__author__ = 'Shahaf Navon'

# ===================================================
# מודול ה-GUI — ממשק המשתמש הגרפי
# כולל את כל המסכים, כפתורים, שדות קלט, וציור.
# מבוסס על pygame ומעוצב בסגנון colorful/playful
# בהשראת Skribbl.io.
# ===================================================

import pygame
import sys
import random
import math

# אתחול pygame ומודול הפונטים
pygame.init()
pygame.font.init()

# ===================================================
# גודל החלון
# ===================================================
WINDOW_WIDTH  = 1100
WINDOW_HEIGHT = 750

# ===================================================
# צבעים — Color Palette
# ===================================================
C_BG         = (255, 252, 238)   # רקע קרם חמים
C_PANEL      = (255, 255, 255)   # פנל לבן
C_OUTLINE    = (28,  28,  28)    # מסגרת שחורה דקה
C_DARK       = (35,  35,  40)    # טקסט כהה
C_TEXT       = (45,  45,  50)    # טקסט רגיל
C_TEXT_LIGHT = (140, 140, 150)   # טקסט משני
C_WHITE      = (255, 255, 255)   # לבן טהור
C_BLACK      = (0,   0,   0)     # שחור
C_CANVAS     = (255, 255, 255)   # רקע לוח הציור
C_LIGHT_GRAY = (236, 236, 240)   # אפור בהיר לקווים ורקעים
C_MID_GRAY   = (160, 160, 168)   # אפור בינוני

# צבעים עיקריים לכפתורים ומרכיבי UI
C_BLUE   = (59,  130, 246)   # כחול — כפתורים ראשיים
C_RED    = (239, 68,  68)    # אדום — שגיאות, עזיבה
C_GREEN  = (34,  197, 94)    # ירוק — אישור, ניחוש נכון
C_YELLOW = (250, 204, 21)    # צהוב — כותרת Game Over
C_ORANGE = (249, 115, 22)    # כתום — קוד חדר, אזהרות
C_PURPLE = (168, 85,  247)   # סגול — Signup, ניקוד
C_PINK   = (236, 72,  153)   # ורוד
C_CYAN   = (6,   182, 212)   # ציאן
C_TEAL   = (20,  184, 166)   # טיל
C_BROWN  = (120, 77,  50)    # חום

# כינויים לתאימות עם client.py
C_ACCENT  = C_BLUE
C_ACCENT2 = C_PURPLE

# ===================================================
# בועות רקע — blob decorations
# כל tuple: (cx, cy, radius, color)
# מצוירות כמעגלים שקופים על הרקע
# ===================================================
_BLOBS = [
    (90,   68,  120, (255, 218, 120)),   # צהוב — שמאל עליון
    (975, 105,   90, (170, 210, 255)),   # תכלת — ימין עליון
    (155, 695,  105, (170, 255, 190)),   # ירוק — שמאל תחתון
    (985, 665,  115, (255, 185, 215)),   # ורוד — ימין תחתון
    (545, 695,   80, (255, 218, 175)),   # אפרסק — מרכז תחתון
]

# ===================================================
# פלטת צבעי ציור — 16 צבעים, 2 שורות × 8
# ===================================================
PALETTE_COLORS = [
    (0,   0,   0),      # שחור
    (80,  80,  80),     # אפור כהה
    (160, 160, 160),    # אפור בינוני
    (255, 255, 255),    # לבן
    (120, 77,  50),     # חום
    (239, 68,  68),     # אדום
    (249, 115, 22),     # כתום
    (250, 204, 21),     # צהוב
    (34,  197, 94),     # ירוק
    (6,   182, 212),    # ציאן
    (59,  130, 246),    # כחול
    (168, 85,  247),    # סגול
    (236, 72,  153),    # ורוד
    (20,  184, 166),    # טיל
    (132, 204, 22),     # ירוק-לימון
    (255, 213, 170),    # בז' / גוון עור
]

# ===================================================
# פונטים — Font System
# מנסה פונטים ידידותיים לפי סדר עדיפות
# ===================================================
def get_font(size, bold=False):
    """
    טוען פונט מערכת לפי רשימת עדיפויות.
    אם אף פונט לא נמצא — חוזר לפונט ברירת מחדל של pygame.
    """
    for name in ('Segoe UI', 'Arial Rounded MT Bold', 'Trebuchet MS', 'Arial'):
        try:
            return pygame.font.SysFont(name, size, bold=bold)
        except Exception:
            continue
    return pygame.font.Font(None, size + 4)

FONT_LOGO  = get_font(40, bold=True)   # לוגו גדול
FONT_TITLE = get_font(46, bold=True)   # כותרת
FONT_BIG   = get_font(30, bold=True)   # כותרת בינונית
FONT_MED   = get_font(21, bold=True)   # טקסט בינוני
FONT_NORM  = get_font(18)              # טקסט רגיל
FONT_SMALL = get_font(15)              # טקסט קטן
FONT_TINY  = get_font(13)              # טקסט זעיר (צ'אט)


# ===================================================
# פונקציות ציור עזר
# ===================================================

def draw_bg(surface):
    """
    מצייר את הרקע הקרם + בועות הצבע העיגוליות.
    נקרא בתחילת כל draw() של כל מסך.
    """
    surface.fill(C_BG)
    for bx, by, br, col in _BLOBS:
        # Surface עם ערוץ alpha לשקיפות
        s = pygame.Surface((br * 2, br * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*col, 30), (br, br), br)
        surface.blit(s, (bx - br, by - br))


def draw_panel(surface, rect, radius=14, bg=C_PANEL,
               border_col=C_OUTLINE, border_w=2):
    """
    מצייר כרטיס מעוגל עם מסגרת.
    משמש לכל הפנלים, כרטיסי שחקנים וחלונות.
    """
    pygame.draw.rect(surface, bg,         rect, border_radius=radius)
    pygame.draw.rect(surface, border_col, rect, border_w, border_radius=radius)


def draw_text(surface, text, font, color, x, y):
    """מצייר טקסט בנקודה (x, y) — פינה שמאל עליונה."""
    surf = font.render(text, True, color)
    surface.blit(surf, (x, y))


def draw_text_centered(surface, text, font, color, cx, cy):
    """מצייר טקסט ממורכז סביב נקודה (cx, cy)."""
    surf = font.render(text, True, color)
    surface.blit(surf, surf.get_rect(center=(cx, cy)))


