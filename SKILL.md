---
name: workbuddy-buddy-jiazhan
description: 当用户要求在 WorkBuddy 桌面应用中领取「BUDDY加油站」每日 100 积分时使用此技能（触发词：领取BUDDY加油站积分、Buddy加油站领积分、每日领100积分、WorkBuddy领积分、积分加油站、每日积分领取）。适用于 Windows 桌面端，通过 UI Automation 定位左下角头像、头像菜单与底部弹窗，点击「立即领取」并核对「领取成功」/「今日已领取」与积分余额，重复运行幂等安全。
agent_created: true
---

# WorkBuddy BUDDY加油站每日 100 积分

## 何时使用

在 Windows 上，用户要求领取 WorkBuddy 桌面应用里「BUDDY加油站」的每日 100 积分、查询今天是否已领取、或想自动化这一操作时，使用本技能。只对已启动并登录的 WorkBuddy 桌面端界面操作，不读取 token、不调用未公开接口、不绕过登录或风控。

## 前置条件

- Windows 桌面端 WorkBuddy 已启动、已登录，且窗口可见（标题为 `WorkBuddy`）。
- Python 3.9+，已安装依赖：`python -m pip install -r requirements.txt`（`pywinauto`、`pyautogui`、`pillow`）。
- 执行脚本的 Python 进程必须与 WorkBuddy 在同一个用户桌面会话（本机普通终端即可）。不要使用 `workbuddy-computer-use` 的隔离虚拟桌面：它是另一块桌面，初始显示 Windows 首次设置界面，看不到用户已打开的 WorkBuddy。

## 快速开始

在技能根目录执行（或使用绝对路径指向 `scripts/buddy_jiazhan.py`）：

```bash
python -m pip install -r requirements.txt
python scripts/buddy_jiazhan.py
```

- 领取：直接运行，脚本会检查今日状态；可领取则点击「立即领取」，已领取则直接返回 `already_claimed`，不会重复点击。
- 只查询不领取：`python scripts/buddy_jiazhan.py --status`
- 领取时留证截图：`python scripts/buddy_jiazhan.py --screenshot claim.png`

脚本始终向 stdout 输出一个 JSON 对象（UTF-8），退出码 0 表示已领取/今日已领取/查询成功，1 表示异常或未能确认。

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

已领取时返回 `"status": "already_claimed"`，`delta` 为 0，余额为当前余额。

## 脚本执行的流程

1. 通过 `pywinauto` 的 `uia` 后端枚举顶层窗口，取标题严格等于 `WorkBuddy`、面积最大的 Electron 主窗口（类名 `Chrome_WidgetWin_1`），`set_focus()` 并等待界面稳定。
2. 在 UIA 树中找左下角头像：`control_type == "MenuItem"`，位于窗口左侧 20%、底部 20% 区域（实测名称为 `hydeila hydeila` 这类昵称重复两次）。用 `pyautogui` 点击其矩形中心。
3. 等 `Button` 名称包含 `积分余额` 出现（如 `积分余额 1,866.18 刷新 购买积分`），用正则解析余额；同时确认菜单已打开。
4. 点击菜单里的 `Text` 控件 `Buddy加油站`（仅左侧标题文字，宽约 100px）。**不要**点击整行 `Button 'Buddy加油站 去邀约 最高得 650 积分/人'` 的中心，否则会命中嵌套的「去邀约」并在浏览器打开邀请页。
5. 底部弹出小窗后，在 2~3 秒内读取弹窗：标题 `Text` 为 `Buddy加油站`（下方有 `每日可领`、`100`、`积分，有效期为领取之日起1个月`），操作按钮位于弹窗右下，名称是 `立即领取` 或 `今日已领取`。小窗是会自动轮播的活动卡片；若已轮播走，脚本会点击轮播圆点 `Button 'Buddy加油站'`（宽约 16px）切回，最多重试 2 次。
6. 若按钮为「今日已领取」：不点击，返回 `already_claimed`。若为「立即领取」：点击其矩形中心，等待约 2~3 秒观察绿色「领取成功」提示，随后脚本重新打开头像菜单读取新余额，并再次查看弹窗按钮状态作为二次确认。
7. 校验到账：`delta >= 50`（领取 +100，扣除对话实时消耗后通常约 +95~100）或看到「领取成功」或按钮变为「今日已领取」，任一成立即判成功。最后按 `Esc` 关闭菜单/弹窗，保持界面整洁。

