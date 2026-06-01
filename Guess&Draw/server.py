__author__ = 'Shahaf Navon'

# ===================================================
# שרת המשחק הראשי — Main Game Server
# אחראי על:
#   - קבלת חיבורי TCP מלקוחות
#   - ניהול thread נפרד לכל לקוח
#   - ניתוב הודעות לפי קוד פרוטוקול
#   - ניהול מחזור חיי המשחק (תורות, סיבובים)
#   - ניהול חדרים ושחקנים בצורה thread-safe
# ===================================================

import socket
import threading
import time
import json
import sys
import os

from auth import signup_user, login_user
from game_logic import (
    Room, generate_room_code, get_word_hint,
    WORD_CHOICE_TIME, DRAWING_TIME
)
from protocol import (
    parse_message, build_message, build_resp, build_draw, build_chat,
    build_score_update, build_turn_end, build_game_over, build_room_update,
    MSG_SIGNUP, MSG_LOGIN, MSG_CREATE_ROOM, MSG_JOIN_ROOM, MSG_START_GAME,
    MSG_DRAW, MSG_CLEAR, MSG_CHAT, MSG_WORD_CHOICE, MSG_LEAVE_ROOM, MSG_RESTART,
    MSG_RESP, MSG_ROOM_CREATED, MSG_ROOM_JOINED, MSG_GAME_START,
    MSG_YOUR_TURN, MSG_TURN_START, MSG_DRAW_DATA, MSG_CLEAR_DATA,
    MSG_CHAT_MSG, MSG_CORRECT, MSG_SCORE_UPDATE, MSG_TIMER,
    MSG_TURN_END, MSG_GAME_OVER, MSG_PLAYER_LEFT, MSG_WORD_HINT, MSG_CHOOSE_WORD,
    STATUS_OK, STATUS_ERROR, MESSAGE_DELIMITER, FIELD_SEPARATOR
)
from crypto_utils import encrypt_message, decrypt_message

# ===================================================
# הגדרות שרת
# ===================================================
HOST = '0.0.0.0'   # מקבל חיבורים מכל כתובת
PORT = 5555         # פורט האזנה

# ===================================================
# מבני נתונים גלובליים — מוגנים ב-locks
#
# rooms:       {room_code: Room}     — כל החדרים הפעילים
# clients:     {socket: username}    — מיפוי socket -> שם משתמש
# user_room:   {username: room_code} — מיפוי משתמש → קוד חדר
# ===================================================
rooms = {}
rooms_lock = threading.Lock()

clients = {}
clients_lock = threading.Lock()

user_room = {}
user_room_lock = threading.Lock()


# ===================================================
# פונקציות שליחת הודעות
# ===================================================

def send_to_client(client_socket, message):
    """
    שולח הודעה מוצפנת ללקוח אחד.
    מצפין לפני שליחה ומוסיף \\n כסיומת.
    שגיאות שליחה מודפסות ומתעלמות (הלקוח ינתק בנפרד).
    """
    try:
        msg_stripped = message.rstrip('\n')
        encrypted = encrypt_message(msg_stripped)
        client_socket.sendall((encrypted + '\n').encode('utf-8'))
    except Exception as e:
        print(f"[ERROR] send_to_client: {e}")


def send_to_room(room, message, exclude=None):
    """
    שולח הודעה לכל השחקנים בחדר.
    exclude: שם משתמש לדלג עליו (לדוגמה: לא לשלוח למצייר את הציור שלו).
    לוקח עותק של רשימת השחקנים לפני שליחה למניעת deadlock.
    """
    with room.lock:
        players_copy = dict(room.players)
    for username, sock in players_copy.items():
        if username != exclude:
            send_to_client(sock, message)


def send_to_user(room, username, message):
    """
    שולח הודעה לשחקן ספציפי בחדר.
    משמש לשליחת מידע פרטי (כגון: המילה למצייר, בחירת מילה).
    """
    with room.lock:
        sock = room.players.get(username)
    if sock:
        send_to_client(sock, message)


