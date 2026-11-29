"""Start the H SPACE desktop application on Windows."""

import argparse
import ctypes
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock, Thread

FROZEN = getattr(
    sys,
    "frozen",
    False,
)
if not FROZEN:
    sys.path.insert(
        0,
        str(Path(__file__).resolve().parent / "src"),
    )


@dataclass(frozen=True)
class BackupAction:
    restore: bool
    path: Path


@contextmanager
def profile_lock(profile):
    import msvcrt

    profile.mkdir(
        parents=True,
        exist_ok=True,
    )
    with (profile / "desktop.lock").open("a+b") as lock:
        try:
            msvcrt.locking(
                lock.fileno(),
                msvcrt.LK_NBLCK,
                1,
            )
        except OSError:
            raise RuntimeError("H SPACE is already open for this profile.") from None
        yield
        # Windows releases the lock when the file is closed.


@contextmanager
def local_web_server(
    app,
    profile,
):
    import uvicorn

    port_file = profile / "desktop-port.txt"
    port = int(port_file.read_text(encoding="ascii")) if port_file.exists() else 0
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as listener:
        listener.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_EXCLUSIVEADDRUSE,
            1,
        )
        try:
            listener.bind(("127.0.0.1", port))
        except OSError:
            raise RuntimeError("The H SPACE desktop port is already in use.") from None
        listener.listen()
        bound_port = listener.getsockname()[1]
        if not port:
            port_file.write_text(
                str(bound_port),
                encoding="ascii",
            )

        config = uvicorn.Config(
            app,
            log_config=None,
            log_level="critical",
            access_log=False,
            timeout_graceful_shutdown=10,
        )
        server = uvicorn.Server(config)
        thread = Thread(
            target=server.run,
            kwargs={"sockets": [listener]},
            daemon=True,
        )
        thread.start()
        try:
            started = time.monotonic()
            while not server.started:
                if (
                    not thread.is_alive()
                    or time.monotonic() - started > 15
                ):
                    raise RuntimeError("Could not start the H SPACE local web server.")
                time.sleep(0.05)
            yield f"http://127.0.0.1:{bound_port}"
        finally:
            server.should_exit = True
            thread.join(timeout=15)
            if thread.is_alive():
                raise RuntimeError("H SPACE could not finish its pending requests.")


def open_window(
    url,
    profile,
    app,
    database,
    setup_token,
):
    import webview
    from webview.menu import Menu, MenuAction
    from limousine.infrastructure.migrations import needs_operator_setup
    from limousine.presentation.web.rendering import STATIC_ROOT
    from limousine.presentation.web.security import SESSION_COOKIE

    # Give the preview its own Windows taskbar identity when launched through Python.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HSPACE.DesktopPreview")
    icon = STATIC_ROOT / "web" / "hspace-desktop.ico"

    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["ALLOW_FILE_URLS"] = False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False

    window = webview.create_window(
        "H SPACE",
        url,
        width=1320,
        height=850,
        min_size=(760, 620),
    )
    initial_directory = Path(os.environ.get("USERPROFILE") or profile)
    if not initial_directory.is_dir():
        initial_directory = profile
    pending = None
    action_lock = Lock()

    def choose_backup(restore):
        nonlocal pending
        if not action_lock.acquire(blocking=False):
            return
        try:
            if pending is not None:
                return
            session = next(
                (
                    cookie[SESSION_COOKIE].value
                    for cookie in window.get_cookies()
                    if SESSION_COOKIE in cookie
                ),
                "",
            )
            first_setup = restore and setup_token and needs_operator_setup(database)
            if (
                not first_setup
                and app.state.accounts.session_user(session) is None
            ):
                message_box("Sign in to H SPACE first.\nسجّل الدخول إلى H SPACE أولاً.")
                return
            if restore:
                paths = window.create_file_dialog(
                    webview.FileDialog.OPEN,
                    directory=str(initial_directory),
                    file_types=("H SPACE backup (*.zip)",),
                )
                if paths and not window.create_confirmation_dialog(
                    "Restore H SPACE | استرجاع النسخة",
                    "Use the selected H SPACE backup as the active data? H SPACE will restart.\n"
                    "سيتم استخدام بيانات نسخة H SPACE المختارة وإعادة فتح البرنامج. هل تريد المتابعة؟",
                ):
                    return
            else:
                paths = window.create_file_dialog(
                    webview.FileDialog.FOLDER,
                    directory=str(initial_directory),
                )
            if not paths:
                return
            if (
                not (first_setup and needs_operator_setup(database))
                and app.state.accounts.session_user(session) is None
            ):
                message_box("Sign in to H SPACE first.\nسجّل الدخول إلى H SPACE أولاً.")
                return
            pending = BackupAction(
                restore=restore,
                path=Path(paths[0]).resolve(),
            )
            window.destroy()
        except Exception:
            message_box("Could not select the backup location.\nتعذّر اختيار مكان النسخة.")
        finally:
            action_lock.release()

    menu = [
        Menu(
            "H SPACE",
            [
                MenuAction(
                    "Back",
                    lambda: window.evaluate_js("history.back()"),
                ),
                MenuAction(
                    "Back to H SPACE",
                    lambda: window.load_url(url.split("/desktop/")[0]),
                ),
            ],
        ),
        Menu(
            "Backup | النسخ الاحتياطي",
            [
                MenuAction(
                    "Create backup | إنشاء نسخة",
                    lambda: choose_backup(False),
                ),
                MenuAction(
                    "Restore backup | استرجاع نسخة",
                    lambda: choose_backup(True),
                ),
            ],
        ),
    ]
    webview.start(
        gui="edgechromium",
        private_mode=False,
        storage_path=str(profile / "webview"),
        menu=menu,
        icon=str(icon),
    )
    return pending


