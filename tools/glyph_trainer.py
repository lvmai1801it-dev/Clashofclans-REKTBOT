"""Cắt glyph OCR từ ảnh chụp game, xuất model .txt cho AutoItOcr (MyBot).

Định dạng mỗi dòng model: hexlabel|width|height|x,y,luma;...
  - hexlabel: nhãn UTF-8 dạng hex ("42" = "B")
  - chỉ lưu pixel CHỮ, dùng ĐÚNG công thức luma của AutoItOcr: (R+2G+B)>>2

Vì sao phải cắt nhiều dòng: cùng một chữ ("o", "a"...) mỗi lần hiển thị có
khử răng cưa hơi khác -> tập điểm khác -> engine so sánh TUYỆT ĐỐI nên trượt.
Lưu MỌI biến thể gặp được (hàng trăm dòng) thì đọc đúng hết. Đo thực tế:
1 biến thể/chữ = 6/9 dòng đúng; mọi biến thể = 9/9.

Dùng:
  python tools/glyph_trainer.py cut  shot.png 526 128 690 146 "Barbarian King" out
  python tools/glyph_trainer.py cut  shot.png 564 248 720 264 "Elixir Collector x 3" out
  python tools/glyph_trainer.py build out runtime/OcrSamples/coc-buildermenu-hv.txt
  python tools/glyph_trainer.py verify shot.png 526 128 690 146 "Barbarian King" out/coc-buildermenu-hv.txt

Chữ dính nhau (ligature) ghi bằng ngoặc: "D r [ago] n" -> 'D','r','ago','n'.
Không cần khai báo nếu mảnh rộng <= 12px; tool tự gộp nhãn cho mảnh rộng.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'source'))

WIDE_PX = 12       # mảnh rộng hơn 12px là chữ dính, cần gộp nhãn
CHAR_PX = 9        # bề rộng trung bình một ký tự, dùng để gộp nhãn tự động


def _luma(bgr):
    """ĐÚNG công thức AutoItOcr dùng khi đọc: (R + 2G + B) >> 2.

    Không dùng cv2.COLOR_BGR2GRAY (0.114B+0.587G+0.299R): trên nền xanh lá của
    dòng hero hai công thức lệch tới ~50 đơn vị, glyph cắt ra sẽ không khớp lúc đọc.
    """
    b = bgr[:, :, 0].astype(np.int32)
    g = bgr[:, :, 1].astype(np.int32)
    r = bgr[:, :, 2].astype(np.int32)
    return (r + 2 * g + b) >> 2


def _text_mask(luma, bgr, luma_thr):
    """Chữ trắng: sáng VÀ ít bão hoà. Lọc bão hoà để loại nền xanh lá của dòng hero."""
    sat = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, :, 1]
    return (luma >= luma_thr) & (sat < 60)


def _segments(mask):
    """Cột có pixel chữ -> [(x1, x2)]. Bỏ đốm <=2 px (mép icon, khử răng cưa)."""
    cols = mask.any(axis=0)
    pixel_count = mask.sum(axis=0)
    runs, start = [], None
    for x, on in enumerate(cols):
        if on and start is None:
            start = x
        elif not on and start is not None:
            runs.append([start, x - 1])
            start = None
    if start is not None:
        runs.append([start, len(cols) - 1])

    merged = []
    for run in runs:
        if merged and run[0] - merged[-1][1] <= 1:
            merged[-1][1] = run[1]
        else:
            merged.append(run)
    return [r for r in merged if int(pixel_count[r[0]:r[1] + 1].sum()) > 2]


def _points(mask, luma, x1, x2):
    """Bbox dọc của mảnh -> (w, h, [(dx, dy, luma)])."""
    seg = mask[:, x1:x2 + 1]
    rows = np.nonzero(seg.any(axis=1))[0]
    top, bottom = int(rows.min()), int(rows.max())
    pts = [(x - x1, y - top, int(luma[y, x]))
           for y in range(top, bottom + 1)
           for x in range(x1, x2 + 1) if mask[y, x]]
    return x2 - x1 + 1, bottom - top + 1, pts


def _align_labels(text, runs):
    """Gán nhãn cho từng mảnh. Mảnh rộng (> WIDE_PX) gộp nhiều ký tự."""
    chars = [c for c in text if c != ' ']
    out, ci, si = [], 0, 0
    while si < len(runs) and ci < len(chars):
        width = runs[si][1] - runs[si][0] + 1
        if width <= WIDE_PX:
            out.append(chars[ci])
            ci += 1
        else:
            take, acc = '', 0
            while ci < len(chars) and acc < width - 4:
                take += chars[ci]
                acc += CHAR_PX
                ci += 1
            out.append(take)
        si += 1
    return out


def cmd_cut(argv):
    image, x1, y1, x2, y2, text, outdir = argv
    luma_thr = int(argv[7]) if len(argv) > 7 else 230
    x1, y1, x2, y2 = map(int, (x1, y1, x2, y2))
    outdir = Path(outdir)

    img = cv2.imread(image)
    if img is None:
        sys.exit(f'không đọc được {image}')
    crop = img[y1:y2, x1:x2]
    luma = _luma(crop)
    mask = _text_mask(luma, crop, luma_thr)
    runs = _segments(mask)
    labels = _align_labels(text, runs)

    if len(runs) != len(labels):
        outdir.mkdir(parents=True, exist_ok=True)
        dbg = outdir / f'mismatch_{len(list(outdir.glob("mismatch_*")))}.png'
        cv2.imwrite(str(dbg), cv2.resize(crop, None, fx=3, fy=3,
                                         interpolation=cv2.INTER_NEAREST))
        print(f'lệch: {len(runs)} mảnh / {len(labels)} nhãn -> {dbg}')
        print(f'  mảnh: {[b - a + 1 for a, b in runs]}')
        print(f'  xem ảnh rồi truyền text có ngoặc, ví dụ "D r [ago] n"')
        return False

    path = outdir / 'glyphs.json'
    manifest = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
    for (a, b), label in zip(runs, labels):
        w, h, pts = _points(mask, luma, a, b)
        manifest.append([label, w, h, pts])

    outdir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
    distinct = len({m[0] for m in manifest})
    print(f'  +{len(labels)} mảnh, tổng {len(manifest)} biến thể / {distinct} ký tự')
    return True


def cmd_build(argv):
    outdir, model_path = Path(argv[0]), Path(argv[1])
    manifest = json.loads((outdir / 'glyphs.json').read_text(encoding='utf-8'))

    lines = []
    for label, w, h, pts in manifest:
        body = ';'.join(f'{x},{y},{l}' for x, y, l in pts)
        lines.append(f'{label.encode("utf-8").hex()}|{w}|{h}|{body}')
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')

    from vision.autoit_ocr import AutoItOcr
    profile = AutoItOcr(model_path.parent).profile(model_path.stem)
    count = len(profile) if profile else 0
    print(f'ghi {len(manifest)} biến thể -> {model_path} (nạp lại: {count})')
    return count == len(manifest)


def cmd_verify(argv):
    image, x1, y1, x2, y2, expected, model = argv
    luma_thr = int(argv[7]) if len(argv) > 7 else None
    x1, y1, x2, y2 = map(int, (x1, y1, x2, y2))
    model_path = Path(model)

    crop = cv2.imread(image)[y1:y2, x1:x2]
    if luma_thr is not None:
        luma = _luma(crop)
        crop = np.where(_text_mask(luma, crop, luma_thr)[:, :, None], crop, 0).astype(np.uint8)

    from vision.autoit_ocr import AutoItOcr
    got = AutoItOcr(model_path.parent).read(crop, model_path.stem)
    ok = got.replace(' ', '').lower() == expected.replace(' ', '').lower()
    print(f'mong đợi: {expected!r}\nđọc được: {got!r}  -> {"OK" if ok else "SAI"}')
    return ok


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    handlers = {'cut': cmd_cut, 'build': cmd_build, 'verify': cmd_verify}
    cmd = sys.argv[1]
    if cmd not in handlers:
        sys.exit(__doc__)
    sys.exit(0 if handlers[cmd](sys.argv[2:]) else 1)


if __name__ == '__main__':
    main()
