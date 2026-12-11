#!/usr/bin/env python3
"""Read-only MEmu validation: real ADB frames and production Vision/debug output."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=21523)
    parser.add_argument('--samples', type=int, default=6)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.samples < 1:
        parser.error('require a valid MEmu port and at least one capture')

    os.environ.setdefault('APP_LAUNCH_DIR', str(ROOT / 'runtime'))
    import cv2
    import numpy as np
    from core import debug_log, fixed_points as fp
    from emulator import adb
    from vision.vision import Vision

    out = Path(tempfile.mkdtemp(prefix='crb-live-'))
    target = f'127.0.0.1:{args.port}'
    result = {'serial': target}

    def finish(verdict, reason):
        result.update(verdict=verdict, reason=reason)
        report = out / 'runtime_adb_metrics.json'
        report.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(f'[ADB read-only] {verdict}: {reason}\n{json.dumps(result, indent=2)}\nReport: {report}')
        return {'PASS': 0, 'FAIL': 1, 'NOT_RUN': 3}[verdict]

    exe = adb._resolve_adb_path()
    if not exe:
        return finish('NOT_RUN', 'ADB executable not found')

    def run(*command):
        return subprocess.run([exe, *command], capture_output=True, check=True, timeout=12).stdout

    try:
        devices = [line.split()[:2] for line in run('devices').decode().splitlines()]
        if [target, 'device'] not in devices:
            return finish('NOT_RUN', 'Configured MEmu serial is not online')
        for key in ('size', 'density'):
            data = run('-s', target, 'shell', 'wm', key).decode().splitlines()
            result[key] = data[-1].rsplit(':', 1)[-1].strip() if data else None
        if (result['size'], result['density']) != ('860x732', '160'):
            return finish('FAIL', 'Expected native 860x732 / 160 DPI; display not changed')

        samples = []
        result['capture_decode_ms'] = samples
        for _ in range(args.samples):
            started = time.perf_counter()
            data = run('-s', target, 'exec-out', 'screencap', '-p')
            frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
            if frame is None or frame.shape != (732, 860, 3):
                return finish('FAIL', 'Missing, invalid or non-native frame')
            samples.append(round((time.perf_counter() - started) * 1000, 2))
        result['median_capture_decode_ms'] = median(samples)
        result['frame_shape'] = list(frame.shape)

        vision = Vision(display_size=(860, 732))
        home = not vision.is_on_builder_base(frame) and vision.is_home_village(frame)
        result['main_village'] = bool(home)
        debug_log.configure({'DEBUG_ENABLED': True, 'DEBUG_LOG': True, 'DEBUG_IMAGES': True,
                             'DEBUG_FEATURES': 'validation', 'DEBUG_MAX_IMAGES': 2})
        debug_log.begin_session(out / 'adb.log')
        try:
            debug_log.debuglog('validation', 'live_adb', 'capture', actual=len(samples))
            images = debug_log.debuglog_img(
                'validation', 'live_adb', frame, 'native_frame',
                marks=(('roi', fp.HOME_GOLD_REGION, 'Home gold OCR ROI'),))
            log = debug_log.session_directory() / 'debug.log'
            result['debug_log'] = log.is_file() and '"event": "capture"' in log.read_text(encoding='utf-8')
            raw, overlay = (cv2.imread(str(path)) for path in images) if len(images) == 2 else (None, None)
            result['debug_raw_overlay'] = (np.array_equal(raw, frame) and overlay is not None
                                           and overlay.shape == frame.shape and not np.array_equal(overlay, frame))
            result['debug_dir'] = str(log.parent)
        finally:
            debug_log.end_session()
        if not result['debug_log'] or not result['debug_raw_overlay']:
            return finish('FAIL', 'Debug Log, RAW or Overlay could not be verified')
        if not home:
            return finish('NOT_RUN', 'Main-village OCR requires the main-village HUD; no taps sent')
        gold, elixir, _dark = vision.read_loot(frame)
        result['home_ocr'] = gold is not None and elixir is not None
        if not result['home_ocr']:
            return finish('FAIL', 'Main village found but Gold/Elixir OCR did not return both values')
        return finish('PASS', 'Real connection, native frames, Vision/OCR and debug artifacts verified')
    except (OSError, subprocess.SubprocessError, cv2.error, ValueError) as exc:
        return finish('FAIL', f'{type(exc).__name__}: {exc}')


if __name__ == '__main__':
    raise SystemExit(main())
