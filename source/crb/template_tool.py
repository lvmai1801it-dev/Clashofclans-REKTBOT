"""Template Cropper & Comparison Tool for Multi-Resolution (860x732).

Allows inspecting existing 1600x900 templates and capturing/cropping
corresponding templates from an 860x732 emulator screenshot.
Includes mouse wheel zoom, pan, manual coordinate input (X, Y, W, H),
real-time ROI (x1, y1, x2, y2) display + copy/paste, and Digit OCR Testing.
"""

import os
from pathlib import Path
import cv2
import numpy as np
import fixed_points as fp
from PySide6.QtCore import Qt, QPoint, QRect, QSize, Signal, QThread
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QWheelEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QFileDialog,
    QMessageBox,
    QSplitter,
    QGroupBox,
    QComboBox,
    QLineEdit,
    QSpinBox,
    QDoubleSpinBox,
)

import adb
from crb.devices import screenshot_image
from digit_ocr import DigitOCR, load_image_gray
from utils.runtime_paths import app_root, resolve_writable_path


TARGET_DIR_NAME = "templates_860x732"


class CaptureThread(QThread):
    captured = Signal(QImage)
    failed = Signal(str)

    def run(self):
        from control import BotStopped

        try:
            img = adb.screenshot()
            if img is None:
                raise RuntimeError("Could not capture emulator screenshot.")
            self.captured.emit(screenshot_image(img, "Failed to encode PNG."))
        except (BotStopped, Exception) as e:
            self.failed.emit(str(e))


class CanvasWidget(QWidget):
    crop_selected = Signal(QRect)

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

        self.raw_image = None
        self.zoom = 1.0
        self.offset = QPoint(0, 0)
        self.is_panning = False
        self.last_mouse_pos = QPoint()

        self.is_selecting = False
        self.sel_start_raw = None
        self.crop_rect_raw = QRect()

    def set_image(self, image: QImage):
        self.raw_image = image
        self.reset_view()

    def reset_view(self):
        if not self.raw_image:
            return
        vw, vh = self.width(), self.height()
        iw, ih = self.raw_image.width(), self.raw_image.height()
        if vw > 10 and vh > 10 and iw > 0 and ih > 0:
            fit_zoom = min(vw / iw, vh / ih)
            self.zoom = max(0.1, min(fit_zoom, 3.0))
            self.offset = QPoint(
                int((vw - iw * self.zoom) / 2), int((vh - ih * self.zoom) / 2)
            )
        else:
            self.zoom = 1.0
            self.offset = QPoint(0, 0)
        self.crop_rect_raw = QRect()
        self.update()

    def set_crop_rect(self, rect: QRect):
        self.crop_rect_raw = rect
        self.update()

    def raw_to_screen(self, pt_raw: QPoint) -> QPoint:
        return QPoint(
            int(pt_raw.x() * self.zoom + self.offset.x()),
            int(pt_raw.y() * self.zoom + self.offset.y()),
        )

    def screen_to_raw(self, pt_screen: QPoint) -> QPoint:
        if self.zoom == 0:
            return QPoint(0, 0)
        rx = int((pt_screen.x() - self.offset.x()) / self.zoom)
        ry = int((pt_screen.y() - self.offset.y()) / self.zoom)
        return QPoint(rx, ry)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(25, 25, 25))

        if not self.raw_image:
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Chưa có ảnh. Bấm Chụp hoặc Mở ảnh.",
            )
            return

        dest_w = int(self.raw_image.width() * self.zoom)
        dest_h = int(self.raw_image.height() * self.zoom)
        dest_rect = QRect(self.offset.x(), self.offset.y(), dest_w, dest_h)
        painter.drawImage(dest_rect, self.raw_image)

        if not self.crop_rect_raw.isEmpty():
            sx = int(self.crop_rect_raw.x() * self.zoom + self.offset.x())
            sy = int(self.crop_rect_raw.y() * self.zoom + self.offset.y())
            sw = int(self.crop_rect_raw.width() * self.zoom)
            sh = int(self.crop_rect_raw.height() * self.zoom)
            screen_crop = QRect(sx, sy, sw, sh)

            painter.fillRect(screen_crop, QColor(0, 150, 255, 60))
            pen = QPen(QColor(0, 220, 255), 2, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.drawRect(screen_crop)

            badge_text = f"{self.crop_rect_raw.width()}x{self.crop_rect_raw.height()}"
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(
                screen_crop.x() + 4, max(14, screen_crop.y() - 4), badge_text
            )

    def wheelEvent(self, event: QWheelEvent):
        if not self.raw_image:
            return
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else (1.0 / 1.15)
        old_zoom = self.zoom
        new_zoom = max(0.2, min(old_zoom * factor, 8.0))

        pos = event.position().toPoint()
        self.offset = pos - (pos - self.offset) * (new_zoom / old_zoom)
        self.zoom = new_zoom
        self.update()

    def mousePressEvent(self, event):
        if not self.raw_image:
            return
        pos = event.position().toPoint()

        if event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self.is_panning = True
            self.last_mouse_pos = pos
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self.is_selecting = True
            raw_pt = self.screen_to_raw(pos)
            rx = max(0, min(raw_pt.x(), self.raw_image.width() - 1))
            ry = max(0, min(raw_pt.y(), self.raw_image.height() - 1))
            self.sel_start_raw = QPoint(rx, ry)
            self.crop_rect_raw = QRect(self.sel_start_raw, QSize(1, 1))
            self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()

        if self.is_panning:
            diff = pos - self.last_mouse_pos
            self.offset += diff
            self.last_mouse_pos = pos
            self.update()
            return

        if self.is_selecting and self.sel_start_raw is not None:
            raw_pt = self.screen_to_raw(pos)
            rx = max(0, min(raw_pt.x(), self.raw_image.width()))
            ry = max(0, min(raw_pt.y(), self.raw_image.height()))
            rect = QRect(self.sel_start_raw, QPoint(rx, ry)).normalized()
            self.crop_rect_raw = rect
            self.update()

    def mouseReleaseEvent(self, event):
        if (
            event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton)
            and self.is_panning
        ):
            self.is_panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)

        if event.button() == Qt.MouseButton.LeftButton and self.is_selecting:
            self.is_selecting = False
            if self.crop_rect_raw.width() > 2 and self.crop_rect_raw.height() > 2:
                self.crop_selected.emit(self.crop_rect_raw)


class TemplateToolDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Template Cropper & Comparison (860x732)")
        self.resize(1200, 780)

        self.ref_templates_dir = self._find_templates_dir()
        runtime_dir = app_root().parent / "runtime"
        self.target_templates_dir = (
            (runtime_dir / TARGET_DIR_NAME)
            if runtime_dir.exists()
            else (app_root() / TARGET_DIR_NAME)
        )
        self.target_templates_dir.mkdir(parents=True, exist_ok=True)

        self.current_screenshot = None
        self.current_crop_rect = None
        self.current_rel_path = None
        self.capture_thread = None

        self._init_ui()
        self._load_template_list()

    def _find_templates_dir(self):
        cand1 = app_root() / "templates"
        if cand1.exists():
            return cand1
        cand2 = app_root().parent / "runtime" / "templates"
        if cand2.exists():
            return cand2
        return cand1

    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_template_panel())
        splitter.addWidget(self._build_capture_panel())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        main_layout.addWidget(splitter)

    def _build_template_panel(self):
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_layout.addWidget(QLabel("<b>Danh sách Template gốc (1600x900)</b>"))

        self.cat_combo = QComboBox()
        self.cat_combo.currentIndexChanged.connect(self._filter_category)
        left_layout.addWidget(self.cat_combo)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm template...")
        self.search_edit.textChanged.connect(self._filter_list)
        left_layout.addWidget(self.search_edit)

        self.template_list = QListWidget()
        self.template_list.currentItemChanged.connect(self._on_item_selected)
        left_layout.addWidget(self.template_list, 1)

        # Quick save custom / digit box
        custom_group = QGroupBox("➕ Lưu ảnh cắt tự do / Số OCR")
        custom_vbox = QVBoxLayout(custom_group)
        custom_row = QHBoxLayout()
        self.custom_subfolder = QComboBox()
        self.custom_subfolder.setEditable(True)
        self.custom_subfolder.addItems(
            ["digits/battle", "digits/home", "digits/ui", "tabs", "(gốc)"]
        )
        custom_row.addWidget(QLabel("Thư mục:"))
        custom_row.addWidget(self.custom_subfolder)
        custom_vbox.addLayout(custom_row)

        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Tên file:"))
        self.custom_filename = QLineEdit()
        self.custom_filename.setPlaceholderText("VD: 0, 1, 2... hoặc gold_icon")
        name_row.addWidget(self.custom_filename)
        custom_vbox.addLayout(name_row)

        self.btn_save_custom = QPushButton("💾 Lưu ảnh tự do")
        self.btn_save_custom.setStyleSheet(
            "background: #0284C7; color: white; font-weight: bold; padding: 4px;"
        )
        self.btn_save_custom.clicked.connect(self._save_custom_crop)
        custom_vbox.addWidget(self.btn_save_custom)
        left_layout.addWidget(custom_group)

        ref_group = QGroupBox("Mẫu cũ tham khảo (1600x900)")
        ref_vbox = QVBoxLayout(ref_group)
        self.ref_preview = QLabel("Chưa chọn ảnh")
        self.ref_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ref_preview.setStyleSheet(
            "background: #202020; color: #aaa; border: 1px dashed #555;"
        )
        self.ref_preview.setMinimumHeight(120)
        self.ref_info = QLabel("")
        self.ref_info.setWordWrap(True)
        ref_vbox.addWidget(self.ref_preview)
        ref_vbox.addWidget(self.ref_info)
        left_layout.addWidget(ref_group)

        return left_widget

    def _build_capture_panel(self):
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Top toolbar
        toolbar = QHBoxLayout()
        self.btn_capture = QPushButton("📸 Chụp từ ADB")
        self.btn_capture.clicked.connect(self._capture_screen)
        toolbar.addWidget(self.btn_capture)

        self.btn_open = QPushButton("📂 Mở ảnh...")
        self.btn_open.clicked.connect(self._open_file)
        toolbar.addWidget(self.btn_open)

        self.btn_fit = QPushButton("🔍 Vừa khung")
        self.btn_fit.clicked.connect(lambda: self.canvas.reset_view())
        toolbar.addWidget(self.btn_fit)

        self.btn_save = QPushButton("💾 Lưu Template này (860x732)")
        self.btn_save.setEnabled(False)
        self.btn_save.setStyleSheet(
            "background: #2E7D32; color: white; font-weight: bold; padding: 6px 12px;"
        )
        self.btn_save.clicked.connect(self._save_crop)
        toolbar.addWidget(self.btn_save)

        toolbar.addStretch()
        right_layout.addLayout(toolbar)

        # Manual Coordinate Tuning & ROI Bar
        coord_bar = QHBoxLayout()
        coord_bar.addWidget(QLabel("<b>Căn chỉnh:</b>"))

        coord_bar.addWidget(QLabel("X:"))
        self.spin_x = QSpinBox()
        self.spin_x.setRange(0, 4000)
        self.spin_x.valueChanged.connect(self._on_spin_changed)
        coord_bar.addWidget(self.spin_x)

        coord_bar.addWidget(QLabel("Y:"))
        self.spin_y = QSpinBox()
        self.spin_y.setRange(0, 4000)
        self.spin_y.valueChanged.connect(self._on_spin_changed)
        coord_bar.addWidget(self.spin_y)

        coord_bar.addWidget(QLabel("W:"))
        self.spin_w = QSpinBox()
        self.spin_w.setRange(1, 4000)
        self.spin_w.valueChanged.connect(self._on_spin_changed)
        coord_bar.addWidget(self.spin_w)

        coord_bar.addWidget(QLabel("H:"))
        self.spin_h = QSpinBox()
        self.spin_h.setRange(1, 4000)
        self.spin_h.valueChanged.connect(self._on_spin_changed)
        coord_bar.addWidget(self.spin_h)

        # ROI Box (x1, y1, x2, y2)
        coord_bar.addSpacing(8)
        coord_bar.addWidget(QLabel("<b>ROI (x1, y1, x2, y2):</b>"))
        self.edit_roi_box = QLineEdit()
        self.edit_roi_box.setReadOnly(True)
        self.edit_roi_box.setPlaceholderText("(0, 0, 0, 0)")
        self.edit_roi_box.setFixedWidth(155)
        self.edit_roi_box.setStyleSheet(
            "background: #1e293b; color: #38bdf8; font-family: Consolas, monospace; font-weight: bold;"
        )
        coord_bar.addWidget(self.edit_roi_box)

        self.btn_copy_roi = QPushButton("📋 Copy")
        self.btn_copy_roi.setToolTip("Copy tọa độ (x1, y1, x2, y2) vào Clipboard")
        self.btn_copy_roi.clicked.connect(self._copy_roi_to_clipboard)
        coord_bar.addWidget(self.btn_copy_roi)

        coord_bar.addSpacing(8)
        self.lbl_zoom_tip = QLabel(
            "<i>(Cuộn: Zoom | Chuột phải: Kéo ảnh | Chuột trái: Khoanh)</i>"
        )
        self.lbl_zoom_tip.setStyleSheet("color: #888;")
        coord_bar.addWidget(self.lbl_zoom_tip)
        coord_bar.addStretch()

        right_layout.addLayout(coord_bar)

        # Canvas Box
        canvas_group = QGroupBox("Màn hình giả lập (Chuột trái kéo vùng chọn)")
        canvas_vbox = QVBoxLayout(canvas_group)
        self.canvas = CanvasWidget()
        self.canvas.crop_selected.connect(self._on_crop_selected)
        canvas_vbox.addWidget(self.canvas)
        right_layout.addWidget(canvas_group, 3)

        right_layout.addLayout(self._build_preview_controls(), 1)
        return right_widget

    def _build_preview_controls(self):
        bottom_box = QHBoxLayout()

        # Box 1: Crop Preview
        preview_group = QGroupBox("Vùng vừa cắt")
        preview_vbox = QVBoxLayout(preview_group)
        self.lbl_cropped_preview = QLabel("Chưa có vùng chọn")
        self.lbl_cropped_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_cropped_preview.setStyleSheet(
            "background: #1e1e1e; border: 1px solid #444;"
        )
        self.lbl_cropped_preview.setFixedHeight(85)
        preview_vbox.addWidget(self.lbl_cropped_preview)
        bottom_box.addWidget(preview_group, 1)

        # Box 2: Test Digit OCR
        ocr_group = QGroupBox("🔍 Test Đọc Số OCR (Digits)")
        ocr_vbox = QVBoxLayout(ocr_group)

        ocr_ctl_layout = QHBoxLayout()
        ocr_ctl_layout.addWidget(QLabel("Thư mục mẫu:"))
        self.combo_ocr_dir = QComboBox()
        self._populate_ocr_dirs()
        ocr_ctl_layout.addWidget(self.combo_ocr_dir)

        ocr_ctl_layout.addWidget(QLabel("Ngưỡng:"))
        self.spin_ocr_thr = QDoubleSpinBox()
        self.spin_ocr_thr.setRange(0.1, 1.0)
        self.spin_ocr_thr.setSingleStep(0.05)
        self.spin_ocr_thr.setValue(0.85)
        ocr_ctl_layout.addWidget(self.spin_ocr_thr)

        self.btn_test_ocr = QPushButton("▶ Thử đọc số vùng này")
        self.btn_test_ocr.setStyleSheet(
            "background: #0284C7; color: white; font-weight: bold; padding: 4px 8px;"
        )
        self.btn_test_ocr.clicked.connect(self._run_test_ocr)
        ocr_ctl_layout.addWidget(self.btn_test_ocr)

        ocr_ctl_layout.addWidget(QLabel("Preset ROI:"))
        self.combo_preset_roi = QComboBox()
        self.combo_preset_roi.addItem("Tùy chọn (vùng khoanh)", None)
        self.combo_preset_roi.addItem("🏠 Home Vàng (860x732)", fp.HOME_GOLD_REGION_860)
        self.combo_preset_roi.addItem(
            "🏠 Home Dầu (860x732)", fp.HOME_ELIXIR_REGION_860
        )
        self.combo_preset_roi.addItem("⚔️ Địch Vàng (860x732)", fp.ENEMY_GOLD_REGION_860)
        self.combo_preset_roi.addItem(
            "⚔️ Địch Dầu (860x732)", fp.ENEMY_ELIXIR_REGION_860
        )
        self.combo_preset_roi.addItem(
            "⚔️ Địch Dầu đen (860x732)", fp.ENEMY_DARK_REGION_860
        )
        self.combo_preset_roi.currentIndexChanged.connect(self._on_preset_roi_picked)
        ocr_ctl_layout.addWidget(self.combo_preset_roi)

        ocr_ctl_layout.addStretch()
        ocr_vbox.addLayout(ocr_ctl_layout)

        self.lbl_ocr_result = QLabel("Kết quả: (Chưa test)")
        self.lbl_ocr_result.setStyleSheet(
            "font-size: 13px; font-weight: bold; color: #38BDF8;"
        )
        ocr_vbox.addWidget(self.lbl_ocr_result)
        bottom_box.addWidget(ocr_group, 2)

        # Box 3: Save Status
        dest_group = QGroupBox("Trạng thái lưu")
        dest_vbox = QVBoxLayout(dest_group)
        self.lbl_dest_path = QLabel(f"Thư mục đích: {TARGET_DIR_NAME}")
        self.lbl_status = QLabel("Sẵn sàng.")
        dest_vbox.addWidget(self.lbl_dest_path)
        dest_vbox.addWidget(self.lbl_status)
        bottom_box.addWidget(dest_group, 1)

        return bottom_box

    def _copy_roi_to_clipboard(self):
        text = self.edit_roi_box.text().strip()
        if text:
            QApplication.clipboard().setText(text)
            self.lbl_status.setText(f"📋 Đã copy ROI: {text}")

    def _populate_ocr_dirs(self):
        cur_text = self.combo_ocr_dir.currentText()
        self.combo_ocr_dir.clear()
        candidates = [
            (
                "Mẫu 860x732: digits/battle",
                self.target_templates_dir / "digits" / "battle",
            ),
            ("Mẫu 860x732: digits/ui", self.target_templates_dir / "digits" / "ui"),
            ("Mẫu 860x732: digits/home", self.target_templates_dir / "digits" / "home"),
            ("Mẫu 860x732: digits (chung)", self.target_templates_dir / "digits"),
            ("Mẫu gốc: digits/battle", self.ref_templates_dir / "digits" / "battle"),
            ("Mẫu gốc: digits/ui", self.ref_templates_dir / "digits" / "ui"),
        ]
        # Auto scan custom folders inside templates_860x732
        if self.target_templates_dir.exists():
            for d in self.target_templates_dir.iterdir():
                if (
                    d.is_dir()
                    and d.name.startswith("digits")
                    and str(d) not in [str(c[1]) for c in candidates]
                ):
                    candidates.append((f"Mẫu 860x732: {d.name}", d))

        for label, p in candidates:
            self.combo_ocr_dir.addItem(label, str(p))
        if cur_text:
            idx = self.combo_ocr_dir.findText(cur_text)
            if idx >= 0:
                self.combo_ocr_dir.setCurrentIndex(idx)

    def _on_preset_roi_picked(self, idx):
        roi = self.combo_preset_roi.itemData(idx)
        if roi:
            x1, y1, x2, y2 = roi
            rect = QRect(x1, y1, x2 - x1, y2 - y1)
            self._on_crop_selected(rect)
            self.canvas.set_crop_rect(rect)

    def _run_test_ocr(self):
        if (
            not self.current_screenshot
            or not self.current_crop_rect
            or self.current_crop_rect.isEmpty()
        ):
            QMessageBox.information(
                self,
                "Chưa chọn vùng",
                "Vui lòng khoanh vùng số cần đọc trước trên ảnh.",
            )
            return

        self._populate_ocr_dirs()
        ocr_dir = self.combo_ocr_dir.currentData()
        thr = float(self.spin_ocr_thr.value())

        # Crop selected area from screenshot
        cropped = self.current_screenshot.copy(self.current_crop_rect)

        # Convert QImage to OpenCV numpy array safely (avoid dangling pointer)
        cropped = cropped.convertToFormat(QImage.Format.Format_RGB888)
        w, h = cropped.width(), cropped.height()
        bytes_per_line = cropped.bytesPerLine()
        buf = cropped.constBits()
        arr = (
            np.array(buf)
            .reshape((h, bytes_per_line))[:, : w * 3]
            .reshape((h, w, 3))
            .copy()
        )
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)

        try:
            reader = DigitOCR(ocr_dir)
            val = reader.read(bgr, threshold=thr)
            if val is not None:
                self.lbl_ocr_result.setText(
                    f"Kết quả đọc được: 👉 [ {val} ] 👈 (ngưỡng {thr:.2f})"
                )
                self.lbl_ocr_result.setStyleSheet(
                    "font-size: 14px; font-weight: bold; color: #4ADE80;"
                )
            else:
                self.lbl_ocr_result.setText(
                    f"Không nhận diện được số nào với ngưỡng {thr:.2f}"
                )
                self.lbl_ocr_result.setStyleSheet(
                    "font-size: 13px; font-weight: bold; color: #F87171;"
                )
        except Exception as e:
            self.lbl_ocr_result.setText(f"Lỗi: {e}")
            self.lbl_ocr_result.setStyleSheet("font-size: 12px; color: #F87171;")

    def _load_template_list(self):
        if not self.ref_templates_dir.exists():
            return
        categories = set(["(Tất cả)"])
        self.all_files = []

        for p in self.ref_templates_dir.rglob("*.png"):
            rel = p.relative_to(self.ref_templates_dir)
            cat = rel.parts[0] if len(rel.parts) > 1 else "gốc"
            categories.add(cat)
            self.all_files.append((cat, str(rel), p))

        self.all_files.sort(key=lambda x: x[1])

        self.cat_combo.blockSignals(True)
        self.cat_combo.clear()
        for c in sorted(list(categories)):
            self.cat_combo.addItem(c)
        self.cat_combo.blockSignals(False)

        self._filter_list()

    def _filter_category(self):
        self._filter_list()

    def _filter_list(self):
        cat = self.cat_combo.currentText()
        query = self.search_edit.text().strip().lower()

        self.template_list.clear()
        for c, rel, p in self.all_files:
            if cat != "(Tất cả)" and c != cat:
                continue
            if query and query not in rel.lower():
                continue

            target_path = self.target_templates_dir / rel
            has_new = "✅" if target_path.exists() else "⚪"
            item = QListWidgetItem(f"{has_new} {rel}")
            item.setData(Qt.ItemDataRole.UserRole, (rel, p, target_path))
            self.template_list.addItem(item)

    def _on_item_selected(self, current, _previous):
        if not current:
            return
        rel, p, target_path = current.data(Qt.ItemDataRole.UserRole)
        self.current_rel_path = rel

        pix = QPixmap(str(p))
        if not pix.isNull():
            self.ref_preview.setPixmap(
                pix.scaled(
                    180,
                    100,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.ref_info.setText(
                f"File: {rel}\nKích thước gốc: {pix.width()}x{pix.height()} px"
            )
        else:
            self.ref_preview.setText("Lỗi đọc ảnh")

        status_text = (
            "Đã có bản 860x732!" if target_path.exists() else "Chưa cắt cho 860x732."
        )
        self.lbl_status.setText(f"Template: {rel} ({status_text})")
        self._update_save_btn()

    def _capture_screen(self):
        if self.capture_thread and self.capture_thread.isRunning():
            return
        self.btn_capture.setEnabled(False)
        self.btn_capture.setText("Đang chụp...")

        self.capture_thread = CaptureThread()
        self.capture_thread.captured.connect(self._on_captured)
        self.capture_thread.failed.connect(self._on_capture_failed)
        self.capture_thread.start()

    def _on_captured(self, qimage: QImage):
        self.btn_capture.setEnabled(True)
        self.btn_capture.setText("📸 Chụp từ ADB")
        self.current_screenshot = qimage
        self.canvas.set_image(qimage)
        self.edit_roi_box.clear()
        self.lbl_status.setText(
            f"Đã chụp màn hình ({qimage.width()}x{qimage.height()})"
        )

    def _on_capture_failed(self, err: str):
        self.btn_capture.setEnabled(True)
        self.btn_capture.setText("📸 Chụp từ ADB")
        QMessageBox.warning(
            self, "Lỗi chụp màn hình", f"Không chụp được từ ADB:\n{err}"
        )

    def _open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Mở ảnh giả lập", "", "Images (*.png *.jpg *.bmp)"
        )
        if path:
            img = QImage(path)
            if not img.isNull():
                self.current_screenshot = img
                self.canvas.set_image(img)
                self.edit_roi_box.clear()
                self.lbl_status.setText(
                    f"Đã mở: {Path(path).name} ({img.width()}x{img.height()})"
                )

    def _on_crop_selected(self, rect: QRect):
        self.current_crop_rect = rect

        for spin in (self.spin_x, self.spin_y, self.spin_w, self.spin_h):
            spin.blockSignals(True)
        self.spin_x.setValue(rect.x())
        self.spin_y.setValue(rect.y())
        self.spin_w.setValue(rect.width())
        self.spin_h.setValue(rect.height())
        for spin in (self.spin_x, self.spin_y, self.spin_w, self.spin_h):
            spin.blockSignals(False)

        self._refresh_preview()

    def _on_spin_changed(self):
        x = self.spin_x.value()
        y = self.spin_y.value()
        w = self.spin_w.value()
        h = self.spin_h.value()
        rect = QRect(x, y, w, h)
        self.current_crop_rect = rect
        self.canvas.set_crop_rect(rect)
        self._refresh_preview()

    def _refresh_preview(self):
        if self.current_crop_rect and not self.current_crop_rect.isEmpty():
            x1 = self.current_crop_rect.x()
            y1 = self.current_crop_rect.y()
            x2 = x1 + self.current_crop_rect.width()
            y2 = y1 + self.current_crop_rect.height()
            self.edit_roi_box.setText(f"({x1}, {y1}, {x2}, {y2})")

        if (
            self.current_screenshot
            and self.current_crop_rect
            and not self.current_crop_rect.isEmpty()
        ):
            cropped = self.current_screenshot.copy(self.current_crop_rect)
            pix = QPixmap.fromImage(cropped)
            self.lbl_cropped_preview.setPixmap(
                pix.scaled(
                    self.lbl_cropped_preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self._update_save_btn()

    def _update_save_btn(self):
        can_save = bool(
            self.current_crop_rect and self.current_rel_path and self.current_screenshot
        )
        self.btn_save.setEnabled(can_save)

    def _save_crop(self):
        if (
            not self.current_crop_rect
            or not self.current_rel_path
            or not self.current_screenshot
        ):
            return

        out_path = self.target_templates_dir / self.current_rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)

        cropped = self.current_screenshot.copy(self.current_crop_rect)
        if cropped.save(str(out_path), "PNG"):
            self.lbl_status.setText(f"✅ Đã lưu: {out_path.name}")
            current = self.template_list.currentItem()
            if current:
                rel, p, target_path = current.data(Qt.ItemDataRole.UserRole)
                current.setText(f"✅ {rel}")
        else:
            QMessageBox.critical(
                self, "Lỗi lưu file", f"Không thể ghi file: {out_path}"
            )

    def _save_custom_crop(self):
        if not self.current_crop_rect or not self.current_screenshot:
            QMessageBox.warning(
                self,
                "Chưa khoanh vùng",
                "Vui lòng khoanh vùng ảnh trên màn hình trước.",
            )
            return

        name = self.custom_filename.text().strip()
        if not name:
            QMessageBox.warning(
                self, "Thiếu tên file", "Vui lòng nhập tên file (ví dụ: 0, 1, 2...)"
            )
            return

        if not name.endswith(".png"):
            name += ".png"

        sub = self.custom_subfolder.currentText()
        if sub == "(gốc)":
            out_path = self.target_templates_dir / name
        else:
            out_path = self.target_templates_dir / sub / name

        out_path.parent.mkdir(parents=True, exist_ok=True)
        cropped = self.current_screenshot.copy(self.current_crop_rect)

        if cropped.save(str(out_path), "PNG"):
            self.lbl_status.setText(
                f"✅ Đã lưu file tự do: {out_path.relative_to(self.target_templates_dir)}"
            )
            QMessageBox.information(
                self, "Thành công", f"Đã lưu thành công vào:\n{out_path}"
            )
            # Refresh list / status
            self._filter_list()
        else:
            QMessageBox.critical(
                self, "Lỗi lưu file", f"Không thể ghi file: {out_path}"
            )