# 新手导读：怎么真正吃透这个项目

> 目标：不是"能跑起来"，而是能在面试里讲清楚每个设计选择，并且敢改它。

## 0. 先建立三个直觉

1. **校园网认证不是"登录网站"，是"网关放行"**。  
   你连上 Wi-Fi 后，网关先给你一个内网地址，但只允许访问认证服务器；认证成功后网关才把你加入放行名单。
2. **HTTP 302 是线索**。未认证时访问任何 http 网站，网关会用 302（或一段自动跳转的 HTML）把你送到认证页，URL 里带着 `wlanuserip`、`wlanacname`、`mac` 这些"这次会话的身份证"。
3. **登录请求就是普通 HTTP**。打开浏览器 F12 → Network，点一次登录，你看到的那条请求，就是这个项目要复刻的东西。

## 1. 运行一次，看到现象

```powershell
python -m campusauth detect     # 看状态：online / captive / offline
python -m campusauth status     # 看配置、Wi-Fi、密码来源、自启动
python -m campusauth doctor     # 体检
```

`detect` 打印的 `state` 就是第 0 节说的三种状态；`captive` 时会打印门户地址和参数。

## 2. 按依赖顺序读代码（约 2 小时）

| 顺序 | 文件 | 读的时候问自己 |
|---|---|---|
| 1 | `campusauth/http.py` | 为什么要禁止自动跟随 302？Cookie 有什么用？ |
| 2 | `campusauth/detect.py` | 204 为什么能判断在线？302 和 200+JS 两种劫持怎么处理？ |
| 3 | `campusauth/config.py` | 配置为什么不用 YAML？密码为什么不在这里？ |
| 4 | `campusauth/credentials.py` | DPAPI 保护的是什么？文件拷走会怎样？ |
| 5 | `campusauth/adapters/base.py` | `Protocol` 和 `dataclass` 各解决什么问题？ |
| 6 | `campusauth/adapters/srun.py` | 请求参数从哪来？`code=0` 为什么不够？ |
| 7 | `campusauth/runner.py` | 为什么登录后还要再探测？退避为什么上限 60 秒？ |
| 8 | `campusauth/wifi.py` | 169.254 开头的 IP 意味着什么？ |
| 9 | `campusauth/cli.py` | 子命令怎么组织？退出码 0/1/2 的区别？ |
| 10 | `campusauth/service/windows.py` | 计划任务为什么比"开机自启文件夹"可靠？ |
| 11 | `tests/` | 哪些测试用了真实抓包？哪些是纯逻辑？ |

## 3. 五个必须能讲清楚的概念

1. **Captive Portal（强制门户）**：网关劫持未认证流量，把浏览器引到认证页。
2. **204 探测**：`generate_204` 本来就该返回空 204；如果返回 302/HTML，说明被劫持。
3. **适配器模式**：把"变化的部分"（厂商协议）隔离在接口后面，新增学校不改核心逻辑。
4. **幂等 + 退避**：守护进程每 20 秒跑一次同样的检查，失败指数退避，避免把学校认证服务器打爆。
5. **假成功**：接口返回 `code=0` 不代表网络可用，必须二次确认。这一点最能体现工程思维。

## 4. 动手练习（从易到难）

1. 把 `interval_seconds` 改成 10，观察日志频率。
2. 用 `campusauth detect` 抓一份你学校的 `captive` 输出，试着写一个 `presets/<学校>.toml`。
3. 读 `tests/test_srun.py`，把 `PORTAL_URL` 里的 IP 改掉，看哪些断言会失败、为什么。
4. 给 `wifi.py` 加一个 macOS 分支（提示：`networksetup -setairportnetwork`）。
5. 给 `generic` 适配器加一个"先 GET 拿 token，再 POST 登录"的两步流程。
6. 把守护进程改造成"网络状态变化时才检查"（提示：Windows 的 `NetworkChange` 事件或轮询 ARP 表）。

## 5. 面试怎么讲（STAR）

- **S（情境）**：学校校园网每次关机都要重新认证，不同学校门户还不一样，市面脚本只支持单一学校。
- **T（任务）**：做一个跨学校、能开机自愈、安全保存凭据的工具，并开源。
- **A（行动）**：
  - 用浏览器抓包 + JS 逆向，还原了深澜门户的三段式协议（跳转参数 → PortalJsonAction 配置 → quickauth 登录）；
  - 抽象出"探测 / 适配器 / 预设"三层，深澜、锐捷、自定义三种实现；
  - 处理了 302 与 200+JS 两种劫持形态、GBK 编码、DPAPI 凭据、认证后二次确认、指数退避；
  - 写了 35 个离线单测（真实抓包做 fixture）和 GitHub Actions CI。
- **R（结果）**：本机实测掉线后 10 秒内自动恢复；新增学校只需 TOML 配置；代码 MIT 开源。

## 6. 简历上怎么写

> **campus-auth｜通用校园网自动认证工具（Python，开源）**  
> - 逆向深澜/锐捷 Portal 协议，抽象出"探测-适配器-预设"三层架构，支持多厂商门户与零代码适配新学校；  
> - 解决开机 Wi-Fi 不自动连接、认证接口假成功、GBK 编码、凭据安全存储（DPAPI）等工程问题；  
> - 35 个离线单元测试 + GitHub Actions CI，MIT 开源。

关键词：**协议逆向、适配器模式、幂等守护、安全存储、CI**。这几个词面试官都爱问，而且你都能展开讲。

## 7. 发布到 GitHub 的检查清单

- [ ] `pytest` 全绿、`ruff check .` 无告警
- [x] README 里的占位符已填成本仓库地址（`H-400/campus-auth`），fork 后记得改成自己的
- [ ] `LICENSE` 里的版权人当前是匿名署名 `campusauth contributors`，想署真名再改
- [ ] 确认仓库里没有个人痕迹：宿舍 SSID（预设已脱敏）、本机绝对路径、真实账号
- [ ] 仓库 About 填一句话 + topics：`campus-network` `captive-portal` `srun` `python`
- [ ] 开一次真实的 GitHub Actions，确认徽章变绿
- [ ] 打 tag `v0.1.0`，写 Release notes（`release.yml` 会自动挂上免安装 exe）
- [ ] 把 `docs/learning-guide.md` 里的 STAR 讲法练到能脱稿
