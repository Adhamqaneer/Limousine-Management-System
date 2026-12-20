"""Signed-in manual backup downloads for the hosted office."""

from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory

import psycopg
from fastapi import Depends, Request
from starlette.concurrency import run_in_threadpool

from limousine.infrastructure.backup import create_backup

from ..file_handlers import TemporaryFileResponse
from ..rendering import render_page
from ..security import current_user, require_csrf


def register_routes(app):
    @app.get("/backup/")
    def backup_page(
        request: Request,
        user=Depends(current_user),
    ):
        return render_page(request, "backup.html", user=user)

    @app.post("/backup/")
    async def download_backup(
        request: Request,
        user=Depends(current_user),
    ):
        async with request.form(max_files=0, max_fields=1) as form:
            require_csrf(request, form.get("csrfmiddlewaretoken"))

        def prepare():
            directory = TemporaryDirectory()
            try:
                archive = create_backup(
                    app.state.settings,
                    Path(directory.name),
                    store=app.state.store,
                )
                response = TemporaryFileResponse(
                    archive,
                    filename=archive.name,
                    media_type="application/zip",
                )
                response.directory = directory
                return response
            except (OSError, RuntimeError, psycopg.Error, SubprocessError):
                directory.cleanup()
                return render_page(
                    request,
                    "backup.html",
                    {"backup_failed": True},
                    status_code=503,
                    user=user,
                )
            except BaseException:
                directory.cleanup()
                raise

        return await run_in_threadpool(prepare)
