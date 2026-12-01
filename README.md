# campusauth · 校园网自动认证

> 开机自动连上校园 Wi-Fi、自动通过认证门户，掉线自动重连。  
> 不绑定某一所学校：内置深澜（Srun）适配器，锐捷（ePortal）实验支持，其余学校可用配置适配，新增学校不需要改代码。

[![CI](https://github.com/H-400/campus-auth/actions/workflows/ci.yml/badge.svg)](https://github.com/H-400/campus-auth/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

---

## 这个项目解决什么问题

高校校园网几乎都是 **Portal 认证**：连上 Wi-Fi 后不认证就上不了网，每次关机/长时间离线后都要重新登录一遍。不同学校用的门户厂商还不一样（深澜、锐捷、华为、城市热点……），所以网上流传的脚本通常只能用于一所学校。

`campusauth` 把这些差异抽象成 **探测 + 适配器 + 预设** 三层：

- **探测**：用 204 探测地址判断"真在线 / 被网关劫持 / 完全离线"，并解析跳转 URL 里的认证参数；
- **适配器**：不同厂商的登录协议（`srun` / `ruijie` / 自定义 `generic`）；
- **预设**：每所学校的门窗地址、Wi-Fi 名称、特殊参数，放在 `campusauth/presets/*.toml`，用户也可以自己加。

## 首次安装：它是怎么知道连哪个网、认证哪个账号的？

这是设计上最容易被问的问题，答案是**三件事来源不同**：

| 信息 | 从哪来 | 能不能自动 |
|---|---|---|
| **认证哪个账号/密码** | 只能由用户在 `setup` 里输入 | ❌ 永远不猜、不爬、不复用别人的 |
| **连哪个 Wi-Fi** | 预设里的 `profiles`；没有预设就扫描当前 SSID 生成草稿；再不行 setup 里手填 | ✅ 能自动 |
| **认证哪个门户** | 运行时探测被网关劫持后的跳转地址，每次现算 | ✅ 能自动 |

首次安装的完整流程：

```text
pipx install campusauth
campusauth setup
  ├─ 自动扫描：当前 Wi-Fi / 是否被劫持 / 门户地址 / 厂商（并写一份草稿预设）
  ├─ 确认或修改：预设、网卡、Wi-Fi 名称（支持前缀自动发现同系列 SSID）
  └─ 输入账号 + 密码（密码直接进 DPAPI，不落明文）
campusauth login        # 验证一次
campusauth install-service
```

如果 `setup` 时你正好已经在线，扫描不到门户也没关系：运行时每次都会重新探测；也可以在配置里写死 `portal.base`。

账号密码**不会**参与自动检测——工具没有任何办法"知道"你的密码，也不应该知道别人怎么输密码。

## 支持矩阵

| 门户 | 适配器 | 状态 | 说明 |
|---|---|---|---|
| 深澜 Srun（`/quickauth.do`、`PortalJsonAction.do`） | `srun` | ✅ 已实测 | 作者学校的真实门户，含 RSA 加密模式 |
| 锐捷 ePortal（`/eportal/portal/login`） | `ruijie` | 🧪 实验性 | 按公开协议实现，未在真实学校验证 |
| 任意 HTTP 表单/JSON 登录 | `generic` | ✅ 可用 | 用 TOML 描述请求，零代码适配 |
| 华为 / 城市热点 / 其他 | — | 🗺 规划中 | 欢迎带抓包来提 PR |

没有你的学校？看 [如何适配一所新学校](docs/adding-a-school.md)，通常 10 分钟、不需要写代码。

## 工作原理

```mermaid
flowchart LR
    A[开机/登录 Windows] --> B[计划任务启动守护进程]
    B --> C{Wi-Fi 连上了吗}
    C -- 没有 --> D[按预设列表 netsh/nmcli 连接]
    C -- 有 --> E[204 探测]
    D --> E
    E -- 204 --> F[在线, 继续巡检]
    E -- 302/跳转页 --> G[解析门户地址与认证参数]
    G --> H[选择适配器]
    H --> I[调用登录接口]
    I -- code=0 --> J[轮询确认真正上线]
    I -- 失败 --> K[退避重试]
    J --> F
    F --> L[每 20 秒重复]
    K --> L
```

关键点：**认证接口返回成功 ≠ 网络立刻可用**。本项目在登录后会真的再探测一次（默认最多等 20 秒），避免"日志说成功、其实还断着"的假象。

## 快速开始

### 不想装 Python：下载打包好的 exe

如果你（或者你想帮忙配的同学）电脑上**没有 Python、也不打算装**，用打包版：

1. 到 [Releases](https://github.com/H-400/campus-auth/releases) 下载 `campusauth.exe`（单文件，自带运行环境）；
2. 双击 → 菜单里选 `1` 初始化（填账号密码、确认 Wi-Fi）→ 选 `2` 验证一次 → 选 `6` 装开机自启；
3. 之后开机就会自动认证，不用再打开它。

细节（体积、杀软误报、文件夹模式、自己构建）见 [打包与分发](docs/packaging.md)。

### Windows（推荐用普通 PowerShell，不需要管理员）

```powershell
# 1. 安装（需要 Python 3.11+；没有的话先 winget install Python.Python.3.12）
pipx install campusauth        # 或者：pip install campusauth

# 2. 初始化：选学校预设 / 填账号密码 / 填 Wi-Fi 名（结束时会问是否立即验证）
campusauth setup

# 3. 如果不验证，也可以手动执行一次
campusauth login

# 4. 安装开机自启（计划任务，登录后 20 秒启动）
#    普通用户跑 schtasks 会被「拒绝访问」，此时会自动改用启动文件夹方式，效果相同
campusauth install-service

# 5. 随时体检
campusauth doctor
```

### Linux

```bash
pipx install campusauth
campusauth setup
campusauth login
campusauth install-service     # 写入 systemd 用户服务
systemctl --user status campusauth
```

### 从源码运行（开发/贡献）

```bash
git clone https://github.com/H-400/campus-auth
cd campus-auth
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m campusauth detect
```

## 配置长什么样

`campusauth setup` 会生成（Windows 在 `%APPDATA%\campusauth\config.toml`）：

```toml
[account]
userid = "2025000001"

[portal]
base = ""            # 留空 = 跟随网关跳转自动发现
adapter = "auto"     # auto / srun / ruijie / generic
preset = "gdaib"     # presets/ 里的学校配置

[network]
interface = "WLAN"
profiles = ["CampusNet-A-5G", "CampusNet-B-5G"]
match = "CampusNet-"  # 自动发现所有同系列 SSID（含 2.4G）

[service]
interval_seconds = 20
timeout_seconds = 8
```

密码**不在**这里，见下一节。

## 密码是怎么存的

| 系统 | 方案 | 安全性 |
|---|---|---|
| Windows | DPAPI `CryptProtectData` | 密文只有当前 Windows 用户能解；文件被拷走也没用 |
| Linux / macOS | 0600 权限文件 | 只防其他用户读取，**不是加密** |
| 任意系统 | 环境变量 `CAMPUSAUTH_PASSWORD` | 适合 CI/临时使用，不落盘 |

注意：校园门户本身可能是 HTTP 明文（不少学校就是这样），所以密码在局域网内以明文传输——这是学校门户的问题，不是本工具能修的。详见 [SECURITY.md](SECURITY.md)。

## 命令一览

| 命令 | 作用 |
|---|---|
| `campusauth setup` | 交互式初始化 |
| `campusauth detect` | 探测在线状态、门户地址、猜测厂商 |
| `campusauth status` | 配置 / Wi-Fi / 连通性 / 自启动状态 |
| `campusauth login` | 立刻认证一次（登录后轮询确认） |
| `campusauth daemon` | 常驻守护，掉线自动认证（开机任务调用它） |
| `campusauth connect-wifi` | 只连 Wi-Fi，不认证 |
| `campusauth doctor` | 自检并给出修复建议 |
| `campusauth install-service` / `uninstall-service` | 安装/卸载开机自启 |

## 目录结构

```
campusauth/
├── campusauth/
│   ├── cli.py            # 命令行入口（setup/status/daemon/...）
│   ├── config.py         # 配置读写（TOML）
│   ├── credentials.py    # 密码存储（DPAPI / 0600）
│   ├── http.py           # 极简 HTTP 会话（Cookie、禁跟随 302、GBK 解码）
│   ├── detect.py         # 204 探测 + 门户参数解析 + 厂商识别
│   ├── wifi.py           # netsh/nmcli 连 Wi-Fi
│   ├── runner.py         # 编排：探测 → 连 Wi-Fi → 登录 → 确认
│   ├── presets.py        # 学校预设加载（内置 + 用户目录覆盖）
│   ├── rsa.py            # PKCS#1 v1.5（部分深澜门户需要）
│   ├── adapters/         # srun / ruijie / generic 适配器
│   ├── service/          # Windows 计划任务 / Linux systemd
│   └── presets/          # 学校预设 TOML
├── docs/                 # 架构、新手指南、加学校、设计取舍、FAQ
├── packaging/            # 打包成免安装 exe（PyInstaller 配置 + 构建脚本 + 使用说明）
└── tests/                # 单元测试（全部离线，用真实抓包做 fixture）
```

## 文档

- [架构说明](docs/architecture.md) — 每个模块为什么长这样
- [新手导读](docs/learning-guide.md) — 如果你是代码小白，从这里开始
- [适配新学校](docs/adding-a-school.md) — 抓包 → 写预设 → 提交 PR
- [设计取舍](docs/design-decisions.md) — 为什么不用第三方库、为什么是守护进程
- [打包与分发](docs/packaging.md) — 怎么出"对方不用装 Python"的 exe
- [常见问题](docs/faq.md)

## 路线图

- [ ] 华为 / 城市热点适配器（需要真实抓包）
- [ ] macOS launchd 自启
- [ ] `campusauth scan`：自动扫描本机能否找到未认证门户
- [ ] Web UI / 托盘图标
- [ ] 多账号（实验室 + 宿舍）

## 贡献

欢迎提交你学校的预设（脱敏后的抓包即可），见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可与免责

MIT。仅用于**你本人账号**在你被授权使用的校园网络上的自动化登录；请遵守学校网络管理规定。见 [DISCLAIMER.md](DISCLAIMER.md)。
