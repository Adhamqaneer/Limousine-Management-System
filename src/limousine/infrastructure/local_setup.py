"""Provision only this project's local PostgreSQL database; never print secrets.

Use the installed PostgreSQL administrator password via getpass, an existing
ignored .env setup field, or --password-stdin (for a hidden terminal session).
Creates a dedicated restricted database role; existing roles/data are preserved.
"""

import secrets
import sys
from getpass import getpass

import psycopg
from dotenv import dotenv_values, set_key, unset_key
from psycopg import sql

from limousine.config.runtime import ROOT


def _administrator_password(
    values,
    password_stdin,
):
    if password_stdin:
        # Suppress terminal echo before signalling readiness for the secret.
        if sys.platform == "win32":
            import ctypes

            kernel = ctypes.windll.kernel32
            handle = kernel.GetStdHandle(-10)
            previous = ctypes.c_ulong()
            if not kernel.GetConsoleMode(
                handle,
                ctypes.byref(previous),
            ):
                print("A private terminal is required.")
                return None
            kernel.SetConsoleMode(
                handle,
                previous.value & ~4,
            )
        else:
            import termios

            previous = termios.tcgetattr(sys.stdin)
            mode = termios.tcgetattr(sys.stdin)
            mode[3] &= ~termios.ECHO
            termios.tcsetattr(
                sys.stdin,
                termios.TCSANOW,
                mode,
            )
        print(
            "Ready for PostgreSQL password (input is hidden).",
            flush=True,
        )
        try:
            admin_password = sys.stdin.readline().rstrip("\r\n")
        finally:
            if sys.platform == "win32":
                kernel.SetConsoleMode(
                    handle,
                    previous.value,
                )
            else:
                termios.tcsetattr(
                    sys.stdin,
                    termios.TCSANOW,
                    previous,
                )
    else:
        admin_password = values.get("LOCAL_POSTGRES_ADMIN_PASSWORD") or getpass(
            "PostgreSQL postgres password: "
        )
    return admin_password


def _prepare_database(
    connection,
    database,
    role,
    values,
    application_password,
):
    role_exists = connection.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s",
        (role,),
    ).fetchone()
    if (
        role_exists
        and not (values.get("DB_USER") == role and values.get("DB_PASSWORD"))
    ):
        print(
            "The project role already exists. Restore its .env credentials; no password was changed."
        )
        return False
    if not role_exists:
        connection.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
            ).format(
                sql.Identifier(role),
                sql.Literal(application_password),
            )
        )
    db_owner = connection.execute(
        "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = %s",
        (database,),
    ).fetchone()
    if (
        db_owner
        and db_owner[0] != role
    ):
        print("Database name belongs to another owner. No existing data was changed.")
        return False
    if not db_owner:
        connection.execute(
            sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(database),
                sql.Identifier(role),
            )
        )
    return True


def _setup_error_reason(error):
    # Database exceptions may include server or SQL details. Do not emit them.
    reason = ""
    if isinstance(
        error,
        psycopg.OperationalError,
    ):
        detail = str(error).lower()
        if "password authentication failed" in detail:
            reason = " PostgreSQL rejected the administrator password."
        elif "refused" in detail:
            reason = " PostgreSQL refused the connection."
        elif "timeout" in detail:
            reason = " The connection timed out."
    return reason


def setup_local(*, password_stdin=False):
    env_path = ROOT / ".env"
    values = dotenv_values(env_path)
    if values.get(
        "DB_HOST",
        "127.0.0.1",
    ) not in ("127.0.0.1", "localhost", "::1"):
        print("Local setup requires a loopback PostgreSQL host.")
        return 1
    # Keep setup scoped to unique project-owned names, never an unrelated DB.
    database, role = "limousine_local", "limousine_local_app"
    existing = values.get("DB_NAME")
    if (
        existing
        and existing != database
    ):
        print("Existing database settings were preserved. Configure this database manually.")
        return 1
    admin_password = _administrator_password(
        values,
        password_stdin,
    )
    if admin_password is None:
        return 1
    application_password = values.get("DB_PASSWORD") or secrets.token_urlsafe(32)
    stage = "administrator connection"
    try:
        with psycopg.connect(
            dbname="postgres",
            user="postgres",
            password=admin_password,
            host="127.0.0.1",
            port=values.get("DB_PORT") or "5432",
            connect_timeout=5,
            autocommit=True,
        ) as connection:
            stage = "project role and database"
            if not _prepare_database(
                connection,
                database,
                role,
                values,
                application_password,
            ):
                return 1
        stage = "local settings"
        for key, value in {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": values.get("DB_PORT") or "5432",
            "DB_NAME": database,
            "DB_USER": role,
            "DB_PASSWORD": application_password,
        }.items():
            set_key(
                env_path,
                key,
                value,
            )
        if not values.get("HSPACE_SECRET_KEY"):
            set_key(
                env_path,
                "HSPACE_SECRET_KEY",
                secrets.token_urlsafe(64),
            )
        if "LOCAL_POSTGRES_ADMIN_PASSWORD" in values:
            unset_key(
                env_path,
                "LOCAL_POSTGRES_ADMIN_PASSWORD",
            )
        from limousine.config.runtime import load_settings
        from limousine.infrastructure.database import Database
        from limousine.infrastructure.migrations import migrate, needs_operator_setup
        from limousine.infrastructure.passwords import prompt_password

        stage = "database migration"
        database_adapter = Database(load_settings())
        password = prompt_password() if needs_operator_setup(database_adapter) else None
        migrate(
            database_adapter,
            operator_password=password,
        )
        print("Local database and the H space account are ready.")
        return 0
    except Exception as error:
        reason = _setup_error_reason(error)
        print(f"Local setup did not finish at {stage} ({type(error).__name__}).{reason}")
        return 1
