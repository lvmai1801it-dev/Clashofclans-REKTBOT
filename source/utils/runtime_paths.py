# Reconstructed from Pyarmor-decrypted bytecode (utils.runtime_paths, Python 3.10).
from pathlib import Path
import shutil, sys, os, threading

# bot.config is read-modify-written as a whole file by three modules (crb.store 'crb_ui',
# startup 'emulator_config_state', updates.client 'updates'). One shared lock keeps their
# interleaved read-modify-write from losing the other writer's section.
BOT_CONFIG_LOCK = threading.RLock()


def is_frozen():
    return bool(getattr(sys, 'frozen', False))


def bundle_root():
    if is_frozen() and hasattr(sys, '_MEIPASS'):
        return Path(getattr(sys, '_MEIPASS'))
    return Path(__file__).resolve().parent.parent


def app_root():
    launch_dir = os.environ.get('APP_LAUNCH_DIR')
    if launch_dir:
        return Path(launch_dir).resolve()
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    root = Path(__file__).resolve().parent.parent
    if (root.parent / 'runtime').is_dir() and (root.parent / 'runtime' / 'profiles').is_dir():
        return (root.parent / 'runtime').resolve()
    return root


def resolve_resource_path(relative_path):
    path = Path(relative_path)
    if path.is_absolute():
        return path
    for root in (app_root(), bundle_root()):
        candidate = root / path
        if candidate.exists():
            return candidate
    # Neither root has it: prefer the writable app folder so the caller's .exists() is False
    # instead of pointing inside the source tree (which never holds assets).
    return app_root() / path


def resolve_writable_path(relative_path):
    path = Path(relative_path)
    if path.is_absolute():
        return path
    return app_root() / path


def adb_candidates():
    """adb.exe locations to try, bundled folder first (see resolve_adb_path)."""
    exe = 'adb.exe' if os.name == 'nt' else 'adb'
    parent = app_root().parent
    return [
        resolve_resource_path(f'Tools/adb/{exe}'),
        resolve_resource_path(f'Tools/platform-tools/{exe}'),
        parent / f'runtime/Tools/platform-tools/{exe}',
        parent / f'runtime/Tools/adb/{exe}',
        parent / f'.crb/venv/Lib/site-packages/adbutils/binaries/{exe}',
        resolve_resource_path(f'adb/{exe}'),
        resolve_resource_path(exe),
    ]


def resolve_adb_path():
    candidates = adb_candidates()
    for candidate in candidates[:2]:
        if candidate.exists():
            return str(candidate)
    on_path = shutil.which('adb')
    if on_path:
        return on_path
    for candidate in candidates[2:]:
        if candidate.exists():
            return str(candidate)
    return None


def resolve_external_resource_path(relative_path):
    path = Path(relative_path)
    if path.is_absolute():
        return path
    return app_root() / path


def ensure_runtime_dirs():
    for name in ('logs', 'profiles', 'treasureloot'):
        resolve_writable_path(name).mkdir(parents=True, exist_ok=True)

