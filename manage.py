#!/usr/bin/env python
"""Local FastAPI development and PostgreSQL management commands."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(
    0,
    str(ROOT / "src"),
)
sys.path.insert(
    0,
    str(ROOT),
)


def run_server(
    parser,
    address,
):
    import uvicorn

    host, port = address.rsplit(
        ":",
        1,
    )
    if host not in ("127.0.0.1", "localhost", "::1"):
        parser.error("Development server must stay on loopback.")
    uvicorn.run(
        "limousine.presentation.web.app:app",
        host=host,
        port=int(port),
        access_log=False,
    )


def run_tests(parser):
    import unittest

    test_directory = ROOT / "tests"
    if not test_directory.is_dir():
        parser.error("This command requires the private local tests directory.")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.discover(
            str(test_directory),
            top_level_dir=str(ROOT),
        )
    )
    return 0 if result.wasSuccessful() else 1


def migrate_local(parser):
    from limousine.config.runtime import load_settings
    from limousine.infrastructure.database import Database
    from limousine.infrastructure.migrations import migrate, needs_operator_setup
    from limousine.infrastructure.passwords import prompt_password

    settings = load_settings()
    if settings.production:
        parser.error("Use python -m limousine.cloud for hosted administration.")
    database = Database(settings)
    password = prompt_password() if needs_operator_setup(database) else None
    backup = migrate(
        database,
        operator_password=password,
    )
    print("PostgreSQL migration completed. Existing vehicles/files preserved.")
    if backup:
        print("Pre-migration database backup saved under .local/backups/.")


def cleanup_files(parser):
    from limousine.config.runtime import load_settings
    from limousine.infrastructure.attachments import LocalAttachmentStore
    from limousine.infrastructure.database import Database
    from limousine.infrastructure.file_cleanup import FileCleanup

    settings = load_settings()
    if settings.production:
        parser.error("Use python -m limousine.cloud cleanup for hosted attachments.")
    completed, pending = FileCleanup(
        Database(settings),
        LocalAttachmentStore(settings.media_root),
    ).retry_pending()
    print(
        f"Cleanup batch: {completed} completed; {pending} deferred. Up to 100 entries per run."
    )


def set_password():
    from limousine.config.runtime import load_settings
    from limousine.infrastructure.accounts import PostgresAccountRepository
    from limousine.infrastructure.database import Database
    from limousine.infrastructure.passwords import prompt_password

    PostgresAccountRepository(Database(load_settings())).set_password(prompt_password())
    print("Office password updated. Existing sessions revoked.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )
    server = commands.add_parser("runserver")
    server.add_argument(
        "address",
        nargs="?",
        default="127.0.0.1:8000",
    )
    commands.add_parser("check")
    commands.add_parser("test")
    setup = commands.add_parser("setup")
    setup.add_argument(
        "--password-stdin",
        action="store_true",
    )
    commands.add_parser("migrate")
    commands.add_parser("cleanupfiles")
    commands.add_parser("setpassword")
    args = parser.parse_args()
    if args.command == "runserver":
        run_server(
            parser,
            args.address,
        )
    elif args.command == "setup":
        from limousine.infrastructure.local_setup import setup_local

        return setup_local(password_stdin=args.password_stdin)
    elif args.command == "test":
        return run_tests(parser)
    elif args.command == "check":
        from limousine.presentation.web.app import app
        from limousine.presentation.web.rendering import templates

        for name in templates.env.list_templates(extensions=["html"]):
            templates.get_template(name)
        print(f"FastAPI loaded; {len(app.routes)} routes and all templates checked.")
    elif args.command == "migrate":
        migrate_local(parser)
    elif args.command == "cleanupfiles":
        cleanup_files(parser)
    elif args.command == "setpassword":
        set_password()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(
            f"Command failed ({type(exc).__name__}). Check local settings; confidential details were suppressed.",
            file=sys.stderr,
        )
        raise SystemExit(1)
