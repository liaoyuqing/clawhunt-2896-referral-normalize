"""本地对称加密：往返、随机 nonce、篡改检测与密钥缺失。"""

from __future__ import annotations

import pytest

from referral_normalize.crypto import EnvelopeCipher, cipher_from_env
from referral_normalize.errors import CipherError, MissingSecretError

KEY = "unit-test-envelope-key-2026"


def test_roundtrip():
    cipher = EnvelopeCipher(KEY)
    token = cipher.encrypt("19900000001")
    assert token != "19900000001"
    assert cipher.decrypt(token) == "19900000001"


def test_each_encryption_uses_fresh_nonce():
    cipher = EnvelopeCipher(KEY)
    assert cipher.encrypt("19900000001") != cipher.encrypt("19900000001")


def test_tampered_ciphertext_is_rejected():
    cipher = EnvelopeCipher(KEY)
    token = cipher.encrypt("19900000001")
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    with pytest.raises(CipherError) as excinfo:
        cipher.decrypt(tampered)
    assert excinfo.value.code == "cipher_error"


def test_wrong_key_cannot_decrypt():
    token = EnvelopeCipher(KEY).encrypt("19900000001")
    with pytest.raises(CipherError):
        EnvelopeCipher(KEY + "-other").decrypt(token)


def test_short_key_is_rejected():
    with pytest.raises(CipherError):
        EnvelopeCipher("tiny")


def test_empty_plaintext_is_rejected():
    with pytest.raises(CipherError):
        EnvelopeCipher(KEY).encrypt("")


def test_cipher_from_env_requires_secret(monkeypatch):
    monkeypatch.delenv("REFERRAL_LOCAL_ENC_KEY", raising=False)
    with pytest.raises(MissingSecretError):
        cipher_from_env()
    monkeypatch.setenv("REFERRAL_LOCAL_ENC_KEY", KEY)
    assert cipher_from_env().decrypt(cipher_from_env().encrypt("x1")) == "x1"
