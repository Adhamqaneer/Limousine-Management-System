"""Portable office snapshots with readable files and a PostgreSQL archive."""

import csv
import hashlib
import io
import json
import os
import re
import subprocess
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from limousine.infrastructure.attachments import LocalAttachmentStore
from limousine.infrastructure.database import Database
from limousine.infrastructure.file_cleanup import BACKUP_LOCK_ID
from limousine.infrastructure.migrations import SCHEMA_VERSION

MANIFEST = "_restore/manifest.json"
DUMP = "_restore/database.dump"
ASSETS = """
    SELECT a.storage_key, a.original_name, a.size, a.id,
           CASE WHEN a.driver_assignment_id IS NULL THEN 'Vehicles' ELSE 'Drivers' END AS scope,
           v.plate_number, a.driver_assignment_id, d.driver_name, a.kind,
           (a.is_deleted OR v.is_deleted) AS deleted
    FROM limo_attachment a JOIN limo_vehicle v ON v.id = a.vehicle_id
    LEFT JOIN hspace_driver_assignment d ON d.id = a.driver_assignment_id
    UNION ALL
    SELECT c.storage_key, c.original_name, c.size, c.id, 'Vehicles', v.plate_number,
           NULL, NULL, 'cover', (c.is_deleted OR v.is_deleted)
    FROM limo_vehicle_cover c JOIN limo_vehicle v ON v.id = c.vehicle_id
    UNION ALL
    SELECT storage_key, original_name, size, id, 'Office', NULL, NULL, NULL, kind, is_deleted
    FROM hspace_office_attachment
    ORDER BY scope, plate_number, driver_assignment_id, kind, id
"""
REPORTS = {
    "Vehicles": "SELECT * FROM limo_vehicle ORDER BY plate_number, id",
    "Vehicle fields": "SELECT id, label FROM hspace_vehicle_field ORDER BY id",
    "Driver periods": "SELECT * FROM hspace_driver_assignment ORDER BY vehicle_id, id",
    "Driver history": "SELECT * FROM hspace_driver_change ORDER BY id",
    "Activity": "SELECT * FROM hspace_activity ORDER BY id",
    "Attachment categories": "SELECT * FROM hspace_attachment_category ORDER BY id",
    "Attachments": ASSETS,
}


def run_database_tool(
    executable,
    settings,
    *arguments,
):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    environment["PGPASSWORD"] = settings.db_password
    environment["PGSSLMODE"] = settings.db_sslmode
    if settings.production:
        environment["PGSSLROOTCERT"] = "system"
    result = subprocess.run(
        [
            str(executable),
            "--host",
            settings.db_host,
            "--port",
            settings.db_port,
            "--username",
            settings.db_user,
            "--dbname",
            settings.db_name,
            "--no-password",
            *map(
                str,
                arguments,
            ),
        ],
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=900,
        creationflags=getattr(
            subprocess,
            "CREATE_NO_WINDOW",
            0,
        ),
    )
    if result.returncode:
        raise RuntimeError("The PostgreSQL backup or restore command failed.")


def _label(value):
    name = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        value or "",
    ).strip(" .")[:72].rstrip(" .")
    if (
        not name
        or PureWindowsPath(name).is_reserved()
    ):
        return "_" + name
    return name


def _asset_entry(row):
    parts = ["Files", "Deleted" if row["deleted"] else "Active", row["scope"]]
    if row["plate_number"] is not None:
        parts.append("Vehicle " + _label(row["plate_number"]))
    if row["driver_assignment_id"] is not None:
        driver = _label(row["driver_name"])[:40].rstrip(" .")
        parts.append(f'{driver} -- Period {row["driver_assignment_id"]}')
    parts.append({"image": "Photos", "file": "Documents", "cover": "Card photos"}[row["kind"]])
    original = PurePosixPath(row["original_name"])
    extension = PurePosixPath(row["storage_key"]).suffix
    parts.append(f'{_label(original.stem)} -- {row["id"]}{extension}')
    return "/".join(parts)


def _copy(
    source,
    target,
):
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(1024 * 1024):
        target.write(chunk)
        digest.update(chunk)
        size += len(chunk)
    return {"size": size, "sha256": digest.hexdigest()}


def _archive_file(
    zip_file,
    path,
    entry,
):
    with (
        path.open("rb") as source,
        zip_file.open(
            entry,
            "w",
            force_zip64=True,
        ) as target,
    ):
        return _copy(
            source,
            target,
        )