# ===================================================
# מחזור חיי המשחק — Game Lifecycle
#
# ארכיטקטורה איטרטיבית: game_loop מריץ לולאה
# שבכל איטרציה מבצעת תור אחד שלם.
# זה מונע stack overflow ברקורסיה עמוקה.
# ===================================================

def wait_for_word_choice(room, drawer, timeout):
    """
    ממתין לבחירת מילה מהמצייר עד timeout שניות.
    בו-זמנית מריץ thread שולח טיימר למצייר בלבד.
    מחזיר True אם נבחרה מילה, False אם פג הזמן.
    """
    def send_timer():
        """Thread נפרד לשליחת ספירה לאחור למצייר."""
        for t in range(timeout, -1, -1):
            if room.current_word or room.state != 'playing':
                break
            send_to_user(room, drawer, build_message(MSG_TIMER, t))
            time.sleep(1)

    threading.Thread(target=send_timer, daemon=True).start()

    # בדיקה כל 0.1 שניות אם המצייר בחר מילה
    start = time.time()
    while time.time() - start < timeout:
        if room.current_word:
            return True
        if room.state != 'playing':
            return False
        time.sleep(0.1)

    return room.current_word is not None


def run_drawing_phase(room, drawer):
    """
    מריץ את שלב הציור של תור אחד.

    תהליך:
    1. שולח רמז ראשוני (כל האותיות מוסתרות) לכולם מלבד המצייר
    2. מאשר למצייר את המילה שבחר
    3. מריץ לולאת טיימר של DRAWING_TIME שניות
    4. בשליש ובשני-שליש של הזמן — שולח רמז חלקי
    5. מסיים אם כולם ניחשו או שהזמן פג
    6. מחשב ניקוד מצייר ומשדר תוצאות

    המילה נשמרת כמשתנה מקומי מיד בתחילת הפונקציה
    כדי למנוע מצב race שבו ניתוק / restart מאפס
    את room.current_word לפני שהפונקציה מסתיימת.
    """
    # שמירת המילה מקומית — מגנה מפני איפוס חיצוני
    word = room.current_word
    if not word:
        return

    print(f"[GAME] Room {room.code}: Drawing phase, word='{word}'")

    # שולח רמז ראשוני — כל האותיות מוסתרות
    hint_msg = build_message(MSG_WORD_HINT, get_word_hint(word, 0.0))
    send_to_room(room, hint_msg, exclude=drawer)

    # מאשר למצייר את המילה
    send_to_user(room, drawer, build_message(MSG_YOUR_TURN, word))

    start_time = time.time()
    hint_sent_at = {0.3: False, 0.6: False}

    # לולאת הציור — מסתיימת בזמן אפס, ניתוק, או כשכולם ניחשו
    while room.state == 'playing':
        elapsed = time.time() - start_time
        remaining = DRAWING_TIME - elapsed

        if remaining <= 0:
            break

        # שולח טיימר לכולם
        send_to_room(room, build_message(MSG_TIMER, int(remaining)))

        # שולח רמז חלקי בשליש ובשני-שליש של הזמן
        fraction = elapsed / DRAWING_TIME
        for reveal_frac in [0.3, 0.6]:
            if fraction >= reveal_frac and not hint_sent_at[reveal_frac]:
                hint_sent_at[reveal_frac] = True
                partial_hint = get_word_hint(word, reveal_frac)
                send_to_room(room,
                             build_message(MSG_WORD_HINT, partial_hint),
                             exclude=drawer)

        # סיום מוקדם — כולם ניחשו
        if room.is_everyone_guessed():
            print(f"[GAME] Room {room.code}: Everyone guessed!")
            break

        time.sleep(1)

    # חישוב ניקוד מצייר ושידור תוצאות הסיבוב
    room.calculate_drawer_score()
    scores = room.get_scores_copy()
    send_to_room(room, build_turn_end(word, scores))


