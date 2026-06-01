__author__ = 'Shahaf Navon'

# ===================================================
# מודול רשת לקוח — Client Network Manager
# אחראי על: חיבור לשרת, שליחת הודעות, קבלה ברקע,
#           וניהול תור הודעות נכנסות thread-safe.
# ===================================================

import socket
import threading
import queue

from protocol    import MESSAGE_DELIMITER
from crypto_utils import encrypt_message, decrypt_message

# ===================================================
# הגדרות ברירת מחדל
# ===================================================
DEFAULT_HOST = '127.0.0.1'  # כתובת שרת — localhost לפיתוח
DEFAULT_PORT = 5555          # פורט שרת


class NetworkClient:
    """
    מנהל את חיבור הרשת של הלקוח.

    ארכיטקטורה:
    - שרשור ייחודי (recv thread) מאזין לנתונים נכנסים ברקע
    - הודעות שלמות מועברות לתור (Queue) thread-safe
    - ה-GUI קורא מהתור בכל frame ללא חסימה
    - שליחת הודעות מוצפנת ב-AES לפני שליחה
    """

    def __init__(self):
        self.sock = None                    # ה-socket הפעיל
        self.message_queue = queue.Queue()  # תור הודעות נכנסות
        self.connected = False              # מצב חיבור נוכחי
        self._recv_thread = None            # thread של הקבלה
        self.on_disconnect = None           # callback לניתוק

    def connect(self, host=DEFAULT_HOST, port=DEFAULT_PORT):
        """
        מתחבר לשרת ומריץ thread קבלה ברקע.
        מחזיר True אם הצליח, False אם נכשל.

        שלבים:
        1. יוצר socket TCP
        2. מגדיר timeout של 10 שניות להתחברות
        3. מתחבר לשרת
        4. מסיר timeout ומריץ recv thread
        """
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(10)          # timeout להתחברות בלבד
            self.sock.connect((host, port))
            self.sock.settimeout(None)        # הסרת timeout לתקשורת שוטפת
            self.connected = True

            # מריץ thread מאזין ב-daemon mode — ייסגר אוטומטית עם התוכנית
            self._recv_thread = threading.Thread(
                target=self._receive_loop,
                daemon=True
            )
            self._recv_thread.start()
            return True

        except Exception as e:
            print(f"[NETWORK] Connection failed: {e}")
            self.connected = False
            if self.sock:
                try:
                    self.sock.close()
                except Exception:
                    pass
                self.sock = None
            return False

    def send(self, message):
        """
        שולח הודעה מוצפנת לשרת.
        מסיר \\n סופי, מצפין, ומוסיף \\n כסיומת.
        מחזיר True אם הצליח, False אחרת.
        """
        if not self.connected or not self.sock:
            return False

        try:
            msg_stripped = message.rstrip('\n')
            encrypted = encrypt_message(msg_stripped)
            self.sock.sendall((encrypted + '\n').encode('utf-8'))
            return True
        except Exception as e:
            print(f"[NETWORK] Send failed: {e}")
            self.connected = False
            return False

    def _receive_loop(self):
        """
        לולאת קבלה — רצה ב-background thread.

        קורא נתונים מה-socket לתוך buffer.
        כל הודעה מסתיימת ב-\\n (MESSAGE_DELIMITER).
        הודעות שלמות מפוענחות ומוכנסות לתור.
        בניתוק — מפעיל callback ומסמן connected=False.
        """
        buffer = ''  # חוצץ להודעות שהגיעו חלקית

        try:
            while self.connected:
                data = self.sock.recv(4096)
                if not data:
                    # השרת סגר את החיבור בצד שלו
                    break

                buffer += data.decode('utf-8', errors='ignore')

                # מעבד כל הודעה שלמה שנמצאת בחוצץ
                while MESSAGE_DELIMITER in buffer:
                    raw_msg, buffer = buffer.split(MESSAGE_DELIMITER, 1)
                    raw_msg = raw_msg.strip()
                    if not raw_msg:
                        continue

                    # מפענח את ההצפנה
                    try:
                        decrypted = decrypt_message(raw_msg)
                    except Exception:
                        decrypted = raw_msg

                    # מכניס לתור — ה-GUI יקרא ממנו ב-main thread
                    self.message_queue.put(decrypted)

        except Exception as e:
            if self.connected:
                print(f"[NETWORK] Receive error: {e}")
        finally:
            # מסמן ניתוק ומודיע ל-callback
            self.connected = False
            if self.on_disconnect:
                self.on_disconnect()

    def get_message(self):
        """
        שולף הודעה מהתור באופן לא-חוסם (non-blocking).
        מחזיר הודעה כמחרוזת, או None אם התור ריק.
        נקרא ב-main thread בכל frame של ה-GUI.
        """
        try:
            return self.message_queue.get_nowait()
        except queue.Empty:
            return None

    def get_message_blocking(self, timeout=5.0):
        """
        שולף הודעה מהתור באופן חוסם עד timeout שניות.
        משמש לפעולות הדורשות תשובה מיידית (login, signup).
        מחזיר None אם פג הזמן.
        """
        try:
            return self.message_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def disconnect(self):
        """
        מנתק מהשרת וסוגר את ה-socket.
        ה-recv thread יסתיים מעצמו כשה-socket ייסגר.
        """
        self.connected = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
