"""Gera os vetores Web Push (RFC 8291, aes128gcm) do CA-M20 para o teste JVM do app Android.

Saída em ``android/app/src/test/resources/webpush/``:

- ``rfc8291.json``: o exemplo do RFC 8291 §5 (conferido aqui com ``cryptography`` antes de gravar);
- ``pywebpush.json``: uma mensagem cifrada pelo ``pywebpush`` (o mesmo caminho do ``ayanami/push.py``)
  para um par P-256 **falso e fixo** derivado de um rótulo público — nenhuma chave real.

Só local (``uv run python scripts/gerar_vetor_webpush.py``); o ``pywebpush`` sorteia a chave efêmera
do servidor e o salt, então cada execução muda o ``corpo`` (o teste só exige que decifre).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

SAIDA = Path(__file__).resolve().parent.parent / "android/app/src/test/resources/webpush"

# RFC 8291 §5 (valores públicos do próprio RFC).
RFC = {
    "texto": "When I grow up, I want to be a watermelon",
    "as_privada": "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw",
    "as_publica": "BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8",
    "ua_privada": "q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94",
    "ua_publica": "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4",
    "auth": "BTBZMqHH6r4Tts7J_aSIgg",
    "corpo": (
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6Tlz"
        "AC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN"
    ),
}

# Payload de exemplo no formato da Ayanami §15 (sem dado real).
PAYLOAD = {
    "v": 1,
    "tipo": "tarefa",
    "id": "01JEXEMPLO0000000000000000",
    "titulo": "Pesquisa pronta",
    "resumo": "Monitores OLED 27″",
    "url": "/app/#/tarefas/01JEXEMPLO0000000000000001",
    "tag": "tarefa-01JEXEMPLO0000000000000001",
    "ts": "2026-10-29T12:00:00Z",
}


def b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode()


def deb64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _hmac(chave: bytes, dados: bytes) -> bytes:
    return hmac.new(chave, dados, hashlib.sha256).digest()


def decifrar(corpo: bytes, ua_privada: bytes, auth: bytes) -> bytes:
    """Referência em Python (um registro só) para conferir os vetores antes de gravar."""
    salt, rs, idlen = corpo[:16], int.from_bytes(corpo[16:20], "big"), corpo[20]
    as_publica = corpo[21 : 21 + idlen]
    cifrado = corpo[21 + idlen :]
    assert len(cifrado) <= rs
    priv = ec.derive_private_key(int.from_bytes(ua_privada, "big"), ec.SECP256R1())
    ua_publica = priv.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_publica)
    segredo = priv.exchange(ec.ECDH(), pub)
    ikm = _hmac(_hmac(auth, segredo), b"WebPush: info\x00" + ua_publica + as_publica + b"\x01")
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    claro = AESGCM(cek).decrypt(nonce, cifrado, None).rstrip(b"\x00")
    assert claro[-1:] == b"\x02", "delimitador do último registro"
    return claro[:-1]


def par_falso(rotulo: str) -> tuple[bytes, bytes]:
    """Par P-256 fixo derivado de um rótulo público (chave falsa, só para teste)."""
    d = int.from_bytes(hashlib.sha256(rotulo.encode()).digest(), "big") % (2**256 - 2**224) or 1
    priv = ec.derive_private_key(d, ec.SECP256R1())
    publica = priv.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return d.to_bytes(32, "big"), publica


def vetor_pywebpush() -> dict[str, str]:
    from pywebpush import WebPusher  # só local; a Ayanami usa o mesmo

    ua_privada, ua_publica = par_falso("condessa-teste-ua")
    auth = hashlib.sha256(b"condessa-teste-auth").digest()[:16]
    texto = json.dumps(PAYLOAD, ensure_ascii=False, separators=(",", ":"))
    assinatura = {
        "endpoint": "https://ayanami.exemplo.ts.net:8443/upEXEMPLO",
        "keys": {"p256dh": b64(ua_publica), "auth": b64(auth)},
    }
    corpo = WebPusher(assinatura).encode(texto.encode(), content_encoding="aes128gcm")["body"]
    assert decifrar(corpo, ua_privada, auth).decode() == texto
    return {
        "texto": texto,
        "ua_privada": b64(ua_privada),
        "ua_publica": b64(ua_publica),
        "auth": b64(auth),
        "corpo": b64(corpo),
    }


def main() -> None:
    claro = decifrar(deb64(RFC["corpo"]), deb64(RFC["ua_privada"]), deb64(RFC["auth"]))
    assert claro.decode() == RFC["texto"], "vetor do RFC 8291 não confere"
    SAIDA.mkdir(parents=True, exist_ok=True)
    for nome, dados in (("rfc8291.json", RFC), ("pywebpush.json", vetor_pywebpush())):
        (SAIDA / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(SAIDA / nome)


if __name__ == "__main__":
    main()
