"""命令行入口：setup / detect / status / login / daemon / doctor / install-service。"""

from __future__ import annotations

import argparse
import sys
import time

from . import __version__, onboarding
from .config import DEFAULT_PROBE_URLS, Config, config_path
from .credentials import load_password, password_source, save_password
from .detect import detect_vendor, probe
from .http import Session
from .logging_setup import setup_logging
from .password_input import read_password
from .presets import list_presets, load_preset
from .runner import ensure_online, local_ip_hint
from .service import backend
from .wifi import ensure_wifi, list_interfaces, wlan_state

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_CONFIG = 2

# 双击 exe 时展示的菜单（只有打包成可执行文件、且没带参数时才会出现）
_MENU = (
    ("setup", "初始化：填账号密码、确认 Wi-Fi（第一次用先跑这个）"),
    ("login", "立刻认证一次"),
    ("status", "看配置 / Wi-Fi / 连通性 / 自启动状态"),
    ("doctor", "体检，并给出下一步建议"),
    ("detect", "探测门户地址，猜是哪家厂商"),
    ("install-service", "装上开机自启（之后开机自动认证）"),
    ("uninstall-service", "卸载开机自启"),
)


def _ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    return answer or default


def _load_config(required: bool = True) -> Config | None:
    try:
        return Config.load()
    except FileNotFoundError:
        if required:
            print(f"还没有配置：{config_path()}\n先运行：campusauth setup")
        return None


# ---------------------------------------------------------------- setup


def _setup_scripted(args: argparse.Namespace, scan) -> int:
    """非交互安装：给 CI、脚本和演示用。

    密码从 stdin 读一行（不经过命令行参数，避免出现在进程列表/历史里）。
    """
    preset_name = args.preset or (scan.draft_name if scan and scan.draft_path else "")
    preset: dict = {}
    if preset_name:
        try:
            preset = load_preset(preset_name)
        except KeyError as exc:
            print(f"错误：{exc}")
            return EXIT_CONFIG

    network = preset.get("network", {})
    detected = list_interfaces()
    interface = (
        args.interface
        or network.get("interface")
        or (detected[0] if detected else onboarding.default_interface())
    )
    profiles = (
        [item.strip() for item in args.profiles.split(",") if item.strip()]
        if args.profiles
        else list(network.get("profiles", []))
    )
    if not profiles and scan and scan.ssid:
        profiles = [scan.ssid]
    match = args.match if args.match is not None else str(network.get("match", ""))

    password = sys.stdin.readline().rstrip("\r\n")
    if not password:
        print("错误：没有从标准输入读到密码")
        return EXIT_CONFIG

    config = Config(
        userid=args.userid,
        portal_base=args.portal_base or "",
        adapter=str(preset.get("adapter", "auto")),
        preset=preset_name,
        interface=interface,
        wifi_profiles=profiles,
        wifi_match=match,
    )
    path = config.save()
    cred_path = save_password(password)
    print(f"配置已保存: {path}")
    print(f"密码已保存: {cred_path}（来源：{password_source()}）")
    print("预设:", preset_name or "（无）", " 网卡:", interface, " Wi-Fi:", profiles or "（未填）")
    return EXIT_OK


