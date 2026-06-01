__author__ = 'Shahaf Navon'

# ===================================================
# פרוטוקול התקשורת — הגדרת כל סוגי ההודעות במשחק
# קובץ זה מגדיר את מבנה ההודעות בין לקוח לשרת.
#
# עיקרון: FIXED-LENGTH — כל קוד הודעה הוא בדיוק 5 תווים.
# שדות מופרדים ב-'|', כל הודעה מסתיימת ב-'\n'.
# ===================================================

import json

# מפריד בין הודעות בתקשורת (סיומת כל הודעה)
MESSAGE_DELIMITER = '\n'

# מפריד בין שדות בתוך הודעה אחת
FIELD_SEPARATOR = '|'

# ===================================================
# קודי הודעות — לקוח שולח לשרת (Client → Server)
# ===================================================
MSG_SIGNUP       = 'SGNUP'   # הרשמה:         SGNUP|username|email|password
MSG_LOGIN        = 'LOGIN'   # התחברות:        LOGIN|username|password
MSG_CREATE_ROOM  = 'CRTRM'   # יצירת חדר:     CRTRM|rounds
MSG_JOIN_ROOM    = 'JOINR'   # הצטרפות לחדר:  JOINR|room_code
MSG_START_GAME   = 'STRTG'   # התחלת משחק:    STRTG|room_code
MSG_DRAW         = 'DRAW_'   # ציור:           DRAW_|x1|y1|x2|y2|color|thickness
MSG_CLEAR        = 'CLEAR'   # ניקוי לוח:     CLEAR
MSG_CHAT         = 'CHAT_'   # צ'אט / ניחוש:  CHAT_|message
MSG_WORD_CHOICE  = 'WRDCH'   # בחירת מילה:    WRDCH|word
MSG_LEAVE_ROOM   = 'LEVRM'   # עזיבת חדר:     LEVRM
MSG_RESTART      = 'RSTAR'   # הפעלה מחדש:    RSTAR|room_code

# ===================================================
# קודי הודעות — שרת שולח ללקוח (Server → Client)
# ===================================================
MSG_RESP         = 'RESPN'   # תשובה כללית:      RESPN|OK/ERROR|message
MSG_ROOM_CREATED = 'RMCRT'   # חדר נוצר:         RMCRT|room_code|rounds
MSG_ROOM_JOINED  = 'RMJND'   # הצטרפות לחדר:     RMJND|room_code|players_json|rounds
MSG_ROOM_UPDATE  = 'RMUPD'   # עדכון שחקנים:     RMUPD|players_json
MSG_GAME_START   = 'GMSTR'   # המשחק מתחיל:      GMSTR|rounds
MSG_YOUR_TURN    = 'YRTRN'   # תורך לצייר:       YRTRN|word
MSG_TURN_START   = 'TRNST'   # סיבוב מתחיל:      TRNST|drawer_name|round|total_rounds
MSG_DRAW_DATA    = 'DRWDT'   # נתוני ציור:        DRWDT|x1|y1|x2|y2|color|thickness
MSG_CLEAR_DATA   = 'CLRDT'   # נקה לוח:          CLRDT
MSG_CHAT_MSG     = 'CHTMS'   # הודעת צ'אט:       CHTMS|username|message
MSG_CORRECT      = 'CRRCT'   # ניחוש נכון:        CRRCT|username|points
MSG_SCORE_UPDATE = 'SCRUP'   # עדכון ניקוד:       SCRUP|scores_json
MSG_TIMER        = 'TIMER'   # טיימר:             TIMER|seconds_left
MSG_TURN_END     = 'TRNND'   # סיבוב הסתיים:     TRNND|word|scores_json
MSG_GAME_OVER    = 'GMOVR'   # המשחק נגמר:        GMOVR|final_scores_json
MSG_PLAYER_LEFT  = 'PLYLF'   # שחקן עזב:         PLYLF|username
MSG_WORD_HINT    = 'WRDHN'   # רמז מילה:         WRDHN|hint_string
MSG_CHOOSE_WORD  = 'CHSWD'   # בחר מילה:         CHSWD|word1|word2

# ===================================================
# קודי סטטוס — שדות ערך בתוך RESPN
# ===================================================
STATUS_OK    = 'OK'
STATUS_ERROR = 'ERROR'

# ===================================================
# וידוא בזמן ייבוא — כל קוד חייב להיות בדיוק 5 תווים
# ===================================================
_ALL_CODES = [
    MSG_SIGNUP, MSG_LOGIN, MSG_CREATE_ROOM, MSG_JOIN_ROOM, MSG_START_GAME,
    MSG_DRAW, MSG_CLEAR, MSG_CHAT, MSG_WORD_CHOICE, MSG_LEAVE_ROOM,
    MSG_RESTART, MSG_RESP, MSG_ROOM_CREATED, MSG_ROOM_JOINED, MSG_ROOM_UPDATE,
    MSG_GAME_START, MSG_YOUR_TURN, MSG_TURN_START, MSG_DRAW_DATA,
    MSG_CLEAR_DATA, MSG_CHAT_MSG, MSG_CORRECT, MSG_SCORE_UPDATE, MSG_TIMER,
    MSG_TURN_END, MSG_GAME_OVER, MSG_PLAYER_LEFT, MSG_WORD_HINT,
    MSG_CHOOSE_WORD,
]
for _code in _ALL_CODES:
    assert len(_code) == 5, (
        f"Protocol violation: '{_code}' is {len(_code)} chars, must be 5")

# ===================================================
# פונקציות בנייה ופענוח הודעות
# ===================================================

def build_message(*parts):
    """
    בונה הודעה מחלקים — מחבר ב-'|' ומוסיף '\\n' בסוף.
    לדוגמה: build_message('RESPN', 'OK', 'Done') → 'RESPN|OK|Done\\n'
    """
    return FIELD_SEPARATOR.join(str(p) for p in parts) + MESSAGE_DELIMITER


def parse_message(raw_message):
    """
    מפרק הודעה גולמית לרשימת חלקים.
    מסיר \\n ומפצל לפי '|'.
    מחזיר רשימה ריקה אם ההודעה ריקה.
    """
    cleaned = raw_message.strip()
    if not cleaned:
        return []
    return cleaned.split(FIELD_SEPARATOR)


def build_resp(status, message):
    """בונה הודעת תשובה: RESPN|OK|message  או  RESPN|ERROR|message"""
    return build_message(MSG_RESP, status, message)


def build_draw(x1, y1, x2, y2, color, thickness):
    """בונה הודעת ציור לשידור: DRWDT|x1|y1|x2|y2|color|thickness"""
    return build_message(MSG_DRAW_DATA, x1, y1, x2, y2, color, thickness)


def build_chat(username, message):
    """בונה הודעת צ'אט לשידור: CHTMS|username|message"""
    return build_message(MSG_CHAT_MSG, username, message)


def build_score_update(scores_dict):
    """בונה הודעת עדכון ניקוד: SCRUP|scores_json"""
    return build_message(MSG_SCORE_UPDATE, json.dumps(scores_dict))


def build_turn_end(word, scores_dict):
    """בונה הודעת סיום סיבוב: TRNND|word|scores_json"""
    return build_message(MSG_TURN_END, word, json.dumps(scores_dict))


def build_game_over(final_scores):
    """בונה הודעת סיום משחק: GMOVR|final_scores_json"""
    return build_message(MSG_GAME_OVER, json.dumps(final_scores))


def build_room_update(players_list):
    """בונה הודעת עדכון רשימת שחקנים: RMUPD|players_json"""
    return build_message(MSG_ROOM_UPDATE, json.dumps(players_list))
