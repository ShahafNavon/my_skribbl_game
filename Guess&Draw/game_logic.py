__author__ = 'Shahaf Navon'

# ===================================================
# מודול לוגיקת המשחק — Game Logic
# אחראי על: ניהול חדרים, תורות, ניקוד, ורמזים.
# אינו תלוי ב-GUI ואינו שולח הודעות רשת ישירות.
# ===================================================

import random
import string
import threading
import time
import json

# ===================================================
# בנק המילים — Word Bank
#  מילים באנגלית מחולקות לקטגוריות
# ===================================================
WORD_BANK = [
    # חיות
    'elephant', 'giraffe', 'penguin', 'dolphin', 'butterfly', 'crocodile',
    'kangaroo', 'octopus', 'flamingo', 'hedgehog', 'cheetah', 'peacock',
    # אוכל
    'pizza', 'hamburger', 'spaghetti', 'watermelon', 'strawberry', 'broccoli',
    'cupcake', 'sandwich', 'pancake', 'avocado', 'sushi', 'donut',
    # מקומות
    'volcano', 'lighthouse', 'castle', 'pyramid', 'skyscraper', 'treehouse',
    'windmill', 'igloo', 'cathedral', 'stadium', 'aquarium', 'library',
    # עצמים
    'telescope', 'umbrella', 'backpack', 'helicopter', 'submarine', 'bicycle',
    'compass', 'keyboard', 'microphone', 'skateboard', 'trampoline', 'lantern',
    # פעולות
    'swimming', 'climbing', 'cooking', 'painting', 'dancing', 'reading',
    'sleeping', 'laughing', 'jumping', 'singing', 'fishing', 'running',
    # טבע
    'rainbow', 'thunderstorm', 'snowflake', 'tornado', 'waterfall', 'glacier',
    'desert', 'forest', 'canyon', 'meteor', 'sunrise', 'earthquake',
]

# ===================================================
# הגדרות ניקוד
# ===================================================
FIRST_GUESS_POINTS  = 500   # ניחוש ראשון נכון
GUESS_PENALTY       = 50    # ירידה בנקודות לכל ניחוש נוסף
DRAWER_POINTS_BASE  = 50    # נקודות למצייר לכל שחקן שניחש
DRAWER_NO_GUESS_PTS = 75    # נקודות למצייר אם אף אחד לא שלח הודעה

# ===================================================
# הגדרות זמן (בשניות)
# ===================================================
WORD_CHOICE_TIME = 30   # זמן לבחירת מילה
DRAWING_TIME     = 90   # זמן לציור


def generate_room_code():
    """
    מייצר קוד חדר אקראי של 8 תווים (אותיות + ספרות).
    לדוגמה: 'aB3xK9Qr'
    """
    chars = string.ascii_letters + string.digits
    return ''.join(random.choices(chars, k=8))


def get_word_hint(word, reveal_fraction=0.0):
    """
    יוצר רמז למילה — מחליף אותיות שלא נחשפו ב-'_'.

    reveal_fraction: אחוז האותיות שנחשפות (0.0 עד 1.0).
    לדוגמה עבור 'elephant' עם reveal_fraction=0.0:
        '_ _ _ _ _ _ _ _'
    עם reveal_fraction=0.5:
        'e _ e _ h _ n _'  (תלוי ב-seed)

    משתמש ב-random.Random(word) כ-seed כדי שאותן האותיות
    תמיד ייחשפו בכל קריאה עם אותה מילה — הרמז לא "מתנדנד".
    """
    if reveal_fraction == 0.0:
        # בתחילת הסיבוב — כל האותיות מוסתרות
        hint = ['_' if c != ' ' else ' ' for c in word]
    else:
        # בוחר אינדקסים של אותיות לחשיפה באמצעות seed קבוע
        letters = [i for i, c in enumerate(word) if c.isalpha()]
        num_reveal = int(len(letters) * reveal_fraction)
        rng = random.Random(word)   # seed מבוסס המילה — עקבי
        shuffled = letters[:]
        rng.shuffle(shuffled)
        revealed = set(shuffled[:num_reveal])

        hint = []
        for i, c in enumerate(word):
            if c == ' ':
                hint.append(' ')
            elif i in revealed:
                hint.append(c)   # אות חשופה
            else:
                hint.append('_') # אות מוסתרת

    # מחזיר רמז עם רווחים בין כל תו: '_ _ e _ _ _ _ _'
    return ' '.join(hint)


