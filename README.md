# CareerNest

CareerNest is a full-stack **Django** job portal where developers find work and companies run their whole hiring process: posting jobs, reviewing applicants, scheduling interviews and making offers. Behind the scenes, **Celery** sends emails and SMS and runs nightly job-lifecycle tasks, **Redis** handles OTP verification and rate limiting, **PostgreSQL** powers ranked full-text search, and every page is built with **Tailwind CSS**.

![CareerNest home page](docs/screenshots/01-home.png)

---

## Screenshots

| Hiring pipeline (company) | Candidate dashboard |
|---|---|
| ![Company hiring pipeline with tabs per stage and actions for each applicant](docs/screenshots/04-hiring-pipeline.png) | ![Candidate dashboard with application statuses, interview details and an offer](docs/screenshots/05-candidate-dashboard.png) |
| **Job search (full-text, ranked)** | **Job details** |
| ![Search results for "python"](docs/screenshots/02-search.png) | ![Job details page with skills, responsibilities and apply box](docs/screenshots/03-job-details.png) |
| **Browse companies** | |
| ![Grid of companies with open job counts](docs/screenshots/06-companies.png) | |

<sub>Screenshots use made-up sample data.</sub>

---

## Features

### For candidates
- Sign up with **email + SMS one-time codes**; unverified accounts are cleaned up automatically
- Browse and **search jobs** by keyword and location, ranked by relevance
- Apply in one click with an optional cover letter (a resume is required)
- **Dashboard** to follow every application: Applied → Shortlisted → Interview → Offered / Rejected
- Interview details and rejection feedback shown in the dashboard and **emailed**
- Public profile page, with contact details and resume visible **only to companies**

### For companies
- Company sign-up with OTP verification, then **admin approval** before posting jobs
- Post and edit jobs with two dates: **applications close** and **job closes**
- **Hiring pipeline** per job: tabs with counts, shortlist, schedule or reschedule interviews, make offers, reject with a reason, or **reject everyone in a stage**
- Notified about every new application

