"""Hosted service and explicit administration commands."""

import argparse
import os
import subprocess
from pathlib import Path

import psycopg

from limousine.config.runtime import load_settings
from limousine.infrastructure.cloud_import import import_office
from limousine.infrastructure.database import Database
from limousine.infrastructure.backup import create_backup
from limousine.infrastructure.file_cleanup import FileCleanup
from limousine.infrastructure.migrations import migrate, needs_operator_setup
from limousine.infrastructure.passwords import prompt_password
from limousine.infrastructure.r2 import R2AttachmentStore


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("serve", "migrate", "cleanup"):
        commands.add_parser(name)
    snapshot = commands.add_parser("backup")
    snapshot.add_argument("destination", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("archive", type=Path)
    args = parser.parse_args()
    settings = load_settings()
    if not settings.production:
        parser.error("Set HSPACE_ENV=production for the cloud entry point.")

    if args.command == "serve":
        import uvicorn

        from limousine.presentation.web.factory import create_app

        uvicorn.run(
            create_app(settings),
            host="0.0.0.0",
            port=int(os.environ.get("PORT", "8080")),
            access_log=False,
            # Cloud Run terminates TLS before forwarding to this container.
            proxy_headers=True,
            forwarded_allow_ips="*",
        )
        return

    try:
        database = Database(settings)
        if args.command == "migrate":
            password = prompt_password() if needs_operator_setup(database) else None
            backup = migrate(database, operator_password=password)
            if backup:
                print(f"Pre-migration database snapshot saved to {backup}.")
        elif args.command == "cleanup":
            cleanup = FileCleanup(
                database,
                R2AttachmentStore(settings),
                coordinate_backup=True,
            )
            completed, pending = cleanup.retry_pending()
            print(f"Removed {completed} unreferenced objects. Deferred {pending}.")
        elif args.command == "backup":
            archive = create_backup(
                settings,
                args.destination,
                store=R2AttachmentStore(settings),
            )
            print(f"Backup saved to {archive}.")
        else:
            import_office(settings, R2AttachmentStore(settings), args.archive)
            print("Office snapshot restored.")
    except (OSError, ValueError, RuntimeError, psycopg.Error, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Cloud administration failed ({type(exc).__name__}). No connection details shown.\n")


if __name__ == "__main__":
    main()
