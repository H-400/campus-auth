"""PyInstaller 的入口脚本。

为什么不直接把 ``campusauth/__main__.py`` 当入口：那里写的是相对导入
（``from .cli import main``），打包器会把它当成顶层 ``__main__`` 模块执行，
一旦没有包上下文，相对导入就报 ImportError。这里用绝对导入，两边的逻辑一致。
"""

import sys

from campusauth.cli import main

if __name__ == "__main__":
    sys.exit(main())