def cmd_setup(args: argparse.Namespace) -> int:
    print("\n=== campusauth 初始化 ===")

    # 第 1 步：能自动知道的部分，先替用户查好
    scan = None
    try:
        scan = onboarding.scan_environment()
        print("\n自动检测：")
        print(f"  当前 Wi-Fi : {scan.ssid or '（未连接）'}  状态: {scan.wifi_state or '未知'}")
        if scan.portal:
            print(f"  认证门户   : {scan.portal.base_url}  猜测厂商: {scan.vendor}")
        else:
            print(f"  认证门户   : 未检测到（可能已在线）  猜测厂商: {scan.vendor}")
        if scan.draft_path:
            print(f"  草稿预设   : {scan.draft_path}")
    except Exception as exc:  # noqa: BLE001 - 探测失败不该挡住手动配置
        print(f"\n自动检测失败（不影响手动配置）：{exc}")

    if args.userid and args.password_stdin:
        return _setup_scripted(args, scan)

    use_auto = False
    if scan and scan.ssid:
        if args.yes:
            use_auto = True
        else:
            use_auto = _ask("使用自动检测结果？(Y/n)", "Y").lower() not in ("n", "no")

    # 第 2 步：预设（学校差异）；没有预设就走手工
    presets = list_presets()
    if presets:
        print("\n可用学校预设（找不到你的学校就留空，之后可以自己加）：")
        for name in sorted(presets):
            print(f"  - {name:<20} {presets[name].get('name', '')}")
    default_preset = args.preset or (scan.draft_name if (use_auto and scan and scan.draft_path) else "")
    preset_name = _ask("选择预设名（留空=不用预设）", default_preset)
    preset: dict = {}
    if preset_name:
        try:
            preset = load_preset(preset_name)
        except KeyError as exc:
            print(f"错误：{exc}")
            return EXIT_CONFIG

    network = preset.get("network", {})
    if not network and use_auto and scan:
        # 没有预设时，用刚才扫描到的 SSID / 前缀兜底
        network = {
            "interface": scan.interface,
            "profiles": [scan.ssid] if scan.ssid else [],
            "match": onboarding.guess_wifi_prefix(scan.ssid),
        }
    userid = _ask("校园网账号", args.userid or str(preset.get("default_userid", "")))
    if not userid:
        print("账号不能为空")
        return EXIT_CONFIG

    password = read_password("密码（输入时不回显）: ")
    if not password:
        print("密码不能为空")
        return EXIT_CONFIG
    if read_password("再输入一次确认: ") != password:
        print("两次输入不一致")
        return EXIT_CONFIG

    detected_interfaces = list_interfaces()
    if detected_interfaces:
        print(f"\n检测到的无线网卡: {', '.join(detected_interfaces)}")

    portal_base = _ask(
        "门户地址（留空 = 运行时自动发现）",
        args.portal_base or str(preset.get("portal_base", "")),
    )
    default_interface = args.interface or str(network.get("interface") or "") or (
        detected_interfaces[0] if detected_interfaces else onboarding.default_interface()
    )
    interface = _ask("无线网卡名（直接回车用检测到的）", default_interface)
    profiles_default = args.profiles or ",".join(network.get("profiles", []))
    profiles_text = _ask("校园 Wi-Fi 名称（多个用逗号分隔）", profiles_default)
    match_default = args.match if args.match is not None else str(network.get("match", ""))
    wifi_match = _ask("Wi-Fi 名称前缀（自动发现同系列 SSID，可留空）", match_default)

    config = Config(
        userid=userid,
        portal_base=portal_base,
        adapter=str(preset.get("adapter", "auto")),
        preset=preset_name,
        interface=interface,
        wifi_profiles=[item.strip() for item in profiles_text.split(",") if item.strip()],
        wifi_match=wifi_match,
    )
    path = config.save()
    cred_path = save_password(password)
    print(f"\n配置已保存: {path}")
    print(f"密码已保存: {cred_path}（来源：{password_source()}）")
    print("\n下一步：")
    print("  1) campusauth login            # 立刻验证一次")
    print("  2) campusauth install-service  # 安装开机自启（之后就会自动认证）")

    if not args.no_login:
        answer = _ask("现在执行一次认证验证吗？(Y/n)", "Y").lower()
        if answer not in ("n", "no"):
            logger = setup_logging(args.verbose)
            outcome = ensure_online(config, password, log=logger.info)
            print(f"\n认证结果: {'成功' if outcome.ok else '失败'} - {outcome.detail}")
            if not outcome.ok:
                print("可以稍后重试：campusauth login")
    return EXIT_OK


# ---------------------------------------------------------------- scan


def cmd_scan(args: argparse.Namespace) -> int:
    """自动检测 Wi-Fi 与门户，并写一份草稿预设。"""
    result = onboarding.scan_environment()
    print(f"网卡: {result.interface}")
    print(f"Wi-Fi: {result.ssid or '未连接'}（状态 {result.wifi_state or '未知'}）")
    print(f"探测: {result.probe_state}")
    if result.portal:
        print(f"门户: {result.portal.base_url}")
        print(f"厂商: {result.vendor}")
        print(f"参数: {result.portal.params}")
    else:
        print("门户: 未检测到（可能当前已在线，建议断开认证后再扫描）")
    if result.draft_path:
        print(f"草稿预设: {result.draft_path}")
        print(f"预设名: {result.draft_name}（campusauth setup 时可直接选它）")
    else:
        print("草稿预设: 未写入")
    return EXIT_OK


# ---------------------------------------------------------------- detect


def cmd_detect(args: argparse.Namespace) -> int:
    config = _load_config(required=False)
    urls = config.probe_urls if config else list(DEFAULT_PROBE_URLS)
    session = Session(timeout=config.timeout_seconds if config else 8)
    result = probe(session, urls)
    print(f"状态: {result.state}")
    print(f"细节: {result.detail}")
    if result.portal:
        print(f"门户: {result.portal.base_url}")
        print(f"参数: {result.portal.params}")
        print(f"猜测厂商: {detect_vendor(result.portal)}")
        print("提示：厂商只是猜测，真实适配器可用 campusauth setup 里强制指定。")
    return EXIT_OK if result.state != "offline" else EXIT_FAIL


