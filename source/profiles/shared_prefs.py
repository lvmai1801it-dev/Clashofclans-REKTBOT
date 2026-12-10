# source/profiles/shared_prefs.py - Fast account switching via Android shared_prefs
# Supports both 'adbd root' (direct uid=0) and 'su -c' (elevated shell via /sdcard fallback).
from __future__ import annotations

import os
import re
import time
import shutil
import subprocess
from pathlib import Path
from utils.runtime_paths import resolve_writable_path

PACKAGE = 'com.supercell.clashofclans'
REMOTE_TMP_DIR = '/sdcard/crb_shared_prefs'
CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0

# MyBot / Simplicity updates these encrypted entries in storage_new.xml before pushing
# to maintain correct resolution zoom, English/Vietnamese language, and bypass ratings.
STORAGE_TAGS = [
    ("d0h6phQUOxO/uSfvat949w==", "FWCNTu39RUlYoSt0Y6mCwg=="),  # language
    ("MjhxqoFNUV+begGvsz3gkg==", "vJsDdCCIGCzyfC7c1FsIrA=="),  # zoom level
    ("7lJCTt3TmNyzikZuHh9wZQ==", "pmvEzdQuRQuKZob4KB0IeA=="),  # rated
    ("AQ+/D2n+JXPIPpMLdPZcqHpYSGJ5PpF3sOnowks5I5s=", "pmvEzdQuRQuKZob4KB0IeA=="),  # google disconnected
]


class SharedPrefsError(RuntimeError):
    pass


def _safe_name(name: str) -> str:
    name = (name or '').strip()
    name = re.sub(r'[^A-Za-z0-9._ -]+', '_', name)
    name = re.sub(r'\s+', '_', name).strip('._-')
    return name[:48] or 'account'


