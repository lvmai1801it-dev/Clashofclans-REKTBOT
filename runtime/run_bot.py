"""Launch Clash Rekt Bot from source, with diagnostics.

This folder is the app root: templates/, assets/, Tools/, profiles/, logs/
and bot.config live here.

Diagnostics (written to logs/diagnostics-<stamp>.log, never into the source):
  * full tracebacks for exceptions escaping the bot thread, other threads and the
    main thread (the bot's own session log only keeps a one-line message);
  * Qt warnings/criticals;
  * native crashes via faulthandler (logs/faults-<stamp>.log);
  * bot start/stop transitions.

Options:
  --autostart            press Start once the window is up
  --auto-restart N       after an unexpected stop, press Start again (at most N
                         times per 30 minutes, 30 s after the stop); 0 disables
"""
import argparse
import datetime
import faulthandler
import json
import os
import sys
import threading
import time
import traceback
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
SOURCE = RUNTIME.parent / "source"

# A farm instance (source/smart/farm.py) keeps its settings and logs in its own folder.
DATA = Path(os.environ.get("CRB_INSTANCE_DIR") or RUNTIME)
os.environ["APP_LAUNCH_DIR"] = str(DATA)
os.environ.setdefault("UIAUTOMATOR2_DATA", str(RUNTIME / "Tools" / "uiautomator2_data"))
sys.path.insert(0, str(SOURCE))
os.chdir(DATA)

LOGS = DATA / "logs"
STAMP = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
DIAG_PATH = LOGS / f"diagnostics-{STAMP}.log"
_diag_lock = threading.Lock()
_diag = None  # opened in main(); multiprocessing children re-import this file and must not log


def _finish_update_first():
    """Before the app imports anything of its own: finish an update that was cut off (power cut,
    killed updater) or undo one that did not start (source/updates/engine.py)."""
    if os.environ.get("CRB_INSTANCE_DIR"):
        return                                     # extra bots of a farm: the main app handles updates
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("crb_update_engine", SOURCE / "updates" / "engine.py")
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        verdict = engine.startup_hook(RUNTIME.parent)
    except Exception:                              # never let this keep the app from opening
        return
    if verdict == "exit":                          # an updater is busy: it opens the app itself
        sys.exit(0)
    if verdict == "restart":                       # the app's files changed under this process
        os.environ[engine.LAUNCH_ENV] = engine.read_version(RUNTIME.parent)
        argv = [sys.executable, str(Path(__file__).resolve())] + sys.argv[1:]
        if os.name == "nt":
            import subprocess
            subprocess.Popen(argv, cwd=str(RUNTIME.parent), close_fds=True, creationflags=0x00000208)
            sys.exit(0)
        os.execv(sys.executable, argv)


def _report_started():
    """The window is up: an update that is waiting for this start knows it worked."""
    try:
        from updates import client
        client.report_started()
    except Exception as exc:
        diag("UPDATE", f"could not report the start: {exc}")


def _open_diagnostics():
    global _diag
    LOGS.mkdir(exist_ok=True)
    _diag = open(DIAG_PATH, "a", encoding="utf-8", buffering=1)
    faults = open(LOGS / f"faults-{STAMP}.log", "a", encoding="utf-8")
    faulthandler.enable(faults, all_threads=True)


def diag(kind, text):
    if _diag is None:
        return
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} [{kind}] {text}"
    with _diag_lock:
        _diag.write(line.rstrip("\n") + "\n")


def _excepthook(exc_type, exc, tb):
    diag("UNCAUGHT", "".join(traceback.format_exception(exc_type, exc, tb)))
    sys.__excepthook__(exc_type, exc, tb)


def _thread_excepthook(args):
    name = args.thread.name if args.thread else "?"
    diag("THREAD", f"thread={name}\n" + "".join(
        traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))


sys.excepthook = _excepthook
threading.excepthook = _thread_excepthook


