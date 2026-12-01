# 更新日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [Unreleased]

### Added
- `campusauth scan`：自动检测当前 Wi-Fi、是否被劫持、门户厂商，并生成草稿预设
- `campusauth setup` 首次运行自动扫描，并据此预填网卡 / SSID / 前缀
- **免安装打包**：`packaging/build.ps1` + `packaging/campusauth.spec` 可产出单文件
  `campusauth.exe`，目标机器不需要安装 Python；`release.yml` 打 tag 时自动发布
- 打包版双击运行时显示中文菜单（初始化 / 认证 / 状态 / 体检 / 装自启），跑完停住不闪退
- 华为 / 城市热点适配器（等待真实抓包）
- macOS launchd 自启动

### Changed
- 开机自启的命令统一由 `service.daemon_command()` 生成：源码运行仍是
  `python -m campusauth daemon`，打包后自动变成 `campusauth.exe daemon`
- 内置预设目录改为"`sys._MEIPASS` → exe 同级 → 源码目录"依次查找，打包后仍能读到学校预设
- 开源前脱敏：预设、文档与测试 fixture 里的真实 Wi-Fi 名、门户内网 IP、本机 IP、设备 MAC
  全部换成示例值（`CampusNet-*` / `10.0.0.x` / `aa:bb:cc:00:11:22`）

## [0.1.1] - 2026-12-01

### Fixed
- **普通用户装不上开机自启**：`schtasks /create /sc ONLOGON` 需要管理员权限，非管理员会得到
  「拒绝访问」（真实用户反馈）。现在 `install-service` 在计划任务被拒时自动退回
  「启动文件夹 + 隐藏窗口 VBS」，无需任何权限即可开机自启；`uninstall-service` 两条路都清理，
  `status` / `doctor` 会报告当前实际用的是哪一种

## [0.1.0] - 2026-12-01

### Added
- 深澜 Srun 适配器：`/PortalJsonAction.do` 取门户配置、`/quickauth.do` 登录、支持 authByRas RSA 模式
- 锐捷 ePortal 适配器（实验性）
- generic 配置化适配器：TOML 描述请求即可适配新学校
- 204 探测，支持 302 与 200+JS 两种网关劫持形态
- Wi-Fi 自动连接（Windows netsh / Linux nmcli），支持 SSID 列表 + 前缀自动发现
- 认证后二次确认，避免"接口成功但网络未恢复"的假成功
- 守护进程：20 秒巡检，失败 5→60 秒指数退避
- 凭据安全：Windows DPAPI、Linux 0600、环境变量覆盖
- 开机自启：Windows 计划任务 / Linux systemd 用户服务
- 内置学校预设与 `_template.toml`
- 20 个离线单元测试与 GitHub Actions CI
