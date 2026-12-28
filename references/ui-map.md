# BUDDY加油站 UI 地图（WorkBuddy 5.13.2 · Windows · 实测）

测试环境：Windows，屏幕 1920×1080，WorkBuddy 桌面端 5.13.2，Electron 窗口标题 `WorkBuddy`，类名 `Chrome_WidgetWin_1`，实测窗口矩形 `(60, 0)–(1860, 1020)`。不同窗口位置/缩放时坐标会变，但 UIA 控件名称与相对层级基本一致；脚本按相对窗口几何定位，不依赖下方绝对坐标。

## 1. 主窗口 UIA 摘要

- `pywinauto.Desktop(backend="uia").windows()` 可枚举到顶层 `Window`/`Pane`；Electron 主窗口 `window_text() == "WorkBuddy"`，面积约 1800×1020。窗口切换/弹窗动画瞬间可能出现第二个同名临时元素，脚本取面积最大者。
- `win.descendants()` 约 170+ 个元素，耗时 0.5~0.8 秒/次；对每个元素取 `element_info.control_type`、`window_text()`、`element_info.rectangle`。
- 聊天正文也会出现在 UIA 树（`Document` 名称很长），筛选时限定 `control_type`、精确名称与区域，避免把聊天里提到的「领取成功」当成提示。

## 2. 元素清单

| 状态 | control_type | 名称（示例） | 矩形 (L,T,R,B) |
|------|--------------|--------------|----------------|
| 常驻左下角 | MenuItem | `hydeila hydeila`（昵称重复两次，随账号变化） | (70, 960, 304, 1010) |
| 头像菜单 | Button | `套餐 体验版 升级套餐` | (91, 338, 308, 446) |
| 头像菜单 | Button | `积分余额 1,869.54 刷新 购买积分` | (312, 338, 529, 446) |
| 头像菜单 | Button（整行） | `Buddy加油站 去邀约 最高得 650 积分/人` | (91, 476, 529, 556) |
| 头像菜单 | Text（标题） | `Buddy加油站` | (133, 484, 236, 508) |
| 头像菜单 | Text | `最高得 650 积分/人` | (357, 524, 497, 547) |
| 头像菜单 | Button | `成长计划 连登抽取 Buddy 周边` | (91, 558, 529, 599) |
| 弹窗（活动卡） | Text | `Buddy加油站` | (93, 822, 201, 847) |
| 弹窗（活动卡） | Text | `每日可领 `、`100`、` 积分，有效期为领取之日起1个月` | 约 (93, 846)–(361, 897) |
| 弹窗（操作按钮） | Button | 可领取：`立即领取`；领取后：`今日已领取` | (283, 901, 376, 932) |
| 弹窗（关闭） | Button | `关闭` | (358, 819, 378, 840) |
| 轮播圆点 | Button | `Buddy加油站` / `活动通知` / `成长计划` 等 | 宽 5~16px，约 y=926~932 |
| 侧栏最近会话 | Button | `领取BUDDY加油站积分` | (75, 437, 394, 477)，注意与弹窗无关 |

> 注意：菜单整行 `Button` 的矩形中心约 (310, 516)，已落入「去邀约」区域。点击它会打开浏览器邀请页（`workbuddy.cn/events/invite...`）。应点击 `Text 'Buddy加油站'` 的矩形中心约 (185, 496)。

## 3. 状态流

```
启动/任意页面
  │ 点击头像 MenuItem
  ▼
头像菜单展开（出现 Button '积分余额 ...'）
  │ 点击 Text 'Buddy加油站' (左侧标题)
  ▼
底部弹窗：活动卡片轮播（第一张通常是 Buddy加油站）
  ├─ Button '今日已领取' → 今日已领，stop（幂等）
  └─ Button '立即领取'   → 点击中心
          │ ~1~2s：出现绿色 Toast「领取成功」，主区域回到首页
          ▼
     再次点击头像 → 菜单里余额 +~100（扣实时消耗后净增约 95~100）
     再次打开 Buddy加油站 → 按钮变为 '今日已领取'
```

- 领取成功后主区域会切回首页（新建任务页），这是正常现象，不是失败。
- 弹窗是活动轮播：如果不操作，几秒后可能切到「年终回望，结伴奔赴 2027」或「邀好友赚积分」等卡片，操作按钮名称也变为「立即创作」「去邀约」。此时点击 `Button 'Buddy加油站'` 小圆点可切回（或按 Esc 后从头像重进）。
- 实测积分变化：1,776.4 → 点击前菜单 1,774.24 → 领取后 1,872.27（约 +98，边领边被本次会话消耗）；回查时 1,869.54 → 1,867.34 → 1,866.18 → 1,851.14 随时间减少，均为正常消耗。

## 4. 时间线（2026-12-28 实测）

| 时间 | 事件 |
|------|------|
| 18:10 任务开始 | WorkBuddy 桌面端已打开；`workbuddy-computer-use` 隔离桌面显示 Windows 首次设置，改用本机 Python |
| 首次点击头像 | `pyautogui.click(95, 985)` 打开菜单，菜单出现「Buddy加油站」入口 |
| 点击菜单项 | `pyautogui.click(190, 496)` 打开底部弹窗，按钮「立即领取」显示于 (338, 920) 附近 |
| 轮播踩坑 | 隔了几秒再点 (338, 920) 时卡片已轮播为其他活动，点到了别的按钮；教训是弹窗打开后 2~3 秒内完成点击，或先确认弹窗标题为 Buddy加油站 |
| 同脚本内连点 | 点 Buddy加油站 → 等 1.0s → 点 (338, 920)，截图确认弹窗为 Buddy加油站且按钮「立即领取」 |
| 领取成功 | 约 1~2s 后左下出现绿色 Toast「领取成功」，主区域回首页，菜单余额由 1,774.24 涨到 1,872.27 |
| 18:19~18:26 脚本化 | UIA 复测：头像菜单出现 `Button '今日已领取'`，`python scripts/buddy_jiazhan.py --status` 返回 `already_claimed` + 余额，验证幂等路径 |

## 5. 调试命令

```python
# 列出 WorkBuddy 窗口及关键元素（只读）
python - <<'PY'
from pywinauto import Desktop
d = Desktop(backend="uia")
for w in d.windows():
    if w.window_text() == "WorkBuddy":
        for e in w.descendants():
            i = e.element_info; r = i.rectangle; t = e.window_text()
            if r.right > r.left and any(k in t for k in ("Buddy", "积分", "领取", "套餐")):
                print(i.control_type, repr(t)[:90], (r.left, r.top, r.right, r.bottom))
PY
```

- 只读查询：`python scripts/buddy_jiazhan.py --status`
- 如需人工目视确认，可在领取中加 `--screenshot claim.png`，或在弹窗打开瞬间用 `PIL.ImageGrab.grab().crop((60, 780, 520, 960)).save("popup.png")`。