def _install_worker_hooks():
    """Wrap BotWorker.run so an escaping exception keeps its traceback."""
    from ui.bot_worker import BotWorker

    original_run = BotWorker.run

    def run(self):
        # Started/returned transitions already reach diagnostics via the STATUS hook in _run_crb
        # and the session log; only an escaping exception needs the full traceback here.
        try:
            original_run(self)
        except BaseException:
            diag("BOT-CRASH", traceback.format_exc())
            print("[DIAG] Bot thread crashed; full traceback in " + DIAG_PATH.name)
            raise

    BotWorker.run = run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--autostart", action="store_true")
    parser.add_argument("--auto-restart", type=int, default=0)
    # Accept saved launcher arguments from before the classic GUI was retired.
    parser.add_argument("--classic", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--headless", action="store_true",
                        help="no window: control the bot from the web dashboard (Smart page)")
    parser.add_argument("--web-port", type=int, default=0, help="web dashboard port for --headless")
    os.environ["CRB_LAUNCH_ARGS"] = json.dumps(sys.argv[1:])   # an update reopens the app the same way
    opts = parser.parse_args()
    if opts.headless:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["CRB_HEADLESS"] = "1"
    if opts.web_port:
        os.environ["CRB_WEB_PORT"] = str(opts.web_port)
    sys.argv = sys.argv[:1]  # keep Qt from seeing our flags
    _open_diagnostics()

    from PySide6.QtCore import QTimer, qInstallMessageHandler, QtMsgType

    def qt_handler(mode, context, message):
        if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            diag("QT", f"{mode.name}: {message}")

    qInstallMessageHandler(qt_handler)
    _install_worker_hooks()

    diag("LAUNCH", f"python={sys.version.split()[0]} autostart={opts.autostart} "
                   f"auto_restart={opts.auto_restart} pid={os.getpid()}")

    _run_crb(opts)


def _run_crb(opts):
    """Clash Rekt Bot window (crb package) with the same diagnostics / autostart / auto-restart."""
    from PySide6.QtCore import QTimer
    import crb.app

    state = {"restarts": [], "current": None}

    def hook(win):
        state["current"] = win

        def still_current():
            # A single-shot queued before a language rebuild (or a Stop/Close) must not fire
            # into the old window: the new window owns a fresh worker and its own timers.
            return (state["current"] is win and not getattr(win, "user_stop", False)
                    and not getattr(win, "_stopping", False)
                    and not win.worker.isRunning())

        win.worker.status.connect(lambda s: diag("STATUS", s))
        QTimer.singleShot(1500, _report_started)

        def on_finished():
            diag("BOT", "worker thread finished")
            if not opts.auto_restart or getattr(win, "user_stop", False):
                return
            now = time.time()
            state["restarts"] = [t for t in state["restarts"] if now - t < 1800]
            if len(state["restarts"]) >= opts.auto_restart:
                diag("BOT", "auto-restart limit reached; leaving bot stopped")
                print("[DIAG] Auto-restart limit reached; bot left stopped")
                return
            state["restarts"].append(now)
            diag("BOT", f"unexpected stop; auto-restart {len(state['restarts'])}/{opts.auto_restart} in 30 s")
            print("[DIAG] Unexpected stop; restarting in 30 s")

            def restart():
                if still_current():
                    win.start_bot()
                else:
                    diag("BOT", "auto-restart skipped (window replaced or stop/close requested)")

            QTimer.singleShot(30000, win, restart)

        win.worker.finished.connect(on_finished)
        if opts.autostart:
            diag("BOT", "autostart in 3 s")

            def autostart():
                if still_current():
                    win.start_bot()
                else:
                    diag("BOT", "autostart skipped (window replaced or stop/close requested)")

            QTimer.singleShot(3000, win, autostart)

    crb.app.run(hook)


if __name__ == "__main__":
    _finish_update_first()
    main()
