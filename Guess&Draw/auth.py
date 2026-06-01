__author__ = 'Shahaf Navon'

# ===================================================
# מודול אימות משתמשים
# אחראי על: הרשמה, התחברות, ואחסון סיסמאות מאובטח
# ===================================================

import hashlib    # לחישוב hash של סיסמאות
import os         # ליצירת salt ו-pepper אקראיים
import pickle     # לשמירת נתוני משתמשים לקובץ
import threading  # לנעילת גישה לקובץ בין threads

# ===================================================
# הגדרות קבצים
# ===================================================
USERS_FILE  = 'users.pkl'   # קובץ אחסון המשתמשים (בינארי)
PEPPER_FILE = 'pepper.txt'  # קובץ ה-pepper הגלובלי של השרת

# נעילה לגישה בטוחה לקובץ מ-threads מרובים
_file_lock = threading.Lock()


# ===================================================
# פונקציות עזר פנימיות
# ===================================================

def _load_pepper():
    """
    טוען את ה-pepper הגלובלי מהקובץ.
    אם הקובץ לא קיים — יוצר pepper אקראי חדש ושומר אותו.

    Pepper הוא סוד של השרת שמוסיף שכבת הגנה נוספת:
    גם אם דולף מסד הנתונים, התוקף עדיין לא יכול לחשב
    את ה-hash הנכון בלי ה-pepper.
    """
    if os.path.exists(PEPPER_FILE):
        with open(PEPPER_FILE, 'r') as f:
            return f.read().strip()

    # יוצר pepper אקראי חדש בן 32 בתים ושומר אותו
    pepper = os.urandom(32).hex()
    with open(PEPPER_FILE, 'w') as f:
        f.write(pepper)
    return pepper


def _load_users():
    """
    טוען את מסד המשתמשים מהקובץ.
    מחזיר מילון בצורה: {username: {email, salt, hash}}
    קורא עם נעילה כדי למנוע קריאה בזמן כתיבה.
    """
    with _file_lock:
        if os.path.exists(USERS_FILE):
            with open(USERS_FILE, 'rb') as f:
                return pickle.load(f)
        # קובץ לא קיים — מחזיר מילון ריק (משתמש ראשון)
        return {}


def _save_users(users_dict):
    """
    שומר את מסד המשתמשים לקובץ.
    כותב עם נעילה למניעת קריאה במקביל.
    """
    with _file_lock:
        with open(USERS_FILE, 'wb') as f:
            pickle.dump(users_dict, f)


def _hash_password(password, salt, pepper):
    """
    מחשב hash מאובטח לסיסמה באמצעות SHA-256.
    נוסחה: SHA256(password + salt + pepper)

    Salt — ייחודי לכל משתמש, מונע התקפות rainbow table.
    Pepper — סוד גלובלי של השרת, שכבת הגנה נוספת.
    מחזיר מחרוזת hex של 64 תווים.
    """
    combined = password + salt + pepper
    return hashlib.sha256(combined.encode('utf-8')).hexdigest()


# ===================================================
# פונקציות ראשיות — API של המודול
# ===================================================

def signup_user(username, email, password):
    """
    רושם משתמש חדש במערכת.

    מקבל: שם משתמש, כתובת אימייל, סיסמה.
    מחזיר: (True, 'Signup successful') אם הצליח,
            (False, 'הודעת שגיאה')      אם נכשל.

    תהליך הרשמה:
    1. בדיקת תקינות הקלט (אורך שם / סיסמה)
    2. בדיקה שהמשתמש / האימייל לא קיימים כבר
    3. יצירת salt אקראי ייחודי
    4. חישוב hash מאובטח
    5. שמירת הנתונים — ללא הסיסמה המקורית!
    """
    # בדיקת תקינות שם משתמש
    if len(username) < 3 or len(username) > 20:
        return False, 'Username must be 3-20 characters'

    # בדיקת תקינות סיסמה
    if len(password) < 4:
        return False, 'Password must be at least 4 characters'

    # טוען רשימת משתמשים קיימים
    users = _load_users()

    # בדיקה: שם המשתמש כבר קיים?
    if username in users:
        return False, 'Username already exists'

    # בדיקה: כתובת האימייל כבר רשומה?
    for u_data in users.values():
        if u_data.get('email') == email:
            return False, 'Email already registered'

    # יוצר salt ייחודי לכל משתמש — 16 בתים אקראיים
    salt = os.urandom(16).hex()

    # טוען את ה-pepper הגלובלי של השרת
    pepper = _load_pepper()

    # מחשב hash מאובטח של הסיסמה
    password_hash = _hash_password(password, salt, pepper)

    # שומר את הנתונים — ללא הסיסמה עצמה!
    users[username] = {
        'email': email,
        'salt':  salt,
        'hash':  password_hash
    }

    _save_users(users)
    return True, 'Signup successful'


def login_user(username, password):
    """
    מאמת משתמש קיים במערכת.

    מקבל: שם משתמש, סיסמה.
    מחזיר: (True, 'Login successful') אם הצליח,
            (False, 'הודעת שגיאה')     אם נכשל.

    תהליך אימות:
    1. בדיקה שהמשתמש קיים
    2. חישוב hash עם ה-salt וה-pepper השמורים
    3. השוואת hash — לא השוואת סיסמה ישירה!
    הודעת השגיאה זהה לשני המקרים (משתמש לא קיים / סיסמה שגויה)
    מסיבות אבטחה — לא חושפים מה שגוי.
    """
    users = _load_users()

    # בדיקה: שם המשתמש קיים? — הודעה כללית מטעמי אבטחה
    if username not in users:
        return False, 'Invalid username or password'

    user_data = users[username]

    # טוען salt ו-pepper כדי לחשב מחדש את ה-hash
    salt   = user_data['salt']
    pepper = _load_pepper()

    # מחשב hash של הסיסמה שהוזנה ומשווה
    computed_hash = _hash_password(password, salt, pepper)

    if computed_hash == user_data['hash']:
        return True, 'Login successful'
    return False, 'Invalid username or password'