def game_loop(room):
    """
    לולאת המשחק הראשית — איטרטיבית.
    כל איטרציה = תור אחד (בחירת מילה + ציור).
    הלולאה מסתיימת כשnext_turn() מחזיר (None, None),
    ואז נקראת end_game().
    """
    while room.state == 'playing':
        drawer, round_num = room.next_turn()

        # next_turn מחזיר None כשנגמרו כל הסיבובים
        if drawer is None:
            end_game(room)
            return

        print(f"[GAME] Room {room.code}: Round {round_num}, Drawer: {drawer}")

        # הודעה לכולם: תור חדש התחיל
        send_to_room(room,
                     build_message(MSG_TURN_START, drawer, round_num, room.total_rounds))

        # שולח 2 מילות בחירה למצייר בלבד
        words = room.get_two_words()
        send_to_user(room, drawer, build_message(MSG_CHOOSE_WORD, words[0], words[1]))

        # ממתין לבחירת מילה עד WORD_CHOICE_TIME שניות
        word_chosen = wait_for_word_choice(room, drawer, WORD_CHOICE_TIME)

        if not word_chosen:
            # המצייר לא בחר מילה בזמן — דולגים על התור
            print(f"[GAME] Room {room.code}: {drawer} skipped word choice")
            skip_msg = build_message(
                MSG_TURN_END, 'N/A', json.dumps(room.get_scores_copy()))
            send_to_room(room, skip_msg)
            if room.state != 'playing':
                return
            time.sleep(2)
            continue

        if room.state != 'playing':
            return

        # מריץ שלב הציור
        run_drawing_phase(room, drawer)

        if room.state != 'playing':
            return

        # הפסקה קצרה בין תורות
        time.sleep(3)


def end_game(room):
    """
    מסיים את המשחק ומשדר תוצאות סופיות לכולם.
    משנה מצב חדר ל-'ended'.
    """
    print(f"[GAME] Room {room.code}: Game over!")
    room.state = 'ended'
    send_to_room(room, build_game_over(room.get_scores_copy()))


def start_game_thread(room):
    """
    מריץ את game_loop ב-thread נפרד (daemon).
    נקרא כשהמנהל לוחץ "Start Game".
    """
    threading.Thread(target=game_loop, args=(room,), daemon=True).start()


# ===================================================
# טיפול בהודעות נכנסות מלקוחות
# ===================================================

