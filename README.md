# H SPACE

A local Windows app for managing vehicles, driver history and office documents. Search records, print reports and back up the office to a ZIP file. Available in English and Arabic.

## Install

Run **H-SPACE-Setup.exe**, then open **H SPACE** from the desktop and choose an office password. To recover existing data, use **Backup → Restore backup** on the first screen.

## Run from source

With Python 3.12+ and local PostgreSQL 14+, run these commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/setup_local.py
.\.venv\Scripts\python.exe manage.py runserver
```

Open **http://127.0.0.1:8000/**.

[Desktop builds and backups](docs/desktop.md) · [Architecture](docs/architecture.md) · [Development checks](docs/maintenance.md)
