"""Restore a trusted H SPACE snapshot into a fresh hosted office."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from limousine.config.runtime import Settings
from limousine.domain.attachments import MAX_ATTACHMENT_BYTES
from limousine.infrastructure.database import Database
from limousine.infrastructure.backup import (
    ASSETS,
    DUMP,
    MANIFEST,
    extract_verified_file,
    run_database_tool,
)
from limousine.infrastructure.migrations import SCHEMA_VERSION, migrate


def _validate_snapshot(
    archive,
    store,
    dump,
):
    """Verify every original before writing anything to the target bucket."""
    filenames = archive.namelist()
    if len(filenames) != len(set(filenames)):
        raise ValueError("Duplicate archive filenames.")
    manifest = json.loads(archive.read(MANIFEST))
    if (
        manifest["format"] != 1
        or not 15 <= manifest["schema"] <= SCHEMA_VERSION
    ):
        raise ValueError("Unsupported H SPACE backup.")
    extract_verified_file(
        archive,
        DUMP,
        dump,
        manifest["database"],
    )
    entries = manifest["files"]
    for key, metadata in entries.items():
        store._check_key(key)
        entry = archive.getinfo(metadata["entry"])
        if (
            entry.file_size != metadata["size"]
            or entry.file_size > MAX_ATTACHMENT_BYTES
        ):
            raise ValueError("Attachment size mismatch.")
        with archive.open(entry) as original:
            if hashlib.file_digest(original, "sha256").hexdigest() != metadata["sha256"]:
                raise ValueError("Attachment integrity check failed.")
    return entries


def import_office(
    settings: Settings,
    store,
    source: Path,
):
    """Keep the target unpublished until verification completes."""
    database = Database(settings)
    with database.connect() as connection:
        tables = connection.execute("""
            SELECT tablename FROM pg_tables WHERE schemaname = 'public' LIMIT 1
        """)
        if tables.fetchone() or not store.is_empty():
            raise ValueError("Restore requires an empty database and a dedicated empty bucket.")

    with TemporaryDirectory() as temporary, ZipFile(source) as archive:
        dump = Path(temporary) / "database.dump"
        entries = _validate_snapshot(
            archive,
            store,
            dump,
        )
        for key, metadata in entries.items():
            store.write_bytes(key, archive.read(metadata["entry"]))

        run_database_tool(
            settings.pg_dump_path.with_name("pg_restore" + settings.pg_dump_path.suffix),
            settings,
            "--no-owner",
            "--no-acl",
            "--single-transaction",
            dump,
        )

    with database.connect() as connection:
        expected = {row["storage_key"]: row["size"] for row in connection.execute(ASSETS)}
        found = {key: metadata["size"] for key, metadata in entries.items()}
        operator = connection.execute("SELECT count(*) AS total FROM hspace_operator").fetchone()
        if (
            found != expected
            or operator["total"] != 1
        ):
            raise ValueError("Backup database records and files do not match.")
        connection.execute("DELETE FROM hspace_session")
    migrate(database)
