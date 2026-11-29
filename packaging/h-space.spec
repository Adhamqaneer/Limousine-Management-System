# -*- mode: python ; coding: utf-8 -*-
"""Build the Windows desktop application with its private PostgreSQL runtime."""

import argparse
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

parser = argparse.ArgumentParser()
parser.add_argument(
    "--postgres-bin",
    type=Path,
    required=True,
)
options = parser.parse_args()
postgres_bin = options.postgres_bin.resolve()
postgres = postgres_bin.parent
root = Path(SPECPATH).parent
web = root / "src" / "limousine" / "presentation" / "web"
icon = web / "static" / "web" / "hspace-desktop.ico"

postgres_executables = ("initdb.exe", "pg_ctl.exe", "postgres.exe", "pg_dump.exe", "pg_restore.exe")
postgres_files = [postgres_bin / name for name in postgres_executables]
postgres_libraries = list(postgres_bin.glob("*.dll"))
postgres_share = postgres / "share"
postgres_lib = postgres / "lib"
postgres_extensions = [
    path for path in postgres_lib.glob("*.dll")
    if not any(language in path.stem for language in ("plperl", "plpython", "pltcl"))
]
postgres_license = postgres / "server_license.txt"
if (
    not all(path.is_file() for path in postgres_files)
    or not postgres_libraries
    or not (postgres_share / "postgres.bki").is_file()
    or not (postgres_lib / "plpgsql.dll").is_file()
    or not (postgres_lib / "dict_snowball.dll").is_file()
    or not postgres_license.is_file()
):
    raise SystemExit("Provide the bin folder from a complete PostgreSQL Windows binary distribution.")

# Only package code, public UI assets, and PostgreSQL distribution files.
data = [
    (str(web / "templates"), "limousine/presentation/web/templates"),
    (str(web / "static"), "limousine/presentation/web/static"),
]

analysis = Analysis(
    [str(root / "desktop.py")],
    pathex=[str(root / "src")],
    datas=data,
    hiddenimports=[
        "anyio._backends._asyncio",
        "psycopg_binary.pq",
        "psycopg_binary._psycopg",
        *collect_submodules("uvicorn"),
    ],
    excludes=["numpy", "wx"],
)
archive = PYZ(analysis.pure)
executable = EXE(
    archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="H SPACE",
    icon=str(icon),
    console=False,
    upx=False,
)
bundle = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    Tree(
        str(postgres_share),
        prefix="postgresql/share",
    ),
    [
        ("postgresql/server_license.txt", str(postgres_license), "DATA"),
        *[
            ("postgresql/lib/" + file.name, str(file), "DATA")
            for file in postgres_extensions
        ],
        *[
            ("postgresql/bin/" + file.name, str(file), "DATA")
            for file in postgres_files + postgres_libraries
        ],
    ],
    name="H SPACE",
    upx=False,
)
