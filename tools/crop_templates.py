# tools/crop_templates.py - Interactive template cropping tool.
#
# Shows each old template (captured at 1600x900) alongside a new-resolution screenshot.
# The user drags a rectangle on the new screenshot; the crop is saved as the new template.
# Auto-suggests the crop region by matching the old template against the new screenshot.
#
# Usage:
#   .crb\venv\Scripts\python.exe tools\crop_templates.py --screen <path\to\new_screenshot.png>
#   --out <output\dir>   (default: runtime\templates_new)
#
# Keys:  D = skip this one,  S / Enter = save & next,  Left/Right = prev/next,
#        +/- = nudge selection by 1px,  0 = reset selection
import argparse
import os
import sys

import cv2
import numpy as np

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow,
                               QMessageBox, QPushButton, QScrollArea, QSpinBox, QSplitter,
                               QVBoxLayout, QWidget)

# ------------------------------------------------------------------ auto-suggest


def suggest_region(template_img, screen_img, old_w=1600, old_h=900):
    """Best-guess rectangle on the new screenshot where the old template now lives."""
    th, tw = template_img.shape[:2]
    sh, sw = screen_img.shape[:2]
    sx, sy = sw / old_w, sh / old_h
    scaled = cv2.resize(template_img, (max(1, int(tw * sx)), max(1, int(th * sy))),
                        interpolation=cv2.INTER_AREA)
    if scaled.shape[0] > sh or scaled.shape[1] > sw:
        return None
    gray_t = cv2.cvtColor(scaled, cv2.COLOR_BGR2GRAY)
    gray_s = cv2.cvtColor(screen_img, cv2.COLOR_BGR2GRAY)
    res = cv2.matchTemplate(gray_s, gray_t, cv2.TM_CCOEFF_NORMED)
    _mn, score, _ml, loc = cv2.minMaxLoc(res)
    if score < 0.25:
        return None, score
    return (loc[0], loc[1], loc[0] + scaled.shape[1], loc[1] + scaled.shape[0]), score


# ------------------------------------------------------------------ crop widget


class CropView(QWidget):
    """A pixmap with a draggable selection rectangle."""
    selectionChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self._pixmap = None
        self._origin = None
        self.selection = QRect()
        self.setMinimumSize(600, 400)

    def setPixmap(self, pixmap):
        self._pixmap = pixmap
        self.setMinimumSize(pixmap.width(), pixmap.height())
        self.update()

    def set_selection(self, rect):
        self.selection = rect
        self.selectionChanged.emit()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._pixmap:
            p.drawPixmap(0, 0, self._pixmap)
        else:
            p.fillRect(self.rect(), QColor('#1a1a2e'))
            p.setPen(QColor('#888'))
            p.drawText(self.rect(), Qt.AlignCenter, 'Open a screenshot')
        if not self.selection.isNull() and self.selection.width() > 2:
            p.setPen(QPen(QColor('#FFD166'), 2, Qt.SolidLine))
            p.drawRect(self.selection)
            # darken outside the selection
            p.setCompositionMode(QPainter.CompositionMode_Clear)
            overlay = QColor(0, 0, 0, 100)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            for area in (QRect(0, 0, self.width(), self.selection.y()),
                         QRect(0, self.selection.bottom() + 1, self.width(),
                               self.height() - self.selection.bottom() - 1),
                         QRect(0, self.selection.y(), self.selection.x(),
                               self.selection.height()),
                         QRect(self.selection.right() + 1, self.selection.y(),
                               self.width() - self.selection.right() - 1, self.selection.height())):
                p.fillRect(area, overlay)
            p.setPen(QPen(QColor('#FFD166'), 2))
            p.drawRect(self.selection)
            p.setPen(QPen(QColor('#4EC9B0'), 1, Qt.DashLine))
            p.drawText(self.selection.x(), self.selection.y() - 4,
                       f'{self.selection.width()}x{self.selection.height()}')
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._origin = e.pos()
            self.selection = QRect(e.pos(), e.pos())
            self.update()

    def mouseMoveEvent(self, e):
        if self._origin:
            self.selection = QRect(self._origin, e.pos()).normalized()
            self.selectionChanged.emit()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._origin = None
            self.selectionChanged.emit()


