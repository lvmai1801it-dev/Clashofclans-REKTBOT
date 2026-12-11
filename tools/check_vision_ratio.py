"""Inspect storage-bar ratios on caller-supplied real 860x732 screenshots."""
import argparse
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
os.environ.setdefault('APP_LAUNCH_DIR', str(ROOT / 'runtime'))

import cv2
from vision.vision import Vision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames', nargs='+', type=Path)
    args = parser.parse_args()
    vision = Vision(display_size=(860, 732))
    failed = False
    for path in args.frames:
        frame = cv2.imread(str(path))
        if frame is None or frame.shape[:2] != (732, 860):
            print(f'{path.name}: expected a readable 860x732 frame', file=sys.stderr)
            failed = True
            continue
        ratios = vision.get_loot_bar_fill_ratios(frame)
        print(f'{path.name}: ' + ', '.join(f'{name}={ratio:.1%}' for name, ratio in ratios.items()))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
