# Online Student ID Card Processing System

Southern Delta University (SDU), Ozoro, Delta State.
Final Year Project — Department of Software Engineering, Faculty of Computing.

A three-tier web application that lets students submit ID card
applications online (bio-data + passport photo + payment token) and
lets MIS administrators review, approve/reject, and compile approved
applications into a single print-ready PDF batch.

## Stack
- **Presentation:** HTML5, CSS3 (custom, SDU blue/gold branding), vanilla JS
- **Application:** Python 3, Flask
- **Data:** SQLite (3NF schema — see `database.py`)
- **PDF generation:** ReportLab (`pdf_engine.py`)
- **Password hashing:** Werkzeug's PBKDF2-SHA256 (`generate_password_hash`)

> Note: the project report (Chapter 3) refers to bcrypt password
> hashing. bcrypt was unavailable in this offline build environment,
> so PBKDF2-SHA256 (Werkzeug's built-in, equally secure default) is
> used instead. To switch to bcrypt, `pip install bcrypt` and swap the
> hashing calls in `app.py` — the rest of the system is unaffected.

## Running locally

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python database.py              # creates sdu_id_system.db + seeds admin account
python app.py                   # runs on http://localhost:5000
```

Default seeded admin login:
- Email: `admin@sdu.edu.ng`
- Password: `Admin@12345`
(Change this immediately after first login in any real deployment.)

## Project structure

```
id_card_system/
├── app.py              # Routes, auth, RBAC, request handling
├── database.py          # SQLite schema + connection helper
├── pdf_engine.py         # ID card layout + batch PDF generation
├── requirements.txt
├── templates/            # Jinja2 HTML templates
├── static/css/style.css   # SDU-branded stylesheet
└── static/uploads/         # Passport photos + generated PDF batches
```

## Hosting on GitHub

1. Create a new empty repository on GitHub (no README/license, so there's no merge conflict).
2. From this project folder:
   ```bash
   git init
   git add .
   git commit -m "Initial commit: Online Student ID Card Processing System"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<repo-name>.git
   git push -u origin main
   ```
3. To also **deploy it live** (not just host the code), the free options that work well with this stack:
   - **Render.com** — connect the GitHub repo, set build command `pip install -r requirements.txt`, start command `gunicorn app:app`.
   - **PythonAnywhere** — free tier, good for Flask + SQLite student projects.

   SQLite is file-based, so on most free hosts the database resets on redeploy — fine for a project demo, but mention this limitation in your Chapter 4 write-up if asked.
