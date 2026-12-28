# workbuddy-buddy-jiazhan

> WorkBuddy Skill：自动领取 WorkBuddy 桌面端「BUDDY加油站」每日 100 积分。  
> 点左下角头像 → 点头像菜单里的「Buddy加油站」→ 在左下角弹出小窗里点「立即领取」，并核对到账。

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## ✨ 特性

- **真实 GUI 操作**：走 Windows UI Automation（`pywinauto`）读取控件名称与矩形，再用 `pyautogui` 点击；不调未公开接口、不读取/上传 token、不绕过登录。
- **不写死坐标**：按控件相对窗口的几何位置定位，窗口移动或分辨率不同也能工作。
- **幂等安全**：按钮显示「今日已领取」时直接返回 `already_claimed`，绝不重复点击。
- **能抗轮播**：底部小窗是会自动轮播的活动卡片；脚本抢在轮播前读取，若已切走会自动点 `Buddy加油站` 圆点切回。
- **领取后可验证**：结合绿色「领取成功」、按钮变为「今日已领取」、以及积分余额净增（约 +100，扣除会话实时消耗）三重校验。
- **JSON 输出**：方便 Agent / 自动化任务直接消费，退出码区分成功与异常。

## 📦 安装

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

需要 Windows + Python 3.9 及以上，并确保 **WorkBuddy 桌面端已启动、已登录、窗口可见**。

### 2. 安装为 WorkBuddy Skill（可选）

把仓库克隆到用户技能目录即可被 WorkBuddy 识别：

```powershell
git clone https://github.com/hydeila/workbuddy-buddy-jiazhan.git "$env:USERPROFILE\.workbuddy\skills\workbuddy-buddy-jiazhan"
```

之后对 WorkBuddy 说「领取BUDDY加油站积分」或「领今日100积分」即可触发。

## 🚀 使用

```bash
# 领取今日 100 积分（今日已领则自动跳过）
python scripts/buddy_jiazhan.py

# 只查询余额与今日领取状态，不点击领取
python scripts/buddy_jiazhan.py --status

# 领取并在触发瞬间留一张截图用于核验
python scripts/buddy_jiazhan.py --screenshot claim.png
```

### 输出示例

领取成功：

```json
{
  "ok": true,
  "action": "claim",
  "status": "claimed",
  "balance_before": 1774.24,
  "balance_after": 1874.1,
  "delta": 99.86,
  "button_before": "立即领取",
  "button_after": "今日已领取",
  "toast_seen": true,
  "message": "已点击「立即领取」，BUDDY 加油站 100 积分领取成功。"
}
```

今日已领（幂等跳过）：

```json
{
  "ok": true,
  "action": "claim",
  "status": "already_claimed",
  "balance_before": 1866.18,
  "balance_after": 1866.18,
  "delta": 0.0,
  "button_before": "今日已领取",
  "message": "今日 100 积分已领取过，无需重复点击。"
}
```

查询模式（实测输出）：

```json
{
  "ok": true,
  "action": "status",
  "status": "already_claimed",
  "balance": 1851.14,
  "button": "今日已领取"
}
```

## 🧭 工作流程

```
查找标题为 WorkBuddy 的桌面窗口
        │
        ▼
点击左下角头像 MenuItem（UIA 名称形如「hydeila hydeila」）
        │
        ▼
读取菜单中的 Button「积分余额 x,xxx.xx 刷新 购买积分」
        │
        ▼
点击菜单里 Text「Buddy加油站」的左侧标题区域
        │
        ▼
左下角弹出活动小窗（自动轮播）
  ┌─────┴──────────────────────────┐
  │ Button「今日已领取」            │ Button「立即领取」
  │ → 幂等返回 already_claimed      │ → 点击矩形中心
  └────────────────────────────────┘        │
                                             ▼
                         绿色「领取成功」Toast、回到首页
                                             │
                                             ▼
                   重新打开头像菜单核对余额 / 弹窗按钮变为「今日已领取」
```

## 🗺️ 实测界面元素（WorkBuddy 5.13.2 · 1920×1080）

| 元素 | UIA 特征 | 实测坐标 (L,T,R,B) |
|------|----------|--------------------|
| 左下角头像 | `MenuItem` `hydeila hydeila` | (70, 960, 304, 1010) |
| 积分余额 | `Button` `积分余额 1,869.54 刷新 购买积分` | (312, 338, 529, 446) |
| 菜单项标题 | `Text` `Buddy加油站` | (133, 484, 236, 508) |
| 菜单项整行（⚠️ 勿点中心） | `Button` `Buddy加油站 去邀约 最高得 650 积分/人` | (91, 476, 529, 556) |
| 弹窗标题 | `Text` `Buddy加油站` | (93, 822, 201, 847) |
| 弹窗按钮 | `Button` `立即领取` / `今日已领取` | (283, 901, 376, 932) |
| 轮播圆点 | `Button` `Buddy加油站` 等小点 | 约 y=926~932 |

更完整的状态流、时间线与调试命令见 [`references/ui-map.md`](references/ui-map.md)。

## ⚠️ 避坑记录

1. **别用隔离虚拟桌面**：`workbuddy-computer-use` 的独立桌面与用户主桌面是分开的，截图只会看到 Windows 首次设置界面「你即将完成电脑设置」，看不到已打开的 WorkBuddy。直接在**本机同一会话**用 Python `pywinauto` + `pyautogui` 即可。
2. **别点菜单整行按钮的中心**：中心落在嵌套的「去邀约」上，会打开浏览器邀请页。要点左侧 `Text 'Buddy加油站'`。
3. **弹窗打开后动作要快**：小窗会自动轮播到「年终回望」「邀好友赚积分」等卡片，隔几秒再点可能点到别的活动按钮；脚本会先确认标题为 `Buddy加油站`，轮播走了就点圆点切回。
4. **余额不是精确 +100**：对话运行本身会实时消耗少量积分，实测净增约 +98；脚本以 `delta >= 50` / Toast / 按钮状态综合判定。
5. **别用 PowerShell `Add-Type` 编译 C#**：可能被安全策略拦截，统一走 Python。

## ❓ 常见问题

**为什么显示 `ok: false` / `clicked_unverified`？**  
先看 WorkBuddy 界面是否有「领取成功」；再运行 `--status`，若返回 `already_claimed` 说明已经领到了。仍失败时检查窗口是否在前台、是否有其它弹窗遮挡左下角。

**会重复领取吗？**  
不会。已领取时按钮文案为「今日已领取」，脚本不会点击并返回 `already_claimed`。

**支持 macOS 吗？**  
目前只支持 Windows（依赖 `pywinauto` 的 UIA 后端）。

**WorkBuddy 升级后界面变了怎么办？**  
运行 `python scripts/buddy_jiazhan.py --status` 查看返回的 `button` 字段或用 `references/ui-map.md` 中的调试脚本列出新控件名，调整 `scripts/buddy_jiazhan.py` 中的定位/文案匹配即可。

## 📌 免责声明

本项目为个人自动化脚本，与 WorkBuddy 官方无关。「BUDDY加油站」的活动规则、积分数量与 UI 可能随时调整；请遵守软件服务条款，因使用本脚本产生的任何后果由使用者自行承担。

## 📄 License

[MIT](LICENSE) © 2026 hydeila