# ---------------------------------------------------------------- status


def cmd_status(args: argparse.Namespace) -> int:
    config = _load_config(required=False)
    print(f"配置文件: {config_path()} {'(存在)' if config else '(缺失)'}")
    print(f"密码来源: {password_source()}")
    state, ssid = wlan_state(config.interface if config else "WLAN")
    ip = local_ip_hint()
    print(f"Wi-Fi: {state or '未知'} {ssid}  本机 IP: {ip or '无'}")
    if config:
        session = Session(timeout=config.timeout_seconds)
        result = probe(session, config.probe_urls)
        print(f"连通性: {result.state} ({result.detail})")
        print(f"适配器: {config.adapter}  预设: {config.preset or '无'}")
    backend_module = backend()
    if backend_module:
        print(backend_module.describe())
    return EXIT_OK


# ---------------------------------------------------------------- login


def cmd_login(args: argparse.Namespace) -> int:
    config = _load_config()
    if config is None:
        return EXIT_CONFIG
    password = load_password()
    if not password:
        print("还没有保存密码，先运行 campusauth setup")
        return EXIT_CONFIG
    logger = setup_logging(args.verbose)
    outcome = ensure_online(config, password, log=logger.info)
    print(f"\n结果: {'成功' if outcome.ok else '失败'} - {outcome.detail}")
    return EXIT_OK if outcome.ok else EXIT_FAIL


# ---------------------------------------------------------------- daemon


def cmd_daemon(args: argparse.Namespace) -> int:
    logger = setup_logging(args.verbose)
    config = _load_config()
    if config is None:
        return EXIT_CONFIG
    password = load_password()
    if not password:
        logger.error("没有保存密码，先运行 campusauth setup")
        return EXIT_CONFIG
    preset = load_preset(config.preset)

    logger.info("守护进程启动，检查间隔 %s 秒", config.interval_seconds)
    backoff = 5
    try:
        while True:
            outcome = ensure_online(config, password, log=logger.info, preset=preset)
            if outcome.ok:
                backoff = 5
                time.sleep(config.interval_seconds)
            else:
                logger.warning("本次未成功：%s；%s 秒后重试", outcome.detail, backoff)
                time.sleep(backoff)
                backoff = min(backoff * 2, 60)
    except KeyboardInterrupt:
        logger.info("收到中断，退出")
    return EXIT_OK


# ---------------------------------------------------------------- doctor


def cmd_doctor(args: argparse.Namespace) -> int:
    problems = 0
    config = _load_config(required=False)
    if config is None:
        problems += 1
    print(f"[{'OK' if config else '!!'}] 配置文件 {config_path()}")

    password = load_password()
    print(f"[{'OK' if password else '!!'}] 密码来源 {password_source()}")
    if not password:
        problems += 1

    state, ssid = wlan_state(config.interface if config else "WLAN")
    ok_wifi = state == "connected"
    print(f"[{'OK' if ok_wifi else '!!'}] Wi-Fi {state or '未知'} {ssid}")

    if config:
        try:
            if config.preset:
                load_preset(config.preset)
            print(f"[OK] 预设 {config.preset or '（无）'} 加载成功")
        except KeyError:
            print("[!!] 预设不存在")
            problems += 1
        session = Session(timeout=config.timeout_seconds)
        result = probe(session, config.probe_urls)
        print(f"[{'OK' if result.state == 'online' else '!!'}] 连通性 {result.state} ({result.detail})")
        if result.portal:
            print(f"[OK] 门户 {result.portal.base_url}，猜测厂商 {detect_vendor(result.portal)}")

    backend_module = backend()
    if backend_module:
        print(f"[OK] 自启动：{backend_module.describe()}")
    print(f"\n结论：{'全部正常' if problems == 0 else f'{problems} 项需要处理'}")
    return EXIT_OK if problems == 0 else EXIT_FAIL


# ---------------------------------------------------------------- service


def cmd_install_service(args: argparse.Namespace) -> int:
    backend_module = backend()
    if backend_module is None:
        print("当前系统暂不支持自动安装开机自启，请手动把 `campusauth daemon` 加到开机项。")
        return EXIT_FAIL
    print(backend_module.install())
    return EXIT_OK


def cmd_uninstall_service(args: argparse.Namespace) -> int:
    backend_module = backend()
    if backend_module is None:
        print("当前系统没有可卸载的自启动项。")
        return EXIT_FAIL
    print(backend_module.uninstall())
    return EXIT_OK


def cmd_connect_wifi(args: argparse.Namespace) -> int:
    config = _load_config()
    if config is None:
        return EXIT_CONFIG
    logger = setup_logging(args.verbose)
    ok = ensure_wifi(config, log=logger.info)
    return EXIT_OK if ok else EXIT_FAIL


