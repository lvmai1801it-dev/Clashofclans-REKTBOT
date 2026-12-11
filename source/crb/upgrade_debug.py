"""Visual test of Build-menu templates with an optional row tap."""

from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QVBoxLayout)

import village.upgrades as upgrades
from crb.i18n import t
from smart import planner

from core import fixed_points as fp
def annotate_page(screen, templates, allowed=None, target=None, cfg=None):
    left, right = upgrades.LIST_X
    top, bottom = upgrades.LIST_Y
    panel = screen[top:bottom, left:right]
    annotated = cv2.copyMakeBorder(panel, 0, 0, 0, 350, cv2.BORDER_CONSTANT, value=(32, 32, 32))
    width = right - left
    cards = upgrades.find_cards(screen)
    matched = 0
    eligible = {}
    target_score = None
    for card in cards:
        identity, selectors, score, status = upgrades.building_card_match(screen, card, templates)
        accepted = status == 'matched'
        is_target = target is not None and identity == target
        if is_target:
            target_score = score if target_score is None else max(score, target_score)
        matched += int(accepted and (target is None or is_target))
        color = (70, 230, 110) if accepted else (80, 190, 255)
        x1, name_top, x2, name_bottom = upgrades.building_name_region(card)
        y1 = card[0] - top
        cv2.rectangle(annotated, (x1 - left, name_top - top), (x2 - left, name_bottom - top - 1), color, 1)
        if identity:
            group, name = identity
            label = f'{group} / {name}'
            detail = f'{score:.3f} | {status}'
            if accepted or is_target:
                affordable = upgrades.card_affordable(screen, card)
                detail += ' | ' + ('affordable' if affordable else 'insufficient')
            if accepted:
                selected = identity == target if target else allowed is None or bool(selectors & allowed)
                if not selected:
                    detail += ' | excluded'
                elif affordable:
                    eligible[card] = name
        else:
            label, detail = 'No candidate', status
        cv2.putText(annotated, label, (width + 8, y1 + 16), cv2.FONT_HERSHEY_SIMPLEX, .52, color, 1, cv2.LINE_AA)
        cv2.putText(annotated, detail, (width + 8, y1 + 34), cv2.FONT_HERSHEY_SIMPLEX, .52, color, 1, cv2.LINE_AA)
    ordered = planner.order_cards(cfg or {}, screen, list(eligible))
    candidate = (eligible[ordered[0]], ordered[0]) if ordered else None
    return annotated, matched, len(cards), candidate, target_score


class _UpgradeScanThread(QThread):
    page_ready = Signal(QImage, int, int)
    status = Signal(str)

    def __init__(self, parent, scrolls=0, path=None, stop_early=False, cfg=None, free_builders=0, target=None):
        super().__init__(parent)
        self.scrolls = scrolls
        self.path = path
        self.stop_early = stop_early
        self.cfg = cfg or {}
        self.free_builders = free_builders
        self.target = target

    def run(self):
        from emulator import adb
        from core.control import BotStopped

        try:
            templates = upgrades._load_building_templates()
            if not templates:
                self.status.emit(t('Capture at least one building name template first.'))
                return
            if self.target and not any(identity == self.target for identity, _, _ in templates):
                self.status.emit(t('The selected building template is unavailable.'))
                return
            if not self.path:
                from vision.vision import Vision

                vision = Vision()
            allowed = upgrades._allowed_types(self.cfg) if self.stop_early and not self.target else None
            reserve = int(self.cfg.get('AUTO_UPGRADE_KEEP_BUILDERS', 0) or 0)
            pages = matched_total = row_total = 0
            best_target_score = None
            for index in range(self.scrolls + 1):
                if self.isInterruptionRequested():
                    break
                if index:
                    adb.swipe(*upgrades.SCROLL, duration=500)
                    self.msleep(850)
                    if self.isInterruptionRequested():
                        break
                if self.path:
                    data = Path(self.path).read_bytes()
                    screen = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                else:
                    screen = adb.screenshot()
                if screen is None or screen.shape[:2] != (900, 1600):
                    self.status.emit(t('A 1600 × 900 screenshot is required.'))
                    return
                if not self.path:
                    close_region = fp.LEGACY_UPGRADE_TOOL_CLOSE_REGION
                    if not vision.match_template(screen, 'upgrade_menu_close', 0.8, region=close_region):
                        self.msleep(350)
                        screen = adb.screenshot()
                        if screen is None or screen.shape[:2] != (900, 1600):
                            self.status.emit(t('A 1600 × 900 screenshot is required.'))
                            return
                        if not vision.match_template(screen, 'upgrade_menu_close', 0.8, region=close_region):
                            self.status.emit(t('Build menu could not be identified on page {page}.')
                                             .format(page=index + 1))
                            return
                image, matched, rows, candidate, target_score = annotate_page(
                    screen, templates, allowed, self.target, self.cfg if self.stop_early else None)
                if target_score is not None:
                    best_target_score = target_score if best_target_score is None else max(best_target_score, target_score)
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                preview = QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888)
                self.page_ready.emit(preview.copy(), matched, rows)
                pages += 1
                matched_total += matched
                row_total += rows
                if self.isInterruptionRequested():
                    break
                if self.stop_early:
                    if self.free_builders <= reserve:
                        self.status.emit(t('No builders available after applying the reserve.'))
                        return
                    if candidate:
                        name, card = candidate
                        if self.path:
                            message = t('Page {page}: {name} meets the test conditions.')
                        else:
                            upgrades.tap_building_card(card)
                            message = t('Stopped on page {page} and tapped {name}.')
                        self.status.emit(message.format(page=pages, name=name))
                        return
            message = t('Scan stopped.') if self.isInterruptionRequested() else t('Scan finished.')
            if self.target and self.stop_early and not self.isInterruptionRequested():
                name = self.target[1]
                if matched_total:
                    self.status.emit(t('{name} matched, but no matching row had enough resources.').format(name=name))
                elif best_target_score is None:
                    self.status.emit(t('{name} was not the closest template on any scanned row.').format(name=name))
                elif best_target_score < upgrades.TEMPLATE_THRESHOLD:
                    self.status.emit(t('{name}: best score {score:.3f} is below the required {threshold:.2f}.')
                                     .format(name=name, score=best_target_score, threshold=upgrades.TEMPLATE_THRESHOLD))
                else:
                    self.status.emit(t('{name} matched ambiguously with another template.').format(name=name))
                return
            self.status.emit(f'{message} ' + t('{pages} pages, {matched}/{rows} rows matched (including repeated rows).')
                             .format(pages=pages, matched=matched_total, rows=row_total))
        except (BotStopped, Exception) as exc:
            self.status.emit(str(exc) or type(exc).__name__)


