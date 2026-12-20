"""Runtime settings for the local-first FastAPI application."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    db_host: str = "127.0.0.1"
    db_port: str = "5432"
    secret: str = "local-development-only-hspace"
    production: bool = False
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "testserver")
    media_root: Path = ROOT / "media"
    session_seconds: int = 8 * 60 * 60
    backup_directory: Path = ROOT / ".local" / "backups"
    pg_dump_path: Path | None = None
    db_sslmode: str = "prefer"
    r2_account: str = ""
    r2_bucket: str = ""
    r2_access_key: str = ""
    r2_secret_key: str = ""
    backup_limit_bytes: int = 128 * 1024 * 1024

    @property
    def database_configured(self):
        return bool(self.db_name and self.db_user and self.db_password)

    def validate(self):
        values = (self.db_name, self.db_user, self.db_password)
        if (
            any(values)
            and not all(values)
        ):
            raise ValueError("Complete DB_NAME, DB_USER and DB_PASSWORD together.")
        if self.production:
            self._validate_production()
        return self

    def _validate_production(self):
        if (
            not self.database_configured
            or len(self.secret) < 50
            or not self.allowed_hosts
            or any("*" in host for host in self.allowed_hosts)
        ):
            raise ValueError(
                "Production requires PostgreSQL, a strong HSPACE_SECRET_KEY and explicit allowed hosts."
            )

        storage_settings = (
            self.r2_account,
            self.r2_bucket,
            self.r2_access_key,
            self.r2_secret_key,
        )
        if (
            self.db_sslmode != "verify-full"
            or not all(storage_settings)
            or not 1 <= self.backup_limit_bytes <= 1024**3
        ):
            raise ValueError(
                "Production requires verified PostgreSQL TLS, private R2 and a backup size limit."
            )


def load_settings():
    load_dotenv(
        ROOT / ".env",
        override=False,
    )
    production = os.getenv("HSPACE_ENV", "local") == "production"
    hosts = os.getenv(
        "HSPACE_ALLOWED_HOSTS",
        "127.0.0.1,localhost,testserver",
    )
    backup_directory = ROOT / ".local" / "backups"
    if production:
        backup_directory = Path("/tmp/hspace-admin-backups")

    return Settings(
        db_name=os.getenv(
            "DB_NAME",
            "",
        ).strip(),
        db_user=os.getenv(
            "DB_USER",
            "",
        ).strip(),
        db_password=os.getenv(
            "DB_PASSWORD",
            "",
        ),
        db_host=os.getenv(
            "DB_HOST",
            "127.0.0.1",
        ),
        db_port=os.getenv(
            "DB_PORT",
            "5432",
        ),
        secret=os.getenv("HSPACE_SECRET_KEY") or "local-development-only-hspace",
        production=production,
        db_sslmode=os.getenv("DB_SSLMODE", "verify-full" if production else "prefer"),
        pg_dump_path=Path("/usr/bin/pg_dump") if production else None,
        backup_directory=backup_directory,
        r2_account=os.getenv("R2_ACCOUNT_ID", ""),
        r2_bucket=os.getenv("R2_BUCKET", ""),
        r2_access_key=os.getenv("R2_ACCESS_KEY_ID", ""),
        r2_secret_key=os.getenv("R2_SECRET_ACCESS_KEY", ""),
        backup_limit_bytes=int(os.getenv("HSPACE_BACKUP_LIMIT_MIB", "128")) * 1024**2,
        allowed_hosts=tuple(host.strip() for host in hosts.split(",") if host.strip()),
    ).validate()
