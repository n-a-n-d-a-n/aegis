"""
Aegis — Backend Tests

Run with: pytest tests/ -v
"""

import pytest
import base64
import json
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes

# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def keypair():
    """Generate a test RSA keypair."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    return private_key, public_key


@pytest.fixture(scope="session")
def public_key_pem(keypair, tmp_path_factory):
    """Write public key to a temp file and return the path."""
    _, public_key = keypair
    pem = public_key.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    keys_dir = tmp_path_factory.mktemp("keys")
    key_path = keys_dir / "journalist_public.pem"
    key_path.write_bytes(pem)
    return str(key_path)


# ── Crypto unit tests ─────────────────────────────────────────────────────────

def test_encrypt_message_roundtrip(keypair):
    from crypto import encrypt_message

    private_key, public_key = keypair
    plaintext = "This is a secret message."

    encrypted = encrypt_message(plaintext, public_key)
    assert isinstance(encrypted, str)

    # Decrypt and verify
    decrypted = private_key.decrypt(
        base64.b64decode(encrypted),
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    assert decrypted.decode() == plaintext


def test_encrypt_file_hybrid_roundtrip(keypair):
    from crypto import encrypt_file_hybrid
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    private_key, public_key = keypair
    file_bytes = b"Secret file content " * 100

    payload_json = encrypt_file_hybrid(file_bytes, public_key)
    payload = json.loads(payload_json)

    # Decrypt AES key with RSA
    aes_key = private_key.decrypt(
        base64.b64decode(payload["encrypted_key"]),
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    # Decrypt file content
    aesgcm = AESGCM(aes_key)
    decrypted = aesgcm.decrypt(
        base64.b64decode(payload["nonce"]),
        base64.b64decode(payload["ciphertext"]),
        None,
    )
    assert decrypted == file_bytes


# ── API integration tests ─────────────────────────────────────────────────────

@pytest.fixture
def client(public_key_pem, monkeypatch, tmp_path):
    # The database module reads its URL at import time.
    import importlib
    import sys

    monkeypatch.setenv("PUBLIC_KEY_PATH", public_key_pem)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    for name in ("database", "main"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    try:
        app_module = importlib.import_module("main")
        # Enter the ASGI lifespan so the real key and database are initialized.
        with TestClient(app_module.app) as test_client:
            yield test_client
    finally:
        sys.modules.pop("main", None)
        db = sys.modules.pop("database", None)
        if db is not None:
            db.engine.dispose()


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_submit_text_only(client):
    response = client.post(
        "/submit",
        data={"message": "Test submission from automated test suite."},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "received"
    assert len(data["id"]) == 36
