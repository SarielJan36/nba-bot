# בוט NBA לוואטסאפ 🏀

כל בוקר ב-8:00 הבוט שולח דירוג של משחקי ה-NBA מהלילה, בלי ספוילרים. מתחת לדירוג יש כפתור שמביא סיכומים ותקצירים.

## איך זה עובד (הסוכנים)

| סוכן | קובץ | מה הוא עושה | עלות |
|---|---|---|---|
| נתונים | `nba_bot/espn.py` | מושך מ-ESPN תוצאות, מהלכים, סיכויי ניצחון וסטטיסטיקות | חינם |
| דירוג | `nba_bot/rating.py` | נותן ציון 0-10 לפי מתח בסיום, תנודות, צמידות, הארכות, קאמבקים ותצוגות אישיות, ובונוס למועדפים | חינם (בלי AI, כדי שלא ידלוף ספוילר) |
| סיכומים | `nba_bot/recap.py` | Claude כותב סיכום בעברית לכל משחק. רץ רק כשלוחצים על הכפתור, פעם ביום לכל היותר | ראו "עלויות" |
| מועדפים | `nba_bot/prefs.py` | Claude מבין טקסט חופשי ("לייקרס ויוקיץ'") והופך אותו לרשימה | זניח |
| מתזמר | `nba_bot/bot.py` | מנהל את השיחה ואת שליחת הבוקר | |

## בדיקה מקומית (בלי וואטסאפ)

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python cli.py ranking                      # הדירוג של הלילה האחרון
.venv\Scripts\python cli.py ranking --date 2026-11-17 --teams LAL --debug
.venv\Scripts\python cli.py recaps                       # צריך ANTHROPIC_API_KEY ב-.env
.venv\Scripts\python cli.py chat                         # שיחה עם הבוט בטרמינל
```

## הקמה (פעם אחת, בערך 30-45 דקות)

### 1. מפתח Claude API
1. נכנסים ל-console.anthropic.com, מוסיפים אמצעי תשלום וטוענים 5$ (זה יספיק לחודשים).
2. יוצרים מפתח ב-API Keys ושומרים אותו בצד: זה `ANTHROPIC_API_KEY`.

### 2. אפליקציה ב-Meta
1. נכנסים ל-developers.facebook.com, לוחצים My Apps, אחר כך Create App, ובוחרים Other ואז Business.
2. מוסיפים לאפליקציה את המוצר **WhatsApp**. מטא נותנים מספר בדיקה חינמי.
3. בעמוד **WhatsApp > API Setup**:
   - מעתיקים את **Phone number ID**: זה `WA_PHONE_NUMBER_ID`.
   - בשדה "To" מוסיפים את מספר הטלפון שלך ומאשרים בקוד שמגיע בוואטסאפ.
4. בעמוד **App settings > Basic** מעתיקים את **App secret**: זה `WA_APP_SECRET`.
5. **טוקן קבוע.** הטוקן שמופיע ב-API Setup פג אחרי 24 שעות, אז יוצרים טוקן קבוע:
   business.facebook.com, אחר כך Settings, Users, System users, Add (תפקיד Admin), ואז Generate token.
   בוחרים את האפליקציה, תוקף Never, והרשאות `whatsapp_business_messaging` ו-`whatsapp_business_management`. הטוקן הוא `WA_TOKEN`.

### 3. תבנית להודעת הבוקר
וואטסאפ מרשה לבוט לפנות ראשון רק עם תבנית מאושרת. ב-**WhatsApp Manager > Message templates > Create template**:
- **שם:** `nba_morning` · **קטגוריה:** Utility · **שפה:** Hebrew
- **גוף ההודעה:** `בוקר טוב! 🏀 הדירוג של {{1}} משחקי הלילה מוכן, בלי ספוילרים. המשחק המוביל: {{2}}`
- **כפתור:** Quick reply בשם `הצג דירוג`

האישור לוקח בדרך כלל כמה דקות. התבנית נשלחת רק כשלא כתבת לבוט ב-24 השעות האחרונות. אם אתה לוחץ על כפתור כל בוקר, הדירוג המלא מגיע ישר וחינם.

### 4. העלאה לענן (Railway)
1. מעלים את הפרויקט ל-GitHub (ריפו פרטי).
2. נכנסים ל-railway.com, לוחצים New Project, אחר כך Deploy from GitHub repo, ובוחרים את הריפו. ה-Dockerfile יזוהה אוטומטית.
3. **Variables:** מעתיקים את כל המשתנים מ-`.env.example` עם הערכים האמיתיים, ומוסיפים `DATA_DIR=/data`.
4. **Volume:** לוחצים קליק ימני על השירות, Attach volume, ונתיב ההרכבה (mount path) הוא `/data`. בלי זה המועדפים נמחקים בכל עדכון.
5. **Settings > Networking > Generate Domain** נותן כתובת כמו `nba-bot-production.up.railway.app`.

### 5. חיבור ה-Webhook
ב-Meta, בעמוד **WhatsApp > Configuration > Webhook > Edit**:
- **Callback URL:** `https://<הכתובת-מ-Railway>/webhook`
- **Verify token:** אותו ערך כמו `WA_VERIFY_TOKEN`
- אחרי האימות לוחצים **Manage** ומסמנים את **messages**.

עכשיו שולחים "היי" למספר של הבוט, והבוט שואל על קבוצות ושחקנים אהובים. 🎉

### גיבוי לתזמון (לא חובה)
אם השרת מתאתחל בדיוק ב-8:00, אפשר להגדיר ב-cron-job.org קריאת POST בשעה 8:05 לכתובת
`https://<הכתובת>/cron/daily?key=<CRON_SECRET>`.

## עלויות (בערך, לחודש)
- **Railway:** תוכנית Hobby, 5$ לחודש, כולל שימוש.
- **וואטסאפ:** הודעת תבנית מסוג Utility עולה בערך 2 אגורות. תשובות בתוך 24 שעות מהודעה שלך חינמיות.
- **Claude:** בערך 15-20 סנט לכל לחיצה על "סיכומים" עם Opus. אם רוצים לחסוך, `CLAUDE_MODEL=claude-haiku-5-5` עולה פחות מסנט, אבל העברית פחות טובה.
