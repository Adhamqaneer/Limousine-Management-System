# Maintenance

## Routine checks

Use the Python interpreter configured for the project. This checkout can use .runtime/python/python.exe. The PowerShell launcher selects it automatically for check/test.

| Command | What it checks |
| --- | --- |
| python manage.py check | Imports FastAPI and compiles all page templates |
| python manage.py test | Isolated Python domain/service/HTTP/storage checks with the private local test suite |
| node scripts/test_frontend.cjs | Browser script syntax and isolated UI checks |
| python scripts/check_readme.py | Implementation changes include a README update |
| python scripts/check_database.py | Read-only local schema/role/index/constraint/file audit |
| git diff --check | Whitespace problems in the patch |

Keep Python at four-space indentation and web files at two spaces (see .editorconfig). Use one parameter per line for Python and JavaScript definitions with multiple parameters, including `self`, and one argument per line in calls with multiple arguments. Use trailing commas where the language permits them. Put each clause of a compound condition on its own line. Keep validation and transaction decisions explicit. Black, Ruff and Prettier are local authoring tools. Keep comments that explain boundaries or security decisions.

## Local data maintenance

Stop the browser server before running `python manage.py migrate` in the intended environment. The current schema is 16. When an upgrade requires a backup, the command writes it before applying changes. Setup of the office account prompts for a password when needed.

Use `python manage.py setpassword` to replace the office password and revoke existing sessions. Use `python manage.py cleanupfiles` to retry queued file removals. The file cleanup checks surviving references before deleting anything, including files that can be recovered from Deleted items.

## Optional real-database verification

The helper scripts, full test suites, fixture verifiers and design-detector settings are kept in the private development checkout. GitHub Actions runs the FastAPI, template and JavaScript syntax checks.

These scripts are for the intended local database while the app is idle. They may back up/upgrade an older schema, create rollback-only fixtures and use temporary media. Rollback can still advance sequences. Read their scope before running:

- scripts/verify_recycling.py: recoverable deletion, actor history and office recovery.
- scripts/verify_drivers.py: assignment/correction, period boundaries and snapshots.
- scripts/verify_attachment_names.py: rename conflicts, original downloads/ZIPs and audit rollback.
- scripts/verify_driver_documents.py: ending periods, document scope and current-driver synchronization.
- scripts/verify_categories.py: labels/aliases/merges, stale uploads, retained originals and category ZIP downloads; requires migrations already applied.
- scripts/verify_office_files.py: independent office documents and recovery/audit.

Historical migrations are kept because fresh installation/upgrades need them. Never remove retained rows/files to clean up test fixtures.

To reorganize local media, stop the app and run `python scripts/organize_media.py`. It backs up the database and files before updating paths.

## Manual release checks

Check both themes and languages on mobile and desktop browsers. Exercise keyboard focus, dialogs, ZIP downloads, both print modes and physical printing. Test recovery against a fresh database and private bucket using [the cloud guide](cloud.md).
