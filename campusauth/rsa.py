"""RSA 加密（给部分开启 authByRas 的深澜门户用）。

为什么不引第三方库：门户只要求 PKCS#1 v1.5 + 十六进制输出，用 Python 内置的
`pow()` 做大数模幂就够了。算法来自 RSA.js（JSBigInt + Barrett）的等价实现。

加密后的字符串是**大写十六进制**，和前端 `encryptedString()` 的返回值一致。
"""

from __future__ import annotations

import os


def encrypt_hex(modulus_hex: str, exponent_hex: str, text: str) -> str:
    """把 text 用 (modulus, exponent) 做 RSA PKCS#1 v1.5 加密，返回大写 hex。"""
    modulus = int(modulus_hex, 16)
    exponent = int(exponent_hex, 16) if exponent_hex else 65537
    message = text.encode("utf-8")
    key_bytes = (modulus.bit_length() + 7) // 8
    padding_len = key_bytes - len(message) - 3
    if padding_len < 8:
        raise ValueError("RSA 模长太小，放不下明文")

    padding = bytearray()
    while len(padding) < padding_len:
        chunk = os.urandom(padding_len - len(padding))
        padding.extend(b for b in chunk if b != 0)

    block = b"\x00\x02" + bytes(padding) + b"\x00" + message
    cipher = pow(int.from_bytes(block, "big"), exponent, modulus)
    return format(cipher, "X")


def pem_modulus_exponent(modulus_hex: str, exponent_hex: str) -> tuple[int, int]:
    """辅助函数：给测试和调试用。"""
    return int(modulus_hex, 16), int(exponent_hex or "10001", 16)