### Platform
- 🔔 **Notifications** in the app (with an unread badge) and by email
- **Nightly scheduled tasks** close applications after the deadline and close expired jobs
- **Rate limiting**: 120 requests/min normally, 10/min for login, sign-up, OTP and contact forms
- Browse and search **companies** and **candidates**
- Contact form, account settings (change username or password) and an About page

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, Django 6.1 |
| Database | PostgreSQL (with `django.contrib.postgres` full-text search) |
| Cache, OTPs, rate limits, task queue | Redis (on Windows: [Memurai](https://www.memurai.com/)) via `django-redis` |
| Background and scheduled tasks | Celery 5.7 + Celery Beat |
| Frontend | Django templates + Tailwind CSS 4 (standalone CLI), Font Awesome icons, a little vanilla JS |
| Email / SMS | Brevo's HTTPS API via `django-anymail` in production, Gmail SMTP in development; Twilio for SMS (optional) |
| Hosting | Railway: web, Celery worker, PostgreSQL, Redis and a volume for uploads |

### How the pieces fit together

```mermaid
flowchart LR
    Browser -->|HTTP| Django
    Django -->|rate limits, OTPs, cache| Redis
    Django -->|models, full-text search| PostgreSQL
    Django -->|queues tasks| Redis
    Beat[Celery Beat<br/>nightly schedule] -->|queues tasks| Redis
    Redis --> Worker[Celery worker]
    Worker -->|emails| Email[Brevo / Gmail]
    Worker -->|SMS| Twilio
    Worker --> PostgreSQL
```

---

## Getting started

### 1. Prerequisites
- **Python 3.12+**
- **PostgreSQL** (running)
- **Redis**: on Windows install [Memurai](https://www.memurai.com/) (Redis-compatible). If the `winget` install fails, run the downloaded `.msi` installer as administrator. `memurai-cli ping` (or `redis-cli ping`) should print `PONG`.
- **Node.js 20+**: only for building the Tailwind CSS

### 2. Install
```bash
git clone https://github.com/suhasgp2003/CareerNest.git CareerNest
cd CareerNest
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
npm install
```

### 3. Configure `.env`
Copy the template and fill in your values. **Never commit `.env`**: it's already in `.gitignore`.
```bash
copy .env.example .env          # macOS/Linux: cp .env.example .env
```
[`.env.example`](.env.example) lists every setting with comments. For local development, the important ones are:

```ini
SECRET_KEY=change-me-to-a-long-random-string
DEBUG=True                      # DEBUG is OFF unless you set this, which keeps servers safe by default
POSTGRES_PASSWORD=your-postgres-password
EMAIL=your-sender@gmail.com     # Gmail account that SENDS emails + its 16-letter App Password
EMAIL_PASSWORD=yourgmailapppassword
PERSONAL_EMAIL=you@example.com  # inbox that RECEIVES Contact Us messages
```

| Variable | Required | Notes |
|---|---|---|
| `SECRET_KEY` | ✅ | Any long random string |
| `DEBUG` | ✅ on your PC | `True` for development. Leave it out (or `False`) on a server |
| `POSTGRES_PASSWORD` | ✅ | Password of the `postgres` user |
| `EMAIL`, `EMAIL_PASSWORD` | For real emails | A Gmail **App Password** (Google Account → Security → App passwords, needs 2-Step Verification). If `EMAIL_PASSWORD` is empty, emails are printed in the worker terminal instead |
| `BREVO_API_KEY` | On a server | Sends email through Brevo's HTTPS API instead of Gmail SMTP (most hosts block SMTP). `EMAIL` must be a verified sender in Brevo |
| `DEMO_MODE` | No | `True` on the public demo: sign-up needs only the email code, and the login page shows the demo accounts |
| `PERSONAL_EMAIL` | For the contact form | Where Contact Us messages are delivered |
| `TWILIO_SID`, `TWILIO_AUTH`, `FROM_NO` | No | Without them, SMS codes are printed in the worker terminal |

### 4. Database
```bash
psql -U postgres -c "CREATE DATABASE career_nest;"
python manage.py migrate
python manage.py createsuperuser
```

### 5. Run it: four terminals
Each terminal needs the virtual environment activated (`venv\Scripts\activate`).

| # | Command | What it does |
|---|---|---|
| 1 | `python manage.py runserver` | The website at http://127.0.0.1:8000 |
| 2 | `npm run css` | Rebuilds Tailwind CSS whenever templates change |
| 3 | `celery -A CareerNest worker -l info --pool=solo` | Sends emails and SMS in the background (`--pool=solo` is needed on Windows) |
| 4 | `celery -A CareerNest beat -l info` | Queues the nightly scheduled tasks |

> The Celery worker **does not reload** when code changes: restart it after editing any `tasks.py`.

### 6. Try it out
1. **Register a company** at `/accounts/register-company/`, then verify it with the two codes (email + the SMS code from the worker terminal).
2. In `/admin` → **Companies**, tick **Is verified** to approve it.
3. Log in as the company and **post a job**.
4. **Register a candidate** at `/accounts/register/` (upload a resume), verify, and **apply**.
5. As the company: **Dashboard → View applicants** → shortlist, schedule an interview, make an offer… and watch the candidate's 🔔.

---

## How it works

### Sign-up with OTP
Two random 6-digit codes are stored in Redis for **3 minutes**. Celery sends them by email and SMS, and the user can request new ones after 45 seconds (at most 5 wrong tries per set of codes). An unverified account is deleted **10 minutes** after sign-up, and a nightly sweep catches any that slip through.

### Hiring pipeline
The allowed moves live on the model (`Application.allowed_next_statuses()`), so the views and the buttons on the page always agree:

```mermaid
stateDiagram-v2
    [*] --> Applied
    Applied --> Shortlisted
    Applied --> InterviewScheduled
    Shortlisted --> InterviewScheduled
    InterviewScheduled --> InterviewScheduled: reschedule
    InterviewScheduled --> Interviewed
    Applied --> Offered
    Shortlisted --> Offered
    InterviewScheduled --> Offered
    Interviewed --> Offered
    Applied --> Rejected
    Shortlisted --> Rejected
    InterviewScheduled --> Rejected
    Interviewed --> Rejected
    Offered --> [*]
    Rejected --> [*]
```

Every change notifies the candidate in the app and by email (queued only after the database commit).

### Scheduled tasks (Celery Beat, India time)
| Time | Task | What it does |
|---|---|---|
| 01:00 | `jobs.tasks.close_applications` | Live jobs past their application deadline → **Applications closed** (interviews can continue); notifies the company |
| 01:05 | `jobs.tasks.close_expired_jobs` | Jobs past their closing date → **Closed**; still-open applications are rejected with a reason; everyone is notified |
| 02:00 | `accounts.tasks.cleanup_unverified_accounts` | Deletes accounts still unverified after a day |

All three are safe to run more than once. To run one now:
```bash
python manage.py shell -c "from jobs.tasks import close_applications; print(close_applications())"
```

### Search
Job search uses PostgreSQL full-text search with **weights**: a match in the title ranks above skills and company, which rank above the description. It understands word forms ("developers" finds "Developer") and web-style queries like `"data engineer"` or `django -intern`. Candidate and company search requires every word to match at least one field.

### Rate limiting
`CareerNest/middleware.py` keeps a **sliding window** of request timestamps per visitor in a Redis sorted set (one pipelined round trip per request). Over the limit, the visitor gets **HTTP 429** with a `Retry-After` header. If Redis is down, the limiter lets requests through rather than breaking the site. The limits are in `RATE_LIMITS` in `settings.py`.

### Public demo
`python manage.py seed_demo` creates three companies, seven jobs, four candidates and a hiring pipeline full of applications, plus two shared logins (`candidate@careernest.test` and `company@careernest.test`). Run it again at any time to reset the demo: it only deletes accounts on the reserved `careernest.test` domain, which can never receive email, so CareerNest never tries to email them. With `DEMO_MODE=True` the login page shows both accounts, and nobody can change their password.

---

## Deployment (Railway)

One Railway project with four services, all deployed from this repository on every push to `main`:

| Service | Source | Commands |
|---|---|---|
| **Postgres** | Railway database template | |
| **Redis** | Railway database template | |
| **web** | This repo | **Build:** `python manage.py collectstatic --noinput`<br>**Pre-deploy:** `python manage.py migrate --noinput`<br>**Start:** `gunicorn CareerNest.wsgi --bind 0.0.0.0:$PORT --workers 2 --access-logfile -`<br>**Healthcheck path:** `/healthz/` · **Volume** mounted at `/app/uploads` |
| **worker** | This repo | **Start:** `celery -A CareerNest worker -B -l info --concurrency 2` (`-B` runs Celery Beat inside the worker: one scheduler, one service less to pay for) |

Shared variables connect everything without code changes:
```ini
DB_HOST=${{Postgres.PGHOST}}   DB_PORT=${{Postgres.PGPORT}}   DB_NAME=${{Postgres.PGDATABASE}}
DB_USER=${{Postgres.PGUSER}}   POSTGRES_PASSWORD=${{Postgres.PGPASSWORD}}
REDIS_CACHE_URL=${{Redis.REDIS_URL}}/1      CELERY_BROKER_URL=${{Redis.REDIS_URL}}/0
SECRET_KEY=…   DEBUG=False   BREVO_API_KEY=…   EMAIL=…   DEMO_MODE=True
```
and on **web**: `ALLOWED_HOSTS=${{RAILWAY_PUBLIC_DOMAIN}}`, `CSRF_TRUSTED_ORIGINS=https://${{RAILWAY_PUBLIC_DOMAIN}}`.

Why it's set up this way:
- **Email goes through an HTTPS API.** Railway blocks outbound SMTP on its Hobby plan, so production sends through Brevo with `django-anymail`. Locally, the same code still uses Gmail or the terminal.
- **`/healthz/`** answers before the HTTPS redirect and the host check (Railway's checker uses plain HTTP and its own Host header), and returns 503 if the database is unreachable, so a broken deploy never receives traffic.
- **Uploads live on a volume**, because each deploy starts from a fresh disk.

---

## Project structure

```
CareerNest/        settings, URLs, Celery app, rate-limit middleware
accounts/          custom User, Candidate & Company, sign-up, login, OTP, edit profile
jobs/              Job model, post/edit/browse/search/details + apply, nightly tasks
applications/      Application model, hiring rules, notification messages
dashboards/        candidate & company dashboards, hiring pipeline
notifications/     Notification model, notify() helper, email task, unread badge
profiles/          browse & public profiles for companies and candidates
core/              home, contact, settings, about, shared email helper, seed_demo command
templates/         Base.html, navbar, footer, reusable components, 429 page
static/src/        Tailwind entry file (input.css); built CSS goes to static/css/output.css
```

---

## Development notes
- **No Twilio?** SMS codes are printed in the worker terminal: `[DEV] SMS OTP for +91…: 123456`.
- **Companies must be approved** in `/admin` (**Is verified**) before they can post jobs.
- **Styles look missing?** Make sure `npm run css` is running (or run `npm run build:css` once).
- **Production-ready settings:** with `DEBUG=False`, the app enforces HTTPS (redirect, secure cookies, HSTS), serves static files through WhiteNoise, and reads every server-specific value (hosts, database, Redis, email, proxy) from environment variables. `python manage.py check --deploy` passes apart from two HSTS warnings that only apply to a domain you own.


