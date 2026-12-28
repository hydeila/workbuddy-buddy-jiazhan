#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automate WorkBuddy's daily "BUDDY加油站" 100-point check-in on Windows.

The script drives the real WorkBuddy desktop app through Windows UI Automation
(pywinauto) for locating controls and pyautogui for clicking their coordinates.
It is intentionally idempotent: when today's 100 points were already claimed the
popup button reads "今日已领取" and the script returns already_claimed without
clicking anything.

Usage:
    python buddy_jiazhan.py            # claim today's 100 points
    python buddy_jiazhan.py --status   # only inspect balance + claim status
"""

from __future__ import annotations

import argparse
import ctypes
import json
import re
import sys
import time
from dataclasses import dataclass
from typing import Callable, Optional


def _enable_dpi_awareness() -> None:
    """Make UIA rectangles and pyautogui coordinates use physical pixels."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_enable_dpi_awareness()

try:
    import pyautogui
    from pywinauto import Desktop
except ImportError as exc:  # pragma: no cover
    sys.stderr.write(
        "Missing dependency: %s\n"
        "Install with: python -m pip install -r requirements.txt\n" % exc
    )
    raise SystemExit(2)

try:  # keep stdout UTF-8 even on GBK consoles
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

pyautogui.PAUSE = 0.12


