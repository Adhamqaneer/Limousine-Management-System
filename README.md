# H SPACE

A bilingual web app for vehicle records, driver history and office files. Search vehicles, print reports and recover deleted items.

## Run locally

Install Python 3.12+ and start PostgreSQL 14+ on this computer. In PowerShell, from the project root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py setup
python manage.py runserver
```

Run setup once. Enter the local PostgreSQL administrator password and choose an office password when prompted. Setup writes private settings to `.env`. Open http://127.0.0.1:8000/ and sign in as **H space**.

## Checks

Run `python manage.py check` to load FastAPI and compile the templates. In the private checkout, run `python manage.py test` and `node scripts/test_frontend.cjs` (Node.js 22).

## Hosted office

To install H SPACE on your phone, open the hosted link in Chrome on Android and choose **Install app** from the menu. On iPhone, open the link in Safari, choose **Share**, then **Add to Home Screen**. Open H SPACE from its icon and sign in. Office features require an internet connection.

Use **Backup** and select **Download backup** to save a private ZIP. On small screens, open the navigation menu to find Backup.

[Cloud setup and recovery](docs/cloud.md) | [Code guide](docs/architecture.md) | [Maintenance](docs/maintenance.md)