def draw_logo(surface, cx, cy, font=None):
    """
    מצייר את לוגו 'GUESS & DRAW' עם כל מילה בצבע שונה.
    GUESS — כתום, & — כהה, DRAW — כחול.
    """
    f = font or FONT_LOGO
    parts = [('GUESS', C_ORANGE), (' & ', C_DARK), ('DRAW', C_BLUE)]
    surfs = [f.render(w, True, c) for w, c in parts]
    total_w = sum(s.get_width() for s in surfs)
    x = cx - total_w // 2
    for surf in surfs:
        surface.blit(surf, (x, cy - surf.get_height() // 2))
        x += surf.get_width()


def draw_logo_small(surface, cx, cy):
    """גרסה קומפקטית של הלוגו לשימוש בסרגלי כותרת."""
    parts = [('GUESS', C_ORANGE), (' & ', C_DARK), ('DRAW', C_BLUE)]
    surfs = [FONT_MED.render(w, True, c) for w, c in parts]
    total_w = sum(s.get_width() for s in surfs)
    x = cx - total_w // 2
    for surf in surfs:
        surface.blit(surf, (x, cy - surf.get_height() // 2))
        x += surf.get_width()


# ===================================================
# מערכת קונפטי — Confetti Particle System
# ===================================================

class ConfettiSystem:
    """
    מערכת חלקיקי קונפטי — מוצגת כשניחוש נכון.

    כל חלקיק הוא מילון עם מיקום, מהירות,
    זווית, גודל, צבע ואורך חיים.
    בכל frame מתעדכן המיקום ומוסרים חלקיקים מתים.
    """
    _COLS = [C_YELLOW, C_ORANGE, C_RED, C_GREEN,
             C_BLUE, C_PURPLE, C_PINK, C_CYAN]

    def __init__(self):
        self.particles = []

    @property
    def active(self):
        """מחזיר True כל עוד יש חלקיקים חיים."""
        return bool(self.particles)

    def trigger(self):
        """מפעיל את הקונפטי — יוצר 80 חלקיקים חדשים."""
        self.particles.clear()
        for _ in range(80):
            life = random.randint(90, 160)
            self.particles.append({
                'x':     random.randint(120, WINDOW_WIDTH - 120),
                'y':     random.randint(-40, 50),
                'vx':    random.uniform(-2.0, 2.0),    # מהירות אופקית
                'vy':    random.uniform(2.5, 6.5),     # מהירות אנכית
                'w':     random.randint(7, 14),        # רוחב
                'h':     random.randint(5, 10),        # גובה
                'color': random.choice(self._COLS),
                'life':  life,
                'max':   life,
                'angle': random.uniform(0, 360),       # זווית ראשונית
                'spin':  random.uniform(-5, 5),        # מהירות סיבוב
            })

    def update_and_draw(self, surface):
        """
        מעדכן מיקום כל חלקיק ומצייר אותו.
        חלקיקים שפג חיים / יצאו מהמסך מוסרים.
        """
        if not self.particles:
            return
        alive = []
        for p in self.particles:
            # עדכון פיזיקה
            p['x']     += p['vx']
            p['y']     += p['vy']
            p['vy']     = min(p['vy'] + 0.13, 11)  # כבידה
            p['life']  -= 1
            p['angle'] += p['spin']

            if p['life'] > 0 and p['y'] < WINDOW_HEIGHT + 30:
                # שקיפות יורדת עם הזמן
                alpha = max(0, int(255 * p['life'] / p['max']))
                s = pygame.Surface((p['w'], p['h']), pygame.SRCALPHA)
                s.fill((*p['color'], alpha))
                rot = pygame.transform.rotate(s, p['angle'])
                surface.blit(rot, (int(p['x']), int(p['y'])))
                alive.append(p)
        self.particles = alive


# ===================================================
# כפתור — Button Widget
# ===================================================

class Button:
    """
    כפתור מלבני מעוגל עם אפקט hover ומצב disabled.
    עם מסגרת שחורה דקה בכל מצב.
    """

    def __init__(self, x, y, w, h, text, color=None,
                 text_color=C_WHITE, radius=12, font=None, outline=C_OUTLINE):
        self.rect     = pygame.Rect(x, y, w, h)
        self.text     = text
        self.color    = color or C_BLUE    # צבע רקע
        self.tc       = text_color         # צבע טקסט
        self.radius   = radius             # עיגול פינות
        self.font     = font or FONT_MED
        self.hovered  = False
        self.disabled = False
        self.outline  = outline

    def draw(self, surface):
        """מצייר את הכפתור — אפור אם disabled, בהיר אם hovered."""
        if self.disabled:
            fill = (185, 185, 192)
        elif self.hovered:
            # מבהיר את הצבע ב-hover
            fill = tuple(min(255, c + 30) for c in self.color)
        else:
            fill = self.color
        pygame.draw.rect(surface, fill, self.rect, border_radius=self.radius)
        pygame.draw.rect(surface, self.outline, self.rect, 2,
                         border_radius=self.radius)
        surf = self.font.render(self.text, True, self.tc)
        surface.blit(surf, surf.get_rect(center=self.rect.center))

    def handle_event(self, event):
        """
        מטפל באירועי עכבר.
        מחזיר True אם לחצו על הכפתור (ולא disabled).
        """
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.rect.collidepoint(event.pos) and not self.disabled):
            return True
        return False


# ===================================================
# שדה קלט טקסט — TextInput Widget
# ===================================================

class TextInput:
    """
    שדה קלט טקסט עם placeholder, cursor מהבהב ומצב סיסמה.
    מוגבל ל-max_len תווים.
    """

    def __init__(self, x, y, w, h, placeholder='', password=False, max_len=50):
        self.rect        = pygame.Rect(x, y, w, h)
        self.placeholder = placeholder
        self.password    = password    # אם True — מציג '*' במקום תווים
        self.max_len     = max_len
        self.text        = ''
        self.focused     = False       # האם השדה פעיל (קיבל focus)
        self.cursor_tick = 0           # מונה לאנימציית cursor

    def draw(self, surface):
        """
        מצייר את שדה הקלט.
        מסגרת כחולה אם focused, אחרת אפורה.
        Cursor מהבהב כל 30 frames.
        """
        pygame.draw.rect(surface, C_WHITE, self.rect, border_radius=10)
        border_col = C_BLUE if self.focused else (90, 90, 100)
        pygame.draw.rect(surface, border_col, self.rect, 2, border_radius=10)

        display = ('*' * len(self.text)) if self.password else self.text
        ty = self.rect.y + (self.rect.h - FONT_NORM.get_height()) // 2

        if display:
            draw_text(surface, display, FONT_NORM, C_TEXT, self.rect.x + 12, ty)
        elif not self.focused:
            # מציג placeholder כשהשדה ריק ולא פעיל
            draw_text(surface, self.placeholder, FONT_NORM, C_MID_GRAY,
                      self.rect.x + 12, ty)

        if self.focused:
            self.cursor_tick += 1
            if self.cursor_tick % 60 < 30:
                # מצייר cursor בסוף הטקסט
                cx = self.rect.x + 12 + FONT_NORM.size(display)[0] + 2
                pygame.draw.line(surface, C_BLUE,
                                 (cx, self.rect.y + 7),
                                 (cx, self.rect.bottom - 7), 2)

    def handle_event(self, event):
        """
        מטפל בלחיצות עכבר (focus) ובהקשות מקלדת.
        Backspace מוחק תו אחרון, תווים רגילים מוסיפים לטקסט.
        """
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.focused = self.rect.collidepoint(event.pos)
        if event.type == pygame.KEYDOWN and self.focused:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key in (pygame.K_RETURN, pygame.K_TAB):
                pass   # Enter / Tab מטופל ברמת המסך
            elif len(self.text) < self.max_len:
                if event.unicode and event.unicode.isprintable():
                    self.text += event.unicode
        return False


# ===================================================
# מסך ברוכים הבאים — Welcome Screen
# ===================================================

class WelcomeScreen:
    """
    מסך הכניסה הראשי.
    מציג לוגו ושני כפתורים: Login ו-Sign Up.
    """

    def __init__(self, window):
        self.window = window
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2

        # חישוב מיקום הכרטיס (ch=320, ממורכז עם הסטה קלה כלפי מעלה)
        _card_y = h // 2 - 160 - 20
        self.btn_login  = Button(cx - 130, _card_y + 172, 260, 50, 'Login',   C_BLUE)
        self.btn_signup = Button(cx - 130, _card_y + 238, 260, 50, 'Sign Up', C_PURPLE)
        self.tick = 0   # מונה frames לאנימציה עתידית

    def draw(self):
        """מצייר רקע, כרטיס לוגו, וכפתורי ניווט."""
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2
        self.tick += 1
        draw_bg(self.window)

        # כרטיס מרכזי
        cw, ch = 440, 320
        card = pygame.Rect(cx - cw // 2, h // 2 - ch // 2 - 20, cw, ch)
        draw_panel(self.window, card, radius=22)

        # לוגו גדול בתוך הכרטיס
        draw_logo(self.window, cx, card.y + 58)

        # תגית
        draw_text_centered(self.window, '✏️  Draw. Guess. Have fun!',
                           FONT_NORM, C_TEXT_LIGHT, cx, card.y + 108)

        # קו מפריד
        pygame.draw.line(self.window, C_LIGHT_GRAY,
                         (card.x + 30, card.y + 132),
                         (card.right - 30, card.y + 132), 2)

        self.btn_login.draw(self.window)
        self.btn_signup.draw(self.window)

        # מידע גרסה בתחתית
        draw_text_centered(self.window, 'Up to 6 players per room  ·  v2.0',
                           FONT_TINY, C_MID_GRAY, cx, h - 22)

    def handle_event(self, event):
        """מחזיר 'go_login' או 'go_signup' לפי הכפתור שנלחץ."""
        if self.btn_login.handle_event(event):
            return 'go_login'
        if self.btn_signup.handle_event(event):
            return 'go_signup'
        return None


# ===================================================
# מסך התחברות — Login Screen
# ===================================================

class LoginScreen:
    """
    מסך Login עם שדות Username / Password וכפתור חזרה.
    Enter מגיש את הטופס כמו לחיצה על Login.
    """

    def __init__(self, window):
        self.window = window
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2

        # שדות קלט וכפתורים — ממורכזים אנכית
        self.inp_user  = TextInput(cx - 160, h // 2 - 54,  320, 46, 'Username')
        self.inp_pass  = TextInput(cx - 160, h // 2 + 10,  320, 46, 'Password',
                                   password=True)
        self.btn_login = Button(cx - 160,   h // 2 + 76,  320, 50, 'Login',  C_BLUE)
        self.btn_back  = Button(cx - 160,   h // 2 + 138, 320, 40, '← Back', C_MID_GRAY)

        self.status_msg   = ''      # הודעת שגיאה / סטטוס
        self.status_color = C_RED

    def draw(self):
        """מצייר כרטיס Login עם פס כותרת כחול."""
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2
        draw_bg(self.window)

        cw, ch = 440, 400
        card = pygame.Rect(cx - cw // 2, h // 2 - ch // 2, cw, ch)
        draw_panel(self.window, card, radius=22)

        # פס כותרת צבעוני בחלק העליון של הכרטיס
        stripe = pygame.Rect(card.x, card.y, cw, 66)
        pygame.draw.rect(self.window, C_BLUE, stripe, border_radius=22)
        pygame.draw.rect(self.window, C_BLUE,
                         pygame.Rect(card.x, card.y + 40, cw, 26))
        pygame.draw.rect(self.window, C_OUTLINE, stripe, 2, border_radius=22)
        pygame.draw.line(self.window, C_OUTLINE,
                         (card.x, card.y + 65), (card.right, card.y + 65), 2)
        draw_text_centered(self.window, '🔑  Login', FONT_BIG, C_WHITE,
                           cx, card.y + 33)

        # תוויות שדות
        draw_text(self.window, 'Username', FONT_SMALL, C_TEXT_LIGHT,
                  cx - 160, h // 2 - 73)
        draw_text(self.window, 'Password', FONT_SMALL, C_TEXT_LIGHT,
                  cx - 160, h // 2 - 9)

        self.inp_user.draw(self.window)
        self.inp_pass.draw(self.window)
        self.btn_login.draw(self.window)
        self.btn_back.draw(self.window)

        if self.status_msg:
            draw_text_centered(self.window, self.status_msg, FONT_SMALL,
                               self.status_color, cx, h // 2 + 188)

    def handle_event(self, event):
        """מגיש טופס Login ב-Enter או בלחיצת כפתור."""
        self.inp_user.handle_event(event)
        self.inp_pass.handle_event(event)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            return ('login', self.inp_user.text, self.inp_pass.text)
        if self.btn_login.handle_event(event):
            return ('login', self.inp_user.text, self.inp_pass.text)
        if self.btn_back.handle_event(event):
            return 'go_welcome'
        return None


# ===================================================
# מסך הרשמה — Signup Screen
# ===================================================

class SignupScreen:
    """
    מסך Sign Up עם שלושה שדות: Username, Email, Password.
    """

    def __init__(self, window):
        self.window = window
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2

        self.inp_user   = TextInput(cx - 160, h // 2 - 84, 320, 44,
                                    'Username (3-20 chars)')
        self.inp_email  = TextInput(cx - 160, h // 2 - 24, 320, 44,
                                    'Email address')
        self.inp_pass   = TextInput(cx - 160, h // 2 + 36, 320, 44,
                                    'Password (min 4 chars)', password=True)
        self.btn_signup = Button(cx - 160, h // 2 + 100, 320, 50,
                                 'Create Account', C_PURPLE)
        self.btn_back   = Button(cx - 160, h // 2 + 162, 320, 40,
                                 '← Back', C_MID_GRAY)

        self.status_msg   = ''
        self.status_color = C_RED

    def draw(self):
        """מצייר כרטיס Signup עם פס כותרת סגול."""
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2
        draw_bg(self.window)

        cw, ch = 440, 450
        card = pygame.Rect(cx - cw // 2, h // 2 - ch // 2, cw, ch)
        draw_panel(self.window, card, radius=22)

        # פס כותרת סגול
        stripe = pygame.Rect(card.x, card.y, cw, 66)
        pygame.draw.rect(self.window, C_PURPLE, stripe, border_radius=22)
        pygame.draw.rect(self.window, C_PURPLE,
                         pygame.Rect(card.x, card.y + 40, cw, 26))
        pygame.draw.rect(self.window, C_OUTLINE, stripe, 2, border_radius=22)
        pygame.draw.line(self.window, C_OUTLINE,
                         (card.x, card.y + 65), (card.right, card.y + 65), 2)
        draw_text_centered(self.window, '✨  Sign Up', FONT_BIG, C_WHITE,
                           cx, card.y + 33)

        # תוויות שדות
        draw_text(self.window, 'Username', FONT_SMALL, C_TEXT_LIGHT,
                  cx - 160, h // 2 - 103)
        draw_text(self.window, 'Email',    FONT_SMALL, C_TEXT_LIGHT,
                  cx - 160, h // 2 - 43)
        draw_text(self.window, 'Password', FONT_SMALL, C_TEXT_LIGHT,
                  cx - 160, h // 2 + 18)

        self.inp_user.draw(self.window)
        self.inp_email.draw(self.window)
        self.inp_pass.draw(self.window)
        self.btn_signup.draw(self.window)
        self.btn_back.draw(self.window)

        if self.status_msg:
            draw_text_centered(self.window, self.status_msg, FONT_SMALL,
                               self.status_color, cx, h // 2 + 212)

    def handle_event(self, event):
        """מגיש טופס Signup ב-Enter או בלחיצת כפתור."""
        self.inp_user.handle_event(event)
        self.inp_email.handle_event(event)
        self.inp_pass.handle_event(event)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            return ('signup', self.inp_user.text, self.inp_email.text,
                    self.inp_pass.text)
        if self.btn_signup.handle_event(event):
            return ('signup', self.inp_user.text, self.inp_email.text,
                    self.inp_pass.text)
        if self.btn_back.handle_event(event):
            return 'go_welcome'
        return None


# ===================================================
# מסך לובי — Lobby Screen
# ===================================================

# צבעי רקע לכרטיסי שחקנים (משתנה לכל שחקן)
_PLAYER_CARD_COLORS = [
    (255, 236, 210),   # אפרסק
    (210, 236, 255),   # תכלת
    (210, 255, 224),   # מנטה
    (255, 210, 236),   # ורוד
    (240, 210, 255),   # לבנדר
    (255, 255, 200),   # לימון
]


class LobbyScreen:
    """
    מסך הלובי — שני מצבים:
    1. not_in_room: יצירה / הצטרפות לחדר
    2. in_room: ממתינים לתחילת המשחק, רשימת שחקנים

    עבר מצבים: in_room ← False/True לפי הודעות RMCRT / RMJND.
    """

    def __init__(self, window, username):
        self.window   = window
        self.username = username
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2

        # מצב פנימי
        self.room_code    = ''
        self.players      = []
        self.is_host      = False
        self.in_room      = False
        self.rounds       = 3
        self.status_msg   = ''
        self.status_color = C_RED

        # ── כפתורים לפני כניסה לחדר ───────────────────
        # פריסה (מלמעלה): כותרת y=175 | כפתורים y=212 |
        # קו y=272 | תווית y=282 | input y=304 | rounds y=385
        self.btn_create      = Button(cx - 215, 212, 195, 50,
                                      '+ Create Room', C_BLUE)
        self.btn_join        = Button(cx + 20,  212, 195, 50,
                                      'Join Room', C_GREEN)
        self.inp_room_code   = TextInput(cx - 130, 304, 260, 46,
                                         'Room code', max_len=8)
        self.btn_rounds_down = Button(cx - 80, 378, 36, 36, '−',
                                      C_ORANGE, font=FONT_MED)
        self.btn_rounds_up   = Button(cx + 44, 378, 36, 36, '+',
                                      C_GREEN,  font=FONT_MED)

        # ── כפתורים בתוך חדר ──────────────────────────
        self.btn_start  = Button(cx - 125, 570, 250, 52,
                                 '▶  Start Game', C_GREEN)
        self.btn_leave  = Button(cx - 125, 634, 250, 44,
                                 'Leave Room', C_RED)

        # כפתור Logout — תמיד מוצג בפינה ימנית עליונה
        self.btn_logout = Button(w - 106, 14, 96, 34, 'Logout',
                                 C_MID_GRAY, font=FONT_SMALL)

    def draw(self):
        """מצייר את מסך הלובי — מצב מתאים לפי in_room."""
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx = w // 2
        draw_bg(self.window)

        # ── סרגל כותרת עליון ───────────────────────────
        hdr = pygame.Rect(0, 0, w, 64)
        pygame.draw.rect(self.window, C_WHITE, hdr)
        pygame.draw.rect(self.window, C_OUTLINE, hdr, 2)
        draw_logo_small(self.window, cx, 32)
        draw_text(self.window, f'👤  {self.username}',
                  FONT_SMALL, C_TEXT_LIGHT, 18, 22)
        self.btn_logout.draw(self.window)

        if not self.in_room:
            self._draw_find_room(cx)
        else:
            self._draw_in_room(cx)

        # הודעת סטטוס בתחתית (שגיאות, מצב)
        if self.status_msg:
            draw_text_centered(self.window, self.status_msg,
                               FONT_SMALL, self.status_color, cx, h - 30)

    def _draw_find_room(self, cx):
        """מצייר את תצוגת 'מצא / צור חדר'."""
        panel = pygame.Rect(cx - 260, 140, 520, 310)
        draw_panel(self.window, panel, radius=18)

        draw_text_centered(self.window, 'Join or create a room',
                           FONT_MED, C_DARK, cx, 175)

        # כפתורי Create / Join
        self.btn_create.draw(self.window)
        self.btn_join.draw(self.window)

        # קו מפריד בין כפתורים לקלט קוד חדר
        pygame.draw.line(self.window, C_LIGHT_GRAY,
                         (cx - 215, 272), (cx + 215, 272), 1)

        # תווית ושדה קלט לקוד חדר
        draw_text(self.window, 'Enter room code to join:',
                  FONT_SMALL, C_TEXT_LIGHT, cx - 130, 282)
        self.inp_room_code.draw(self.window)

        # בחירת מספר סיבובים
        rounds_label = FONT_NORM.render(f'Rounds:  {self.rounds}', True, C_TEXT)
        self.window.blit(rounds_label,
                         rounds_label.get_rect(center=(cx, 385)))
        self.btn_rounds_down.draw(self.window)
        self.btn_rounds_up.draw(self.window)

    def _draw_in_room(self, cx):
        """מצייר את תצוגת 'בתוך חדר' — קוד + רשימת שחקנים."""
        # כרטיס קוד החדר
        code_card = pygame.Rect(cx - 200, 76, 400, 74)
        draw_panel(self.window, code_card, radius=16,
                   bg=(255, 250, 228), border_col=C_ORANGE)
        draw_text_centered(self.window, 'Room Code',
                           FONT_SMALL, C_TEXT_LIGHT, cx, 100)
        draw_text_centered(self.window, self.room_code,
                           FONT_BIG, C_ORANGE, cx, 127)

        # כותרת רשימת שחקנים
        draw_text_centered(self.window,
                           f'Players  {len(self.players)} / 6',
                           FONT_MED, C_DARK, cx, 192)

        # כרטיסי שחקנים — 2 עמודות
        for i, player in enumerate(self.players):
            col = i % 2
            row = i // 2
            px  = cx - 225 + col * 235
            py  = 210 + row * 72
            pr  = pygame.Rect(px, py, 218, 56)
            bg  = _PLAYER_CARD_COLORS[i % len(_PLAYER_CARD_COLORS)]
            draw_panel(self.window, pr, radius=12, bg=bg,
                       border_col=C_OUTLINE)
            # כתר למנהל, בקר לשאר
            icon = '👑' if i == 0 else '🎮'
            name = player[:14] + ('…' if len(player) > 14 else '')
            draw_text_centered(self.window, f'{icon}  {name}',
                               FONT_NORM, C_TEXT, pr.centerx, pr.centery)

        # כפתור Start (למנהל) / הודעת המתנה (לשאר)
        if self.is_host:
            self.btn_start.draw(self.window)
        else:
            draw_text_centered(self.window, 'Waiting for host to start…',
                               FONT_NORM, C_MID_GRAY, cx, 586)

        self.btn_leave.draw(self.window)

    def handle_event(self, event):
        """
        מטפל באירועים ומחזיר פעולה מתאימה.
        אירועים רלוונטיים בלבד מועברים לפי מצב in_room.
        """
        if self.btn_logout.handle_event(event):
            return 'logout'

        if not self.in_room:
            self.inp_room_code.handle_event(event)

            if self.btn_create.handle_event(event):
                return ('create_room', self.rounds)

            if self.btn_join.handle_event(event):
                code = self.inp_room_code.text.strip()
                if code:
                    return ('join_room', code)
                self.status_msg   = 'Please enter a room code'
                self.status_color = C_RED

            # Enter בשדה קוד חדר = הצטרפות
            if (event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN
                    and self.inp_room_code.focused):
                code = self.inp_room_code.text.strip()
                if code:
                    return ('join_room', code)

            # שינוי מספר סיבובים
            if self.btn_rounds_down.handle_event(event):
                self.rounds = max(2, self.rounds - 1)
            if self.btn_rounds_up.handle_event(event):
                self.rounds = min(10, self.rounds + 1)
        else:
            if self.is_host and self.btn_start.handle_event(event):
                return 'start_game'
            if self.btn_leave.handle_event(event):
                return 'leave_room'

        return None


# ===================================================
# מסך המשחק — Game Screen
# ===================================================

# קבועי פלטת הציור (עמודות × שורות)
_PAL_BTN  = 22   # גודל ריבוע צבע (פיקסלים)
_PAL_GAP  = 2    # רווח בין ריבועים
_PAL_COLS = 8    # ריבועים לשורה (2 שורות × 8 = 16 צבעים)

# גדלי מברשת זמינים
_BRUSH_SIZES = [3, 6, 10, 16]


class GameScreen:
    """
    מסך המשחק הראשי — המסך הכי מורכב.

    פריסה:
    ┌─── Header (68px) ─────────────────────────────┐
    │ Logo | Who is drawing / word hint | Round info│
    ├─ Scoreboard ─┬─── Canvas 630×468 ──┬─ Chat ───┤
    │  (166px)     │                     │ Timer    │
    │  Ranks       │   Drawing area      │ Messages │
    │              │                     │ Input    │
    ├──────────────┴────── Tools ─────────┴──────────┤
    │  Palette (16 colors)  Eraser  Clear  Sizes     │
    └────────────────────────────────────────────────┘
    """

    def __init__(self, window, username):
        self.window   = window
        self.username = username
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT

        # ── גבולות לוח הציור ──────────────────────────
        self.CANVAS_X = 176
        self.CANVAS_Y = 72
        self.CANVAS_W = 630
        self.CANVAS_H = 468

        # Surface לבנה של לוח הציור — נפרדת מהחלון
        self.canvas_surface = pygame.Surface((self.CANVAS_W, self.CANVAS_H))
        self.canvas_surface.fill(C_CANVAS)

        # ── מצב ציור ──────────────────────────────────
        self.selected_color  = C_BLACK     # צבע נבחר
        self.brush_size      = _BRUSH_SIZES[1]  # גודל מברשת נבחר
        self.is_eraser       = False       # מצב מחק
        self.last_draw_pos   = None        # נקודה קודמת לציור קו
        self.drawing_enabled = False       # רק כשהתור שלי
        self.is_drawing      = False       # עכבר לחוץ

        # ── מצב משחק ──────────────────────────────────
        self.my_turn       = False
        self.drawer_name   = ''
        self.round_num     = 1
        self.total_rounds  = 3
        self.timer         = 0
        self.word_hint     = ''            # רמז המילה (לשחקנים המנחשים)
        self.current_word  = ''            # המילה המלאה (למצייר)
        self.scores        = {}
        self.choosing_word = False         # האם overlay בחירת מילה פעיל
        self.word_options  = []

        # ── גאומטריה של הפנל הימני ────────────────────
        CHAT_X = self.CANVAS_X + self.CANVAS_W + 8   # 814
        CHAT_W = w - CHAT_X - 4                       # 282

        # תיבת טיימר מעל הצ'אט
        self.timer_rect = pygame.Rect(CHAT_X, self.CANVAS_Y, CHAT_W, 50)

        # פנל הצ'אט (מתחת לטיימר)
        self.chat_rect = pygame.Rect(
            CHAT_X,
            self.timer_rect.bottom + 4,
            CHAT_W,
            self.CANVAS_H - self.timer_rect.height - 8)

        # שדה קלט צ'אט + כפתור שליחה (מתחת לפנל)
        INPUT_Y = self.chat_rect.bottom + 4
        self.chat_input_rect = pygame.Rect(CHAT_X, INPUT_Y, CHAT_W - 42, 38)
        self.chat_send_rect  = pygame.Rect(
            self.chat_input_rect.right + 4, INPUT_Y, 38, 38)

        # ── מצב צ'אט ──────────────────────────────────
        self.chat_messages   = []    # רשימת (text, color)
        self.chat_input_text = ''
        self.chat_focused    = False

        # ── כפתורי כלים ───────────────────────────────
        _ty      = self.CANVAS_Y + self.CANVAS_H + 6
        _tools_x = self.CANVAS_X + _PAL_COLS * (_PAL_BTN + _PAL_GAP) + 8

        self.btn_eraser = Button(_tools_x,      _ty + 2, 74, 34,
                                 'Eraser', C_ORANGE, font=FONT_SMALL)
        self.btn_clear  = Button(_tools_x + 80, _ty + 2, 68, 34,
                                 'Clear',  C_RED,    font=FONT_SMALL)

        # כפתורי overlay לבחירת מילה
        self.btn_word1 = Button(w // 2 - 230, h // 2 + 24, 210, 58,
                                '', C_BLUE,   font=FONT_MED)
        self.btn_word2 = Button(w // 2 + 20,  h // 2 + 24, 210, 58,
                                '', C_PURPLE, font=FONT_MED)

        # מערכת קונפטי לניחוש נכון
        self.confetti = ConfettiSystem()

    # ── פונקציות ציבוריות ─────────────────────────────

    def trigger_confetti(self):
        """מפעיל אנימציית קונפטי (נקרא בניחוש נכון)."""
        self.confetti.trigger()

    def add_chat_message(self, text, color=None):
        """מוסיף הודעה לצ'אט, שומר מקסימום 120 הודעות."""
        self.chat_messages.append((text, color or C_TEXT))
        if len(self.chat_messages) > 120:
            self.chat_messages = self.chat_messages[-120:]

    def clear_canvas(self):
        """מנקה את לוח הציור לבן."""
        self.canvas_surface.fill(C_CANVAS)

    def draw_line_on_canvas(self, x1, y1, x2, y2, color, thickness):
        """
        מצייר קו על לוח הציור.
        מוסיף עיגולים בנקודות הקצה לחיבור חלק.
        """
        try:
            if isinstance(color, str):
                color = (tuple(int(color.lstrip('#')[i:i+2], 16)
                               for i in (0, 2, 4))
                         if color.startswith('#') else C_BLACK)
            t = max(1, thickness)
            pygame.draw.line(self.canvas_surface, color, (x1, y1), (x2, y2), t)
            pygame.draw.circle(self.canvas_surface, color, (x1, y1), max(1, t // 2))
            pygame.draw.circle(self.canvas_surface, color, (x2, y2), max(1, t // 2))
        except Exception as e:
            print(f"[GUI] draw_line error: {e}")

    def color_to_hex(self, color_tuple):
        """ממיר tuple RGB למחרוזת hex: (255,0,0) → '#ff0000'"""
        r, g, b = color_tuple[:3]
        return f'#{r:02x}{g:02x}{b:02x}'

    def hex_to_color(self, hex_str):
        """ממיר מחרוזת hex ל-tuple RGB: '#ff0000' → (255,0,0)"""
        try:
            h = hex_str.lstrip('#')
            return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
        except Exception:
            return C_BLACK

    def canvas_pos(self, sx, sy):
        """ממיר קואורדינטות מסך לקואורדינטות לוח ציור."""
        return (sx - self.CANVAS_X, sy - self.CANVAS_Y)

    def is_on_canvas(self, x, y):
        """מחזיר True אם הנקודה נמצאת בגבולות לוח הציור."""
        return (self.CANVAS_X <= x <= self.CANVAS_X + self.CANVAS_W and
                self.CANVAS_Y <= y <= self.CANVAS_Y + self.CANVAS_H)

    # ── ציור מסך ─────────────────────────────────────

    def draw(self):
        """
        מצייר את כל מרכיבי מסך המשחק בסדר נכון.
        כלים מוצגים רק כשהתור שלנו.
        Overlay בחירת מילה מוצג מעל הכל.
        """
        self.window.fill(C_BG)
        self._draw_header()
        self._draw_scoreboard()
        self._draw_canvas()
        self._draw_right_panel()
        if self.drawing_enabled:
            self._draw_tools()
        if self.choosing_word:
            self._draw_word_choice_overlay()
        self.confetti.update_and_draw(self.window)

    def _draw_header(self):
        """
        מצייר סרגל כותרת עליון.
        שמאל: לוגו. מרכז: מי מצייר + רמז. ימין: מספר סיבוב.
        """
        w = WINDOW_WIDTH
        hdr = pygame.Rect(0, 0, w, 68)
        pygame.draw.rect(self.window, C_WHITE, hdr)
        pygame.draw.rect(self.window, C_OUTLINE, hdr, 2)

        draw_logo_small(self.window, 100, 34)

        # מידע מרכזי
        if self.my_turn:
            draw_text_centered(self.window, '✏️  Your turn to draw!',
                               FONT_MED, C_ORANGE, w // 2, 22)
        else:
            draw_text_centered(self.window, f'🖊  {self.drawer_name} is drawing',
                               FONT_MED, C_DARK, w // 2, 22)

        # מילה / רמז מתחת לשורת המידע
        if self.my_turn and self.current_word:
            draw_text_centered(self.window,
                               f'Your word:  {self.current_word}',
                               FONT_SMALL, C_GREEN, w // 2, 50)
        elif self.word_hint:
            draw_text_centered(self.window, self.word_hint,
                               FONT_MED, C_BLUE, w // 2, 50)

        # מספר סיבוב בצד ימין
        draw_text_centered(self.window,
                           f'Round  {self.round_num} / {self.total_rounds}',
                           FONT_SMALL, C_TEXT_LIGHT, w - 80, 50)

    def _draw_scoreboard(self):
        """
        מצייר לוח ניקוד בצד שמאל — מסודר מגבוה לנמוך.
        3 מקומות ראשונים מסומנים בזהב / כסף / ארד.
        """
        sb = pygame.Rect(4, self.CANVAS_Y, 166, self.CANVAS_H)
        draw_panel(self.window, sb, radius=14)

        draw_text_centered(self.window, '🏆 Scores',
                           FONT_SMALL, C_DARK, sb.centerx, sb.y + 18)
        pygame.draw.line(self.window, C_LIGHT_GRAY,
                         (sb.x + 8, sb.y + 32),
                         (sb.right - 8, sb.y + 32), 1)

        # מיון מגבוה לנמוך
        sorted_sc = sorted(self.scores.items(),
                           key=lambda x: x[1], reverse=True)
        medals   = ['🥇', '🥈', '🥉']
        row_bgs  = [
            (255, 248, 210),   # גוון זהב
            (235, 238, 245),   # גוון כסף
            (255, 234, 210),   # גוון ארד
        ]

        for i, (player, score) in enumerate(sorted_sc):
            ry  = sb.y + 40 + i * 56
            pr  = pygame.Rect(sb.x + 6, ry, sb.width - 12, 48)
            bg  = row_bgs[i] if i < 3 else C_LIGHT_GRAY
            draw_panel(self.window, pr, radius=10, bg=bg,
                       border_col=(200, 200, 210), border_w=1)

            medal    = medals[i] if i < 3 else f'{i + 1}.'
            name_col = C_BLUE if player == self.username else C_TEXT
            name_s   = player[:10] + ('…' if len(player) > 10 else '')

            draw_text(self.window, medal,      FONT_TINY, C_TEXT,
                      pr.x + 5,  ry + 5)
            draw_text(self.window, name_s,     FONT_TINY, name_col,
                      pr.x + 28, ry + 5)
            draw_text(self.window, str(score), FONT_SMALL, C_PURPLE,
                      pr.x + 28, ry + 24)

    def _draw_canvas(self):
        """מצייר את לוח הציור עם מסגרת כחולה."""
        cr = pygame.Rect(self.CANVAS_X, self.CANVAS_Y,
                         self.CANVAS_W, self.CANVAS_H)
        # מסגרת כחולה סביב הלוח
        pygame.draw.rect(self.window, C_BLUE,    cr.inflate(6, 6), border_radius=12)
        pygame.draw.rect(self.window, C_OUTLINE, cr.inflate(6, 6), 2, border_radius=12)
        # מצייר את ה-Surface של הלוח
        self.window.blit(self.canvas_surface, (self.CANVAS_X, self.CANVAS_Y))

    def _draw_right_panel(self):
        """
        מצייר את הפנל הימני: טיימר, פנל צ'אט, ושדה קלט.
        הטיימר משנה צבע: ירוק → כתום → אדום לפי הזמן שנותר.
        """
        # ── טיימר ─────────────────────────────────────
        tr    = self.timer_rect
        t_col = (C_RED    if self.timer <= 10 else
                 C_ORANGE if self.timer <= 30 else C_GREEN)
        draw_panel(self.window, tr, radius=12, bg=C_WHITE, border_col=t_col)
        draw_text_centered(self.window, f'⏱  {self.timer}s',
                           FONT_MED, t_col, tr.centerx, tr.centery)

        # ── פנל צ'אט ──────────────────────────────────
        cr = self.chat_rect
        draw_panel(self.window, cr, radius=12)
        draw_text_centered(self.window, '💬  Chat & Guesses',
                           FONT_SMALL, C_DARK, cr.centerx, cr.y + 16)
        pygame.draw.line(self.window, C_LIGHT_GRAY,
                         (cr.x + 6, cr.y + 30),
                         (cr.right - 6, cr.y + 30), 1)

        # ── הצגת הודעות — גלילה אוטומטית מלמטה ───────
        msg_area = pygame.Rect(cr.x + 5, cr.y + 34, cr.w - 10, cr.h - 38)
        LINE_H   = 17
        max_w    = msg_area.w - 8
        pool     = self.chat_messages[-35:]

        # עטיפת שורות ארוכות
        lines = []
        for text, color in pool:
            words = text.split(' ')
            cur   = ''
            for word in words:
                test = cur + word + ' '
                if FONT_TINY.size(test)[0] > max_w and cur.strip():
                    lines.append((cur.rstrip(), color))
                    cur = word + ' '
                else:
                    cur = test
            if cur.strip():
                lines.append((cur.rstrip(), color))

        # חיתוך לשורות שנכנסות באזור
        max_ln = msg_area.h // LINE_H
        if len(lines) > max_ln:
            lines = lines[-max_ln:]

        # ציור עם clipping למניעת גלישה מחוץ לפנל
        old_clip = self.window.get_clip()
        self.window.set_clip(msg_area)
        start_y = msg_area.y + msg_area.h - len(lines) * LINE_H
        for i, (ln, color) in enumerate(lines):
            y = start_y + i * LINE_H
            if y >= msg_area.y:
                surf = FONT_TINY.render(ln, True, color)
                self.window.blit(surf, (msg_area.x + 4, y))
        self.window.set_clip(old_clip)

        # ── שדה קלט צ'אט ──────────────────────────────
        ir     = self.chat_input_rect
        sr     = self.chat_send_rect
        border = C_BLUE if self.chat_focused else (90, 90, 100)
        pygame.draw.rect(self.window, C_WHITE, ir, border_radius=9)
        pygame.draw.rect(self.window, border,  ir, 2, border_radius=9)

        if self.chat_input_text:
            # מציג את סוף הטקסט אם ארוך מדי
            draw_text(self.window,
                      self.chat_input_text[-(ir.w // 8):],
                      FONT_TINY, C_TEXT, ir.x + 6, ir.y + 11)
        else:
            draw_text(self.window, 'Type your guess…',
                      FONT_TINY, C_MID_GRAY, ir.x + 6, ir.y + 11)

        # כפתור שליחה (חץ)
        pygame.draw.rect(self.window, C_BLUE,    sr, border_radius=9)
        pygame.draw.rect(self.window, C_OUTLINE, sr, 2, border_radius=9)
        arrow = FONT_SMALL.render('➤', True, C_WHITE)
        self.window.blit(arrow, arrow.get_rect(center=sr.center))

    def _draw_tools(self):
        """
        מצייר כלי ציור (פלטה, מחק, ניקוי, גדלי מברשת).
        מוצג רק כשהתור שלנו (drawing_enabled=True).
        """
        ty = self.CANVAS_Y + self.CANVAS_H + 6

        # ── פלטת צבעים ────────────────────────────────
        for i, color in enumerate(PALETTE_COLORS):
            row = i // _PAL_COLS
            col = i % _PAL_COLS
            px  = self.CANVAS_X + col * (_PAL_BTN + _PAL_GAP)
            py  = ty + row * (_PAL_BTN + _PAL_GAP)
            r   = pygame.Rect(px, py, _PAL_BTN, _PAL_BTN)
            pygame.draw.rect(self.window, color, r, border_radius=4)
            # מסגרת עבה לצבע הנבחר
            if color == self.selected_color and not self.is_eraser:
                pygame.draw.rect(self.window, C_OUTLINE, r, 3, border_radius=4)
            else:
                pygame.draw.rect(self.window, (100, 100, 100), r, 1,
                                 border_radius=4)

        # ── כפתורי מחק / ניקוי ────────────────────────
        _tools_x = self.CANVAS_X + _PAL_COLS * (_PAL_BTN + _PAL_GAP) + 8
        self.btn_eraser.rect.x = _tools_x
        self.btn_eraser.rect.y = ty + 2
        self.btn_clear.rect.x  = _tools_x + 80
        self.btn_clear.rect.y  = ty + 2

        # מסגרת כתומה למחק כשפעיל
        if self.is_eraser:
            er = self.btn_eraser.rect.inflate(4, 4)
            pygame.draw.rect(self.window, C_ORANGE, er, 3, border_radius=12)

        self.btn_eraser.draw(self.window)
        self.btn_clear.draw(self.window)

        # ── בחירת גודל מברשת (עיגולים) ───────────────
        size_x = _tools_x + 162
        draw_text(self.window, 'Size:', FONT_TINY, C_TEXT_LIGHT,
                  size_x, ty + 6)
        for idx, size in enumerate(_BRUSH_SIZES):
            bx     = size_x + 44 + idx * 38
            by     = ty + 20
            rad    = size // 2 + 3
            is_sel = (size == self.brush_size)
            col    = C_BLUE if is_sel else C_MID_GRAY
            pygame.draw.circle(self.window, col, (bx, by), rad)
            if is_sel:
                pygame.draw.circle(self.window, C_OUTLINE, (bx, by), rad + 3, 2)

    def _draw_word_choice_overlay(self):
        """
        מצייר overlay חצי-שקוף לבחירת מילה (רק למצייר).
        מוצג מעל כל שאר המסך עד שהמצייר בוחר.
        """
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        ov = pygame.Surface((w, h), pygame.SRCALPHA)
        ov.fill((20, 20, 30, 170))   # ריבוע כהה עם שקיפות
        self.window.blit(ov, (0, 0))

        card = pygame.Rect(w // 2 - 260, h // 2 - 110, 520, 230)
        draw_panel(self.window, card, radius=22)

        draw_text_centered(self.window, '✏️  Pick a word to draw!',
                           FONT_MED, C_DARK, w // 2, h // 2 - 68)
        draw_text_centered(self.window, f'{self.timer} seconds to choose',
                           FONT_SMALL, C_TEXT_LIGHT, w // 2, h // 2 - 38)

        if len(self.word_options) >= 2:
            self.btn_word1.text = self.word_options[0]
            self.btn_word2.text = self.word_options[1]
            self.btn_word1.draw(self.window)
            self.btn_word2.draw(self.window)

    # ── טיפול באירועים ────────────────────────────────

    def handle_event(self, event):
        """
        מטפל בכל אירועי ה-GUI של מסך המשחק.

        סדר עדיפויות:
        1. Overlay בחירת מילה — אוכל את כל שאר האירועים
        2. כלי ציור (רק כשהתור שלנו)
        3. שדה קלט צ'אט
        """
        # ── overlay בחירת מילה ────────────────────────
        if self.choosing_word:
            if self.btn_word1.handle_event(event) and self.word_options:
                return ('choose_word', self.word_options[0])
            if (len(self.word_options) >= 2 and
                    self.btn_word2.handle_event(event)):
                return ('choose_word', self.word_options[1])
            return None

        # ── כלי ציור ──────────────────────────────────
        if self.drawing_enabled:
            ty       = self.CANVAS_Y + self.CANVAS_H + 6
            _tools_x = self.CANVAS_X + _PAL_COLS * (_PAL_BTN + _PAL_GAP) + 8

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos

                # לחיצה על פלטת צבעים
                for i, color in enumerate(PALETTE_COLORS):
                    row = i // _PAL_COLS
                    col = i % _PAL_COLS
                    px  = self.CANVAS_X + col * (_PAL_BTN + _PAL_GAP)
                    py  = ty + row * (_PAL_BTN + _PAL_GAP)
                    if pygame.Rect(px, py, _PAL_BTN, _PAL_BTN).collidepoint(mx, my):
                        self.selected_color = color
                        self.is_eraser      = False
                        return None

                # לחיצה על גדל מברשת
                size_x = _tools_x + 162
                for idx, size in enumerate(_BRUSH_SIZES):
                    bx = size_x + 44 + idx * 38
                    by = ty + 20
                    if abs(mx - bx) < 16 and abs(my - by) < 16:
                        self.brush_size = size
                        return None

            if self.btn_eraser.handle_event(event):
                self.is_eraser = not self.is_eraser
                return None
            if self.btn_clear.handle_event(event):
                return 'clear_canvas'

            # התחלת ציור — לחיצה על הלוח
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                if self.is_on_canvas(mx, my):
                    self.is_drawing    = True
                    self.last_draw_pos = self.canvas_pos(mx, my)
                    return None

            # סיום ציור — שחרור עכבר
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.is_drawing    = False
                self.last_draw_pos = None

            # ציור רציף — תנועת עכבר עם לחיצה
            if event.type == pygame.MOUSEMOTION and self.is_drawing:
                mx, my = event.pos
                if self.is_on_canvas(mx, my):
                    nx, ny = self.canvas_pos(mx, my)
                    if self.last_draw_pos:
                        draw_color = (C_CANVAS if self.is_eraser
                                      else self.selected_color)
                        size = (self.brush_size * 3 if self.is_eraser
                                else self.brush_size)
                        x1, y1 = self.last_draw_pos
                        self.draw_line_on_canvas(x1, y1, nx, ny, draw_color, size)
                        hex_col            = self.color_to_hex(draw_color)
                        self.last_draw_pos = (nx, ny)
                        # מחזיר נתוני ציור לשליחה לשרת
                        return ('draw', x1, y1, nx, ny, hex_col, size)
                    self.last_draw_pos = (nx, ny)

        # ── שדה קלט צ'אט ──────────────────────────────
        if event.type == pygame.MOUSEBUTTONDOWN:
            mx, my = event.pos
            self.chat_focused = (self.chat_input_rect.collidepoint(mx, my) or
                                 self.chat_send_rect.collidepoint(mx, my))
            if self.chat_send_rect.collidepoint(mx, my):
                return self._send_chat()

        if event.type == pygame.KEYDOWN and self.chat_focused:
            if event.key == pygame.K_RETURN:
                return self._send_chat()
            elif event.key == pygame.K_BACKSPACE:
                self.chat_input_text = self.chat_input_text[:-1]
            elif event.unicode and event.unicode.isprintable():
                if len(self.chat_input_text) < 60:
                    self.chat_input_text += event.unicode

        return None

    def _send_chat(self):
        """
        שולח הודעת צ'אט / ניחוש.
        מנקה את שדה הקלט אחרי שליחה.
        מחזיר ('chat', message) או None אם ריק.
        """
        msg = self.chat_input_text.strip()
        if msg:
            self.chat_input_text = ''
            return ('chat', msg)
        return None


# ===================================================
# מסך סיום — Game Over Screen
# ===================================================

# צבעי רקע לשלושת המקומות הראשונים
_MEDAL_BG = [
    (255, 245, 180),   # זהב
    (228, 232, 240),   # כסף
    (255, 224, 194),   # ארד
]


class GameOverScreen:
    """
    מסך תוצאות סופיות.
    מציג את שמות השחקנים לפי סדר ניקוד עם מדליות.
    כפתורי 'Play Again' ו-'Exit'.
    """

    def __init__(self, window, username, final_scores):
        self.window       = window
        self.username     = username
        self.final_scores = final_scores
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx   = w // 2

        self.btn_restart = Button(cx - 195, h - 128, 178, 52,
                                  '🔄 Play Again', C_BLUE)
        self.btn_exit    = Button(cx + 17,  h - 128, 178, 52,
                                  '🚪 Exit',       C_RED)

    def draw(self):
        """
        מצייר לוח תוצאות עם כותרת ורשימת שחקנים.
        גובה הכרטיס מחושב דינמית לפי מספר השחקנים.
        """
        w, h = WINDOW_WIDTH, WINDOW_HEIGHT
        cx   = w // 2
        draw_bg(self.window)

        # מיון ניקוד מגבוה לנמוך
        sorted_s = sorted(self.final_scores.items(),
                          key=lambda x: x[1], reverse=True)

        card_w = 660
        card_h = 210 + len(sorted_s) * 66
        BTNS_TOP = h - 148

        # מרכוז הכרטיס אנכית, תוך שמירה על מרווח מהכפתורים
        desired_y = h // 2 - card_h // 2 - 20
        card_y    = max(18, min(desired_y, BTNS_TOP - card_h - 10))
        card_x    = cx - card_w // 2

        draw_panel(self.window,
                   pygame.Rect(card_x, card_y, card_w, card_h),
                   radius=22)

        # ── פס כותרת צהוב ─────────────────────────────
        stripe = pygame.Rect(card_x, card_y, card_w, 72)
        pygame.draw.rect(self.window, C_YELLOW, stripe, border_radius=22)
        pygame.draw.rect(self.window, C_YELLOW,
                         pygame.Rect(card_x, card_y + 40, card_w, 32))
        pygame.draw.rect(self.window, C_OUTLINE, stripe, 2, border_radius=22)
        pygame.draw.line(self.window, C_OUTLINE,
                         (card_x, card_y + 71),
                         (card_x + card_w, card_y + 71), 2)
        draw_text_centered(self.window, '🎉  Game Over!',
                           FONT_BIG, C_DARK, cx, card_y + 36)

        # שם המנצח
        if sorted_s:
            winner = sorted_s[0][0]
            col    = C_ORANGE if winner == self.username else C_BLUE
            draw_text_centered(self.window, f'🏆  Winner:  {winner}!',
                               FONT_MED, col, cx, card_y + 100)

        # ── שורות שחקנים ──────────────────────────────
        medals = ['🥇', '🥈', '🥉']
        for i, (player, score) in enumerate(sorted_s):
            ry     = card_y + 130 + i * 66
            pr     = pygame.Rect(card_x + 30, ry, card_w - 60, 54)
            bg     = _MEDAL_BG[i] if i < 3 else C_LIGHT_GRAY
            border = (C_ORANGE       if i == 0 else
                      C_MID_GRAY     if i == 1 else
                      (180, 120, 80) if i == 2 else (200, 200, 210))
            draw_panel(self.window, pr, radius=12, bg=bg, border_col=border)

            medal    = medals[i] if i < 3 else f'#{i + 1}'
            name_col = C_BLUE if player == self.username else C_DARK
            draw_text(self.window, f'{medal}  {player}',
                      FONT_MED, name_col, pr.x + 16, pr.y + 14)
            draw_text(self.window, f'{score} pts',
                      FONT_MED, C_PURPLE, pr.right - 110, pr.y + 14)

        self.btn_restart.draw(self.window)
        self.btn_exit.draw(self.window)

    def handle_event(self, event):
        """מחזיר 'restart' או 'exit' לפי הכפתור שנלחץ."""
        if self.btn_restart.handle_event(event):
            return 'restart'
        if self.btn_exit.handle_event(event):
            return 'exit'
        return None
