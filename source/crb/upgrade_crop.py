"""Capture Build-menu name templates for the building upgrade filter."""

import re
from uuid import uuid4

from PySide6.QtCore import QPoint, QRect, Qt, QThread, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QRubberBand, QVBoxLayout)

import upgrades
from crb.i18n import t


class _CaptureThread(QThread):
    captured = Signal(QImage)
    failed = Signal(str)

    def run(self):
        import adb
        import cv2
        from control import BotStopped

        try:
            ok, png = cv2.imencode('.png', adb.screenshot())
            if not ok:
                raise RuntimeError('Could not encode the emulator screenshot')
            self.captured.emit(QImage.fromData(png.tobytes()))
        except (BotStopped, Exception) as exc:
            self.failed.emit(str(exc) or type(exc).__name__)


class _CropPreview(QLabel):
    def __init__(self):
        super().__init__()
        self.setFixedSize(423, 550)
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.origin = None
        self.selection = QRect()
        self.panel = QImage()
        self.display = QRect()

    def load(self, image):
        left, right = upgrades.LIST_X
        top, bottom = upgrades.LIST_Y
        self.panel = image.copy(left, top, right - left, bottom - top)
        pixmap = QPixmap.fromImage(self.panel).scaled(
            self.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.setPixmap(pixmap)
        self.display = QRect(QPoint(), pixmap.size())
        self.origin = None
        self.selection = QRect()
        self.band.hide()

    def mousePressEvent(self, event):
        point = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and self.display.contains(point):
            self.origin = point
            self.selection = QRect(point, point)
            self.band.setGeometry(self.selection)
            self.band.show()

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            self.selection = QRect(self.origin, event.position().toPoint()).normalized().intersected(self.display)
            self.band.setGeometry(self.selection)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.origin is not None:
            self.mouseMoveEvent(event)
            self.origin = None

    def cropped_name(self):
        if self.selection.isEmpty():
            return QImage()
        scale_x = self.panel.width() / self.display.width()
        scale_y = self.panel.height() / self.display.height()
        left = round(self.selection.x() * scale_x)
        top = round(self.selection.y() * scale_y)
        right = round((self.selection.x() + self.selection.width()) * scale_x)
        bottom = round((self.selection.y() + self.selection.height()) * scale_y)
        min_left, max_right = (x - upgrades.LIST_X[0] for x in upgrades.TEMPLATE_X)
        if left < min_left or right > max_right or not (8 <= right - left and 8 <= bottom - top <= 100):
            return QImage()
        return self.panel.copy(left, top, right - left, bottom - top)


class UpgradeCropDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t('Crop upgrade templates'))
        self._capture = None
        self.screenshot = QImage()
        layout = QVBoxLayout(self)
        instructions = QLabel(t('Open Build → Buildings & Heroes and capture or open a 1600 × 900 screenshot. Select only the building name.'))
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        sources = QHBoxLayout()
        self.capture_button = QPushButton(t('Capture emulator'))
        self.capture_button.clicked.connect(self._capture_screen)
        self.open_button = QPushButton(t('Open screenshot'))
        self.open_button.clicked.connect(self._open_image)
        self.export_button = QPushButton(t('Save full screenshot'))
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self._export_image)
        sources.addWidget(self.capture_button)
        sources.addWidget(self.open_button)
        sources.addWidget(self.export_button)
        layout.addLayout(sources)
        self.preview = _CropPreview()
        layout.addWidget(self.preview)
        fields = QHBoxLayout()
        self.group = QComboBox()
        for group in upgrades.TEMPLATE_GROUPS:
            self.group.addItem(t(group.title()), group)
        self.item = QComboBox()
        self.item.setEditable(True)
        self.item.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.group.currentIndexChanged.connect(self._update_items)
        self._update_items()
        self.save_button = QPushButton(t('Save template'))
        self.save_button.clicked.connect(self._save)
        fields.addWidget(self.group)
        fields.addWidget(self.item, 1)
        fields.addWidget(self.save_button)
        layout.addLayout(fields)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

    def _update_items(self):
        self.item.clear()
        group = self.group.currentData()
        for category, _, children in upgrades.UPGRADE_TREE:
            if upgrades.TEMPLATE_FOLDERS.get(category, category) == group:
                for key, label in children:
                    self.item.addItem(label, key)

    def _open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, t('Open screenshot'), '', 'Images (*.png *.jpg *.jpeg *.bmp)')
        if path:
            self._load_image(QImage(path))

    def _load_image(self, image):
        if image.width() != 1600 or image.height() != 900:
            self.status.setText(t('A 1600 × 900 screenshot is required.'))
            return
        self.screenshot = image
        self.export_button.setEnabled(True)
        self.preview.load(image)
        self.status.clear()

    def _export_image(self):
        path, _ = QFileDialog.getSaveFileName(
            self, t('Save full screenshot'), 'upgrade-buildings.png', 'PNG (*.png)')
        if not path:
            return
        if not self.screenshot.save(path, 'PNG'):
            QMessageBox.warning(self, t('Save full screenshot'), t('Could not save the screenshot.'))
            return
        self.status.setText(t('Screenshot saved') + f' {path}')

    def _capture_screen(self):
        if self._capture is not None:
            return
        self.capture_button.setEnabled(False)
        self.open_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.status.setText(t('Capturing emulator…'))
        self._capture = _CaptureThread(self)
        self._capture.captured.connect(self._load_image)
        self._capture.failed.connect(self.status.setText)
        self._capture.finished.connect(self._capture_finished)
        self._capture.start()

    def _capture_finished(self):
        self._capture.deleteLater()
        self._capture = None
        self.capture_button.setEnabled(True)
        self.open_button.setEnabled(True)
        self.export_button.setEnabled(not self.screenshot.isNull())
        self.save_button.setEnabled(True)

    def reject(self):
        if self._capture is None:
            super().reject()

    def _save(self):
        image = self.preview.cropped_name()
        if image.isNull():
            self.status.setText(t('Crop tightly around the building name, leaving out the icon, level and price.'))
            return
        chosen = self.item.currentIndex()
        name = self.item.currentText()
        if chosen >= 0 and name == self.item.itemText(chosen):
            name = self.item.itemData(chosen)
        slug = upgrades.template_item_slug(name)
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
            self.status.setText(t('Choose a building or enter a name using letters and numbers.'))
            return
        group = self.group.currentData()
        folder = upgrades.upgrade_template_root() / group / slug
        path = folder / f'{uuid4().hex[:12]}.png'
        try:
            for category in upgrades.TEMPLATE_GROUPS:
                (upgrades.upgrade_template_root() / category).mkdir(parents=True, exist_ok=True)
            folder.mkdir(exist_ok=True)
            if not image.save(str(path), 'PNG'):
                raise OSError(f'Could not save {path}')
        except OSError as exc:
            QMessageBox.warning(self, t('Save template'), str(exc))
            return
        self.status.setText(t('Template saved') + f' {group}/{slug}/{path.name}')