## 关键界面事实（WorkBuddy 5.13.2 实测）

| 元素 | UIA 特征 | 实测位置（窗口 60,0–1860,1020 下） |
|------|----------|--------------------------------------|
| 左下角头像 | `MenuItem`，名称是 `<昵称> <昵称>` | 矩形约 (70,960)–(304,1010) |
| 积分余额 | 头像菜单内的 `Button`，名称 `积分余额 1,869.54 刷新 购买积分` | 菜单卡片左上 |
| 菜单项 Buddy加油站 | `Text` 名称 `Buddy加油站`，宽约 103px；整行 `Button` 名称含 `去邀约 最高得 650 积分/人` | 标题约 (133,484)–(236,508) |
| 弹窗标题 | 底部 `Text` 名称 `Buddy加油站` | 约 (93,822)–(201,847) |
| 弹窗操作按钮 | `Button` 名称 `立即领取` 或 `今日已领取` | 约 (283,901)–(376,932) |
| 轮播圆点 | 多个小 `Button`，名称如 `Buddy加油站`、`活动通知`、`成长计划`，宽 5~16px | 约 y=926~932 |
| 弹窗关闭 | `Button` 名称 `关闭` | 约 (358,819)–(378,840) |

完整实测坐标与时间线见 `references/ui-map.md`。脚本不使用硬编码坐标点击，而是根据 UIA 矩形相对窗口几何定位，因此对窗口位置、分辨率、DPI 缩放更稳。

## 避坑指南

- **不要用隔离虚拟桌面**：`workbuddy-computer-use` 的独立桌面与本机桌面是分开的，截图只会看到 Windows 首次设置“你即将完成电脑设置”，无法操作用户已打开的 WorkBuddy。直接用本机 Python `pywinauto` + `pyautogui`（同会话即可），无需 `gui_setup_permission`。
- **不要用 PowerShell `Add-Type` 编译 C#**：当前环境会以安全策略拦截；鼠标键盘操作统一交给 Python。
- **不要点头像菜单整行按钮的中心**：中心落在「去邀约」上，会打开浏览器邀请页。要点左侧 `Text 'Buddy加油站'` 的中心。若误触，按 `Ctrl+W` 关闭新开的标签页并重新 `set_focus()` WorkBuddy 即可。
- **弹窗是自动轮播的**：打开后动作要快（脚本在 1 秒内读完），不要先等待或先截图再点击；手动操作若发现小窗变成「年终回望」「邀好友赚积分」等其他卡片，点击底部 `Buddy加油站` 圆点或从头像重新进入。
- **幂等**：按钮显示「今日已领取」时绝对不要再点；脚本据此直接返回。
- **余额是动态的**：本对话运行本身会消耗少量积分，领取后净增可能略小于 100，不要因不是精确 +100 而判定失败。
- 脚本运行期间不要同时操作键鼠，避免抢焦点导致点击偏移。

## 故障排除

| 现象 | 原因 | 处理 |
|------|------|------|
| `未找到标题为 WorkBuddy 的桌面应用窗口` | 应用未启动/最小化到托盘/标题被改 | 启动并登录 WorkBuddy，确认任务栏有 WorkBuddy 窗口 |
| `点击头像后未出现头像菜单` | 窗口未在前台或坐标被其他窗口遮挡 | 先把 WorkBuddy 切到前台再运行；检查是否有弹窗遮挡左下角 |
| `未定位到领取按钮` | 小窗轮播走了或按钮文案升级 | 重跑 `--status`；或打开 `references/ui-map.md` 按 UIA 名称核对新文案并调整定位逻辑 |
| `ModuleNotFoundError: pywinauto/pyautogui` | 缺依赖 | `python -m pip install -r requirements.txt` |
| 点击「Buddy加油站」打开了浏览器邀请页 | 点到了整行按钮中心 | 关闭新标签，改为点击 `Text 'Buddy加油站'` 的中心 |
| 领取后核对显示 `clicked_unverified` | 界面跳转慢或消耗波动 | 查看界面是否有「领取成功」；重跑 `--status`，若为 `already_claimed` 即已成功 |

## 文件说明

- `scripts/buddy_jiazhan.py`：定位、点击、校验的完整实现，含 `--status` / `--screenshot`。
- `requirements.txt`：Python 依赖。
- `references/ui-map.md`：实测 UIA 结构、坐标、状态流与调试命令。
- `README.md`、`LICENSE`：仓库说明与 MIT 许可。
