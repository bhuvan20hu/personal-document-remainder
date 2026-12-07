# Personal Document Reminder System

A full-stack Django & Django REST Framework web application that helps individuals and families securely store personal documents, track expiry dates dynamically, manage family vaults, log renewal history, and receive automated email & in-app expiry reminders.

---

## Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (zero external CSS/JS frameworks)
- **Backend:** Python 3, Django, Django REST Framework
- **Database:** SQLite (local development) & PostgreSQL compatible (`DATABASE_URL`)
- **Email:** Django Email Backend (Console for local dev, Gmail SMTP for production)
- **Automation:** Custom Django management command `send_expiry_reminders` + OS Scheduler (Windows Task Scheduler / Linux cron)

---

## Core Features

1. **User Authentication & Security:** Registration, login (username or email), logout, password reset flow, PBKDF2 password hashing, CSRF protection, and strict per-user data isolation.
2. **Real-Time SaaS Dashboard:** Live database statistics (Total, Active, Expiring Soon, Urgent/Critical, Expired, No Expiry Date), SVG Donut chart, Category bar chart, Upcoming Expirations, Recent Notifications, and Family Summary.
3. **Document Management:** Add, edit, view, delete, search, filter by category/status/owner, sort by expiry date, and paginate across 8 categories (Driving Licence, Vehicle Insurance, Vehicle RC, Passport, Aadhaar Card, PAN Card, Educational Certificates, Other).
4. **Private Secure File Storage:** Supports PDF, JPG, and PNG (max 5 MB) with extension + magic-byte validation. Files are stored in `private_media/` outside public URLs and served only through authenticated owner-checked download endpoints.
5. **Automatic Expiry Tracking:** Remaining days and status (`Active`, `Expiring Soon`, `Urgent`, `Critical`, `Expired`, `No Expiry Date`) are computed dynamically from the current date.
6. **Automated Email & In-App Reminders:** Scheduled command sends reminders at **30, 15, 7, 1, and 0 days** before expiry, respects user preferences, prevents duplicates via `ReminderLog`, and records delivery failures.
7. **Family Document Management:** Add/edit/delete family members and assign documents for family-wise expiry tracking.
8. **Document Renewal History:** Renew documents in one click while recording previous expiry date, new expiry date, renewal date, and notes.
9. **REST APIs:** Full DRF endpoints under `/api/`.

---

## Local Development Setup

### 1. Create & Activate Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and adjust values:
```bash
cp .env.example .env
```

For local development, keep `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` so reminder emails print directly to your terminal.

### 3. Run Migrations & Seed Sample Data (Optional)

```bash
python manage.py migrate
python manage.py seed_demo_data   # Optional: creates demo user (demo / DemoPass123!)
```

### 4. Start the Development Server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

---

## Gmail SMTP Configuration (Real Email Delivery)

To send real reminder emails via Gmail:

1. Enable **2-Step Verification** on your Google Account (`myaccount.google.com/security`).
2. Generate a **16-character App Password** under *Security → 2-Step Verification → App passwords*.
3. Update `.env` (never hardcode credentials in `settings.py`):
   ```env
   EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
   EMAIL_HOST=smtp.gmail.com
   EMAIL_PORT=587
   EMAIL_USE_TLS=True
   EMAIL_HOST_USER=your-email@gmail.com
   EMAIL_HOST_PASSWORD=your-16-char-app-password
   DEFAULT_FROM_EMAIL=Personal Document Reminder System <your-email@gmail.com>
   ```

---

## Automated Daily Reminder Execution

The reminder engine runs independently of website visits via:

```bash
python manage.py send_expiry_reminders
```

Useful flags:
- `--dry-run`: Preview matching documents without sending emails or creating logs.
- `--date YYYY-MM-DD`: Simulate reminder execution for a specific date.

### Windows Task Scheduler Setup

1. Open **Task Scheduler** → **Create Basic Task**.
2. Name it `Personal Document Reminder Daily Check` and select **Daily** (e.g., `08:00 AM`).
3. Action: **Start a program**:
   - **Program/script:** `C:\New folder\venv\Scripts\python.exe`
   - **Add arguments:** `manage.py send_expiry_reminders`
   - **Start in:** `C:\New folder`
4. Enable *"Run whether user is logged on or not"* in task properties if running on a server.

### Linux Cron Setup

Open crontab with `crontab -e` and add a daily 8:00 AM job:

```cron
0 8 * * * /path/to/project/venv/bin/python /path/to/project/manage.py send_expiry_reminders >> /var/log/docreminder_cron.log 2>&1
```

---

## PostgreSQL Deployment Configuration

Set `DATABASE_URL` in `.env` (or your hosting provider environment):

```env
DATABASE_URL=postgres://dbuser:dbpassword@localhost:5432/docreminder_db
```

Then run `python manage.py migrate` and `python manage.py collectstatic`.

---

## REST API Endpoints

All endpoints require authentication (`SessionAuthentication` or `BasicAuthentication`):

- `GET/POST /api/documents/` — List, search, filter, sort, or create documents
- `GET/PUT/PATCH/DELETE /api/documents/<id>/` — Retrieve, update, or delete a document
- `POST /api/documents/<id>/renew/` — Renew document and log `RenewalHistory`
- `GET /api/documents/<id>/download/` — Secure private file download
- `GET/POST /api/family-members/` & `/api/family-members/<id>/` — Family Member CRUD
- `GET /api/dashboard/stats/` — Live dashboard counts & summaries
- `GET /api/expiry-tracking/` — Expiry-tracked documents sorted by remaining days
- `GET /api/notifications/` — List notifications (`?is_read=true|false`)
- `POST /api/notifications/<id>/mark-read/` & `/api/notifications/mark-all-read/`
- `DELETE /api/notifications/<id>/` — Delete notification
- `GET /api/renewals/` — Renewal history log
- `GET/PUT/PATCH /api/settings/` — User profile & reminder preferences

---

## Running Tests

```bash
python manage.py test
```