def handle_message(client_socket, raw_message, username):
    """
    מנתח הודעה שהגיעה מלקוח ומפנה לטיפול המתאים.
    נקרא בתוך handle_client לאחר פענוח ההצפנה.

    הודעות Login / Signup לא דורשות שם משתמש מחובר.
    כל שאר הפעולות דורשות username קיים (מחובר).
    """
    parts = parse_message(raw_message)
    if not parts:
        return

    msg_type = parts[0]

    # ──────────────────────────────────────────────────
    # הרשמה — SGNUP|username|email|password
    # ──────────────────────────────────────────────────
    if msg_type == MSG_SIGNUP:
        if len(parts) < 4:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Invalid signup format'))
            return
        uname, email, password = parts[1], parts[2], parts[3]
        success, msg = signup_user(uname, email, password)
        if success:
            send_to_client(client_socket, build_resp(STATUS_OK, 'Signup successful'))
        else:
            send_to_client(client_socket, build_resp(STATUS_ERROR, msg))

    # ──────────────────────────────────────────────────
    # התחברות — LOGIN|username|password
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_LOGIN:
        if len(parts) < 3:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Invalid login format'))
            return
        uname, password = parts[1], parts[2]
        success, msg = login_user(uname, password)
        if success:
            # רושם את הלקוח במילון clients
            with clients_lock:
                clients[client_socket] = uname
            # שולח תשובה עם שם המשתמש (הלקוח ישתמש בו)
            send_to_client(client_socket,
                           build_message(MSG_RESP, STATUS_OK, 'Login successful', uname))
        else:
            send_to_client(client_socket, build_resp(STATUS_ERROR, msg))

    # ──────────────────────────────────────────────────
    # יצירת חדר — CRTRM|rounds
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_CREATE_ROOM:
        if not username:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Not logged in'))
            return

        # בדיקה: השחקן כבר נמצא בחדר — מניעת יצירת חדרים כפולה
        # (נגרם מלחיצה מהירה על Create Room לפני קבלת תשובה מהשרת)
        with user_room_lock:
            existing = user_room.get(username)
        if existing:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Already in a room'))
            return

        # קורא מספר סיבובים (ברירת מחדל: 3, מינ': 2, מקס': 10)
        rounds = 3
        if len(parts) >= 2:
            try:
                rounds = max(2, min(10, int(parts[1])))
            except ValueError:
                pass

        # מייצר קוד חדר ייחודי
        room_code = generate_room_code()
        with rooms_lock:
            while room_code in rooms:
                room_code = generate_room_code()
            new_room = Room(room_code, username, rounds)
            new_room.add_player(username, client_socket)
            rooms[room_code] = new_room

        with user_room_lock:
            user_room[username] = room_code

        send_to_client(client_socket,
                       build_message(MSG_ROOM_CREATED, room_code, rounds))
        print(f"[ROOM] Created room {room_code} by {username}")

    # ──────────────────────────────────────────────────
    # הצטרפות לחדר — JOINR|room_code
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_JOIN_ROOM:
        if not username:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Not logged in'))
            return
        if len(parts) < 2:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'No room code provided'))
            return

        room_code = parts[1]
        with rooms_lock:
            room = rooms.get(room_code)

        if not room:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Room not found'))
            return
        if room.is_full():
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Room is full'))
            return
        if room.state != 'waiting':
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Game already started'))
            return

        # מוסיף שחקן ומשדר עדכון לכולם
        room.add_player(username, client_socket)
        with user_room_lock:
            user_room[username] = room_code

        player_list = room.get_player_list()
        send_to_client(client_socket,
                       build_message(MSG_ROOM_JOINED, room_code,
                                     json.dumps(player_list), room.total_rounds))
        send_to_room(room, build_room_update(player_list))
        print(f"[ROOM] {username} joined room {room_code}")

    # ──────────────────────────────────────────────────
    # התחלת משחק — STRTG|room_code (רק המנהל יכול)
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_START_GAME:
        if not username:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Not logged in'))
            return

        with user_room_lock:
            room_code = user_room.get(username)
        if not room_code:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Not in a room'))
            return

        with rooms_lock:
            room = rooms.get(room_code)
        if not room:
            return

        if room.host != username:
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Only host can start'))
            return
        if not room.can_start():
            send_to_client(client_socket,
                           build_resp(STATUS_ERROR, 'Need at least 2 players'))
            return

        # מתחיל משחק ומריץ game_loop ב-thread
        room.start_game()
        send_to_room(room, build_message(MSG_GAME_START, room.total_rounds))
        start_game_thread(room)
        print(f"[GAME] Game started in room {room_code}")

    # ──────────────────────────────────────────────────
    # בחירת מילה — WRDCH|word (המצייר בוחר)
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_WORD_CHOICE:
        if not username or len(parts) < 2:
            return
        with user_room_lock:
            room_code = user_room.get(username)
        if not room_code:
            return
        with rooms_lock:
            room = rooms.get(room_code)
        if not room:
            return
        room.set_word(parts[1])
        print(f"[GAME] {username} chose word: '{parts[1]}'")

    # ──────────────────────────────────────────────────
    # ציור — DRAW_|x1|y1|x2|y2|color|thickness
    # מועבר רק לשחקנים האחרים בחדר
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_DRAW:
        if not username or len(parts) < 7:
            return
        with user_room_lock:
            room_code = user_room.get(username)
        if not room_code:
            return
        with rooms_lock:
            room = rooms.get(room_code)
        if not room:
            return
        # רק המצייר הנוכחי יכול לשלוח נתוני ציור
        if room.current_drawer != username:
            return
        send_to_room(room,
                     build_message(MSG_DRAW_DATA, *parts[1:]),
                     exclude=username)

    # ──────────────────────────────────────────────────
    # ניקוי לוח — CLEAR
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_CLEAR:
        if not username:
            return
        with user_room_lock:
            room_code = user_room.get(username)
        if not room_code:
            return
        with rooms_lock:
            room = rooms.get(room_code)
        if not room:
            return
        if room.current_drawer == username:
            send_to_room(room,
                         build_message(MSG_CLEAR_DATA),
                         exclude=username)

    # ──────────────────────────────────────────────────
    # צ'אט / ניחוש — CHAT_|message
    # אם המשחק פעיל — בודק אם זהו ניחוש נכון
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_CHAT:
        if not username or len(parts) < 2:
            return
        with user_room_lock:
            room_code = user_room.get(username)
        if not room_code:
            return
        with rooms_lock:
            room = rooms.get(room_code)
        if not room:
            return

        # מחבר חזרה כל החלקים — מתיר '|' בהודעות
        guess_text = FIELD_SEPARATOR.join(parts[1:])

        if room.state == 'playing' and room.current_word:
            is_correct, points = room.handle_guess(username, guess_text)
            if is_correct:
                # ניחוש נכון — מודיע לכולם ומעדכן ניקוד
                send_to_room(room, build_message(MSG_CORRECT, username, points))
                send_to_room(room, build_score_update(room.get_scores_copy()))
            else:
                # ניחוש שגוי — משדר כהודעת צ'אט
                send_to_room(room, build_chat(username, guess_text))
        else:
            # לא במשחק — שולח כהודעת צ'אט רגילה
            send_to_room(room, build_chat(username, guess_text))

    # ──────────────────────────────────────────────────
    # עזיבת חדר — LEVRM
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_LEAVE_ROOM:
        handle_player_disconnect(client_socket, username)

    # ──────────────────────────────────────────────────
    # הפעלה מחדש — RSTAR|room_code (רק המנהל)
    # ──────────────────────────────────────────────────
    elif msg_type == MSG_RESTART:
        if not username:
            return
        with user_room_lock:
            room_code = user_room.get(username)
        if not room_code:
            return
        with rooms_lock:
            room = rooms.get(room_code)
        if not room:
            return

        if room.host == username:
            # מאפס את כל מצב המשחק לחדר חדש
            room.state = 'waiting'
            room.current_round = 0
            room._turns_in_round = 0
            room.current_drawer = None
            room.current_word = None
            room.correct_guessers = []
            room.messages_sent = False
            room.draw_order = []
            for u in room.scores:
                room.scores[u] = 0

            # שולח עדכון רשימת שחקנים — לקוחות יעברו למסך לובי
            player_list = room.get_player_list()
            send_to_room(room, build_room_update(player_list))