# ---------------------------------------------------------------- main


def _should_offer_menu() -> bool:
    """用户是不是"双击了 exe"：只有打包版 + 没参数 + 终端可交互才走菜单。

    源码运行时（开发、CI、命令行老手）永远走 argparse，行为不变。
    """
    if not getattr(sys, "frozen", False):
        return False
    try:
        return bool(sys.stdin and sys.stdin.isatty())
    except (AttributeError, ValueError):
        return False


def _interactive_menu() -> int:
    print("\n=== campusauth · 校园网自动认证 ===")
    for index, (name, desc) in enumerate(_MENU, start=1):
        print(f"  {index}) {name:<18}{desc}")
    print("  0) 退出")
    last = EXIT_OK
    while True:
        try:
            choice = input("\n请选择编号：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return last
        if choice in ("0", "q", "quit", "exit"):
            return last
        if not choice:
            continue
        if not choice.isdigit() or not 1 <= int(choice) <= len(_MENU):
            print(f"请输入 0-{len(_MENU)} 之间的编号")
            continue
        name = _MENU[int(choice) - 1][0]
        print()
        try:
            last = main([name])
        except KeyboardInterrupt:
            print("\n已中断")
            last = EXIT_FAIL
        except Exception as exc:  # noqa: BLE001 - 双击场景不能把窗口直接关掉
            print(f"出错了：{exc}")
            print("把这段内容截图给维护者，会比「没反应」好排查得多。")
            last = EXIT_FAIL
        print("\n" + "-" * 52)


def _menu_flow() -> int:
    """菜单跑完后停一下，不然双击的窗口会闪退，用户看不到结果。"""
    try:
        code = _interactive_menu()
    except (EOFError, KeyboardInterrupt):
        code = EXIT_OK
    try:
        input("\n按回车键关闭窗口...")
    except (EOFError, KeyboardInterrupt):
        pass
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="campusauth",
        description="通用校园网自动认证：探测 -> 连 Wi-Fi -> 适配门户协议 -> 确认在线",
    )
    parser.add_argument("--verbose", action="store_true", help="输出调试日志")
    parser.add_argument("--version", action="version", version=f"campusauth {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    setup_parser = subparsers.add_parser(
        "setup", help="交互式初始化账号、密码、门户和 Wi-Fi（也支持 --password-stdin 非交互）"
    )
    setup_parser.add_argument("--preset", help="直接指定学校预设名")
    setup_parser.add_argument("--userid", help="校园网账号（配合 --password-stdin 可非交互）")
    setup_parser.add_argument("--portal-base", default=None, help="门户地址，留空自动发现")
    setup_parser.add_argument("--interface", default=None, help="无线网卡名")
    setup_parser.add_argument("--profiles", default=None, help="Wi-Fi 名称，逗号分隔")
    setup_parser.add_argument("--match", default=None, help="Wi-Fi 名称前缀")
    setup_parser.add_argument(
        "--password-stdin", action="store_true", help="从标准输入读密码（不落命令行参数）"
    )
    setup_parser.add_argument("--yes", action="store_true", help="跳过确认，接受自动检测结果")
    setup_parser.add_argument(
        "--no-login", action="store_true", help="保存后不立即执行认证验证"
    )
    setup_parser.set_defaults(func=cmd_setup)
    subparsers.add_parser("scan", help="自动检测 Wi-Fi 和门户，生成草稿预设").set_defaults(
        func=cmd_scan
    )
    subparsers.add_parser("detect", help="探测当前网络状态和门户厂商").set_defaults(
        func=cmd_detect
    )
    subparsers.add_parser("status", help="查看配置、Wi-Fi、连通性和自启动状态").set_defaults(
        func=cmd_status
    )
    subparsers.add_parser("login", help="立刻执行一次认证").set_defaults(func=cmd_login)
    subparsers.add_parser("daemon", help="常驻守护：掉线自动认证（开机任务用它）").set_defaults(
        func=cmd_daemon
    )
    subparsers.add_parser("doctor", help="自检并给出修复建议").set_defaults(func=cmd_doctor)
    subparsers.add_parser("connect-wifi", help="只连 Wi-Fi，不认证").set_defaults(
        func=cmd_connect_wifi
    )
    subparsers.add_parser("install-service", help="安装开机自启").set_defaults(
        func=cmd_install_service
    )
    subparsers.add_parser("uninstall-service", help="卸载开机自启").set_defaults(
        func=cmd_uninstall_service
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments and _should_offer_menu():
        return _menu_flow()
    parser = build_parser()
    args = parser.parse_args(arguments)
    return int(args.func(args))