def message_box(message):
    ctypes.windll.user32.MessageBoxW(
        None,
        message,
        "H SPACE",
        0x40,
    )


def run_desktop(
    profile,
    postgres,
):
    from limousine.infrastructure.database import Database
    from limousine.infrastructure.desktop_backup import create_backup
    from limousine.infrastructure.migrations import migrate, needs_operator_setup
    from limousine.presentation.web.factory import create_app

    with postgres.running() as settings:
        database = Database(settings)
        setup_token = None
        if needs_operator_setup(database):
            setup_token = secrets.token_urlsafe(32)
        else:
            migrate(database)

        app = create_app(
            settings,
            setup_token=setup_token,
        )
        with local_web_server(
            app,
            profile,
        ) as origin:
            url = origin
            if setup_token:
                url += "/desktop/setup/?token=" + setup_token
            action = open_window(
                url,
                profile,
                app,
                database,
                setup_token,
            )
        if (
            action is None
            or action.restore
        ):
            return action
        try:
            target = create_backup(
                settings,
                action.path,
            )
            message_box(f"Backup saved | حُفظت النسخة\n{target.name}")
        except Exception:
            message_box("Backup could not be saved.\nتعذّر حفظ النسخة الاحتياطية.")
        return action


def main():
    if sys.platform != "win32":
        raise RuntimeError("The H SPACE desktop application requires Windows.")

    from limousine.infrastructure.desktop_backup import active_profile, restore_backup
    from limousine.infrastructure.desktop_postgres import DesktopPostgres

    parser = argparse.ArgumentParser(description=__doc__)
    profile_name = "Data" if FROZEN else "Desktop Preview"
    default_profile = Path(os.environ["LOCALAPPDATA"]) / "H SPACE" / profile_name
    parser.add_argument(
        "--profile",
        type=Path,
        default=default_profile,
    )
    parser.add_argument(
        "--postgres",
        type=Path,
        required=not FROZEN,
        default=(Path(sys._MEIPASS) / "postgresql" / "bin") if FROZEN else None,
        help="PostgreSQL bin directory",
    )
    arguments = parser.parse_args()
    profile = arguments.profile.resolve()
    binaries = arguments.postgres.resolve()
    with profile_lock(profile):
        postgres = DesktopPostgres(
            binaries,
            active_profile(profile),
        )
        action = run_desktop(
            profile,
            postgres,
        )
        if (
            action is not None
            and action.restore
        ):
            try:
                restore_backup(
                    profile,
                    binaries,
                    action.path,
                )
                message_box(
                    "Backup restored. Sign in with the password from the backup.\n"
                    "تم الاسترجاع. سجّل الدخول بكلمة السر التي كانت مستخدمة وقت النسخ."
                )
            except Exception:
                message_box(
                    "Restore failed. Current data was kept.\n"
                    "تعذّر الاسترجاع. تم الاحتفاظ بالبيانات الحالية."
                )
    if action is not None:
        command = [sys.executable]
        environment = os.environ.copy()
        if FROZEN:
            environment["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        else:
            command.append(str(Path(__file__).resolve()))
        command.extend(sys.argv[1:])
        subprocess.Popen(
            command,
            env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        message = "H SPACE could not start. (" + type(error).__name__ + ")"
        if isinstance(
            error,
            RuntimeError,
        ):
            message = str(error)
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                None,
                message,
                "H SPACE",
                0x10,
            )
        else:
            print(
                message,
                file=sys.stderr,
            )
        raise SystemExit(1) from None