class SharedPrefsManager:
    def __init__(self, package: str = PACKAGE):
        self.package = package
        self._root_mode = None
        self.update_storage = True

    @property
    def profiles_base_dir(self) -> Path:
        p = resolve_writable_path('profiles')
        p.mkdir(parents=True, exist_ok=True)
        return p

    def profile_dir(self, name: str) -> Path:
        return self.profiles_base_dir / _safe_name(name)

    def local_prefs(self, name: str) -> Path:
        return self.profile_dir(name) / 'shared_prefs'

    def has_profile(self, name: str) -> bool:
        prefs = self.local_prefs(name)
        return prefs.is_dir() and len(list(prefs.glob('*.xml'))) >= 3

    def list_saved_profiles(self) -> list[str]:
        res = []
        if not self.profiles_base_dir.is_dir():
            return res
        for sub in sorted(self.profiles_base_dir.iterdir()):
            if sub.is_dir() and (sub / 'shared_prefs').is_dir():
                xml_count = len(list((sub / 'shared_prefs').glob('*.xml')))
                if xml_count >= 3:
                    res.append(sub.name)
        return res

    # ------------------------------------------------------------------ ADB execution
    def _run_adb(self, args: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
        from emulator import adb
        adb_bin = adb._require_adb_path()
        target = adb.get_active_target()
        cmd = [adb_bin, '-s', target] + args
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW
        )

    def _shell(self, cmd: str, timeout: int = 60) -> subprocess.CompletedProcess:
        return self._run_adb(['shell', cmd], timeout=timeout)

    def root_mode(self, refresh: bool = False) -> str | None:
        """Detect privilege:
        - 'direct': adbd runs as root (uid=0)
        - 'su': root available via 'su -c'
        - None: unrooted / permission denied
        """
        if self._root_mode is not None and not refresh:
            return self._root_mode
        try:
            # 1. Test direct shell uid (fast 3s timeout)
            p = self._run_adb(['shell', 'id'], timeout=3)
            if p.returncode == 0 and 'uid=0' in (p.stdout or ''):
                self._root_mode = 'direct'
                return self._root_mode

            # 2. Test su -c id
            p = self._run_adb(['shell', 'su', '-c', 'id'], timeout=3)
            if p.returncode == 0 and 'uid=0' in (p.stdout or ''):
                self._root_mode = 'su'
                return self._root_mode

            # 3. Test su 0 id (some emulators)
            p = self._run_adb(['shell', 'su', '0', 'id'], timeout=3)
            if p.returncode == 0 and 'uid=0' in (p.stdout or ''):
                self._root_mode = 'su_0'
                return self._root_mode
        except Exception as exc:
            print(f'[SHARED_PREFS] root check error: {exc}')

        self._root_mode = None
        return None

    def root_label(self) -> str:
        mode = self.root_mode()
        if mode == 'direct':
            return 'adbd root (uid=0)'
        if mode in ('su', 'su_0'):
            return 'su (root shell)'
        return 'Chưa có quyền su'

    def _root_shell(self, cmd: str, timeout: int = 90) -> subprocess.CompletedProcess:
        mode = self.root_mode()
        if mode == 'direct':
            return self._run_adb(['shell', cmd], timeout=timeout)
        if mode == 'su':
            return self._run_adb(['shell', 'su', '-c', cmd], timeout=timeout)
        if mode == 'su_0':
            return self._run_adb(['shell', 'su', '0', cmd], timeout=timeout)
        raise SharedPrefsError("Giả lập chưa cấp quyền su.")

    def _require_ok(self, proc: subprocess.CompletedProcess, task_name: str):
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or '').strip()
            raise SharedPrefsError(f"{task_name} thất bại: {err[:250]}")

    @property
    def data_dir(self) -> str:
        return f"/data/data/{self.package}"

    @property
    def remote_prefs_dir(self) -> str:
        return f"{self.data_dir}/shared_prefs"

    def android_id(self) -> str:
        p = self._run_adb(['shell', 'settings', 'get', 'secure', 'android_id'], timeout=5)
        return (p.stdout or '').strip()

    # ------------------------------------------------------------------ Actions
    def pull_profile(self, name: str, close_game: bool = True):
        """Save the game's current shared_prefs into profile folder `name`."""
        if not self.root_mode():
            raise SharedPrefsError("Cần quyền root hoặc su trên giả lập để pull shared_prefs.")

        pdir = self.profile_dir(name)
        pdir.mkdir(parents=True, exist_ok=True)
        tmp = pdir / '_pull_tmp'
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)

        print(f"[SHARED_PREFS] Pulling current account into profile '{name}'...")
        if close_game:
            self._stop_game()
            time.sleep(0.5)

        try:
            self._pull_remote_to_local(self.remote_prefs_dir, tmp)

            files = list(tmp.glob('*.xml')) if tmp.is_dir() else []
            if len(files) < 3:
                raise SharedPrefsError(f"Chỉ lấy được {len(files)} file XML (cần ít nhất 3 file).")

            prefs = pdir / 'shared_prefs'
            if prefs.exists():
                shutil.rmtree(prefs, ignore_errors=True)
            tmp.rename(prefs)
            print(f"[SHARED_PREFS] Pulled {len(files)} XML files into {prefs}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            if close_game:
                self._launch_game()

    def push_profile(self, name: str, current_profile: str = '', close_game: bool = True):
        """Restore profile `name` into the game.
        If `current_profile` is given, pull current account first to avoid data loss.
        """
        if not self.root_mode():
            raise SharedPrefsError("Cần quyền root hoặc su trên giả lập để push shared_prefs.")
        if not self.has_profile(name):
            raise SharedPrefsError(f"Profile '{name}' chưa có shared_prefs hợp lệ.")

        print(f"[SHARED_PREFS] Pushing profile '{name}' into game...")
        if close_game:
            self._stop_game()
            time.sleep(0.6)

        try:
            if current_profile and _safe_name(current_profile) != _safe_name(name):
                try:
                    self._pull_without_launch(current_profile)
                except Exception as e:
                    print(f"[SHARED_PREFS] Cảnh báo: Không pull được account hiện tại ({e})")

            prefs = self.local_prefs(name)
            if self.update_storage:
                self._patch_storage_new(prefs)
            self._push_local_to_remote(prefs, self.remote_prefs_dir)
            print(f"[SHARED_PREFS] Restored profile '{name}' successfully.")
        finally:
            if close_game:
                self._launch_game()

    def switch_profile(self, current_profile: str, target_profile: str):
        """Auto pull current account, push target account, and restart game."""
        self.push_profile(target_profile, current_profile=current_profile, close_game=True)

    # ------------------------------------------------------------------ Internals
    def _pull_without_launch(self, name: str):
        pdir = self.profile_dir(name)
        pdir.mkdir(parents=True, exist_ok=True)
        tmp = pdir / '_pull_tmp'
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
        self._pull_remote_to_local(self.remote_prefs_dir, tmp)
        files = list(tmp.glob('*.xml')) if tmp.is_dir() else []
        if len(files) < 3:
            shutil.rmtree(tmp, ignore_errors=True)
            raise SharedPrefsError("Pull account hiện tại không đủ file XML.")
        prefs = pdir / 'shared_prefs'
        if prefs.exists():
            shutil.rmtree(prefs, ignore_errors=True)
        tmp.rename(prefs)
        print(f"[SHARED_PREFS] Auto-saved {len(files)} files into '{name}'")

    def _pull_remote_to_local(self, remote_prefs: str, local_dir: Path):
        # 1. Direct pull if direct root
        if self.root_mode() == 'direct':
            p = self._run_adb(['pull', remote_prefs, str(local_dir)], timeout=90)
            if p.returncode == 0 and local_dir.is_dir() and any(local_dir.iterdir()):
                return

        # 2. Fallback via /sdcard staging directory
        shutil.rmtree(local_dir, ignore_errors=True)
        local_dir.mkdir(parents=True, exist_ok=True)
        self._root_shell(f"rm -rf {REMOTE_TMP_DIR} && cp -r {remote_prefs} {REMOTE_TMP_DIR}")
        p = self._run_adb(['pull', REMOTE_TMP_DIR, str(local_dir)], timeout=90)
        self._root_shell(f"rm -rf {REMOTE_TMP_DIR}")
        self._require_ok(p, "Pull shared_prefs qua /sdcard")

        # If pulled as a subfolder cocbot_shared_prefs inside local_dir
        sub = local_dir / 'crb_shared_prefs'
        if sub.is_dir():
            for item in sub.iterdir():
                dest = local_dir / item.name
                if dest.exists():
                    if dest.is_dir():
                        shutil.rmtree(dest)
                    else:
                        dest.unlink()
                item.rename(dest)
            shutil.rmtree(sub, ignore_errors=True)

    def _push_local_to_remote(self, local_prefs: Path, remote_prefs: str):
        # Push to /sdcard staging area first
        self._shell(f"rm -rf {REMOTE_TMP_DIR} && mkdir -p {REMOTE_TMP_DIR}")
        p = self._run_adb(['push', str(local_prefs), REMOTE_TMP_DIR], timeout=90)
        self._require_ok(p, "Push shared_prefs lên /sdcard")

        # Detect owner of /data/data/com.supercell.clashofclans
        p_stat = self._root_shell(f"stat -c %u:%g {self.data_dir}")
        owner = (p_stat.stdout or '').strip() or '1000:1000'

        # Atomic copy, ownership fix & chmod
        cmd = (
            f"rm -rf {remote_prefs} && "
            f"cp -r {REMOTE_TMP_DIR}/shared_prefs {remote_prefs} && "
            f"chown -R {owner} {remote_prefs} && "
            f"chmod 770 {remote_prefs} && "
            f"find {remote_prefs} -type f -exec chmod 660 {{}} \\; ; "
            f"restorecon -R {remote_prefs} 2>/dev/null || true"
        )
        p = self._root_shell(cmd, timeout=90)
        self._shell(f"rm -rf {REMOTE_TMP_DIR}")
        if 'cp: ' in (p.stderr or ''):
            raise SharedPrefsError(f"Restore shared_prefs thất bại: {p.stderr.strip()[:200]}")

    def _patch_storage_new(self, local_prefs: Path):
        """Update storage_new.xml with standard MyBot tags to reset zoom/language/rating prompts."""
        path = local_prefs / 'storage_new.xml'
        if not path.is_file():
            return
        try:
            text = path.read_text(encoding='utf-8-sig', errors='ignore')
        except Exception:
            return

        updated = text
        for old, new in STORAGE_TAGS:
            pattern = re.compile(r'<string name="' + re.escape(old) + r'">.*?</string>', re.DOTALL)
            replacement = f'<string name="{old}">{new}</string>'
            if pattern.search(updated):
                updated = pattern.sub(replacement, updated, count=1)
            elif '</map>' in updated:
                updated = updated.replace('</map>', f"    {replacement}\n</map>", 1)

        if updated != text:
            path.write_text(updated, encoding='utf-8')

    def _stop_game(self):
        self._shell(f"am force-stop {self.package}")

    def _launch_game(self):
        self._shell(f"monkey -p {self.package} -c android.intent.category.LAUNCHER 1")
