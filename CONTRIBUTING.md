# 贡献指南

## 分支模型（为什么这么分）

| 分支 | 作用 | 规则 |
|---|---|---|
| `main` | 可发布的稳定版本 | 只接受 PR 合并，CI 必须绿，受保护 |
| `dev` | 日常集成分支 | 功能 PR 先合到这里，攒够一批再发版 |
| `feature/<scope>` | 单个功能，例：`feature/ruijie-adapter` | 从 `dev` 切出，PR 回 `dev` |
| `fix/<scope>` | 单个修复，例：`fix/gbk-decode` | 从 `dev` 切出，紧急修复可从 `main` 切 |
| `release/vX.Y.Z` | 发版准备（改版本号、CHANGELOG） | 从 `dev` 切出，合回 `main` 并打 tag |
| `preset/<school>` | 新增学校预设 | 可直接回 `main`，改动小、独立 |

为什么不只用 `main`：这个项目会不断收到"某某学校"的预设，`dev` 可以先把实验性适配器、未验证的预设攒着，
`main` 始终保持"至少作者验证过"的状态。

## 提交信息（Conventional Commits）

```
feat(srun): 支持 authByRas 的 RSA 登录
fix(wifi): 169.254 地址时不要误判为已连接
docs(preset): 补充 XX 大学抓包说明
test(detect): 增加 200+JS 劫持用例
```

类型：`feat` `fix` `docs` `test` `refactor` `chore` `ci`。

## 提 PR 前

- [ ] `pytest` 全绿
- [ ] `ruff check .` 无告警
- [ ] 新增逻辑有对应单测（离线，不要访问真实网络）
- [ ] 新增学校预设已脱敏（删掉账号、密码、真实 IP 可打码）
- [ ] 改了用户可见行为，同步更新 README / docs
- [ ] 动了 `cli.py` 的入口、自启动命令或资源路径，跑一次 `packaging\build.ps1` 确认打包版还能用
      （源码能跑不代表打包能跑，见 [docs/packaging.md](docs/packaging.md)）

## 新增学校预设

见 [docs/adding-a-school.md](docs/adding-a-school.md)。预设 PR 请在描述里贴：

1. `campusauth detect` 的输出（IP 打码）；
2. 门户厂商与适配器；
3. 测试结果（`campusauth login` 成功截图或日志）。

## 新增适配器

1. `campusauth/adapters/<vendor>.py` 实现 `login()`；
2. `adapters/__init__.py` 注册；
3. `tests/test_<vendor>.py` 用假响应覆盖成功/失败；
4. 在 README 支持矩阵里加一行，并标注验证状态（已实测 / 实验性）。

## 代码风格

- 行宽 100，`ruff` 管格式与 lint；
- 公开函数写 docstring，说明"为什么"而不是"做了什么"；
- 不引入运行时第三方依赖（见 `docs/design-decisions.md`）。
