# 如何适配一所新学校

> 90% 的学校不需要写代码：找到门户类型，写一个 TOML 预设就行。

## 第 1 步：制造"未认证"状态

1. 断开再连上校园 Wi-Fi（或者等它掉线）。
2. **先别登录**，打开 `http://neverssl.com` 或 `http://connect.rom.miui.com/generate_204`。
3. 浏览器会跳到认证页，地址栏就是线索，例如：

```
http://10.0.0.1/portal.do?wlanuserip=10.0.0.66&wlanacname=AC-NORTH&mac=e0:...&vlan=2406
```

> 如果跳转很快，按 F12 → Network → 勾选 Preserve log，再刷新。

## 第 2 步：判断厂商

| 看到什么 | 大概率是 |
|---|---|
| 地址里有 `quickauth.do`、请求过 `PortalJsonAction.do` | 深澜 Srun |
| 地址里有 `/eportal/`、返回 `dr1003({...})` | 锐捷 ePortal |
| 其他 | 用 generic |

不确定就跑：

```bash
python -m campusauth detect
```

它会打印门户地址、参数和猜测的厂商。

## 第 3 步：抓登录请求

1. F12 → Network → 过滤 `Fetch/XHR`。
2. 输入账号密码，点登录。
3. 找到那条"登录成功前发出"的请求，右键 → **Copy as cURL**。
4. 从 cURL 里抄出：请求方法（GET/POST）、URL、参数名。

**脱敏**：把真实账号、密码、IP 换成占位符，别把密码提交到 GitHub。

## 第 4 步：写预设

内置预设放在 `campusauth/presets/`，用户自己的放：

- Windows：`%APPDATA%\campusauth\presets\<学校>.toml`
- Linux：`~/.config/campusauth/presets/<学校>.toml`

### 情况 A：深澜 / 锐捷

```toml
name = "某某大学"
adapter = "srun"          # 或 "ruijie"
portal_base = ""          # 留空自动发现
default_userid = ""

[network]
interface = "WLAN"
profiles = ["Campus-WiFi", "Campus-WiFi-5G"]
match = "Campus-WiFi"
```

然后 `campusauth setup` 里选这个预设，跑 `campusauth login` 验证。

### 情况 B：其他协议（generic）

```toml
name = "某某学院"
adapter = "generic"

[adapter_options]
method = "POST"
login_url = "{portal_base}/login"
[adapter_options.fields]
username = "{userid}"
password = "{password}"
ip = "{wlanuserip}"
mac = "{mac}"
[adapter_options.success]
json_path = "code"
equals = "0"
```

可用变量：`{portal_base} {userid} {password} {wlanuserip} {wlanacname} {wlanacip} {mac} {vlan} {ssid} {version}`。

如果成功判据不是 JSON（比如返回一段 HTML），用：

```toml
[adapter_options.success]
regex = "登录成功|success"
```

## 第 5 步：验证

```bash
python -m campusauth detect        # 应该显示 captive
python -m campusauth login         # 应该成功并确认在线
```

如果失败，看日志 `~/.config/campusauth/campusauth.log`：

- `门户拒绝: xxx` → 参数或密码问题，对照抓包逐个字段检查；
- `响应不是 JSON` → 成功判据不对，改用 regex；
- `没有拿到门户地址` → 在配置里显式填 `portal_base`。

## 第 6 步：提交 PR

1. 把预设加到 `campusauth/presets/<学校简写>.toml`（记得脱敏）。
2. 跑 `pytest` 和 `ruff check .`。
3. PR 标题：`feat(preset): 某某大学 (srun)`。
4. 描述里写：门户厂商、使用的适配器、`detect` 的输出（打码）、测试结果。

## 遇到不认识的新协议？

在 `campusauth/adapters/` 新建 `your_vendor.py`，实现：

```python
class YourVendorAdapter:
    name = "your_vendor"

    def login(self, session, portal, account, *, options=None):
        ...
        return LoginResult(ok=True, code="0", message="ok")
```

然后在 `adapters/__init__.py` 注册，加一个用假响应的单测（参考 `tests/test_srun.py`）。