# ===================================================
# ניתוק שחקן
# ===================================================

def handle_player_disconnect(client_socket, username):
    """
    מטפל בניתוק שחקן — בין אם מרצון (עזיבת חדר)
    ובין אם כתוצאה מסגירת socket.

    אם המשחק פעיל — מסיים את המשחק ומודיע לשאר.
    אם בהמתנה — מסיר מהחדר ומשדר עדכון.
    אם החדר ריק לגמרי — מוחק אותו.
    """
    print(f"[SERVER] Player disconnected: {username}")

    # מסיר ממיפוי user_room
    with user_room_lock:
        room_code = user_room.pop(username, None)

    if room_code:
        with rooms_lock:
            room = rooms.get(room_code)

        if room:
            was_playing = (room.state == 'playing')
            room.remove_player(username)

            if was_playing:
                # שחקן עזב במהלך משחק — מסיים המשחק
                room.state = 'ended'

                # אם המנהל שעזב — מעבירים ניהול לשחקן הראשון שנשאר,
                # כדי שמישהו אחר יוכל ללחוץ "Play Again" לאחר מכן.
                if room.host == username:
                    remaining = room.get_player_list()
                    if remaining:
                        room.host = remaining[0]
                        print(f"[SERVER] Host transferred to {room.host} in room {room_code}")

                # מודיע לשאר השחקנים על הניתוק
                send_to_room(room, build_message(MSG_PLAYER_LEFT, username))

                # אם כולם עזבו — מוחק את החדר
                if room.player_count() == 0:
                    with rooms_lock:
                        rooms.pop(room_code, None)
                    print(f"[SERVER] Room {room_code} deleted (all players left during game)")
            else:
                # עזב בזמן המתנה — בדיקה אם החדר ריק
                if room.player_count() == 0:
                    with rooms_lock:
                        rooms.pop(room_code, None)
                else:
                    # אם המנהל עזב בזמן המתנה — מעביר ניהול לשחקן הראשון שנשאר
                    if room.host == username:
                        remaining = room.get_player_list()
                        if remaining:
                            room.host = remaining[0]
                            print(f"[SERVER] Host transferred to {room.host} in room {room_code}")
                    # מעדכן את שאר השחקנים ברשימת השחקנים הנוכחית
                    send_to_room(room, build_room_update(room.get_player_list()))

    # הערה: clients.pop אינו נעשה כאן — הלקוח עשוי להמשיך להשתמש בחיבור
    # (לדוגמה: עזב חדר אבל עדיין מחובר ורוצה ליצור חדר חדש).
    # מחיקת הרשומה ב-clients נעשית רק ב-finally של handle_client
    # כשה-socket נסגר לגמרי.


