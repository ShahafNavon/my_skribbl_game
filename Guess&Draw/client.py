__author__ = 'Shahaf Navon'

# ===================================================
# לקוח המשחק הראשי — Main Game Client
# אחראי על:
#   - ניהול מצבי יישום (Welcome → Login → Lobby → Game → GameOver)
#   - חיבור ה-GUI לרשת: שליחת אירועי משתמש כהודעות פרוטוקול
#   - עיבוד הודעות נכנסות מהשרת ועדכון ה-GUI בהתאם
# ===================================================

import pygame
import sys
import json
import threading
import queue

from network import NetworkClient
from gui import (
    WelcomeScreen, LoginScreen, SignupScreen,
    LobbyScreen, GameScreen, GameOverScreen,
    WINDOW_WIDTH, WINDOW_HEIGHT,
    C_GREEN, C_RED, C_MID_GRAY, C_ORANGE, C_ACCENT, C_WHITE, C_TEXT
)
from protocol import (
    parse_message, build_message,
    MSG_SIGNUP, MSG_LOGIN, MSG_CREATE_ROOM, MSG_JOIN_ROOM,
    MSG_START_GAME, MSG_DRAW, MSG_CLEAR, MSG_CHAT,
    MSG_WORD_CHOICE, MSG_LEAVE_ROOM, MSG_RESTART,
    MSG_RESP, MSG_ROOM_CREATED, MSG_ROOM_JOINED, MSG_ROOM_UPDATE,
    MSG_GAME_START, MSG_YOUR_TURN, MSG_TURN_START, MSG_DRAW_DATA,
    MSG_CLEAR_DATA, MSG_CHAT_MSG, MSG_CORRECT, MSG_SCORE_UPDATE,
    MSG_TIMER, MSG_TURN_END, MSG_GAME_OVER, MSG_PLAYER_LEFT,
    MSG_WORD_HINT, MSG_CHOOSE_WORD,
    STATUS_OK, STATUS_ERROR
)

# ===================================================
# הגדרות שרת וקבועי מצב יישום
# ===================================================
SERVER_HOST = '127.0.0.1'
SERVER_PORT = 5555

# מצבי היישום — מגדירים איזה מסך מוצג
STATE_WELCOME = 'welcome'
STATE_LOGIN = 'login'
STATE_SIGNUP = 'signup'
STATE_LOBBY = 'lobby'
STATE_GAME = 'game'
STATE_GAMEOVER = 'gameover'


