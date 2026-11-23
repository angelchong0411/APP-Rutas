# DHL Rutas · Waybill Scanner

Web app for DHL Operations to manage delivery **routes** and **locations**. Scan a waybill barcode and it instantly shows which location and route the package belongs to.

Proof of concept

## Features

- **Barcode scanning**: USB scanner or phone camera → waybill → location → route
- **Routes & locations**: admins can create, edit and delete them; users can view them
- **User management**: admins create users with a temporary password, reset passwords, edit roles and delete users
- **Forced password change** on first login and after every reset
- **Secure passwords**: only a salted `scrypt` hash is stored, never the password
- **Basic RBAC**: roles map to permissions, checked server-side on every route

## Tech Stack

Python 3.12 · Flask · Flask-Login · SQLAlchemy · PostgreSQL · Gunicorn · Docker · Railway

## Data Model

```
Ruta (1) ──< (N) Location (1) ──< (N) Guia
Usuario (role: admin | user)
```

A waybill only stores its location; the route is resolved through it. If a location moves to a different route, all of its waybills follow automatically.

## Roles & Permissions

| Permission | admin | user |
|---|:-:|:-:|
| Scan waybills | ✅ | ✅ |
| View routes, locations, waybills | ✅ | ✅ |
| Edit routes & locations | ✅ | ❌ |
| Manage users | ✅ | ❌ |

## Run Locally

**With Docker (recommended):**

```bash
docker compose up --build
```

**Without Docker** (uses SQLite):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --debug
```

Open http://localhost:8000 (Docker) or http://localhost:5000 (Flask).

Default admin: `admin@dhl.local` / `Admin12345`. You'll be asked to change the password on first login.

On first startup, the app creates the tables and the admin user, and loads the sample routes, locations and waybills from `data/seed.json`.

## Deploy on Railway

1. Create a new project from this GitHub repo.
2. Add a **PostgreSQL** database to the project.
3. Set these variables on the app service:
   - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`
   - `SECRET_KEY` = a long random string
   - `ADMIN_EMAIL` / `ADMIN_PASSWORD` (optional)
4. Generate a public domain. HTTPS is required for the camera scanner.

## Project Structure

```
app.py          Routes and app config
models.py       Database tables
rbac.py         Roles and permissions
seed.py         First-run setup (tables, admin, sample data)
data/seed.json  Sample routes, locations and waybills
templates/      HTML (Jinja2)
static/         CSS
```