# ===================================================
# לולאת טיפול בלקוח — רצה ב-thread נפרד לכל חיבור
# ===================================================

def handle_client(client_socket, address):
    """
    מטפל בלקוח אחד לאורך כל חיי החיבור.
    קורא נתונים מה-socket לתוך buffer,
    מפצל לפי \\n, מפענח הצפנה, ומפנה ל-handle_message.

    רץ ב-thread daemon — נסגר עם השרת.
    """
    print(f"[SERVER] New connection from {address}")
    buffer = ''

    try:
        while True:
            data = client_socket.recv(4096)
            if not data:
                # הלקוח סגר את החיבור
                break

            buffer += data.decode('utf-8', errors='ignore')

            # מעבד כל הודעה שלמה (מופרדת ב-\n)
            while MESSAGE_DELIMITER in buffer:
                raw_msg, buffer = buffer.split(MESSAGE_DELIMITER, 1)
                if not raw_msg.strip():
                    continue

                # מפענח הצפנה
                try:
                    decrypted = decrypt_message(raw_msg.strip())
                except Exception:
                    decrypted = raw_msg.strip()

                # קורא שם משתמש מהמילון (מוגן)
                with clients_lock:
                    username = clients.get(client_socket, '')

                # מטפל בהודעה — תופס שגיאות כדי לא לשבור את ה-thread
                try:
                    handle_message(client_socket, decrypted, username)
                except Exception as e:
                    print(f"[ERROR] handle_message: {e}")

    except ConnectionResetError:
        print(f"[SERVER] Connection reset by {address}")
    except Exception as e:
        print(f"[ERROR] Client handler error: {e}")
    finally:
        # ניקוי בסיום — נקרא בין אם ניתוק מרצון ובין אם שגיאה.
        # קורא שם משתמש עדיין-קיים לפני שמוחקים.
        with clients_lock:
            username = clients.get(client_socket, '')

        # מנקה חדר/משחק אם הלקוח עדיין שייך לאחד
        if username:
            handle_player_disconnect(client_socket, username)

        # כאן — ורק כאן — מוחקים מ-clients:
        # השרת כבר לא מקבל הודעות מ-socket זה.
        with clients_lock:
            clients.pop(client_socket, None)

        try:
            client_socket.close()
        except Exception:
            pass
        print(f"[SERVER] Connection closed: {address}")


# ===================================================
# פונקציה ראשית — מריצה את השרת
# ===================================================

def main():
    """
    מאתחל socket שרת ומאזין לחיבורים נכנסים.
    לכל חיבור חדש — מריץ thread של handle_client.
    נסגר בנקיון ב-KeyboardInterrupt (Ctrl+C).
    """
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen(10)

    print(f"[SERVER] Draw & Guess Server started on {HOST}:{PORT}")
    print(f"[SERVER] Waiting for connections...")

    try:
        while True:
            client_socket, address = server_socket.accept()
            print(f"[SERVER] Accepted connection from {address}")
            threading.Thread(
                target=handle_client,
                args=(client_socket, address),
                daemon=True
            ).start()
    except KeyboardInterrupt:
        print("\n[SERVER] Shutting down...")
    finally:
        server_socket.close()


if __name__ == '__main__':
    main()
