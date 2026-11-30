"""TLS 1.3 for the Studio webcam media connection (Brief 013, M98).

No custom cryptography: the picture is encrypted by standard TLS 1.3 (Python's ``ssl`` module,
OpenSSL). What TLS needs and a two-person session lacks is a certificate both sides can trust;
it is solved with the existing session secret instead of a certificate authority:

* the Host makes a fresh self-signed certificate (ECDSA P-256, valid one day) for each media
  connection; the private key never leaves memory except for the moment ``ssl`` loads it from
  a private temporary file, which is deleted at once;
* the Guest accepts the certificate the connection presents, computes its SHA-256 fingerprint
  and puts that fingerprint into its HMAC-authenticated hello (session key from the 80-bit
  invitation code); the Host only answers a hello whose fingerprint is its own certificate's,
  and its answer covers the fingerprint too. A relay in the middle presents a different
  certificate, so its hello can never verify: this is the "tls-server-end-point" channel
  binding of RFC 5929, with the session key in place of a certificate authority.

``cryptography`` (Apache-2.0 OR BSD-3-Clause) is used only to create the certificate. Without
it ``available()`` is False and the Brief 012 rule applies (media only over an encrypted
private network or on one computer).
"""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import os
import ssl
import tempfile


def available() -> bool:
    try:
        import cryptography.x509  # noqa: F401
    except ImportError:
        return False
    return True


def fingerprint(der: bytes) -> str:
    return hashlib.sha256(der).hexdigest()


def server_context() -> tuple[ssl.SSLContext, str]:
    """A TLS 1.3 server context with a fresh certificate, and that certificate's fingerprint."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "interactive-scrolling-media")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    der = cert.public_bytes(serialization.Encoding.DER)
    pem = cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    # Brief 014: no TLS 1.3 session tickets. They are sent after the handshake and, measured
    # on Windows with the websockets sync server, about 1 in 13 connections then stalled until
    # the open timeout (the server read no HTTP request). Sessions are never resumed anyway.
    ctx.num_tickets = 0
    # ``ssl`` loads certificates only from files: a private temporary file, deleted at once.
    fd, path = tempfile.mkstemp(prefix="is-media-", suffix=".pem")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(pem)
        ctx.load_cert_chain(path)
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)
    return ctx, fingerprint(der)


def client_context() -> ssl.SSLContext:
    """TLS 1.3, no certificate authority: the certificate is checked through the
    authenticated hello (see the module docstring), never trusted on its own."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def peer_fingerprint(sock) -> str | None:  # type: ignore[no-untyped-def]
    """The fingerprint of the certificate the server presented on this TLS socket."""
    getpeercert = getattr(sock, "getpeercert", None)
    try:
        der = getpeercert(binary_form=True) if getpeercert is not None else None
    except (OSError, ValueError, AttributeError):
        # The peer already closed the connection (e.g. a Host refusing a third Guest): the
        # caller reports the peer's reason instead (Brief 014).
        return None
    return fingerprint(der) if der else None


def cipher(sock) -> str | None:  # type: ignore[no-untyped-def]
    get = getattr(sock, "cipher", None)
    info = get() if get is not None else None
    return f"{info[1]} {info[0]}" if info else None
