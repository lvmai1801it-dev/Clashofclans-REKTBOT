"""Cac phep kiem pixel trang thai man hinh, port tu MyBot ScreenCoordinates.au3.

Nguon: MyBot.run -> COCBot/functions/Config/ScreenCoordinates.au3 (90 entry co mau)

Cach AutoIt lam:
    _CheckPixel($aSomeName)  -> so mau tai (x, y) voi mau ky vong, sai so <= tol

Uu diem so voi template matching:
  * 1 lan GetPixel, khong crop/resize/correlate -> micro giay thay vi mili giay
  * khong phu thuoc file PNG template
  * 10 nam cong dong MyBot da hieu chinh tung mau

Nhuoc diem: mau de lech khi Supercell doi giao dien -> phai cap nhat tay.
Vi vay dung ket hop: pixel mau cho cau hoi nhanh, template cho cau hoi kho.

OFFSET: MyBot cong $g_iBottomOffsetY (=60) va $g_iMidOffsetY (=30) vao truc Y.
Da cong san vao tung toa do duoi day, nen dung truc tiep screen[y, x].
"""

from __future__ import annotations

import numpy as np

from fixed_points import (
    PIXEL_BOTTOM_OFFSET_Y as BOTTOM_OFFSET_Y,
    PIXEL_MID_OFFSET_Y as MID_OFFSET_Y,
    PIXEL_CHECKS,
)


# (x, y, rgb, tolerance) â€” rgb la so nguyen 0xRRGGBB nhu AutoIt


def _rgb(pixel_bgr):
    """BGR (nhu OpenCV) -> 0xRRGGBB (nhu AutoIt)."""
    b, g, r = int(pixel_bgr[0]), int(pixel_bgr[1]), int(pixel_bgr[2])
    return (r << 16) | (g << 8) | b


def check_pixel(screen, key, capture=None):
    """Kiem tra 1 pixel theo entry trong PIXEL_CHECKS.

    Tuong duong _CheckPixel($aName) cua AutoIt: so tung kenh mau voi
    sai so <= tolerance (AutoIt dung _ColorCheck).

    screen : numpy BGR ca khung hinh
    key    : khoa trong PIXEL_CHECKS
    Tra ve True/False. False neu khong co entry hoac toa do ngoai anh.
    """
    spec = PIXEL_CHECKS.get(key)
    if spec is None or screen is None:
        return False
    x, y, rgb, tol = spec
    h, w = screen.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        return False
    b, g, r = (int(v) for v in screen[y, x][:3])
    er = abs(r - ((rgb >> 16) & 0xFF))
    eg = abs(g - ((rgb >> 8) & 0xFF))
    eb = abs(b - (rgb & 0xFF))
    return er <= tol and eg <= tol and eb <= tol


def pixel_distance(screen, key):
    """Sai so lon nhat giua mau thuc va mau ky vong (None neu khong co entry).

    Dung de hieu chinh: gia tri cang nho cang gan mau goc.
    """
    spec = PIXEL_CHECKS.get(key)
    if spec is None or screen is None:
        return None
    x, y, rgb, _tol = spec
    h, w = screen.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        return None
    b, g, r = (int(v) for v in screen[y, x][:3])
    er = abs(r - ((rgb >> 16) & 0xFF))
    eg = abs(g - ((rgb >> 8) & 0xFF))
    eb = abs(b - (rgb & 0xFF))
    return max(er, eg, eb)


def check_all(screen):
    """Tra ve dict {key: True/False} cho moi entry â€” de do tim mau lech."""
    return {k: check_pixel(screen, k) for k in PIXEL_CHECKS}
