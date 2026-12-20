"""Compose services and register HTTP features; start here to follow the web app."""

import mimetypes

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

from limousine.application.accounts import AccountService
from limousine.application.attachment_download import AttachmentDownloadService
from limousine.application.categories import CategoryService
from limousine.application.drivers import DriverService
from limousine.application.office import OfficeService
from limousine.application.recycling import RecyclingService
from limousine.application.vehicles import VehicleService
from limousine.config.runtime import load_settings
from limousine.infrastructure.accounts import PostgresAccountRepository
from limousine.infrastructure.attachment_download import (
    PostgresAttachmentDownloadRepository,
)
from limousine.infrastructure.attachments import LocalAttachmentStore
from limousine.infrastructure.categories import PostgresCategoryRepository
from limousine.infrastructure.database import Database
from limousine.infrastructure.drivers import PostgresDriverRepository
from limousine.infrastructure.file_cleanup import FileCleanup
from limousine.infrastructure.media_layout import MediaOrganizer
from limousine.infrastructure.office import PostgresOfficeRepository
from limousine.infrastructure.vehicle_repository import PostgresVehicleRepository

from .http_errors import configure_http
from .rendering import STATIC_ROOT
from .routes import (
    accounts,
    backup,
    attachment_download,
    categories,
    drivers,
    health,
    office,
    recycling,
    vehicles,
)


def create_app(settings=None):
    # Windows MIME registries may omit WebP; serve local artwork consistently.
    mimetypes.add_type(
        "image/webp",
        ".webp",
    )
    settings = (settings or load_settings()).validate()
    app = FastAPI(
        title="H SPACE",
        version="2.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    database = Database(settings)
    app.state.database = database
    if settings.production:
        from limousine.infrastructure.r2 import R2AttachmentStore

        app.state.store = R2AttachmentStore(settings)
    else:
        app.state.store = LocalAttachmentStore(settings.media_root)
    app.state.cleanup = FileCleanup(
        database,
        app.state.store,
        coordinate_backup=settings.production,
    )
    app.state.media_layout = (
        MediaOrganizer(
            database,
            app.state.store,
        )
        if settings.database_configured and not settings.production
        else None
    )
    app.state.accounts = PostgresAccountRepository(database)
    app.state.account_service = AccountService(app.state.accounts)
    app.state.categories = CategoryService(PostgresCategoryRepository(database))
    app.state.attachment_download = AttachmentDownloadService(
        PostgresAttachmentDownloadRepository(database),
    )
    app.state.vehicles = VehicleService(
        PostgresVehicleRepository(
            database,
            media_layout=app.state.media_layout,
        )
    )
    app.state.recycling = RecyclingService(PostgresVehicleRepository(database))
    app.state.office = OfficeService(PostgresOfficeRepository(database))
    app.state.drivers = DriverService(
        PostgresDriverRepository(
            database,
            media_layout=app.state.media_layout,
        )
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(settings.allowed_hosts),
    )
    app.mount(
        "/static",
        StaticFiles(directory=STATIC_ROOT),
        name="static",
    )

    configure_http(
        app,
        settings,
    )
    health.register_routes(app)
    accounts.register_routes(app)
    vehicles.register_routes(app)
    drivers.register_routes(app)
    recycling.register_routes(app)
    office.register_routes(app)
    categories.register_routes(app)
    attachment_download.register_routes(app)
    if settings.production:
        backup.register_routes(app)
    return app
