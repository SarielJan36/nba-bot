# בוט NBA לוואטסאפ 🏀

כל בוקר ב-8:00 הבוט שולח דירוג של משחקי ה-NBA מהלילה, בלי ספוילרים. מתחת לדירוג יש כפתור שמביא סיכומים ותקצירים.

## איך זה עובד (הסוכנים)

| סוכן | קובץ | מה הוא עושה | עלות |
|---|---|---|---|
| נתונים | `nba_bot/espn.py` | מושך מ-ESPN תוצאות, מהלכים, סיכויי ניצחון וסטטיסטיקות | חינם |
| דירוג | `nba_bot/rating.py` | נותן ציון 0-10 לפי מתח בסיום, תנודות, צמידות, הארכות, קאמבקים ותצוגות אישיות, ובונוס למועדפים | חינם (בלי AI, כדי שלא ידלוף ספוילר) |
| סיכומים | `nba_bot/recap.py` | Claude כותב סיכום בעברית לכל משחק. רץ רק כשלוחצים על הכפתור, פעם ביום לכל היותר | חינם (על חשבון המנוי שלך ל-Claude) |
| מועדפים | `nba_bot/prefs.py` | Claude מבין טקסט חופשי ("לייקרס ויוקיץ'") והופך אותו לרשימה | זניח |
| מתזמר | `nba_bot/bot.py` | מנהל את השיחה ואת שליחת הבוקר | |

## בדיקה מקומית (בלי וואטסאפ)

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python cli.py ranking                      # הדירוג של הלילה האחרון
.venv\Scripts\python cli.py ranking --date 2026-11-17 --teams LAL --debug
.venv\Scripts\python cli.py recaps                       # משתמש ב-Claude Code המחובר אצלך
.venv\Scripts\python cli.py chat                         # שיחה עם הבוט בטרמינל
```

## הקמה (פעם אחת, בערך שעה) - הכל בחינם

### 1. טוקן Claude מהמנוי שלך
במחשב שלך, בטרמינל:
```bash
claude setup-token
```
נפתח דפדפן לאישור, ובסוף מודפס טוקן ארוך (תקף לשנה). שמור אותו בצד: זה `CLAUDE_CODE_OAUTH_TOKEN`.

### 2. אפליקציה ב-Meta
1. developers.facebook.com ← My Apps ← Create App ← Other ← Business.
2. מוסיפים את המוצר **WhatsApp** (מקבלים מספר בדיקה בחינם).
3. **WhatsApp ← API Setup**:
   - מעתיקים את **Phone number ID** ← `WA_PHONE_NUMBER_ID`.
   - בשדה "To" מוסיפים את המספר שלך ומאשרים בקוד שמגיע בוואטסאפ.
4. **App settings ← Basic** ← מעתיקים את **App secret** ← `WA_APP_SECRET`.
5. **טוקן קבוע** (הטוקן שב-API Setup פג אחרי 24 שעות):
   business.facebook.com ← Settings ← Users ← System users ← Add (Admin) ← Generate token.
   בוחרים את האפליקציה, תוקף Never, והרשאות `whatsapp_business_messaging` ו-`whatsapp_business_management` ← `WA_TOKEN`.

### 3. תבנית להודעת הבוקר
וואטסאפ מרשה לבוט לפנות ראשון רק עם תבנית מאושרת. **WhatsApp Manager ← Message templates ← Create template**:
- **שם:** `nba_morning` · **קטגוריה:** Utility · **שפה:** Hebrew
- **גוף:** `בוקר טוב! 🏀 הדירוג של {{1}} משחקי הלילה מוכן, בלי ספוילרים. המשחק המוביל: {{2}}`
- **כפתור:** Quick reply בשם `הצג דירוג`

התבנית נשלחת רק אם לא כתבת לבוט ב-24 השעות האחרונות. אם אתה לוחץ על כפתור כל בוקר, הדירוג המלא מגיע ישר ובחינם.

### 4. שרת חינמי ב-Google Cloud
1. נכנסים ל-console.cloud.google.com ונרשמים. צריך כרטיס אשראי לאימות, אבל e2-micro נכלל ב-Always Free ולא מחויב.
2. **Compute Engine ← VM instances ← Create instance**:
   - **Region:** `us-central1` (או `us-west1` / `us-east1`; רק אלה חינמיים)
   - **Machine type:** `e2-micro`
   - **Boot disk:** Debian 12, ‏Standard persistent disk, ‏30GB
   - **Firewall:** מסמנים את **Allow HTTP traffic** ואת **Allow HTTPS traffic**
3. כדי שהכתובת לא תשתנה: **VPC network ← IP addresses** ← ליד ה-IP של המכונה לוחצים **Reserve static address** (חינם כל עוד המכונה דולקת).
4. מכינים את הקוד להעלאה. במחשב שלך, בתיקיית הפרויקט:
   ```bash
   git archive -o nba-bot.zip HEAD
   ```
5. בדף המכונה לוחצים **SSH** (נפתח טרמינל בדפדפן) ← ⚙️ ← **Upload file** ← בוחרים `nba-bot.zip`. אחר כך מריצים:
   ```bash
   unzip -o nba-bot.zip -d nba-bot && cd nba-bot && bash deploy/setup.sh
   ```
6. ממלאים את הסודות מהשלבים 1-3:
   ```bash
   nano .env
   ```
   (שמירה: Ctrl+O, Enter, ‏Ctrl+X) ואז מפעילים מחדש:
   ```bash
   sudo systemctl restart nba-bot
   ```
   הסקריפט מדפיס בסוף את כתובת ה-Webhook, למשל `https://34-123-45-67.sslip.io/webhook`.

### 5. חיבור ה-Webhook
ב-Meta, **WhatsApp ← Configuration ← Webhook ← Edit**:
- **Callback URL:** הכתובת שהסקריפט הדפיס
- **Verify token:** אותו ערך כמו `WA_VERIFY_TOKEN`
- אחרי האימות: **Manage** ← מסמנים את **messages**.

שולחים "היי" למספר של הבוט, והוא שואל על קבוצות ושחקנים אהובים. 🎉

### עדכון קוד בהמשך
יוצרים zip חדש (שלב 4.4), מעלים אותו, ומריצים שוב `unzip -o nba-bot.zip -d nba-bot && cd nba-bot && bash deploy/setup.sh`. הקובץ `.env` והמועדפים נשמרים.

### פקודות שימושיות בשרת
- `journalctl -u nba-bot -f`: לוגים בזמן אמת
- `.venv/bin/python cli.py ranking`: בדיקה שהשרת מגיע ל-ESPN

## עלויות
- **שרת:** חינם (Google Cloud Always Free).
- **Claude:** חינם, מתוך המנוי שלך. לחיצה על "סיכומים" היא קריאה אחת ביום בערך.
- **וואטסאפ:** חינם, חוץ מהודעת התבנית בבקרים שבהם לא כתבת לבוט יום קודם (בערך 2 אגורות).
