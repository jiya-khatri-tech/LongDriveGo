# LongDriveGo

Standalone Django starter for the LongDriveGo rental platform.

## Run locally

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set DB_PASSWORD and DJANGO_SECRET_KEY in .env.
python manage.py migrate
python manage.py runserver
```

The public landing page is at `http://localhost:8000/` and the health check is
at `http://localhost:8000/api/health`. Customer pages include `/cars/`,
`/register/`, `/login/`, and `/dashboard/`. Staff operations are at `/staff/`;
the full model editor is at `/admin/`.

PostgreSQL is configured through `backend/.env`. The settings load this local,
git-ignored file; use `backend/.env.example` as the template. The app expects a
PostgreSQL database and login role with the values in that file. SQLite remains
available by setting `DB_ENGINE=sqlite`.

Create a staff login with `python manage.py createsuperuser`. Add hubs and cars
in Django admin before accepting real bookings. Customers can then register,
choose a car and dates, and manage their bookings from the dashboard. Payments
are not part of this starter flow.

Tailwind's CDN script is included for this development scaffold. For production,
replace it with a compiled Tailwind build.