class UpgradeDebugDialog(QDialog):
    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.setWindowTitle(t('Test upgrade templates'))
        self.scan = None
        self.images = []
        self.cfg = cfg
        layout = QVBoxLayout(self)
        hint = QLabel(t('Open Build → Buildings & Heroes at the top of the list. Early stop taps the first eligible row without confirming the upgrade.'))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        controls = QHBoxLayout()
        self.scrolls = QSpinBox()
        self.scrolls.setRange(0, 30)
        self.scrolls.setValue(upgrades.MAX_SCROLLS)
        self.live_button = QPushButton(t('Scan emulator'))
        self.live_button.clicked.connect(lambda: self._start(self.scrolls.value()))
        self.file_button = QPushButton(t('Test screenshot'))
        self.file_button.clicked.connect(self._open_image)
        self.stop_button = QPushButton(t('Stop scan'))
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self._stop)
        controls.addWidget(QLabel(t('Scrolls')))
        controls.addWidget(self.scrolls)
        controls.addWidget(self.live_button)
        controls.addWidget(self.file_button)
        controls.addWidget(self.stop_button)
        layout.addLayout(controls)
        target_controls = QHBoxLayout()
        target_label = QLabel(t('Building to test'))
        self.target = QComboBox()
        self.target.addItem(t('Use current upgrade selection'))
        identities = sorted({identity for identity, _, _ in upgrades._load_building_templates()})
        for group, name in identities:
            self.target.addItem(f'{t(group.title())} / {name.replace("-", " ").title()}', (group, name))
        target_label.setBuddy(self.target)
        target_controls.addWidget(target_label)
        target_controls.addWidget(self.target, 1)
        layout.addLayout(target_controls)
        condition_controls = QHBoxLayout()
        builders_label = QLabel(t('Free builders to test'))
        self.free_builders = QSpinBox()
        self.free_builders.setRange(0, 9)
        builders_label.setBuddy(self.free_builders)
        self.stop_early = QCheckBox(t('Stop at the first affordable selected building'))
        self.stop_early.setChecked(True)
        condition_controls.addWidget(builders_label)
        condition_controls.addWidget(self.free_builders)
        condition_controls.addWidget(self.stop_early)
        condition_controls.addStretch()
        layout.addLayout(condition_controls)
        self.pages = QComboBox()
        self.pages.currentIndexChanged.connect(self._show_page)
        layout.addWidget(self.pages)
        self.preview = QLabel()
        self.preview.setFixedSize(730, 540)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.preview)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

    def _open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, t('Open screenshot'), '', 'Images (*.png *.jpg *.jpeg *.bmp)')
        if path:
            self._start(0, path)

    def _start(self, scrolls, path=None):
        self.images.clear()
        self.pages.clear()
        self.preview.clear()
        self.status.setText(t('Scanning upgrade rows…'))
        self.live_button.setEnabled(False)
        self.file_button.setEnabled(False)
        self.target.setEnabled(False)
        self.free_builders.setEnabled(False)
        self.stop_early.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.scan = _UpgradeScanThread(self, scrolls, path, self.stop_early.isChecked(), self.cfg,
                                       free_builders=self.free_builders.value(),
                                       target=tuple(self.target.currentData()) if self.target.currentIndex() > 0 else None)
        self.scan.page_ready.connect(self._add_page)
        self.scan.status.connect(self.status.setText)
        self.scan.finished.connect(self._finished)
        self.scan.start()

    def _add_page(self, image, matched, rows):
        self.images.append(image)
        label = ('Page {page} · {matched}/{rows} match the selected building' if self.target.currentIndex() > 0
                 else 'Page {page} · {matched}/{rows} matched')
        self.pages.addItem(t(label)
                           .format(page=len(self.images), matched=matched, rows=rows))
        self.pages.setCurrentIndex(len(self.images) - 1)

    def _show_page(self, index):
        if index >= 0:
            self.preview.setPixmap(QPixmap.fromImage(self.images[index]).scaled(
                self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def _finished(self):
        self.scan.deleteLater()
        self.scan = None
        self.live_button.setEnabled(True)
        self.file_button.setEnabled(True)
        self.target.setEnabled(True)
        self.free_builders.setEnabled(True)
        self.stop_early.setEnabled(True)
        self.stop_button.setEnabled(False)

    def _stop(self):
        if self.scan is not None:
            self.scan.requestInterruption()
            self.stop_button.setEnabled(False)
            self.status.setText(t('Stopping scan…'))

    def reject(self):
        if self.scan is not None:
            self._stop()
            return
        super().reject()
