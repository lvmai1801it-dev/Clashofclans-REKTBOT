"""Kiểm tra kho đầy, port nguyên logic MyBot isGoldFull / isElixirFull / isDarkElixirFull.

Nguồn:
  MyBot.run -> COCBot/functions/Village/isGoldFull.au3
  MyBot.run -> COCBot/functions/Village/isElixirFull.au3
  MyBot.run -> COCBot/functions/Village/isDarkElixirFull.au3

Vì sao dùng cách này thay vì đo tỉ lệ thanh:
  AutoIt kiểm ĐÚNG 2 pixel (một sáng ở đỉnh thanh, một tối ở vạch giới hạn).
  Thanh đầy thì cả hai pixel đều đạt. Đây là cách cộng đồng MyBot hiệu chỉnh
  suốt 10 năm trên mọi màn hình / mọi bản game — chính xác hơn việc đo chiều
  dài phần tô màu bằng HSV (dễ sai khi có hiệu ứng, shield, hoặc màu sự kiện).

Logic "sticky" (dính) của AutoIt:
  Khi đã từng thấy đầy, nó KHÔNG tắt ngay — chỉ tắt khi tài nguyên tụt dưới
  ngưỡng resume. Nhờ vậy bot không nhảy qua nhảy lại giữa "đầy" và "chưa đầy"
  khi thanh dao động quanh vạch.

  isGoldFull:
      If pixel(light) And pixel(dark) Then
          full = True
      ElseIf full Then                              ; đã từng đầy
          If current >= resumeThreshold Then full = True
          Else                                full = False
      EndIf
"""

from __future__ import annotations

import pixel_checks as pc

# Tên entry trong pixel_checks.PIXEL_CHECKS
_LIGHT_DARK = {
    "gold": ("main_storage_gold_full_light", "main_storage_gold_full"),
    "elixir": ("main_storage_elixir_full_light", "main_storage_elixir_full"),
    "dark": ("main_storage_dark_full_light", "main_storage_dark_full"),
}

# $aVillageHasDarkElixir — làng có hầm Dark Elixir không
_DARK_PRESENT = "village_has_dark_elixir"


class StorageState:
    """Trạng thái đầy kho, giữ cờ sticky giống $g_abFullStorage của AutoIt."""

    def __init__(self) -> None:
        self.full = {"gold": False, "elixir": False, "dark": False}
        # Ngưỡng resume: khi đã đầy, còn >= ngưỡng này thì vẫn coi là đầy.
        # AutoIt dùng $g_aiResumeAttackLoot do người dùng đặt; mặc định 0 = tắt.
        self.resume = {"gold": 0, "elixir": 0, "dark": 0}

    def set_resume(self, gold: int = 0, elixir: int = 0, dark: int = 0) -> None:
        self.resume = {"gold": int(gold), "elixir": int(elixir), "dark": int(dark)}

    def is_full(self, screen, resource: str, current: int | None = None) -> bool:
        """Trả về True nếu kho của `resource` đầy.

        screen  : numpy BGR
        resource: 'gold' | 'elixir' | 'dark'
        current : số tài nguyên hiện có (để áp ngưỡng resume), có thể None
        """
        if resource not in _LIGHT_DARK:
            return False

        # isDarkElixirFull: làng không có hầm DE thì bỏ qua hẳn
        if resource == "dark" and not pc.check_pixel(screen, _DARK_PRESENT):
            return False

        light_key, dark_key = _LIGHT_DARK[resource]
        if pc.check_pixel(screen, light_key) and pc.check_pixel(screen, dark_key):
            self.full[resource] = True
            return True

        if self.full[resource]:
            threshold = self.resume.get(resource, 0)
            if current is None or int(current) >= int(threshold):
                # vẫn coi là đầy (Almost Full) như AutoIt
                return True
            self.full[resource] = False
        return False

    def all_full(self, screen, gold=None, elixir=None, dark=None) -> dict:
        """Kiểm cả 3 tài nguyên, trả dict {name: bool} như AutoIt's aStoragesFull."""
        values = {"gold": gold, "elixir": elixir, "dark": dark}
        return {name: self.is_full(screen, name, values.get(name)) for name in values}

    def reset(self) -> None:
        for name in self.full:
            self.full[name] = False


# Tiện dụng: kiểm nhanh không cần giữ trạng thái sticky
def is_loot_full_now(screen) -> dict:
    """Kiểm đầy kho tức thời (không sticky) — dùng khi chỉ cần đọc 1 lần."""
    result = {}
    for name, (light_key, dark_key) in _LIGHT_DARK.items():
        if name == "dark" and not pc.check_pixel(screen, _DARK_PRESENT):
            result[name] = False
            continue
        result[name] = (pc.check_pixel(screen, light_key)
                        and pc.check_pixel(screen, dark_key))
    return result


# ==========================================================================
# LÀNG PHỤ (Builder Base)
# ==========================================================================
# PrepareAttackBB.au3:16-34 — CheckBBGoldStorageFull / CheckBBElixirStorageFull
# Khác làng chính: chỉ kiểm 1 pixel (không cặp light/dark) và KHÔNG có cờ sticky.
# Toạ độ và màu lấy nguyên từ PrepareAttackBB.au3:17 và :27.

_BB_FULL_KEY = {
    "gold": "bb_gold_full",       # (650, 29, 0xE7C00D, 10)
    "elixir": "bb_elixir_full",   # (650, 66, 0x8027FF, 10)
}


def is_bb_gold_full(screen) -> bool:
    """CheckBBGoldStorageFull — kho vàng làng phụ đầy chưa."""
    return pc.check_pixel(screen, _BB_FULL_KEY["gold"])


def is_bb_elixir_full(screen) -> bool:
    """CheckBBElixirStorageFull — kho elixir làng phụ đầy chưa."""
    return pc.check_pixel(screen, _BB_FULL_KEY["elixir"])


def is_bb_full_now(screen) -> dict:
    """Kiểm cả hai kho làng phụ. BB không có dark elixir."""
    return {
        "gold": is_bb_gold_full(screen),
        "elixir": is_bb_elixir_full(screen),
    }


def is_on_builder_base(screen) -> bool:
    """Đang ở làng phụ không — IsMainPageBuilderBase dùng pixel 844,65."""
    return pc.check_pixel(screen, "is_on_builder_base")