def _write_report(
    zip_file,
    title,
    cursor,
):
    with zip_file.open(
        f"Records/{title}.csv",
        "w",
        force_zip64=True,
    ) as member:
        with io.TextIOWrapper(
            member,
            encoding="utf-8-sig",
            newline="",
        ) as output:
            writer = csv.writer(output)
            columns = [column.name for column in cursor.description if column.name != "storage_key"]
            writer.writerow(columns)
            for row in cursor:
                # Neutralize formulas in office-provided text when opened in Excel.
                cells = []
                for column in columns:
                    value = row[column]
                    if (
                        isinstance(
                            value,
                            str,
                        )
                        and value.lstrip().startswith(("=", "+", "-", "@"))
                    ):
                        value = "'" + value
                    cells.append(value)
                writer.writerow(cells)


@contextmanager
def backup_connection(settings):
    with Database(settings).connect() as connection:
        if settings.production:
            # Lock before taking the repeatable-read snapshot.
            connection.autocommit = True
            acquired = connection.execute(
                "SELECT pg_try_advisory_lock(%s) AS acquired",
                (BACKUP_LOCK_ID,),
            ).fetchone()
            if not acquired["acquired"]:
                raise OSError("An office backup is already running.")
            connection.autocommit = False
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        yield connection


def _dump_snapshot(
    connection,
    settings,
    dump,
):
    if settings.production:
        sizes = connection.execute(f"""
            SELECT COALESCE(sum(size), 0) AS media,
                   pg_database_size(current_database()) AS database
            FROM ({ASSETS}) AS assets
        """).fetchone()
        if sizes["media"] + sizes["database"] > settings.backup_limit_bytes:
            raise OSError("The office exceeds the configured backup size limit.")
    version = connection.execute(
        "SELECT max(version) AS version FROM hspace_schema_migration"
    ).fetchone()
    if version["version"] != SCHEMA_VERSION:
        raise OSError("The office database schema is out of date.")
    snapshot = connection.execute("SELECT pg_export_snapshot() AS id").fetchone()["id"]
    run_database_tool(
        settings.pg_dump_path,
        settings,
        "--format=custom",
        "--no-owner",
        "--no-acl",
        "--exclude-table-data=public.hspace_session",
        "--snapshot",
        snapshot,
        "--file",
        dump,
    )


def _write_snapshot(
    archive,
    connection,
    dump,
    open_asset,
):
    manifest = {
        "format": 1,
        "schema": SCHEMA_VERSION,
        "database": _archive_file(
            archive,
            dump,
            DUMP,
        ),
        "files": {},
    }
    for title, query in REPORTS.items():
        _write_report(
            archive,
            title,
            connection.execute(query),
        )
    for row in connection.execute(ASSETS):
        key = row["storage_key"]
        entry = _asset_entry(row)
        with (
            open_asset(key) as source,
            archive.open(entry, "w", force_zip64=True) as target_file,
        ):
            metadata = _copy(source, target_file)
        if (
            metadata["size"] != row["size"]
            or key in manifest["files"]
        ):
            raise RuntimeError("An attachment did not match its database record.")
        manifest["files"][key] = {"entry": entry, **metadata}
    archive.writestr(
        MANIFEST,
        json.dumps(
            manifest,
            ensure_ascii=False,
        ),
    )


def create_backup(
    settings,
    destination,
    *,
    store=None,
):
    """Write a portable snapshot using the selected attachment store."""
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S_%f%z")
    target = destination / f"H SPACE {stamp}.zip"
    partial = destination / f".hspace-{uuid4().hex}.partial"
    if store is None:
        store = LocalAttachmentStore(settings.media_root)
    try:
        working_directory = destination if settings.production else settings.media_root.parent
        with TemporaryDirectory(dir=working_directory) as temporary:
            dump = Path(temporary) / "database.dump"
            with backup_connection(settings) as connection:
                _dump_snapshot(
                    connection,
                    settings,
                    dump,
                )
                with ZipFile(
                    partial,
                    "x",
                    compression=ZIP_DEFLATED,
                ) as archive:
                    _write_snapshot(
                        archive,
                        connection,
                        dump,
                        store.stream if settings.production else store.open,
                    )
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def extract_verified_file(
    archive,
    entry,
    path,
    metadata,
):
    if archive.getinfo(entry).file_size != metadata["size"]:
        raise ValueError("The backup contains a file of the wrong size.")
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    with archive.open(entry) as source, path.open("xb") as target:
        actual = _copy(
            source,
            target,
        )
        if (
            actual["size"] != metadata["size"]
            or actual["sha256"] != metadata["sha256"]
        ):
            raise ValueError("The backup failed its integrity check.")
