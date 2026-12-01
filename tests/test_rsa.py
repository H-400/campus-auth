from campusauth.rsa import encrypt_hex

# 固定的 1024 位测试密钥（n 与私钥 d 成对），只用于验证 PKCS#1 v1.5 填充与模幂，
# 与任何真实学校无关。
N_HEX = "A4A315D038999DD9A93D633E2836ED0B6E574C7CDD2331A89A705ACC3105450760368C228E114166AF9C506F7852E361DCE4FD779A9173D1B297F5B26C49AC67216F7A99B144C21407F98746AF5D9CD963DD38227E1166B2DCC4CBD5DD89A8005D863B87730E5CE68B5F808AADC65C7A3983E336FC48E8752E61E7DC1ADADA11"
D_HEX = "10879F450CA9BFC37ECE7F0C5A95492F80A09B395E2A8E6DD333BCAA0BB1EFC051D4A8353FF6538EAFCB0DF863284F54200D8DB5587B8A195FC90A0E23F931A9EFAA661FADD0342094D168F89B1520CE30494AF76416B52743F034E62C7BFE6FE316BF53A4FA99A5C2970B0D439BA341AB146791D8384DB08B952905AB7A2101"


def test_pkcs1_v15_roundtrip():
    message = "hello-campus"
    cipher_hex = encrypt_hex(N_HEX, "10001", message)

    assert cipher_hex == cipher_hex.upper()
    modulus = int(N_HEX, 16)
    private = int(D_HEX, 16)
    block = pow(int(cipher_hex, 16), private, modulus).to_bytes(
        (modulus.bit_length() + 7) // 8, "big"
    )
    assert block[:2] == b"\x00\x02"
    assert block.endswith(b"\x00" + message.encode("utf-8"))
    body = block[2:]
    separator = body.index(b"\x00")
    assert separator >= 8
    assert b"\x00" not in body[:separator]


def test_rejects_too_small_modulus():
    import pytest

    with pytest.raises(ValueError):
        encrypt_hex("FFFF", "10001", "hello")
