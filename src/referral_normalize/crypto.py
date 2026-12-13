"""本地对称加密：HMAC-SHA256 计数器密钥流 + 加密后认证，仅用标准库。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os

from .errors import CipherError, MissingSecretError

ENC_ENV = "REFERRAL_LOCAL_ENC_KEY"
VERSION = 1
NONCE_BYTES = 16
TAG_BYTES = 16
MIN_KEY_BYTES = 16


class EnvelopeCipher:
    """把手机号明文加密成可逆密文；同一明文每次密文不同（随机 nonce）。"""

    def __init__(self, key: str | bytes) -> None:
        material = key.encode("utf-8") if isinstance(key, str) else key
        if len(material) < MIN_KEY_BYTES:
            raise CipherError("加密密钥过短", detail="至少 " + str(MIN_KEY_BYTES) + " 字节")
        self._enc_key = hmac.new(material, b"referral.envelope.enc", hashlib.sha256).digest()
        self._mac_key = hmac.new(material, b"referral.envelope.mac", hashlib.sha256).digest()

    def _keystream(self, nonce: bytes, length: int) -> bytes:
        blocks: list[bytes] = []
        produced = 0
        counter = 0
        while produced < length:
            block = hmac.new(
                self._enc_key, nonce + counter.to_bytes(8, "big"), hashlib.sha256
            ).digest()
            blocks.append(block)
            produced += len(block)
            counter += 1
        return b"".join(blocks)[:length]

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            raise CipherError("待加密内容为空")
        data = plaintext.encode("utf-8")
        nonce = os.urandom(NONCE_BYTES)
        stream = self._keystream(nonce, len(data))
        ciphertext = bytes(left ^ right for left, right in zip(data, stream))
        tag = hmac.new(
            self._mac_key, bytes([VERSION]) + nonce + ciphertext, hashlib.sha256
        ).digest()[:TAG_BYTES]
        envelope = bytes([VERSION]) + nonce + ciphertext + tag
        return base64.urlsafe_b64encode(envelope).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            envelope = base64.urlsafe_b64decode(token.encode("ascii"))
        except Exception as exc:  # noqa: BLE001 - 统一转译为 CipherError
            raise CipherError("密文不是合法的 base64url", detail=str(exc)) from exc
        if len(envelope) < 1 + NONCE_BYTES + TAG_BYTES:
            raise CipherError("密文长度不足", detail=str(len(envelope)))
        version = envelope[0]
        if version != VERSION:
            raise CipherError("密文版本不受支持", detail=str(version))
        nonce = envelope[1 : 1 + NONCE_BYTES]
        ciphertext = envelope[1 + NONCE_BYTES : -TAG_BYTES]
        tag = envelope[-TAG_BYTES:]
        expected = hmac.new(
            self._mac_key, bytes([VERSION]) + nonce + ciphertext, hashlib.sha256
        ).digest()[:TAG_BYTES]
        if not hmac.compare_digest(tag, expected):
            raise CipherError("密文校验失败：内容被篡改或密钥不匹配")
        stream = self._keystream(nonce, len(ciphertext))
        return bytes(left ^ right for left, right in zip(ciphertext, stream)).decode("utf-8")


def cipher_from_env(key: str | bytes | None = None) -> EnvelopeCipher:
    """从参数或环境变量取密钥构造加密器。"""
    material = key if key is not None else os.environ.get(ENC_ENV)
    if not material:
        raise MissingSecretError("缺少本地加密密钥", detail="环境变量 " + ENC_ENV)
    return EnvelopeCipher(material)
