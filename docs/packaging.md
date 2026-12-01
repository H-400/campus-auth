# 打包：让同学不装 Python 也能用

## 为什么要打包

`pipx install campusauth` 很好，但它默认对方**已经装好 Python 3.11+**。现实情况是：
大部分同学没有 Python，看到 `winget install` 就已经放弃了。campusauth 本身零第三方依赖，
所有逻辑都在标准库里，所以完全适合直接打成一个自带解释器的 exe：

| 分发方式 | 对方要装什么 | 适合谁 |
|---|---|---|
| `pipx install campusauth` | Python 3.11+ | 有开发环境的人、macOS/Linux 用户 |
| `campusauth.exe` | **什么都不用装** | 同学、只想要"双击能用"的人 |
| `campusauth.exe` + 文件夹 | 什么都不用装（启动更快） | 同上，但愿意收一个压缩包 |

## 一条命令构建（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

产物：`dist\campusauth.exe` + `dist\使用说明.txt`。

脚本干的事：建一个干净的 `.build\venv` → 装 PyInstaller → 按 `packaging/campusauth.spec`
打包 → 抽查 `--version` / `--help` → 把使用说明一起放进 `dist\`。

想要"文件夹 + exe"（启动更快、被杀软误杀的概率更低）：

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -OneDir
```

产物是 `dist\campusauth\`，分发时要整个文件夹一起打包。

> 构建机需要 Python 3.11+，**运行 exe 的人不需要**。

手动构建（等价）：

```powershell
python -m pip install pyinstaller
python -m PyInstaller packaging\campusauth.spec --noconfirm
```

## 打包后行为不变的部分

- 配置文件位置：`%APPDATA%\campusauth\`（可用 `CAMPUSAUTH_CONFIG` 覆盖）；
- 密码存储：还是 DPAPI，密文只对当前 Windows 用户可解；
- 学校预设：`campusauth/presets/*.toml` 被当作数据文件打进包里，用户仍可在
  `%APPDATA%\campusauth\presets\` 放同名文件覆盖；
- 所有命令：`setup / login / status / doctor / detect / daemon / install-service ...`
  都照旧可以当参数传给 exe，例如 `campusauth.exe status`。

## 为了让打包版能跑，代码里改了什么

这几处是"源码能跑、打包就废"的典型坑，已经在代码里处理：

1. **开机自启的命令**（`campusauth/service/__init__.py`）
   源码运行是 `python -m campusauth daemon`；打包后 `sys.executable` 就是 exe 本身，
   再拼 `-m campusauth` 会变成非法参数。现在统一由 `daemon_command()` 判断
   `sys.frozen` 后生成，Windows 计划任务和 Linux systemd 都用它。

2. **预设目录**（`campusauth/presets.py`）
   源码里用 `Path(__file__).parent / "presets"` 定位；打包后文件被解到 `sys._MEIPASS`，
   所以改成"`_MEIPASS` → exe 同级 → 源码目录"依次查找。

3. **入口脚本**（`packaging/entry.py`）
   `campusauth/__main__.py` 用的是相对导入，不能直接当 PyInstaller 入口，需要一层
   绝对导入的壳。

4. **双击 exe 时给菜单**（`campusauth/cli.py`）
   双击一个纯命令行程序，原来会打印 argparse 的英文报错然后窗口闪退。现在**只有打包版**
   在"没有参数 + 终端可交互"时进入中文菜单（初始化 / 认证 / 状态 / 体检 / 装自启），
   跑完还会停住等回车，不闪退。源码运行、CI、脚本调用完全不受影响。

## 体积、启动速度和杀软

- 单文件 exe 约 9–13 MB（Python 运行时 + 标准库，已经排掉 tkinter/unittest 等）；
- 单文件模式每次启动要解压到临时目录，冷启动多约 0.5–1 秒——对"开机跑一次"的守护进程
  无所谓，对双击菜单也能接受；追求更快就用 `-OneDir`；
- 未签名的单文件 exe 容易被 Windows Defender/360 误报。可选对策：
  1. 分发时附上"右键 → 属性 → 解除锁定"的说明（`packaging/使用说明.txt` 里已写）；
  2. 用代码签名证书签名（`signtool sign /fd sha256 /a campusauth.exe`）；
  3. 改用 `-OneDir`，误报率明显更低。

## CI 自动出包

`.github/workflows/release.yml` 会在两个时机构建 Windows exe：

- 打 tag（`git tag v0.1.0 && git push --tags`）→ 自动建 Release 并挂上
  `campusauth.exe` 和《使用说明.txt》；
- 手动 `workflow_dispatch` → 只上传 artifact，方便先试。

## 发布检查清单

- [ ] `packaging/version_info.txt` 的版本号和 `campusauth/__init__.py` 的 `__version__` 一致
- [ ] `pytest` 与 `ruff check .` 通过
- [ ] 在**没装 Python** 的干净 Windows 机器（或虚拟机）上双击 exe 走一遍：
      `setup` → `login` → `install-service` → 重启确认自动认证
- [ ] `%APPDATA%\campusauth\` 目录里只有 `config.toml`、`credentials.dat`、日志，
      确认没有明文密码
- [ ] 卸载路径可用：菜单 7 卸载自启 + 删除配置目录

## 不用 PyInstaller 的其他选择

| 方案 | 优点 | 代价 |
|---|---|---|
| **PyInstaller**（本项目采用） | 零改造、成熟、单文件 | 体积大、可能被杀软误报 |
| Nuitka `--onefile` | 编译成机器码、启动更快、误报更少 | 需要 C 编译器，构建慢很多 |
| Python embeddable + 启动脚本 | 体积可控、行为透明 | 不是一个 exe，得带一个文件夹，还是要写 `.bat` |

如果以后真的收到大量杀软误报，把 `packaging/build.ps1` 换成 Nuitka 即可，
`campusauth.spec` 之外的东西不用动——因为上面第 1–4 点的改造对两种打包器都适用。
