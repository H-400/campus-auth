免安装版：下载 `campusauth.exe` 双击即可，**不需要安装 Python，也不用联网装依赖**。

- `campusauth-v<tag>-win64.zip`：exe + 中文《使用说明.txt》打包在一起，推荐直接下这个
- `campusauth.exe`：只想拿单个程序的可以直接下这个

第一次使用：双击 → 菜单选 `1` 初始化（填校园网账号密码、确认 Wi-Fi）→ 选 `2` 验证一次 → 选 `6` 装开机自启。之后开机自动认证，不用再打开。

- 源码、配置说明、如何适配你们学校：[README](https://github.com/H-400/campus-auth#readme)
- 打包与分发细节：[docs/packaging.md](https://github.com/H-400/campus-auth/blob/main/docs/packaging.md)

> 未签名 exe 可能被杀软误报：右键 → 属性 → 勾选「解除锁定」。项目为 MIT 开源，源码可查。
