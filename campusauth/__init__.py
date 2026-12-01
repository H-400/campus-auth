"""campusauth - 通用校园网自动认证。

包结构（按职责分层）：

- config / credentials / http   基础设施：配置、凭据、HTTP 会话
- detect                       探测：这次是"在线"还是"被网关拦截"
- adapters                     适配器：不同厂商门户的登录协议
- wifi                         网络层：没网时主动连接校园 Wi-Fi
- runner                       编排：探测 -> 适配器登录 -> 确认恢复
- cli                          入口：setup / login / status / daemon / install-service

想读懂这个项目，请先看 docs/learning-guide.md。
"""

__version__ = "0.1.0"
