# 安全说明

## 密码与凭据

| 平台 | 存储方式 | 说明 |
|---|---|---|
| Windows | DPAPI（`CryptProtectData`） | 密文绑定当前 Windows 用户，文件被复制到别的账户/机器都无法解密 |
| Linux / macOS | `~/.config/campusauth/credentials.dat`，权限 0600 | **不是加密**，只限制同机其他用户读取 |
| 所有平台 | 环境变量 `CAMPUSAUTH_PASSWORD` | 优先级最高，适合临时/CI 使用，不落盘 |

- 密码不会写入 `config.toml`，不会出现在日志里。
- 适配器只向 `portal_base`（门户）发送凭据，不发送到任何第三方地址。
- 深澜部分门户把密码放在 GET 查询串里，这是门户设计问题；本工具不会把完整登录 URL 写进日志。

## 网络行为

本工具只做三件事：

1. 访问探测地址（默认 `connect.rom.miui.com/generate_204` 等）判断是否被劫持；
2. 访问门户地址获取配置、提交登录；
3. 连接配置里列出的 Wi-Fi。

不做端口扫描、不抓包、不上传数据、不修改系统代理。

## 报告漏洞

请不要在公开 issue 里贴真实密码或学号。  
通过 GitHub Security Advisory（仓库 → Security → Report a vulnerability）私下报告，或在 issue 里只描述复现步骤。

## 已知限制

- Linux 的凭据文件不是加密的；
- 门户如果是明文 HTTP，密码在局域网内以明文传输；
- 本项目不验证门户服务器证书（内网 IP 通常无证书）。
