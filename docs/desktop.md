# Windows desktop preview

`desktop.py` opens the existing FastAPI interface in a pywebview EdgeChromium window. The launcher binds the HTTP listener to loopback and reserves a stable port for the profile so language and theme preferences persist. The website development entry point remains `manage.py runserver`.

The preview starts its own loopback PostgreSQL instance using the selected binaries. It generates credentials within the profile and creates a dedicated database and application role. The first-run screen uses a per-process setup token and session-bound CSRF, then applies the same database schema as the website. PostgreSQL stops on normal exit. A subsequent start reopens the same data and can recover an instance left by an abnormal exit.

The default development profile is `.local/desktop-preview/`. It contains the database, attachments, configuration and WebView profile. A second preview profile can be selected with `-Profile`. Keep these directories private. PostgreSQL and FastAPI listen only on the local computer.

The launcher passes `hspace-desktop.ico` to pywebview and sets the Windows taskbar identity to `HSPACE.DesktopPreview`. The icon uses the office wordmark at larger sizes and the existing H brand mark at small sizes. The multi-size icon was exported with Pillow. A Windows shortcut can use the same icon file.

The source preview runs on the development computer. Installation testing on a clean Windows machine is tracked separately.

The Windows preview was opened and the first-run screen was checked in WebView2. A separate PostgreSQL smoke test verified an empty vehicle list, password setup, sign-in, a test vehicle and attachment, restart persistence, and clean shutdown. Native print and download dialogs still need an in-window check.

## Portable backups and recovery

The native Backup menu sits next to H SPACE in the Windows menu bar and uses the current H space session. The pickers start in the Windows user folder or the desktop profile if that folder is unavailable, including when the shortcut launches without `HOMEPATH`. Restore is also available during first setup so a replacement computer can recover the existing account and records. The desktop launcher drains HTTP requests before exporting or switching data, then reopens the application.

Each dated ZIP contains a PostgreSQL logical dump, a file integrity manifest and the original bytes of all referenced attachments, including recoverable items. The **Files** directories use attachment display names with IDs to distinguish files. **Records** contains UTF-8 CSV exports for reading outside the program. Import identifier columns as text in a spreadsheet to retain leading zeros. Keep the original ZIP for recovery.

Restore checks the recorded sizes and SHA-256 hashes, imports the PostgreSQL dump into a fresh private cluster, and compares the restored file references with the ZIP manifest before activating it. Each ZIP must come from a trusted H SPACE installation. The destination generates its own database credentials and session secret. Existing sessions are cleared and the backup's H space password is used. A failed restore leaves the active profile in place. A successful restore retains the previous data on disk and selects the new directory through `active-data-profile.txt` under the original profile.

## PyInstaller build

Build on Windows with an x64 Python environment and the x64 PostgreSQL binary distribution. Install `requirements-build.txt`, then run `scripts/build_desktop.ps1`. The script selects the checkout's vendored PostgreSQL when available. Use `-PostgresBin` to select another complete binary distribution and `-Python` to select the build interpreter.

The PyInstaller spec builds a one-folder application at `dist\H SPACE`. Launch `H SPACE.exe` from that folder. Keep `_internal` beside the executable. Python, Jinja templates, static assets, pywebview and the private PostgreSQL executables and runtime files are bundled. The target computer must have the Microsoft Edge WebView2 Runtime.

The packaged executable uses `%LOCALAPPDATA%\H SPACE\Data` and creates its own PostgreSQL cluster on first launch. Pass `--profile` to test a separate profile. The source preview continues to use its existing data directory. Application builds contain no database cluster, uploaded media, credentials, or backups from the source checkout.

The packaged smoke test used an isolated profile and launched from a separate working directory with no Python or PostgreSQL tools on its PATH. It covered WebView2 setup, sign-in, vehicle creation, photo and document uploads, original download, persistence after restart and PostgreSQL shutdown. A separate isolated check exercised backup and restore with the bundled PostgreSQL tools. Clean-machine installation remains a separate check.

## Windows installer

Build the PyInstaller application first. Use Inno Setup 6.4.3 or a later appropriately licensed version, and obtain the signed [Microsoft Evergreen Bootstrapper](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section). Run `scripts/build_installer.ps1`, supplying `-Compiler` and `-WebViewBootstrapper` if these tools are outside the standard locations. The script verifies the bootstrapper signature and checks the bundle for private data before compiling `dist\H-SPACE-Setup.exe`.

The installer targets x64 Windows 10 or later and installs for the current user in `%LOCALAPPDATA%\Programs\H SPACE`. It creates shortcuts on the desktop and in the Start menu. If WebView2 is missing, the included Microsoft bootstrapper uses the Internet to install it. H SPACE initializes its bundled PostgreSQL on first launch. The database and uploads live separately at `%LOCALAPPDATA%\H SPACE\Data`, so reinstalling or uninstalling the program preserves them. A new computer starts with an empty profile.
