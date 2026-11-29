# H SPACE

H SPACE is a local Windows application for managing a vehicle office. It brings vehicle records, driver history and office documents together so staff can find a record, check what is missing and print or export what they need.

The interface supports English and Arabic, including right-to-left layout, with light and dark themes. The desktop window uses pywebview and WebView2 to show the same FastAPI and Jinja interface available in a local browser. PostgreSQL stores records and file metadata. JavaScript handles the interactive screens.

## Install on Windows

Run **`H-SPACE-Setup.exe`** on an x64 Windows 10 or 11 computer. From a local build, find the installer under `dist\`. It adds a **H SPACE** shortcut to the desktop and Start menu. If WebView2 is missing, the installer downloads it from Microsoft.

On first launch, choose a password for the office account, **H space**. If the office already has a backup, choose **Backup → Restore backup** from the Windows menu before setting up a new account. A new installation starts with an empty profile and initializes its own PostgreSQL database.

## Use H SPACE

- **Vehicles** — Search by plate or type, then narrow the list by owner, model year or vehicle type. Enter new plates with English digits and a hyphen, like `50-31142`. Plates stay reserved while the vehicle is in Deleted items.
- **Driver history** — Record handovers and corrections through dated driver periods. Attach each driver's documents to the relevant period.
- **Photos and files** — Search by name or open a preview with **View**. Vehicle gallery attachments can be classified after upload. **Download attachments** uses the current vehicle search and filters to show which documents are available or missing and download the originals in a ZIP.
- **Reports** — Print vehicle data with fields in the order you selected them, or print a driver's history. Both reports support the office letterhead.
- **Deleted items** — Restore items, review the activity history or permanently delete selected items after confirmation.

The username is case-insensitive, the password is case-sensitive, and a session lasts eight hours from sign-in. Uploads allow up to 25 MB per file, with a 40-megapixel limit for images.

### Back up and restore

In the desktop window, open **Backup → Create backup** and pick a destination, such as a USB drive. H SPACE saves a dated ZIP containing the database and the original attachments. You can browse the files and read the exported CSV tables separately. Keep the ZIP private because it contains office data.

To recover on another computer, open **Backup → Restore backup**, select the ZIP and confirm. Sign in with the password in use when that backup was made.

## Run from source

The browser version requires Python 3.12+ and a local PostgreSQL 14+ server. Set up and start a fresh checkout from PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/setup_local.py
.\scripts\run.ps1
```

Setup asks privately for the PostgreSQL administrator password and your chosen H SPACE password. It provisions the application database and writes the local `.env` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` and `HSPACE_SECRET_KEY`. Open **http://127.0.0.1:8000/**. Press **Ctrl+C** in the terminal to stop the server.

For the Windows desktop preview, install [requirements-desktop.txt](requirements-desktop.txt) in the same Python environment and run the command below. The preview requires WebView2 and PostgreSQL binaries. See the [desktop guide](docs/desktop.md) for runtime paths, testing profiles and the PyInstaller/Inno Setup build instructions.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_desktop.ps1
```

## Check a change

```powershell
.\scripts\run.ps1 check
node scripts/test_frontend.cjs
.\.venv\Scripts\python.exe scripts/check_readme.py
```

The frontend syntax check uses Node.js 22+ and runs without installing npm dependencies. The office keeps its automated test suites in a private local directory. The database audit requires the intended local PostgreSQL environment. See [maintenance](docs/maintenance.md) for that audit and upgrade checks.

## Project documentation

- [Architecture and data rules](docs/architecture.md)
- [Frontend and reports](docs/frontend.md)
- [Desktop, backups and Windows builds](docs/desktop.md)
- [Maintenance and integration checks](docs/maintenance.md)
- [Open verification work](docs/next-steps.md)
