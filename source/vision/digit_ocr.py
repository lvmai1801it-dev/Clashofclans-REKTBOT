"""Read HUD digits with OpenCV template matching."""

import re
from pathlib import Path

import cv2
import numpy as np


def load_image_gray(path):
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        raise ValueError(f"Không đọc được ảnh: {path}")
    image = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError(f"Không decode được ảnh: {path}")
    return image


class DigitOCR:
    def __init__(self, directory):
        self.templates = []
        dir_path = Path(directory)
        if not dir_path.exists():
            raise ValueError(f"Thư mục không tồn tại: {directory}")

        for path in sorted(dir_path.glob("*.png")):
            name = re.fullmatch(r"([0-9])(?:[_-].+)?", path.stem)
            if name:
                template = load_image_gray(path)
                if template.std() == 0:
                    continue
                self.templates.append((name[1], template))

        # Relaxed check: allow partial digit sets (e.g. testing with just 0, 1, 2...)
        if not self.templates:
            raise ValueError(f"Không có mẫu số hợp lệ nào trong: {directory}")

    def read(self, image, roi=None, threshold=0.85):
        """Accept a uint8 grayscale or BGR image. Return digits as text or None."""
        if not 0 < threshold <= 1:
            raise ValueError("Ngưỡng phải lớn hơn 0 và tối đa bằng 1.")
        if roi is not None:
            x, y, width, height = roi
            if (
                x < 0
                or y < 0
                or width <= 0
                or height <= 0
                or x + width > image.shape[1]
                or y + height > image.shape[0]
            ):
                raise ValueError("ROI nằm ngoài ảnh hoặc có kích thước không hợp lệ.")
            image = image[y : y + height, x : x + width]
        if image.ndim == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        candidates = []
        kernel = np.ones((3, 3), np.uint8)
        for digit, template in self.templates:
            height, width = template.shape
            if height > image.shape[0] or width > image.shape[1]:
                continue
            scores = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
            peaks = (scores >= threshold) & (scores == cv2.dilate(scores, kernel))
            for y, x in zip(*np.where(peaks)):
                candidates.append((float(scores[y, x]), int(x), int(x) + width, digit))

        selected = []
        for _, left, right, digit in sorted(candidates, reverse=True):
            if any(
                min(right, end) - max(left, start)
                >= 0.5 * min(right - left, end - start)
                for start, end, _ in selected
            ):
                continue
            selected.append((left, right, digit))
        return "".join(digit for _, _, digit in sorted(selected)) or None