# ------------------------------------------------------------------ main window


class CropperWindow(QMainWindow):
    def __init__(self, screen_path, templates_dir, out_dir):
        super().__init__()
        self.screen_img = cv2.imread(screen_path)
        if self.screen_img is None:
            raise FileNotFoundError(f'cannot read screenshot: {screen_path}')
        self.screen_pixmap = self._mat_to_pixmap(self.screen_img)
        self.templates_dir = templates_dir
        self.out_dir = out_dir
        os.makedirs(out_dir, exist_ok=True)

        # collect all template PNGs (recursive)
        self.templates = []
        for root, _dirs, files in os.walk(templates_dir):
            for f in sorted(files):
                if f.lower().endswith('.png'):
                    rel = os.path.relpath(os.path.join(root, f), templates_dir)
                    self.templates.append(rel)
        if not self.templates:
            raise FileNotFoundError(f'no PNG templates found in: {templates_dir}')
        self.index = 0
        self.done = set()

        self.setWindowTitle(f'Template Cropper — {os.path.basename(screen_path)}')
        self.setMinimumSize(1100, 700)
        self._build()
        self._load_current()

    @staticmethod
    def _mat_to_pixmap(mat):
        h, w, ch = mat.shape
        bytes_per_line = ch * w
        return QPixmap.fromImage(
            QImage(mat.data, w, h, bytes_per_line, QImage.Format_BGR888))

    def _build(self):
        central = QWidget()
        lay = QHBoxLayout(central)

        splitter = QSplitter(Qt.Horizontal)

        # ---- left: template reference + info
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(4, 4, 4, 4)
        left_lay.setSpacing(4)

        self.info_label = QLabel()
        self.info_label.setStyleSheet(
            'background: #0F172A; color: #D8DEE9; padding: 6px; font-family: Consolas;')
        self.info_label.setWordWrap(True)
        left_lay.addWidget(self.info_label)

        self.ref_label = QLabel('template reference')
        self.ref_label.setAlignment(Qt.AlignCenter)
        self.ref_label.setMinimumHeight(120)
        self.ref_label.setStyleSheet(
            'background: #1a1a2e; border: 2px dashed #3B4A7A; color: #888;')
        left_lay.addWidget(self.ref_label, 1)

        self.score_label = QLabel()
        self.score_label.setStyleSheet('color: #6E77A3; padding: 2px;')
        left_lay.addWidget(self.score_label)

        left_lay.addStretch(1)

        # ---- right: screenshot with crop view
        self.crop_view = CropView()
        self.crop_view.setPixmap(self.screen_pixmap)
        scroll = QScrollArea()
        scroll.setWidget(self.crop_view)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(0)

        splitter.addWidget(left)
        splitter.addWidget(scroll)
        splitter.setSizes([300, 800])
        lay.addWidget(splitter)

        # ---- bottom bar
        bar = QHBoxLayout()
        self.progress = QLabel('0/0')
        self.progress.setStyleSheet('font-family: Consolas; font-weight: 700; color: #FFD166;')
        bar.addWidget(self.progress)
        bar.addStretch(1)
        self.btn_prev = QPushButton('◀ Back')
        self.btn_prev.clicked.connect(self.prev)
        self.btn_skip = QPushButton('Skip (D)')
        self.btn_skip.clicked.connect(self.skip)
        self.btn_save = QPushButton('Save & Next (S)')
        self.btn_save.setStyleSheet(
            'background: #1F9D55; color: white; font-weight: 700; padding: 4px 16px;')
        self.btn_save.clicked.connect(self.save_and_next)
        bar.addWidget(self.btn_prev)
        bar.addWidget(self.btn_skip)
        bar.addWidget(self.btn_save)
        left_lay.addLayout(bar)

        self.setCentralWidget(central)
        self._bind_keys()

    def _bind_keys(self):
        QShortcut(QKeySequence('S'), self, activated=self.save_and_next)
        QShortcut(QKeySequence(Qt.Key_Return), self, activated=self.save_and_next)
        QShortcut(QKeySequence('D'), self, activated=self.skip)
        QShortcut(QKeySequence(Qt.Key_Left), self, activated=self.prev)
        QShortcut(QKeySequence(Qt.Key_Right), self, activated=self.next)
        QShortcut(QKeySequence('0'), self, activated=self._reset_selection)

    def _load_current(self):
        if not self.templates:
            return
        rel = self.templates[self.index]
        tpl_path = os.path.join(self.templates_dir, rel)
        tpl_img = cv2.imread(tpl_path)
        done_mark = '  ✓' if rel in self.done else ''
        self.info_label.setText(
            f'[{self.index + 1}/{len(self.templates)}]  {rel}{done_mark}\n'
            f'source: {tpl_path}')
        if tpl_img is not None:
            pm = self._mat_to_pixmap(tpl_img)
            pm = pm.scaledToWidth(260, Qt.SmoothTransformation)
            self.ref_label.setPixmap(pm)
        else:
            self.ref_label.setText('cannot read template')
        self.progress.setText(f'{self.index + 1}/{len(self.templates)}')
        self.progress.setStyleSheet(
            f'font-family: Consolas; font-weight: 700; color: '
            f'{"#1F9D55" if rel in self.done else "#FFD166"};')

        # auto-suggest: find this template on the new screenshot
        if tpl_img is not None:
            rect, score = suggest_region(tpl_img, self.screen_img)
            if rect:
                x1, y1, x2, y2 = rect
                self.crop_view.set_selection(QRect(x1, y1, x2 - x1, y2 - y1))
                self.score_label.setText(f'auto-match score: {score:.2f}'
                                          + ('  (low — check manually)' if score < 0.5 else ''))
            else:
                self.crop_view.set_selection(QRect())
                self.score_label.setText('auto-match: not found — drag to select manually')

    def _reset_selection(self):
        self.crop_view.set_selection(QRect())

    def save_and_next(self):
        sel = self.crop_view.selection
        if sel.width() < 4 or sel.height() < 4:
            QMessageBox.information(self, 'Too small',
                                    'Drag a rectangle on the screenshot first (at least 4x4 px).')
            return
        rel = self.templates[self.index]
        out_path = os.path.join(self.out_dir, rel)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        crop = self.screen_img[sel.y():sel.y() + sel.height(),
                               sel.x():sel.x() + sel.width()]
        cv2.imwrite(out_path, crop)
        self.done.add(rel)
        self.next()

    def skip(self):
        self.next()

    def prev(self):
        if self.index > 0:
            self.index -= 1
            self._load_current()

    def next(self):
        if self.index < len(self.templates) - 1:
            self.index += 1
            self._load_current()
        else:
            remaining = len(self.templates) - len(self.done)
            QMessageBox.information(
                self, 'Done!',
                f'All {len(self.templates)} templates processed.\n'
                f'Saved: {len(self.done)}  |  Skipped: {remaining}\n'
                f'Output: {self.out_dir}')


def main():
    parser = argparse.ArgumentParser(description='Interactive template cropping tool')
    parser.add_argument('--screen', required=True, help='screenshot at the new resolution')
    parser.add_argument('--templates', default=None,
                        help='input templates dir (default: runtime/templates)')
    parser.add_argument('--out', default=None,
                        help='output dir (default: runtime/templates_new)')
    args = parser.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    templates_dir = args.templates or os.path.join(root, 'runtime', 'templates')
    out_dir = args.out or os.path.join(root, 'runtime', 'templates_new')

    if not os.path.exists(args.screen):
        print(f'ERROR: screenshot not found: {args.screen}')
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    win = CropperWindow(args.screen, templates_dir, out_dir)
    win.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
