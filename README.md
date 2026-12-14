# BookBazz 📚

A web platform for **buying, selling and trading secondhand books**.
Users keep a **Selling Library** and a **Buying Library** (wishlist), browse the **Book Market**,
chat with each other, and use the **TRADE** feature: the site matches the books one user sells
with the books the other user wants.

> 3rd-year Computer Science project.
> Full feature spec: [`docs/BookBazzInfo.txt`](docs/BookBazzInfo.txt)

**Live site:** _coming soon_

## Tech stack

| Layer | Technology |
|---|---|
| Backend / API | Python, Django, Django REST Framework |
| Authentication | Email + password, hashed passwords, JWT (access + refresh tokens) |
| Database | SQLite (development), PostgreSQL (production) |
| Realtime chat | Django Channels (WebSockets) — *in progress* |
| Frontend | React + Vite — *in progress* |

## Project structure

```
backend/    Django project (config/) and apps (users/, books/, chat/)
frontend/   React app
docs/       Spec and API docs
design/     Logo and font references
```

## Running locally (Windows)

Requirements: Python 3.12+, Git.

```powershell
git clone https://github.com/anitapek3r/BookBazz.git
cd BookBazz\backend
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # then put a random SECRET_KEY in .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

On macOS/Linux use `python3 -m venv venv`, `source venv/bin/activate` and `cp` instead of `copy`.

- API: http://127.0.0.1:8000/api/
- Admin panel: http://127.0.0.1:8000/admin/

### Run the tests

```powershell
cd backend
pytest
```

## API (so far)

| Method | URL | Auth | Description |
|---|---|---|---|
| GET | `/api/health/` | – | Health check |
| POST | `/api/auth/register/` | – | `{email, display_name, password}` → user + tokens |
| POST | `/api/auth/login/` | – | `{email, password}` → `{access, refresh, user}` |
| POST | `/api/auth/refresh/` | – | `{refresh}` → new `access` token |
| GET / PATCH | `/api/auth/me/` | Bearer | Current user / change display name |

Send the access token as a header: `Authorization: Bearer <access>`.
