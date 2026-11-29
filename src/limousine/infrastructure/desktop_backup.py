"""Portable desktop snapshots with readable files and a PostgreSQL archive."""

import csv
import hashlib
import io
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from limousine.infrastructure.attachments import LocalAttachmentStore
from limousine.infrastructure.database import Database
from limousine.infrastructure.desktop_postgres import DesktopPostgres
from limousine.infrastructure.migrations import SCHEMA_VERSION, migrate

MANIFEST = "_restore/manifest.json"
DUMP = "_restore/database.dump"
ACTIVE_PROFILE = "active-data-profile.txt"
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
    "Driver periods": "SELECT * FROM hspace_driver_assignment ORDER BY vehicle_id, id",
    "Driver history": "SELECT * FROM hspace_driver_change ORDER BY id",
    "Activity": "SELECT * FROM hspace_activity ORDER BY id",
    "Attachment categories": "SELECT * FROM hspace_attachment_category ORDER BY id",
    "Attachments": ASSETS,
}


def active_profile(profile):
    pointer = profile / ACTIVE_PROFILE
    if not pointer.exists():
        return profile
    name = pointer.read_text(encoding="ascii").strip()
    if not re.fullmatch(
        r"restored-[0-9a-f]{32}",
        name,
    ):
        raise RuntimeError("The H SPACE data profile reference is invalid.")
    selected = profile / name
    if (
        selected.resolve().parent != profile
        or not (selected / "postgres-data" / "PG_VERSION").is_file()
    ):
        raise RuntimeError("The restored H SPACE data profile is missing.")
    return selected


def _database_tool(
    executable,
    settings,
    *arguments,
):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    environment["PGPASSWORD"] = settings.db_password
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


def create_backup(
    settings,
    destination,
):
    """Run after the desktop HTTP server has drained and stopped."""
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S_%f%z")
    target = destination / f"H SPACE {stamp}.zip"
    partial = destination / f".hspace-{uuid4().hex}.partial"
    store = LocalAttachmentStore(settings.media_root)
    try:
        with TemporaryDirectory(dir=settings.media_root.parent) as temporary:
            dump = Path(temporary) / "database.dump"
            with Database(settings).connect() as connection:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                snapshot = connection.execute("SELECT pg_export_snapshot() AS id").fetchone()["id"]
                _database_tool(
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
                with ZipFile(
                    partial,
                    "x",
                    compression=ZIP_DEFLATED,
                ) as archive:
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
                        metadata = _archive_file(
                            archive,
                            store.path(key),
                            entry,
                        )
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
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def _extract(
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


def restore_backup(
    profile,
    binaries,
    source,
):
    """Validate and restore into a fresh private cluster before switching profiles."""
    with TemporaryDirectory(
        prefix="restore-work-",
        dir=profile,
    ) as temporary:
        workspace = Path(temporary)
        staged = workspace / "data"
        staged.mkdir()
        dump = workspace / "database.dump"
        with ZipFile(source) as archive:
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("The backup contains duplicate files.")
            manifest = json.loads(archive.read(MANIFEST))
            if (
                manifest["format"] != 1
                or not 15 <= manifest["schema"] <= SCHEMA_VERSION
            ):
                raise ValueError("This H SPACE backup version is unsupported.")
            _extract(
                archive,
                DUMP,
                dump,
                manifest["database"],
            )
            store = LocalAttachmentStore(staged / "media")
            for key, metadata in manifest["files"].items():
                _extract(
                    archive,
                    metadata["entry"],
                    store.path(key),
                    metadata,
                )
        postgres = DesktopPostgres(
            binaries,
            staged,
        )
        with postgres.running() as settings:
            _database_tool(
                binaries / "pg_restore.exe",
                settings,
                "--no-owner",
                "--no-acl",
                "--single-transaction",
                dump,
            )
            database = Database(settings)
            migrate(database)
            with database.connect() as connection:
                version = connection.execute(
                    "SELECT max(version) AS version FROM hspace_schema_migration"
                ).fetchone()["version"]
                expected = {row["storage_key"]: row["size"] for row in connection.execute(ASSETS)}
                found = {key: item["size"] for key, item in manifest["files"].items()}
                operator = connection.execute("SELECT count(*) AS total FROM hspace_operator").fetchone()
                if (
                    version != SCHEMA_VERSION
                    or expected != found
                    or operator["total"] != 1
                ):
                    raise ValueError("The backup database and files do not match.")
                connection.execute("DELETE FROM hspace_session")
        selected = profile / f"restored-{uuid4().hex}"
        staged.rename(selected)
        pointer = workspace / ACTIVE_PROFILE
        pointer.write_text(
            selected.name,
            encoding="ascii",
        )
        pointer.replace(profile / ACTIVE_PROFILE)
