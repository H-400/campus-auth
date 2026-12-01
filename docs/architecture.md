# 架构说明

## 一句话

> 探测（detect）告诉我"现在是什么状态、门户在哪"，Wi-Fi（wifi）保证链路通，
> 适配器（adapters）负责"按学校的协议登录"，编排（runner）把这三步串起来，
> 命令行（cli）和自启动（service）只是外壳。

## 分层与依赖方向

```
cli.py ──► runner.py ──► detect.py
  │            │ ├──► wifi.py
  │            │ ├──► adapters/（srun | ruijie | generic）
  │            │ └──► presets.py
  │            └──► config.py / credentials.py / http.py
  ├──► onboarding.py（首次安装：扫描环境、生成草稿预设）
  └──► service/（windows | linux）
```

依赖只向下，不反向：`detect` 不知道适配器存在，适配器不知道 CLI 存在。这样测试可以只测中间层。

## 一次自动认证的完整时序

1. `campusauth daemon` 启动，读 `config.toml` 和 DPAPI 里的密码。
2. `runner.ensure_online()`：
   1. `detect.probe()` 依次访问探测地址（默认 `generate_204`）：
      - `204` → 已在线，返回；
      - `3xx + Location` → 解析出 `PortalContext`（门户根地址 + `wlanuserip` 等参数）；
      - `200 + location.replace(...)` → 国内网关常见的"劫持页"，从 HTML 里挖 URL；
      - 全失败 → 判定离线。
   2. 离线时 `wifi.ensure_wifi()`：按 `profiles` + `match` 自动发现校园 SSID，逐个 `netsh wlan connect`，直到拿到非 169.254 的 IP。
   3. 再探测一次，已在线就结束。
   4. `detect.detect_vendor()` 判断厂商，`adapters.get_adapter()` 取适配器。
   5. 适配器登录，返回 `LoginResult(ok, code, message, detail)`。
   6. **确认阶段**：每 2 秒探测一次，最多 20 秒，直到 204。认证接口成功但网络没恢复时记为失败，交给重试。
3. 守护循环：成功则 20 秒后再查；失败按 5→10→…→60 秒退避。

## 关键数据结构

```python
PortalContext(base_url, raw_url, params, source)   # 门户上下文
ProbeResult(state, detail, portal)                 # online / captive / offline
Account(userid, password)                          # 凭据
LoginResult(ok, code, message, detail, raw, extra) # 适配器结果
Outcome(ok, action, detail)                        # 一次 ensure_online 的结果
```

这些都用 `dataclass`，好处是 IDE 有补全、测试好构造、日志好打印。

## 为什么适配器是"协议 + 预设分离"

- 适配器里只有**协议逻辑**（怎么拼参数、怎么判断成功），对所有使用该厂商的学校都一样；
- 预设里只有**学校差异**（门户地址、Wi-Fi 名、特殊参数），改预设不用改代码；
- 用户可以在 `~/.config/campusauth/presets/` 放同名预设覆盖内置版本，升级不冲突。

## 错误处理

| 情况 | 表现 |
|---|---|
| 没有配置/密码 | 退出码 2，提示先 setup |
| 探测全失败 | 先尝试连 Wi-Fi，再判定 offline |
| 适配器抛异常 | 转成 `Outcome(ok=False)`，不把栈甩给用户 |
| 登录被拒 | 保留门户返回的 message（如"密码错误"） |
| 登录成功但没网 | 明确记录"未恢复"，避免假成功 |

## 安全模型

- 密码：Windows DPAPI；Linux 0600；环境变量优先。
- 日志：不打印密码，不打印完整登录 URL。
- 网络：只访问 `portal.base` 和探测地址，不做端口扫描、不发凭据到其他域。

## 扩展点

- 新厂商：`adapters/<name>.py` 实现 `login()`，注册到 `adapters/__init__.py`。
- 新自启动方式：`service/<os>.py` 实现 `install/uninstall/describe`。
- 新探测策略：`detect.probe()` 里加判定规则，并在 fixture 里加样本。
