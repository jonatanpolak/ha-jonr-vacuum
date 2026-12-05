"""Local miIO UDP/54321 protocol codec and async client using cryptography."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import socket
import struct
import time
from typing import Any

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.padding import PKCS7

    _USE_CRYPTOGRAPHY = True
except ModuleNotFoundError:  # pragma: no cover - fallback for local test venvs with pycryptodome
    from Crypto.Cipher import AES  # type: ignore[import-not-found]
    from Crypto.Util.Padding import pad as _pkcs7_pad, unpad as _pkcs7_unpad  # type: ignore[import-not-found]

    _USE_CRYPTOGRAPHY = False

_LOGGER = logging.getLogger(__name__)

MIIO_PORT = 54321
HELLO_PACKET = bytes.fromhex(
    "21310020ffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
)


class MiIOError(Exception):
    """Base error for local miIO communication."""


class MiIOTimeoutError(MiIOError):
    """Timeout waiting for UDP response from miIO device."""


class MiIOAuthError(MiIOError):
    """Invalid token or checksum mismatch."""


class MiIOProtocolError(MiIOError):
    """Malformed miIO frame or device returned an RPC error."""


def _aes_cbc_encrypt(key: bytes, iv: bytes, raw: bytes) -> bytes:
    if _USE_CRYPTOGRAPHY:
        padder = PKCS7(128).padder()
        padded = padder.update(raw) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        return encryptor.update(padded) + encryptor.finalize()
    padded = _pkcs7_pad(raw, 16, style="pkcs7")
    return AES.new(key, AES.MODE_CBC, iv).encrypt(padded)


def _aes_cbc_decrypt(key: bytes, iv: bytes, ciphertext: bytes) -> bytes:
    if _USE_CRYPTOGRAPHY:
        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        padded = decryptor.update(ciphertext) + decryptor.finalize()
        unpadder = PKCS7(128).unpadder()
        return unpadder.update(padded) + unpadder.finalize()
    padded = AES.new(key, AES.MODE_CBC, iv).decrypt(ciphertext)
    return _pkcs7_unpad(padded, 16, style="pkcs7")


def encrypt_miio_payload(token_bytes: bytes, payload: dict[str, Any]) -> bytes:
    """Encrypt JSON payload using AES-128-CBC + PKCS7 with trailing null byte."""
    key = hashlib.md5(token_bytes).digest()
    iv = hashlib.md5(key + token_bytes).digest()
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8") + b"\x00"
    return _aes_cbc_encrypt(key, iv, raw)


def decrypt_miio_payload(token_bytes: bytes, ciphertext: bytes) -> dict[str, Any]:
    """Decrypt AES-128-CBC + PKCS7 miIO payload into a JSON object."""
    if not ciphertext:
        raise MiIOProtocolError("Empty miIO payload")
    key = hashlib.md5(token_bytes).digest()
    iv = hashlib.md5(key + token_bytes).digest()
    try:
        unpadded = _aes_cbc_decrypt(key, iv, ciphertext)
    except ValueError as err:
        raise MiIOAuthError("Invalid token or corrupted miIO padding") from err

    cleaned = unpadded.rstrip(b"\x00")
    candidates = [cleaned]
    if b"\x00" in cleaned:
        candidates.append(cleaned[: cleaned.rfind(b"\x00")])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(parsed, dict):
            return parsed
    raise MiIOProtocolError("Failed to decode JSON from miIO payload")


def build_miio_packet(
    token_bytes: bytes, device_id: int, stamp: int, encrypted: bytes
) -> bytes:
    """Assemble 32-byte miIO header + MD5 checksum + encrypted payload."""
    total_length = 32 + len(encrypted)
    header_prefix = struct.pack(
        ">HHIII",
        0x2131,
        total_length,
        0x00000000,
        device_id & 0xFFFFFFFF,
        stamp & 0xFFFFFFFF,
    )
    checksum = hashlib.md5(header_prefix + token_bytes + encrypted).digest()
    return header_prefix + checksum + encrypted


def parse_miio_header(data: bytes) -> tuple[int, int, int, int, int, bytes]:
    """Parse 32-byte miIO header into (magic, length, unknown, device_id, stamp, encrypted)."""
    if len(data) < 32:
        raise MiIOProtocolError(f"miIO packet too short: {len(data)} bytes")
    magic, length, unknown, device_id, stamp = struct.unpack(">HHIII", data[:16])
    if magic != 0x2131:
        raise MiIOProtocolError(f"Invalid miIO magic header: 0x{magic:04x}")
    if length < 32 or len(data) < length:
        raise MiIOProtocolError(
            f"Incomplete miIO packet: length={length}, received={len(data)}"
        )
    return magic, length, unknown, device_id, stamp, data[32:length]


class _UDPMiIOProtocol(asyncio.DatagramProtocol):
    def __init__(self, future: asyncio.Future[bytes]) -> None:
        self._future = future

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if not self._future.done():
            self._future.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self._future.done():
            self._future.set_exception(exc)


class JonrMiIOClient:
    """Async local miIO UDP/54321 client serialized via asyncio.Lock."""

    def __init__(
        self,
        host: str,
        token: str,
        *,
        port: int = MIIO_PORT,
        timeout: float = 5.0,
    ) -> None:
        clean_token = str(token).strip()
        if len(clean_token) != 32:
            raise ValueError("miIO token must be exactly 32 hex characters")
        try:
            self.token_bytes = bytes.fromhex(clean_token)
        except ValueError as err:
            raise ValueError("miIO token contains invalid hex characters") from err
        if len(self.token_bytes) != 16:
            raise ValueError("miIO token must decode to 16 bytes")

        self.host = str(host).strip()
        if not self.host:
            raise ValueError("Host IP cannot be empty")
        self.port = int(port)
        self.timeout = float(timeout)

        self._lock = asyncio.Lock()
        self._discovered = False
        self._device_id = 0
        self._device_stamp = 0
        self._last_stamp_monotonic = 0.0
        self._next_id = 1

    async def _udp_exchange(self, packet: bytes) -> bytes:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[bytes] = loop.create_future()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: _UDPMiIOProtocol(future),
            remote_addr=(self.host, self.port),
            family=socket.AF_INET,
        )
        try:
            transport.sendto(packet)
            return await asyncio.wait_for(future, timeout=self.timeout)
        finally:
            transport.close()

    def _record_stamp(self, stamp: int) -> None:
        self._device_stamp = stamp
        self._last_stamp_monotonic = time.monotonic()

    def _bump_msg_id(self, delta: int = 1) -> int:
        current = self._next_id
        nxt = current + delta
        self._next_id = 1 if nxt >= 999_999_999 else nxt
        return current

    async def _prepare_retry_unlocked(
        self, reason: str, *, sleep_s: float = 0.05, rehandshake: bool = False
    ) -> None:
        _LOGGER.debug("%s; retrying miIO request", reason)
        self._bump_msg_id(100)
        if sleep_s > 0:
            await asyncio.sleep(sleep_s)
        if rehandshake:
            try:
                await self._handshake_unlocked(retries=1)
            except MiIOError:
                pass

    def _decode_response_body(
        self,
        raw: bytes,
        length: int,
        resp_stamp: int,
        encrypted: bytes,
        method: str,
        msg_id: int,
    ) -> dict[str, Any]:
        """Validate MD5 checksum, decrypt AES payload, and verify message id."""
        if length == 32 or not encrypted:
            self._record_stamp(resp_stamp)
            raise MiIOProtocolError(f"Empty miIO payload for {method}")

        expected_checksum = hashlib.md5(
            raw[:16] + self.token_bytes + encrypted
        ).digest()
        if raw[16:32] != expected_checksum:
            raise MiIOAuthError(
                "miIO MD5 checksum mismatch — verify device token"
            )

        self._record_stamp(resp_stamp)
        try:
            decoded = decrypt_miio_payload(self.token_bytes, encrypted)
        except (MiIOAuthError, MiIOProtocolError) as err:
            raise MiIOProtocolError(
                f"Corrupted miIO payload for {method}: {err}"
            ) from err

        resp_id = decoded.get("id")
        if resp_id is not None and resp_id != msg_id:
            raise MiIOProtocolError(
                f"miIO response id mismatch for {method}: expected {msg_id}, got {resp_id}"
            )
        return decoded

    async def _handshake_unlocked(self, retries: int = 3) -> tuple[int, int]:
        last_exc: Exception | None = None
        for _ in range(retries):
            try:
                raw = await self._udp_exchange(HELLO_PACKET)
            except TimeoutError as err:
                last_exc = err
                continue
            except OSError as err:
                raise MiIOError(f"UDP handshake network error: {err}") from err

            _, _, _, device_id, stamp, _ = parse_miio_header(raw)
            self._device_id = device_id
            self._record_stamp(stamp)
            self._discovered = True
            return device_id, stamp

        raise MiIOTimeoutError(
            f"No response to miIO hello on {self.host}:{self.port}"
        ) from last_exc

    async def _send_unlocked(
        self, method: str, params: Any = None, *, retries: int = 2
    ) -> Any:
        if params is None:
            params = []
        if not self._discovered:
            await self._handshake_unlocked()

        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            msg_id = self._bump_msg_id(1)
            elapsed = max(1, int(time.monotonic() - self._last_stamp_monotonic))
            send_stamp = self._device_stamp + elapsed
            payload = {"id": msg_id, "method": method, "params": params}
            packet = build_miio_packet(
                self.token_bytes,
                self._device_id,
                send_stamp,
                encrypt_miio_payload(self.token_bytes, payload),
            )

            try:
                raw = await self._udp_exchange(packet)
            except TimeoutError as err:
                last_exc = err
                if attempt < retries:
                    await self._prepare_retry_unlocked(
                        f"Timed out waiting for {method}",
                        sleep_s=0.0,
                        rehandshake=True,
                    )
                    continue
                raise MiIOTimeoutError(
                    f"Timed out waiting for {method} from {self.host}:{self.port}"
                ) from err
            except OSError as err:
                raise MiIOError(f"UDP socket error during {method}: {err}") from err

            try:
                _, length, _, _, resp_stamp, encrypted = parse_miio_header(raw)
            except MiIOProtocolError as err:
                last_exc = err
                if attempt < retries:
                    await self._prepare_retry_unlocked(
                        f"Invalid miIO header for {method}: {err}",
                        rehandshake=True,
                    )
                    continue
                raise

            try:
                decoded = self._decode_response_body(
                    raw, length, resp_stamp, encrypted, method, msg_id
                )
            except MiIOProtocolError as err:
                last_exc = err
                if attempt < retries:
                    await self._prepare_retry_unlocked(str(err))
                    continue
                raise

            if decoded.get("error") is not None:
                raise MiIOProtocolError(
                    f"Device error for {method}: {decoded['error']}"
                )
            return decoded.get("result")

        raise MiIOTimeoutError(
            f"No response for {method} from {self.host}:{self.port}"
        ) from last_exc

    async def async_send(self, method: str, params: Any = None) -> Any:
        """Send an encrypted miIO RPC command."""
        async with self._lock:
            return await self._send_unlocked(method, params)

    async def async_info(self) -> dict[str, Any]:
        """Fetch miIO.info metadata."""
        result = await self.async_send("miIO.info", [])
        return result if isinstance(result, dict) else {"raw": result}

    async def async_get_properties(
        self,
        properties: list[tuple[int, int]],
        *,
        chunk_size: int = 8,
    ) -> dict[tuple[int, int], Any]:
        """Read MIoT properties in chunks with single-property fallback."""
        values: dict[tuple[int, int], Any] = {}
        step = max(1, int(chunk_size))

        async with self._lock:
            for start in range(0, len(properties), step):
                chunk = properties[start : start + step]
                wire = [
                    {"did": f"{siid}-{piid}", "siid": siid, "piid": piid}
                    for siid, piid in chunk
                ]
                try:
                    raw_list = await self._send_unlocked("get_properties", wire)
                    if not isinstance(raw_list, list):
                        raise MiIOProtocolError("Unexpected get_properties response")
                    for entry in raw_list:
                        if not isinstance(entry, dict):
                            continue
                        if entry.get("code") == 0 and entry.get("siid") is not None and entry.get("piid") is not None:
                            values[(int(entry["siid"]), int(entry["piid"]))] = entry.get("value")
                except (MiIOTimeoutError, MiIOProtocolError):
                    if len(chunk) == 1:
                        continue
                    for siid, piid in chunk:
                        single_wire = [{"did": f"{siid}-{piid}", "siid": siid, "piid": piid}]
                        try:
                            single = await self._send_unlocked("get_properties", single_wire)
                        except (MiIOTimeoutError, MiIOProtocolError):
                            continue
                        if isinstance(single, list) and single and isinstance(single[0], dict):
                            entry = single[0]
                            if entry.get("code") == 0:
                                values[(siid, piid)] = entry.get("value")

        return values

    async def async_action(
        self,
        siid: int,
        aiid: int,
        params: list[tuple[int, Any]] | None = None,
    ) -> Any:
        """Invoke a MIoT action RPC."""
        payload = {
            "did": f"{siid}-{aiid}",
            "siid": int(siid),
            "aiid": int(aiid),
            "in": [
                {"piid": int(piid), "value": value}
                for piid, value in (params or [])
            ],
        }
        result = await self.async_send("action", payload)
        if isinstance(result, dict):
            code = result.get("code")
            if code is not None and int(code) != 0:
                raise MiIOProtocolError(
                    f"MIoT action {siid}.{aiid} failed with code {code}"
                )
        return result
