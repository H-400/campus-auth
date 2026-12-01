from campusauth.cli import build_parser


def test_parser_accepts_main_commands():
    parser = build_parser()
    for command in [
        "setup",
        "scan",
        "detect",
        "status",
        "login",
        "daemon",
        "doctor",
        "connect-wifi",
        "install-service",
    ]:
        args = parser.parse_args([command])
        assert args.command == command
