# NetPulse Django Capstone

An independent server-rendered Django implementation of the NetPulse device-monitoring scenario. It has its own SQLite database; it does not use or import the earlier FastAPI/React application or its `netpulse.db`.

## Setup

From this directory, check Python and create the environment:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, use:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The Django *project* (`netpulse_django`) contains settings and the root URL configuration. The `devices` *app* owns the device model, Admin configuration, views, templates, and management command.

## Database and Admin

```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py test devices
```

Create a personal Admin user interactively; choose credentials privately and do not commit them:

```bash
python manage.py createsuperuser
```

Start the development server (8085 is the verified lab port):

```bash
python manage.py runserver 127.0.0.1:8085
```

Open [http://127.0.0.1:8085/admin/](http://127.0.0.1:8085/admin/) and sign in to add, change, search, filter, and delete devices using Django Admin's standard CRUD screens.

## Dashboard and routes

- `/` — ORM-backed overview totals for devices, online/offline devices, and distinct locations.
- `/devices/` — responsive inventory table with empty state and server-side GET search/filter controls.
- `/admin/` — Django Admin.

The Add Device links use Django URL reversing to open the Admin add form. Inventory search supports device name, ID, IP address, and location, with device-type and status filters.

The Model-Template-View request flow is: **browser → URL route → view → model/ORM → SQLite → template → browser**. The view requests data through the `Device` model; Django ORM translates these operations into SQL against this project's `db.sqlite3`, and the template renders the result as HTML.

## Repeatable sample data

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The command defines 15 devices: five each of Router, Switch, and Server, five locations, 11 Online and four Offline. `get_or_create(device_id=..., defaults=...)` makes repeats idempotent and preserves existing records, including learner edits. Each run reports created, already-existing, and current total counts. On a fresh database the dashboard shows 15 total, 11 online, four offline, and five locations; pre-existing records make totals higher.

For ORM practice:

```bash
python manage.py shell
```

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status="Online")
Device.objects.filter(device_type="Router")
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="server")
```

`all()` and `filter()` build querysets; `count()` performs a count query. Field lookups such as `device_name__icontains` map to SQL predicates. Querysets are evaluated when consumed (for example by iteration or `count()`).

## Verification and evidence checklist

```bash
python manage.py check
python manage.py test
```

Expected checks: seed once and twice, confirm the second run creates zero rows, check the fresh-database 15/11/4/5 totals, test search and combined status/type filters, and open the Add Device link. Browser captures and verification logs are saved in `evidence/hands-on-8-django-fundamentals-admin/`:

- `01-dashboard.png` — 15 total, 11 online, four offline, five locations.
- `02-inventory.png` — all 15 seeded devices.
- `03-switch-offline-filter.png` — combined Switch and Offline filter.
- `05-chennai-search.png` — search results for Chennai.
- `04-admin-login.png` and `06-admin-add-login.png` — Admin authentication entry pages.
- `11-admin-device-list.png` — authenticated Django Admin list showing the 15 seeded devices with search and type/status filters.
- `12-admin-add-device.png` — authenticated Admin device-creation form.
- `07-seed-run-1.txt` and `08-seed-run-2.txt` — initial and idempotent seed output.
- `09-final-validation.txt` — final system check, Django tests, and migration check.
- `10-orm-demo.txt` — ORM query examples and results.

An authenticated Admin session was used to capture the CRUD list and Add Device form. Do not include passwords or other credentials in evidence.

The generated Django development key is a local-only placeholder. Set a private `DJANGO_SECRET_KEY` environment variable before deploying; never use the fallback in production.