# ===================================================
# מחלקת חדר משחק
# ===================================================

class Room:
    """
    מייצג חדר משחק אחד.

    שומר את רשימת השחקנים, מצב המשחק, הניקוד, סדר
    הציור, ומידע על הסיבוב הנוכחי.
    כל גישה לנתונים משותפים מוגנת ב-lock.
    """

    def __init__(self, room_code, host_username, rounds):
        # פרטי החדר הבסיסיים
        self.code = room_code
        self.host = host_username
        self.total_rounds = rounds

        # שחקנים וניקוד
        self.players = {}   # {username: client_socket}
        self.scores = {}   # {username: int}

        # מצב המשחק: 'waiting' | 'playing' | 'ended'
        self.state = 'waiting'

        # מצב הסיבוב הנוכחי
        self.current_round = 0
        self.current_drawer = None
        self.current_word = None
        self.draw_order = []    # סדר הציור המעורבב

        # מעקב אחר ניחושים בסיבוב
        self.correct_guessers = []   # שחקנים שניחשו נכון בסיבוב זה
        self.messages_sent = False  # האם נשלחה הודעה כלשהי בסיבוב
        self._turns_in_round = 0    # מספר תורות שהתבצעו בסיבוב הנוכחי

        # נעילה לגישה בטוחה ב-multi-thread
        self.lock = threading.Lock()

    # ──────────────────────────────────────────────────
    # ניהול שחקנים
    # ──────────────────────────────────────────────────

    def add_player(self, username, client_socket):
        """מוסיף שחקן לחדר ומאתחל את ניקודו לאפס."""
        with self.lock:
            self.players[username] = client_socket
            self.scores[username]  = 0

    def remove_player(self, username):
        """מסיר שחקן מהחדר (בניתוק / עזיבה)."""
        with self.lock:
            self.players.pop(username, None)

    def get_player_list(self):
        """מחזיר רשימת שמות השחקנים בחדר."""
        with self.lock:
            return list(self.players.keys())

    def is_full(self):
        """מחזיר True אם החדר מלא (מקסימום 6 שחקנים)."""
        with self.lock:
            return len(self.players) >= 6

    def can_start(self):
        """מחזיר True אם יש לפחות 2 שחקנים — מינימום להתחלה."""
        with self.lock:
            return len(self.players) >= 2

    def player_count(self):
        """מחזיר את מספר השחקנים הנוכחי באופן thread-safe."""
        with self.lock:
            return len(self.players)

    # ──────────────────────────────────────────────────
    # ניהול משחק
    # ──────────────────────────────────────────────────

    def start_game(self):
        """
        מתחיל את המשחק: מגריל סדר ציור, מאפס ניקוד וסיבובים.
        """
        with self.lock:
            self.state = 'playing'
            self.current_round = 0
            self._turns_in_round = 0
            self.draw_order = list(self.players.keys())
            random.shuffle(self.draw_order)  # מגריל את סדר הציור
            for u in self.players:
                self.scores[u] = 0           # מאפס ניקוד לכולם

    def next_turn(self):
        """
        מחשב מי המצייר הבא ומעדכן את הסיבוב.
        מחזיר (drawer_username, round_number).
        מחזיר (None, None) כשנגמרו כל הסיבובים.

        לוגיקת הסיבובים:
        - כל שחקן מצייר פעם אחת בכל סיבוב
        - אחרי שכולם ציירו — עוברים לסיבוב הבא
        - כשמספר הסיבובים מגיע ל-total_rounds — המשחק נגמר
        """
        with self.lock:
            played_in_round = self._turns_in_round

            # בדיקה: כולם ציירו בסיבוב הנוכחי — עוברים לסיבוב הבא
            if played_in_round >= len(self.draw_order):
                self.current_round  += 1
                self._turns_in_round = 0
                played_in_round = 0

            # בדיקה: נגמרו כל הסיבובים — המשחק הסתיים
            if self.current_round >= self.total_rounds:
                return None, None

            # קובע מי המצייר הבא לפי סדר ההגרלה
            drawer = self.draw_order[played_in_round]
            self._turns_in_round = played_in_round + 1

            # מאפס מצב סיבוב
            self.current_drawer = drawer
            self.correct_guessers = []
            self.messages_sent = False
            self.current_word = None

            return drawer, self.current_round + 1

    # ──────────────────────────────────────────────────
    # מילים
    # ──────────────────────────────────────────────────

    def get_two_words(self):
        """בוחר 2 מילים אקראיות מהבנק לבחירת המצייר."""
        return random.sample(WORD_BANK, 2)

    def set_word(self, word):
        """קובע את המילה לסיבוב הנוכחי (לאחר שהמצייר בחר)."""
        with self.lock:
            self.current_word = word

    # ──────────────────────────────────────────────────
    # ניחושים וניקוד
    # ──────────────────────────────────────────────────

    def handle_guess(self, guesser_username, guess_text):
        """
        מטפל בניחוש של שחקן ומחשב ניקוד.
        מחזיר (is_correct: bool, points_awarded: int).

        כללים:
        - המצייר אינו יכול לנחש
        - שחקן שניחש נכון אינו מקבל נקודות שוב
        - הניקוד יורד ב-GUESS_PENALTY לכל ניחוש נוסף
        - מינימום 100 נקודות לניחוש נכון
        """
        with self.lock:
            # המצייר לא מנחש
            if guesser_username == self.current_drawer:
                return False, 0
            # שחקן שכבר ניחש לא מנחש שוב
            if guesser_username in self.correct_guessers:
                return False, 0

            self.messages_sent = True  # מסמן שנשלחה הודעה בסיבוב

            # בדיקה: ניחוש נכון?
            if (self.current_word and
                    guess_text.strip().lower() == self.current_word.lower()):
                guess_number = len(self.correct_guessers)
                points = max(100, FIRST_GUESS_POINTS - guess_number * GUESS_PENALTY)
                self.scores[guesser_username] = (
                    self.scores.get(guesser_username, 0) + points)
                self.correct_guessers.append(guesser_username)
                return True, points

            return False, 0

    def calculate_drawer_score(self):
        """
        מחשב ומוסיף נקודות למצייר בסוף סיבוב.
        אם אף אחד לא ניחש ואף אחד לא שלח הודעה — 75 נקודות.
        אחרת: 30 × מספר המנחשים הנכונים.
        מחזיר את הנקודות שנוספו.
        """
        with self.lock:
            num_correct = len(self.correct_guessers)
            if num_correct == 0:
                points = DRAWER_NO_GUESS_PTS if not self.messages_sent else 0
            else:
                points = DRAWER_POINTS_BASE * num_correct

            if self.current_drawer:
                self.scores[self.current_drawer] = (
                    self.scores.get(self.current_drawer, 0) + points)
            return points

    def get_scores_copy(self):
        """מחזיר עותק של מילון הניקוד (לשידור ללקוחות)."""
        with self.lock:
            return dict(self.scores)

    def is_everyone_guessed(self):
        """
        מחזיר True אם כל השחקנים (מלבד המצייר) ניחשו נכון.
        משמש לסיום מוקדם של הסיבוב.
        """
        with self.lock:
            guessers = [u for u in self.players if u != self.current_drawer]
            return (len(self.correct_guessers) >= len(guessers)
                    and len(guessers) > 0)
