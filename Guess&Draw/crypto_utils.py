__author__ = 'Shahaf Navon'

# ===================================================
# מודול הצפנה — Encryption Utilities
# מממש הצפנת AES-CBC לתקשורת בין לקוח לשרת.
# כל הודעה מוצפנת לפני שליחה ומפוענחת בקבלה.
# ===================================================

import base64
import hashlib
import os

# ניסיון ייבוא pycryptodome — ספריית הצפנה חיצונית
try:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad, unpad
    CRYPTO_AVAILABLE = True
except ImportError:
    # אם הספרייה לא מותקנת — נחזור ל-base64 בלבד
    CRYPTO_AVAILABLE = False

# ===================================================
# מפתח הצפנה — AES Key
#
# ===================================================
_RAW_KEY = b'DrawAndGuessGame'           # 16 בתים — בסיס המפתח
AES_KEY  = hashlib.sha256(_RAW_KEY).digest()[:16]  # מפתח AES-128 סופי


def encrypt_message(message: str) -> str:
    """
    מצפין הודעת טקסט באמצעות AES-CBC.
    מחזיר מחרוזת מקודדת ב-base64 המתאימה לשליחה כטקסט.

    תהליך:
    1. יוצר IV (Initialization Vector) אקראי של 16 בתים
    2. מרפד את ההודעה לכפולה של block_size
    3. מצפין עם AES-CBC
    4. מחבר IV + נתונים מוצפנים ומקודד ב-base64

    אם pycryptodome לא זמין — מחזיר base64 בלבד (ללא הצפנה).
    """
    if not CRYPTO_AVAILABLE:
        return base64.b64encode(message.encode('utf-8')).decode('utf-8')

    # IV אקראי חדש לכל הודעה — חיוני לאבטחת CBC
    iv = os.urandom(16)

    cipher = AES.new(AES_KEY, AES.MODE_CBC, iv)
    padded = pad(message.encode('utf-8'), AES.block_size)
    encrypted = cipher.encrypt(padded)

    # IV + נתונים מוצפנים → base64 → מחרוזת טקסט
    return base64.b64encode(iv + encrypted).decode('utf-8')


def decrypt_message(encoded_message: str) -> str:
    """
    מפענח הודעה מוצפנת שהגיעה כ-base64.
    מחזיר את ההודעה המקורית כטקסט.

    תהליך:
    1. מפענח base64
    2. מפריד IV (16 בתים ראשונים) מהנתונים המוצפנים
    3. מפענח עם AES-CBC
    4. מסיר ריפוד

    אם הפענוח נכשל — מנסה fallback ל-base64 בלבד,
    ואם גם זה נכשל — מחזיר את ההודעה כמו שהיא.
    """
    if not CRYPTO_AVAILABLE:
        try:
            return base64.b64decode(encoded_message.encode('utf-8')).decode('utf-8')
        except Exception:
            return encoded_message

    try:
        raw = base64.b64decode(encoded_message.encode('utf-8'))
        iv = raw[:16]        # 16 הבתים הראשונים הם ה-IV
        encrypted = raw[16:]        # שאר הבתים הם הנתונים המוצפנים

        cipher = AES.new(AES_KEY, AES.MODE_CBC, iv)
        decrypted = unpad(cipher.decrypt(encrypted), AES.block_size)
        return decrypted.decode('utf-8')

    except Exception:
        # fallback — מנסה base64 רגיל (למקרה שההצפנה כבויה בצד אחד)
        try:
            return base64.b64decode(encoded_message.encode('utf-8')).decode('utf-8')
        except Exception:
            return encoded_message