class GameClient:
    """
    מחלקת הלקוח הראשית.

    מנהלת שלושה שכבות:
    1. מצב — איזה state פעיל (welcome / login / ...)
    2. GUI  — איזה מסך מוצג ואיזה אירועים מגיעים ממנו
    3. רשת  — שליחת הודעות לשרת ועיבוד תשובות
    """

    def __init__(self):
        pygame.init()
        pygame.display.set_caption('Draw & Guess — Skribbl Clone')

        self.window = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()

        # מודול הרשת — מנהל socket ותור הודעות
        self.network = NetworkClient()
        self.connected = False

        # מצב נוכחי ושם משתמש מחובר
        self.state = STATE_WELCOME
        self.username = ''

        # מסכים — נוצרים לפי הצורך בכל מעבר
        self.screen_welcome = WelcomeScreen(self.window)
        self.screen_login = None
        self.screen_signup = None
        self.screen_lobby = None
        self.screen_game = None
        self.screen_gameover = None

        # קוד החדר הנוכחי וניקוד סופי
        self.room_code = ''
        self.final_scores = {}

    # ──────────────────────────────────────────────────
    # ניהול חיבור רשת
    # ──────────────────────────────────────────────────

    def connect_to_server(self):
        """
        מתחבר לשרת אם לא מחובר כבר.
        מגדיר callback לאירוע ניתוק.
        מחזיר True אם מחובר, False אם נכשל.
        """
        if not self.connected:
            success = self.network.connect(SERVER_HOST, SERVER_PORT)
            if success:
                self.connected = True
                self.network.on_disconnect = self._on_disconnect
            return success
        return True

    def _on_disconnect(self):
        """נקרא ב-network thread כשהחיבור נסגר."""
        self.connected = False
        print("[CLIENT] Disconnected from server")

    def send(self, message):
        """
        שולח הודעה לשרת.
        אם לא מחובר — מנסה להתחבר תחילה.
        """
        if not self.connected:
            if not self.connect_to_server():
                return False
        return self.network.send(message)

    # ──────────────────────────────────────────────────
    # עיבוד הודעות נכנסות
    # ──────────────────────────────────────────────────

    def process_incoming(self):
        """
        מרוקן את תור ההודעות הנכנסות ומעבד כל אחת.
        נקרא בכל frame של לולאת ה-GUI (60 פעמים בשנייה).
        """
        while True:
            msg = self.network.get_message()
            if msg is None:
                break
            self._handle_server_message(msg)

    def _handle_server_message(self, raw_msg):
        """
        מנתח הודעה שהגיעה מהשרת ומעדכן את ה-GUI בהתאם.
        כל סוג הודעה מטופל בנפרד לפי קוד הפרוטוקול.
        """
        parts = parse_message(raw_msg)
        if not parts:
            return

        msg_type = parts[0]

        # ── תשובה כללית — RESPN|status|message ──────────
        if msg_type == MSG_RESP:
            if len(parts) < 3:
                return
            status = parts[1]
            message = parts[2]

            if self.state == STATE_LOGIN:
                if status == STATUS_OK:
                    # LOGIN הצליח — קורא שם משתמש מהתשובה
                    uname = (parts[3] if len(parts) > 3
                             else self.screen_login.inp_user.text)
                    self.username = uname
                    self._go_to_lobby()
                else:
                    self.screen_login.status_msg = message
                    self.screen_login.status_color = C_RED

            elif self.state == STATE_SIGNUP:
                if status == STATUS_OK:
                    self.screen_signup.status_msg = 'Account created! Please login.'
                    self.screen_signup.status_color = C_GREEN
                else:
                    self.screen_signup.status_msg = message
                    self.screen_signup.status_color = C_RED

            elif self.state in (STATE_LOBBY, STATE_GAME):
                if status == STATUS_ERROR and self.screen_lobby:
                    self.screen_lobby.status_msg   = message
                    self.screen_lobby.status_color = C_RED

        # ── חדר נוצר — RMCRT|room_code|rounds ───────────
        elif msg_type == MSG_ROOM_CREATED:
            if len(parts) < 2:
                return
            self.room_code = parts[1]
            rounds = int(parts[2]) if len(parts) > 2 else 3
            if self.screen_lobby:
                self.screen_lobby.room_code = self.room_code
                self.screen_lobby.players = [self.username]
                self.screen_lobby.is_host = True
                self.screen_lobby.in_room = True
                self.screen_lobby.status_msg = ''
                self.screen_lobby.rounds = rounds

        # ── הצטרפות לחדר — RMJND|code|players_json|rounds
        elif msg_type == MSG_ROOM_JOINED:
            if len(parts) < 3:
                return
            self.room_code = parts[1]
            players_list = json.loads(parts[2])
            rounds = int(parts[3]) if len(parts) > 3 else 3
            if self.screen_lobby:
                self.screen_lobby.room_code = self.room_code
                self.screen_lobby.players = players_list
                self.screen_lobby.is_host = (players_list[0] == self.username
                                                if players_list else False)
                self.screen_lobby.in_room = True
                self.screen_lobby.status_msg = ''
                self.screen_lobby.rounds = rounds

        # ── עדכון שחקנים — RMUPD|players_json ───────────
        elif msg_type == MSG_ROOM_UPDATE:
            if len(parts) < 2:
                return
            players_list = json.loads(parts[1])

            # אם קיבלנו RMUPD בזמן שאנחנו במסך משחק או סיום —
            # זה אומר שהמנהל הפעיל restart. עוברים חזרה ללובי
            # כדי שכל השחקנים יראו את החדר הממתין.
            if self.state in (STATE_GAME, STATE_GAMEOVER) and self.room_code:
                self._go_to_lobby()

            if self.screen_lobby:
                self.screen_lobby.players = players_list
                self.screen_lobby.is_host = (players_list[0] == self.username
                                              if players_list else False)
                # אם יש room_code — הלקוח עדיין בחדר (לאחר restart)
                if self.room_code and self.username in players_list:
                    self.screen_lobby.in_room = True
                    self.screen_lobby.room_code = self.room_code
                    self.screen_lobby.status_msg = ''

        # ── משחק מתחיל — GMSTR|rounds ────────────────────
        elif msg_type == MSG_GAME_START:
            rounds = int(parts[1]) if len(parts) > 1 else 3
            self._go_to_game(rounds)

        # ── תור חדש — TRNST|drawer|round|total ───────────
        elif msg_type == MSG_TURN_START:
            if len(parts) < 4:
                return
            drawer = parts[1]
            round_num = int(parts[2])
            total_rnds = int(parts[3])

            if self.screen_game:
                # מאפס מצב תור קודם
                self.screen_game.drawer_name = drawer
                self.screen_game.round_num = round_num
                self.screen_game.total_rounds = total_rnds
                self.screen_game.my_turn = (drawer == self.username)
                self.screen_game.drawing_enabled = (drawer == self.username)
                self.screen_game.word_hint = ''
                self.screen_game.current_word = ''
                self.screen_game.choosing_word =  False
                # מאפס מצב ציור — מונע קו-רפאים אם העכבר היה לחוץ בסוף התור הקודם
                self.screen_game.is_drawing = False
                self.screen_game.last_draw_pos = None
                self.screen_game.clear_canvas()

                if drawer == self.username:
                    self.screen_game.add_chat_message(
                        '--- Your turn to draw! ---', C_ORANGE)
                else:
                    self.screen_game.add_chat_message(
                        f'--- {drawer} is drawing ---', C_MID_GRAY)

        # ── בחר מילה — CHSWD|word1|word2 ─────────────────
        elif msg_type == MSG_CHOOSE_WORD:
            if len(parts) < 3:
                return
            if self.screen_game:
                self.screen_game.word_options = [parts[1], parts[2]]
                self.screen_game.choosing_word = True
                self.screen_game.timer = 30

        # ── תורך לצייר — YRTRN|word ──────────────────────
        elif msg_type == MSG_YOUR_TURN:
            if len(parts) < 2:
                return
            if self.screen_game:
                self.screen_game.current_word  = parts[1]
                self.screen_game.choosing_word = False
                self.screen_game.add_chat_message(
                    f'Your word is: {parts[1]}', C_ACCENT)

        # ── נתוני ציור — DRWDT|x1|y1|x2|y2|color|thick ──
        elif msg_type == MSG_DRAW_DATA:
            if len(parts) < 7 or not self.screen_game:
                return
            try:
                x1  = int(parts[1]); y1 = int(parts[2])
                x2  = int(parts[3]); y2 = int(parts[4])
                col = self.screen_game.hex_to_color(parts[5])
                sz  = int(parts[6])
                self.screen_game.draw_line_on_canvas(x1, y1, x2, y2, col, sz)
            except Exception as e:
                print(f"[CLIENT] Draw error: {e}")

        # ── נקה לוח — CLRDT ───────────────────────────────
        elif msg_type == MSG_CLEAR_DATA:
            if self.screen_game:
                self.screen_game.clear_canvas()

        # ── הודעת צ'אט — CHTMS|username|message ──────────
        elif msg_type == MSG_CHAT_MSG:
            if len(parts) < 3:
                return
            sender  = parts[1]
            # מחבר חזרה — מתיר '|' בגוף ההודעה
            message = '|'.join(parts[2:])
            if self.screen_game:
                col = C_ACCENT if sender == self.username else C_TEXT
                self.screen_game.add_chat_message(f'{sender}: {message}', col)

        # ── ניחוש נכון — CRRCT|username|points ───────────
        elif msg_type == MSG_CORRECT:
            if len(parts) < 3:
                return
            guesser = parts[1]
            points  = parts[2]
            if self.screen_game:
                self.screen_game.add_chat_message(
                    f'🎉 {guesser} guessed correctly! +{points}', C_GREEN)
                # קונפטי רק אם אנחנו הניחשנו נכון
                if guesser == self.username:
                    self.screen_game.trigger_confetti()

        # ── עדכון ניקוד — SCRUP|scores_json ──────────────
        elif msg_type == MSG_SCORE_UPDATE:
            if len(parts) < 2:
                return
            try:
                scores = json.loads(parts[1])
                if self.screen_game:
                    self.screen_game.scores = scores
            except Exception:
                pass

        # ── טיימר — TIMER|seconds_left ───────────────────
        elif msg_type == MSG_TIMER:
            if len(parts) < 2:
                return
            try:
                t = int(parts[1])
                if self.screen_game:
                    self.screen_game.timer = t
            except Exception:
                pass

        # ── סיום סיבוב — TRNND|word|scores_json ──────────
        elif msg_type == MSG_TURN_END:
            if len(parts) < 3:
                return
            word = parts[1]
            try:
                scores = json.loads(parts[2])
            except Exception:
                scores = {}
            if self.screen_game:
                self.screen_game.scores = scores
                self.screen_game.drawing_enabled = False
                self.screen_game.choosing_word = False
                self.screen_game.add_chat_message(
                    f'--- Round over! The word was: {word} ---', C_ORANGE)

        # ── משחק נגמר — GMOVR|final_scores_json ──────────
        elif msg_type == MSG_GAME_OVER:
            if len(parts) < 2:
                return
            try:
                final = json.loads(parts[1])
            except Exception:
                final = {}
            self.final_scores = final
            self._go_to_gameover()

        # ── שחקן עזב — PLYLF|username ────────────────────
        elif msg_type == MSG_PLAYER_LEFT:
            leaver = parts[1] if len(parts) > 1 else 'A player'
            if self.screen_game:
                self.screen_game.add_chat_message(
                    f'⚠️ {leaver} left the game!', C_RED)
                # מפסיק ציור ומאפס מצב עכבר — מונע קו-רפאים
                self.screen_game.drawing_enabled = False
                self.screen_game.is_drawing = False
                self.screen_game.last_draw_pos = None
            # עובר לסיום עם הניקוד הקיים
            if self.state == STATE_GAME:
                self.final_scores = (self.screen_game.scores
                                     if self.screen_game else {})
                self._go_to_gameover()

        # ── רמז מילה — WRDHN|hint_string ─────────────────
        elif msg_type == MSG_WORD_HINT:
            if len(parts) < 2:
                return
            # רמז מוצג רק לשחקנים שאינם המצייר
            if self.screen_game and not self.screen_game.my_turn:
                self.screen_game.word_hint = parts[1]

    # ──────────────────────────────────────────────────
    # מעברי מצב בין מסכים
    # ──────────────────────────────────────────────────

    def _go_to_lobby(self):
        """מעבר למסך לובי לאחר login מוצלח."""
        self.state = STATE_LOBBY
        self.screen_lobby = LobbyScreen(self.window, self.username)

    def _go_to_game(self, rounds):
        """מעבר למסך משחק כשהשרת שולח GAME_START."""
        self.state = STATE_GAME
        self.screen_game = GameScreen(self.window, self.username)
        self.screen_game.total_rounds = rounds

    def _go_to_gameover(self):
        """מעבר למסך תוצאות עם הניקוד הסופי."""
        self.state = STATE_GAMEOVER
        self.screen_gameover = GameOverScreen(
            self.window, self.username, self.final_scores)

    # ──────────────────────────────────────────────────
    # לולאה ראשית — Main Loop
    # ──────────────────────────────────────────────────

    def run(self):
        """
        לולאת המשחק הראשית — 60 FPS.

        בכל frame:
        1. מעבד אירועי pygame (עכבר, מקלדת, סגירה)
        2. מרוקן תור הודעות נכנסות מהשרת
        3. מצייר את המסך הנוכחי
        4. מחכה ל-frame הבא (clock.tick)
        """
        self.connect_to_server()

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                self._handle_event(event)

            if self.connected:
                self.process_incoming()

            self._draw_current_screen()
            pygame.display.flip()
            self.clock.tick(60)

    def _handle_event(self, event):
        """
        מנתב אירועי pygame למסך הנוכחי ומטפל בתוצאות.
        כל מסך מחזיר string / tuple המתאר את הפעולה הרצויה.
        """

        # ── מסך ברוכים הבאים ─────────────────────────
        if self.state == STATE_WELCOME:
            result = self.screen_welcome.handle_event(event)
            if result == 'go_login':
                self.state = STATE_LOGIN
                self.screen_login = LoginScreen(self.window)
            elif result == 'go_signup':
                self.state = STATE_SIGNUP
                self.screen_signup = SignupScreen(self.window)

        # ── מסך התחברות ──────────────────────────────
        elif self.state == STATE_LOGIN:
            result = self.screen_login.handle_event(event)
            if result == 'go_welcome':
                self.state = STATE_WELCOME
            elif isinstance(result, tuple) and result[0] == 'login':
                _, username, password = result
                if not username.strip() or not password.strip():
                    self.screen_login.status_msg = 'Please fill all fields'
                    self.screen_login.status_color = C_RED
                    return
                if not self.connect_to_server():
                    self.screen_login.status_msg = 'Cannot connect to server'
                    self.screen_login.status_color = C_RED
                    return
                self.send(build_message(MSG_LOGIN, username.strip(), password))
                self.screen_login.status_msg = 'Logging in...'
                self.screen_login.status_color = C_MID_GRAY

        # ── מסך הרשמה ────────────────────────────────
        elif self.state == STATE_SIGNUP:
            result = self.screen_signup.handle_event(event)
            if result == 'go_welcome':
                self.state = STATE_WELCOME
            elif isinstance(result, tuple) and result[0] == 'signup':
                _, username, email, password = result
                if not username.strip() or not email.strip() or not password.strip():
                    self.screen_signup.status_msg = 'Please fill all fields'
                    self.screen_signup.status_color = C_RED
                    return
                if not self.connect_to_server():
                    self.screen_signup.status_msg = 'Cannot connect to server'
                    self.screen_signup.status_color = C_RED
                    return
                self.send(build_message(MSG_SIGNUP,
                                        username.strip(), email.strip(), password))
                self.screen_signup.status_msg = 'Creating account...'
                self.screen_signup.status_color = C_MID_GRAY

        # ── מסך לובי ─────────────────────────────────
        elif self.state == STATE_LOBBY:
            result = self.screen_lobby.handle_event(event)

            if result == 'logout':
                # ניתוק ומעבר למסך פתיחה
                self.network.disconnect()
                self.connected = False
                self.username = ''
                self.room_code = ''
                self.state = STATE_WELCOME
                self.screen_welcome = WelcomeScreen(self.window)

            elif isinstance(result, tuple) and result[0] == 'create_room':
                self.send(build_message(MSG_CREATE_ROOM, result[1]))

            elif isinstance(result, tuple) and result[0] == 'join_room':
                self.send(build_message(MSG_JOIN_ROOM, result[1]))

            elif result == 'start_game':
                self.send(build_message(MSG_START_GAME, self.room_code))

            elif result == 'leave_room':
                # שולח עזיבת חדר ומאפס מצב לובי
                self.send(build_message(MSG_LEAVE_ROOM))
                self.room_code = ''
                if self.screen_lobby:
                    self.screen_lobby.in_room = False
                    self.screen_lobby.room_code = ''
                    self.screen_lobby.players = []
                    self.screen_lobby.is_host = False
                    self.screen_lobby.status_msg = 'You left the room'
                    self.screen_lobby.status_color = C_MID_GRAY

        # ── מסך משחק ─────────────────────────────────
        elif self.state == STATE_GAME:
            result = self.screen_game.handle_event(event)
            if isinstance(result, tuple):
                action = result[0]
                if action == 'draw':
                    # שולח קואורדינטות ציור לשרת
                    _, x1, y1, x2, y2, color_hex, size = result
                    self.send(build_message(MSG_DRAW, x1, y1, x2, y2, color_hex, size))
                elif action == 'chat':
                    self.send(build_message(MSG_CHAT, result[1]))
                elif action == 'choose_word':
                    # המצייר בחר מילה — מעדכן מקומית ושולח לשרת
                    _, word = result
                    self.screen_game.choosing_word = False
                    self.screen_game.current_word = word
                    self.send(build_message(MSG_WORD_CHOICE, word))
            elif result == 'clear_canvas':
                self.screen_game.clear_canvas()
                self.send(build_message(MSG_CLEAR))

        # ── מסך סיום ─────────────────────────────────
        elif self.state == STATE_GAMEOVER:
            result = self.screen_gameover.handle_event(event)
            if result == 'restart':
                # עובר ללובי עם מצב החדר הקיים.
                # is_host מוגדר False כי איננו יודעים בצד הלקוח מי המנהל
                # הנוכחי — הערך הנכון יגיע מהשרת ב-RMUPD שנשלח בתגובה ל-RSTAR.
                self._go_to_lobby()
                if self.screen_lobby and self.room_code:
                    self.screen_lobby.in_room = True
                    self.screen_lobby.room_code = self.room_code
                    self.screen_lobby.is_host = False
                    self.screen_lobby.players = [self.username]
                    self.screen_lobby.status_msg = 'Waiting for host...'
                    self.screen_lobby.status_color = C_MID_GRAY
                self.send(build_message(MSG_RESTART, self.room_code))

            elif result == 'exit':
                self.network.disconnect()
                pygame.quit()
                sys.exit()

    def _draw_current_screen(self):
        """מצייר את המסך המתאים למצב הנוכחי."""
        if self.state == STATE_WELCOME:
            self.screen_welcome.draw()
        elif self.state == STATE_LOGIN and self.screen_login:
            self.screen_login.draw()
        elif self.state == STATE_SIGNUP and self.screen_signup:
            self.screen_signup.draw()
        elif self.state == STATE_LOBBY and self.screen_lobby:
            self.screen_lobby.draw()
        elif self.state == STATE_GAME and self.screen_game:
            self.screen_game.draw()
        elif self.state == STATE_GAMEOVER and self.screen_gameover:
            self.screen_gameover.draw()


# ===================================================
# נקודת כניסה
# ===================================================
if __name__ == '__main__':
    client = GameClient()
    client.run()