@dataclass(frozen=True)
class Item:
    kind: str
    name: str
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    @property
    def center(self) -> tuple[int, int]:
        return ((self.left + self.right) // 2, (self.top + self.bottom) // 2)


@dataclass(frozen=True)
class Geom:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


# ---------------------------------------------------------------------------
# Window discovery and UIA snapshot
# ---------------------------------------------------------------------------

def find_main_window() -> tuple[object, Geom]:
    """Return the WorkBuddy Electron main window (title exactly 'WorkBuddy')."""
    desktop = Desktop(backend="uia")
    best: Optional[tuple[int, object, Geom]] = None
    for win in desktop.windows():
        try:
            if win.window_text() != "WorkBuddy":
                continue
            r = win.rectangle()
            area = (r.right - r.left) * (r.bottom - r.top)
            if area < 600 * 400:
                continue
            if best is None or area > best[0]:
                best = (area, win, Geom(r.left, r.top, r.right, r.bottom))
        except Exception:
            continue
    if best is None:
        raise RuntimeError(
            "未找到标题为 WorkBuddy 的桌面应用窗口。请先启动 WorkBuddy 桌面端并登录。"
        )
    return best[1], best[2]


def snapshot(win: object) -> list[Item]:
    """Read all visible UIA descendants of the WorkBuddy window."""
    items: list[Item] = []
    try:
        children = win.descendants()
    except Exception:
        return items
    for el in children:
        try:
            info = el.element_info
            r = info.rectangle
            if r.right <= r.left or r.bottom <= r.top:
                continue
            items.append(
                Item(
                    kind=info.control_type or "",
                    name=el.window_text() or "",
                    left=r.left,
                    top=r.top,
                    right=r.right,
                    bottom=r.bottom,
                )
            )
        except Exception:
            continue
    return items


def wait_for(
    win: object,
    predicate: Callable[[list[Item]], Optional[object]],
    timeout: float = 3.0,
    interval: float = 0.3,
) -> tuple[Optional[object], list[Item]]:
    deadline = time.time() + timeout
    items = snapshot(win)
    while True:
        value = predicate(items)
        if value:
            return value, items
        if time.time() >= deadline:
            return None, items
        time.sleep(interval)
        items = snapshot(win)


def click_item(item: Item) -> None:
    """Click the center of an element's rectangle on the main desktop."""
    x, y = item.center
    pyautogui.moveTo(x, y, duration=0.15)
    pyautogui.click(x, y)


def press_esc(times: int = 1) -> None:
    for _ in range(times):
        pyautogui.press("esc")
        time.sleep(0.25)


# ---------------------------------------------------------------------------
# Locators (relative to the WorkBuddy window geometry)
# ---------------------------------------------------------------------------

def find_balance_button(items: list[Item]) -> Optional[Item]:
    return next(
        (it for it in items if it.kind == "Button" and "积分余额" in it.name),
        None,
    )


def find_avatar(items: list[Item], g: Geom) -> Optional[Item]:
    """Bottom-left account MenuItem (e.g. 'hydeila hydeila')."""
    return next(
        (
            it
            for it in items
            if it.kind == "MenuItem"
            and it.left - g.left < int(g.width * 0.20)
            and it.top >= g.top + int(g.height * 0.80)
            and it.bottom <= g.bottom + 5
        ),
        None,
    )


def find_menu_buddy_text(items: list[Item], g: Geom) -> Optional[Item]:
    """The 'Buddy加油站' title Text inside the avatar menu (left side, ~48% h)."""
    return next(
        (
            it
            for it in items
            if it.kind == "Text"
            and it.name.strip() == "Buddy加油站"
            and it.width > 40
            and it.bottom < g.top + int(g.height * 0.75)
        ),
        None,
    )


def find_popup_title(items: list[Item], g: Geom) -> Optional[Item]:
    """The 'Buddy加油站' title Text inside the bottom-left promo popup."""
    return next(
        (
            it
            for it in items
            if it.kind == "Text"
            and it.name.strip() == "Buddy加油站"
            and it.width > 40
            and it.top >= g.top + int(g.height * 0.75)
        ),
        None,
    )


def find_popup_dot(items: list[Item], g: Geom) -> Optional[Item]:
    """Carousel dot Button whose accessible name is 'Buddy加油站'."""
    return next(
        (
            it
            for it in items
            if it.kind == "Button"
            and it.name.strip() == "Buddy加油站"
            and it.width <= 40
            and it.top >= g.top + int(g.height * 0.85)
        ),
        None,
    )


def find_claim_button(items: list[Item], g: Geom) -> Optional[Item]:
    """Action button of the bottom-left popup: 立即领取 / 今日已领取."""
    for it in items:
        if it.kind != "Button" or "领取" not in it.name or it.width < 50:
            continue
        if it.top < g.top + int(g.height * 0.84):
            continue
        if it.bottom > g.top + int(g.height * 0.96):
            continue
        if it.left < g.left + int(g.width * 0.05) or it.right > g.left + int(g.width * 0.40):
            continue
        return it
    return None


def parse_balance(button: Item) -> Optional[float]:
    m = re.search(r"积分余额\s*([0-9][0-9,]*(?:\.[0-9]+)?)", button.name)
    if not m:
        return None
    return float(m.group(1).replace(",", ""))


# ---------------------------------------------------------------------------
# UI workflows
# ---------------------------------------------------------------------------

def ensure_menu_open(win: object, g: Geom) -> list[Item]:
    items = snapshot(win)
    if find_balance_button(items):
        return items
    avatar = find_avatar(items, g)
    if avatar is None:
        raise RuntimeError("未在左下角找到头像入口（界面结构可能已变化）。")
    click_item(avatar)
    btn, items = wait_for(win, lambda its: find_balance_button(its), timeout=3.5)
    if btn is None:
        raise RuntimeError("点击头像后未出现头像菜单，请确认 WorkBuddy 窗口在前台。")
    return items


def inspect_popup(win: object, g: Geom, timeout: float = 4.0) -> tuple[Item, list[Item]]:
    """Locate the Buddy加油站 slide and its 领取 button; recover from carousel rotation."""
    deadline = time.time() + timeout
    dot_clicks = 0
    last_items: list[Item] = []
    while True:
        items = snapshot(win)
        last_items = items
        title = find_popup_title(items, g)
        button = find_claim_button(items, g)
        if title is not None and button is not None:
            return button, items
        if title is None:
            dot = find_popup_dot(items, g)
            if dot is not None and dot_clicks < 2:
                click_item(dot)
                dot_clicks += 1
                time.sleep(0.6)
                continue
        if time.time() > deadline:
            raise RuntimeError(
                "已打开「Buddy加油站」小窗，但未定位到领取按钮（小窗可能已自动轮播到其他活动）。"
            )
        time.sleep(0.3)


def open_buddy_popup(win: object, g: Geom) -> tuple[Item, list[Item]]:
    """Open avatar menu -> click the 'Buddy加油站' text -> return popup action button."""
    last_error: Optional[Exception] = None
    for _ in range(2):
        try:
            items = ensure_menu_open(win, g)
            buddy = find_menu_buddy_text(items, g)
            if buddy is None:
                time.sleep(0.4)
                items = snapshot(win)
                buddy = find_menu_buddy_text(items, g)
            if buddy is None:
                raise RuntimeError("头像菜单中未找到「Buddy加油站」入口。")
            # Important: click the Text itself (left half). Clicking the center of
            # the whole row would hit the nested「去邀约」link and open a browser.
            click_item(buddy)
            return inspect_popup(win, g)
        except Exception as exc:  # retry once after closing overlays
            last_error = exc
            press_esc(2)
            time.sleep(0.5)
    raise last_error if last_error else RuntimeError("无法打开 Buddy加油站小窗")


def read_current_balance(win: object, g: Geom) -> float:
    items = ensure_menu_open(win, g)
    button = find_balance_button(items)
    if button is None:
        raise RuntimeError("未能读取积分余额。")
    value = parse_balance(button)
    if value is None:
        raise RuntimeError("未能解析积分余额：%r" % button.name)
    return value


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def run(win: object, g: Geom, status_only: bool, screenshot: Optional[str]) -> dict:
    win.set_focus()
    time.sleep(0.5)

    if status_only:
        items = ensure_menu_open(win, g)
        balance = parse_balance(find_balance_button(items))
        button, _ = open_buddy_popup(win, g)
        name = button.name.strip()
        claimed = "已领取" in name
        press_esc(2)
        return {
            "ok": True,
            "action": "status",
            "status": "already_claimed" if claimed else "claimable",
            "balance": balance,
            "button": name,
        }

    items = ensure_menu_open(win, g)
    balance_before = parse_balance(find_balance_button(items))
    button, _ = open_buddy_popup(win, g)
    button_before = button.name.strip()

    if "已领取" in button_before:
        press_esc(2)
        return {
            "ok": True,
            "action": "claim",
            "status": "already_claimed",
            "balance_before": balance_before,
            "balance_after": balance_before,
            "delta": 0.0,
            "button_before": button_before,
            "message": "今日 100 积分已领取过，无需重复点击。",
        }

    # Claimable: the button currently reads 立即领取 (or similar without 已领取).
    click_item(button)

    toast_seen = False
    button_after: Optional[str] = None
    balance_after: Optional[float] = None
    deadline = time.time() + 3.2
    shot_taken = False
    while time.time() < deadline:
        if screenshot and not shot_taken:
            try:
                pyautogui.screenshot().save(screenshot)
                shot_taken = True
            except Exception:
                pass
        items = snapshot(win)
        if any(
            it.kind in ("Text", "Button") and it.name.strip() == "领取成功"
            for it in items
        ):
            toast_seen = True
        if any(it.kind == "Button" and "积分余额" in it.name for it in items):
            break
        time.sleep(0.25)

    # Verify landing: reopen avatar menu and compare balance (claim adds +100,
    # net of a few points that may be consumed by the running conversation).
    time.sleep(0.8)
    try:
        items = ensure_menu_open(win, g)
        btn = find_balance_button(items)
        if btn is not None:
            balance_after = parse_balance(btn)
    except Exception:
        pass

    delta = None
    if balance_before is not None and balance_after is not None:
        delta = round(balance_after - balance_before, 2)

    verified_by_balance = delta is not None and delta >= 50
    verified = verified_by_balance or toast_seen

    # Extra confirmation from the popup state (今日已领取) when balance is ambiguous.
    if not verified:
        try:
            press_esc(2)
            time.sleep(0.4)
            btn2, _ = open_buddy_popup(win, g)
            button_after = btn2.name.strip()
            verified = "已领取" in button_after
        except Exception:
            pass
    elif balance_after is not None:
        # Best effort: capture post-claim button state for the report.
        try:
            press_esc(2)
            time.sleep(0.4)
            btn2, _ = open_buddy_popup(win, g)
            button_after = btn2.name.strip()
        except Exception:
            pass

    press_esc(2)

    result = {
        "ok": verified,
        "action": "claim",
        "status": "claimed" if verified else "clicked_unverified",
        "balance_before": balance_before,
        "balance_after": balance_after,
        "delta": delta,
        "button_before": button_before,
        "button_after": button_after,
        "toast_seen": toast_seen,
        "message": (
            "已点击「立即领取」，BUDDY 加油站 100 积分领取成功。"
            if verified
            else "已点击领取按钮，但未能确认到账，请查看 WorkBuddy 界面或稍后重试。"
        ),
    }
    if screenshot:
        result["screenshot"] = screenshot
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="WorkBuddy BUDDY加油站每日100积分自动领取（Windows UI 自动化）"
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="只查询积分余额与今日领取状态，不点击领取",
    )
    parser.add_argument(
        "--screenshot",
        metavar="PATH",
        help="可选：领取后保存一张截图用于核验",
    )
    args = parser.parse_args()

    try:
        win, geom = find_main_window()
        result = run(win, geom, args.status, args.screenshot)
    except Exception as exc:
        try:
            press_esc(1)
        except Exception:
            pass
        result = {"ok": False, "status": "error", "error": str(exc)}

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
