"""Offline unit tests for Jonr Vacuum (miIO codec, MIoT v4 spec, XTL map & PNG renderer)."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


def _install_ha_stub() -> None:
    pkg_root = Path(__file__).resolve().parents[1] / "custom_components"
    if "custom_components" not in sys.modules:
        cc = types.ModuleType("custom_components")
        cc.__path__ = [str(pkg_root)]
        sys.modules["custom_components"] = cc
    if "custom_components.jonr_vacuum" not in sys.modules:
        jv = types.ModuleType("custom_components.jonr_vacuum")
        jv.__path__ = [str(pkg_root / "jonr_vacuum")]
        sys.modules["custom_components.jonr_vacuum"] = jv
    if "aiohttp" not in sys.modules:
        aio = types.ModuleType("aiohttp")
        aio.ClientSession = object
        aio.ClientTimeout = object
        sys.modules["aiohttp"] = aio


_install_ha_stub()

from custom_components.jonr_vacuum.cloud_map import (  # noqa: E402
    decode_lz4_block,
    parse_xtl_map_bundle,
    render_map_png,
)
from custom_components.jonr_vacuum.miio_protocol import (  # noqa: E402
    HELLO_PACKET,
    JonrMiIOClient,
    MiIOAuthError,
    MiIOProtocolError,
    _aes_cbc_encrypt,
    build_miio_packet,
    decrypt_miio_payload,
    encrypt_miio_payload,
    parse_miio_header,
)
from custom_components.jonr_vacuum.spec import (  # noqa: E402
    ALL_READABLE_PROPERTIES,
    JonrAction,
    JonrState,
    error_description,
    expand_zone_coordinates,
    message_description,
    parse_rooms_map,
)


def _encode_lz4_literals(raw: bytes) -> bytes:
    n = len(raw)
    out = bytearray()
    if n < 15:
        out.append(n << 4)
    else:
        out.append(0xF0)
        rem = n - 15
        while rem >= 255:
            out.append(255)
            rem -= 255
        out.append(rem)
    out.extend(raw)
    return bytes(out)


class TestMiIOProtocol(unittest.TestCase):
    """Test local AES-128-CBC + MD5 miIO framing."""

    def test_encrypt_decrypt_roundtrip_and_packet_header(self) -> None:
        token = bytes.fromhex("00112233445566778899aabbccddeeff")
        payload = {"id": 1, "method": "miIO.info", "params": []}
        enc = encrypt_miio_payload(token, payload)
        pkt = build_miio_packet(token, 0x12345678, 999, enc)

        magic, length, _, did, stamp, body = parse_miio_header(pkt)
        self.assertEqual(magic, 0x2131)
        self.assertEqual(length, len(pkt))
        self.assertEqual(did, 0x12345678)
        self.assertEqual(stamp, 999)
        self.assertEqual(decrypt_miio_payload(token, body), payload)

    def test_wrong_token_raises_auth_error(self) -> None:
        tok1 = bytes.fromhex("00112233445566778899aabbccddeeff")
        tok2 = bytes.fromhex("ffeeddccbbaa99887766554433221100")
        enc = encrypt_miio_payload(tok1, {"id": 2, "result": []})
        with self.assertRaises(MiIOAuthError):
            decrypt_miio_payload(tok2, enc)

    def test_hello_packet_length(self) -> None:
        self.assertEqual(len(HELLO_PACKET), 32)
        magic, length, _, _, _, body = parse_miio_header(HELLO_PACKET)
        self.assertEqual((magic, length, body), (0x2131, 32, b""))


class TestJonrSpec(unittest.TestCase):
    """Test MIoT v4 spec mapping, property decoding, and helpers."""

    def test_actions_and_polling_properties(self) -> None:
        self.assertEqual((JonrAction.START_CLEAN.siid, JonrAction.START_CLEAN.aiid), (17, 1))
        self.assertEqual(JonrAction.START_CLEAN.build_params([3, "[3,4]"]), [(8, 3), (34, "[3,4]")])
        self.assertEqual((JonrAction.STOP_CLEAN.siid, JonrAction.STOP_CLEAN.aiid), (17, 3))
        self.assertEqual((JonrAction.PAUSE_SWEEPING.siid, JonrAction.PAUSE_SWEEPING.aiid), (2, 7))
        self.assertEqual((JonrAction.START_SWEEP.siid, JonrAction.START_SWEEP.aiid), (2, 1))
        self.assertNotIn((17, 46), ALL_READABLE_PROPERTIES)

    def test_apply_properties_and_error_decoding(self) -> None:
        st = JonrState()
        st.apply_properties(
            {
                (2, 2): 5,
                (16, 1): 84,
                (17, 9): 8,
                (17, 10): 0,
                (17, 12): 2,
                (17, 13): 3,
                (17, 14): 2,
                (17, 26): 420,
                (17, 27): 19,
                (17, 32): json.dumps([{"type": "filter", "used": 23}, {"type": "mop", "used": 10}]),
                (17, 34): "[3,4]",
                (17, 35): 4003,
                (17, 36): 2003,
                (17, 51): 0,
                (17, 52): 2,
                (17, 79): 4503,
            }
        )
        self.assertEqual(st.status_key, "sweeping_and_mopping")
        self.assertEqual(st.battery_level, 84)
        self.assertEqual(st.clean_type_key, "area_clean")
        self.assertEqual(st.fan_mode, "turbo")
        self.assertEqual(st.water_mode, "high")
        self.assertEqual(st.clean_count, 2)
        self.assertEqual(st.consumables_remaining["filter"], 77)
        self.assertEqual(st.consumables_remaining["mop"], 90)
        self.assertEqual(st.active_clean_ids, [3, 4])
        self.assertTrue(st.has_problem)
        self.assertTrue(st.needs_maintenance)
        self.assertEqual(error_description(st.robot_error_code), "Roller brush entangled")
        self.assertEqual(
            error_description(st.station_error_code, is_station=True),
            "Dirty water full or dirty water tank not installed",
        )
        self.assertEqual(message_description(2003)[1], "maintenance")

    def test_zone_and_rooms_helpers(self) -> None:
        self.assertEqual(expand_zone_coordinates([10, 20, 5, 25]), [5, 20, 10, 20, 10, 25, 5, 25])
        self.assertEqual(parse_rooms_map("3=Living Room, 4=Kitchen\n5=Hall"), {3: "Living Room", 4: "Kitchen", 5: "Hall"})


class TestXtlCloudMap(unittest.TestCase):
    """Test XTL LZ4 map parsing and pure-Python PNG rendering."""

    def test_parse_xtl_map_and_render_png(self) -> None:
        # 4x4 grid: 0=unknown, 1=wall, 2=floor, 3=room 3
        grid = bytes([1, 1, 1, 1, 1, 3, 3, 1, 1, 2, 2, 1, 1, 1, 1, 1])
        lz4_map = _encode_lz4_literals(grid)
        trace_raw = struct.pack("<HHBBB", 1, 1, 0, 0, 0) + struct.pack("<HHBBB", 2, 2, 0, 0, 0)
        lz4_trace = _encode_lz4_literals(trace_raw)

        f0 = json.dumps(
            {
                "width": 4,
                "height": 4,
                "xMin": 0,
                "yMax": 0,
                "resolution": 5,
                "chargePos": {"x": 1, "y": 1},
                "map": base64.b64encode(lz4_map).decode("ascii"),
            }
        )
        f1 = json.dumps(
            {
                "trace": base64.b64encode(lz4_trace).decode("ascii"),
                "lz4Len": len(trace_raw),
            }
        )
        f2 = json.dumps({"x": 2, "y": 2})
        f3 = json.dumps([{"room_id": 3, "name": "Office"}])

        bundle = json.dumps({"mapId": 1, "fields": [f0, f1, f2, f3]}).encode("utf-8")
        self.assertEqual(decode_lz4_block(lz4_map, expected_length=16), grid)

        parsed = parse_xtl_map_bundle(bundle)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual((parsed.width, parsed.height), (4, 4))
        self.assertEqual(len(parsed.clean_path), 2)
        self.assertEqual(parsed.rooms[0].room_id, 3)
        self.assertEqual(parsed.rooms[0].name, "Office")

        png = render_map_png(parsed, scale=2)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        ihdr_w, ihdr_h = struct.unpack(">II", png[16:24])
        self.assertEqual((ihdr_w, ihdr_h), (8, 8))

    def test_xtl_map_coordinate_transform_and_trace_flags(self) -> None:
        # 10x12 crop inside an 800x800 canvas:
        # x_origin = yMax = 353, y_origin = totalHeight - xMin - height = 800 - 308 - 12 = 480
        width, height = 10, 12
        grid = bytes([3] * (width * height))
        lz4_map = _encode_lz4_literals(grid)
        trace_raw = b"".join(
            [
                struct.pack("<HHhB", 355, 483, 120, 0x02),
                struct.pack("<HHhB", 357, 485, -45, 0x0A),
                struct.pack("<HHhB", 359, 486, 5, 0x80),
            ]
        )
        lz4_trace = _encode_lz4_literals(trace_raw)

        f0 = json.dumps(
            {
                "width": width,
                "height": height,
                "totalWidth": 800,
                "totalHeight": 800,
                "xMin": 308,
                "yMax": 353,
                "chargePos": {"x": 356, "y": 484, "a": -17998},
                "map": base64.b64encode(lz4_map).decode("ascii"),
            }
        )
        f1 = json.dumps(
            {
                "trace": base64.b64encode(lz4_trace).decode("ascii"),
                "lz4Len": len(trace_raw),
            }
        )
        f2 = json.dumps({"x": 357, "y": 484, "a": 5})

        bundle = json.dumps({"mapId": 1, "fields": [f0, f1, f2]}).encode("utf-8")
        parsed = parse_xtl_map_bundle(bundle)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.charger_pos, (3.0, 4.0))
        self.assertEqual(parsed.robot_pos, (4.0, 4.0))
        self.assertEqual(parsed.clean_path, [(2.0, 3.0), (4.0, 5.0), (6.0, 6.0)])
        self.assertEqual(parsed.clean_path_flags, [0x02, 0x0A, 0x80])

        png = render_map_png(parsed, scale=2)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        ihdr_w, ihdr_h = struct.unpack(">II", png[16:24])
        self.assertEqual((ihdr_w, ihdr_h), (20, 24))


class TestJonrMiIOClient(unittest.IsolatedAsyncioTestCase):
    """Test JonrMiIOClient retry behavior on transient corrupted miIO frames."""

    TOKEN_HEX = "00112233445566778899aabbccddeeff"
    WRONG_TOKEN_HEX = "ffeeddccbbaa99887766554433221100"
    DEVICE_ID = 0x12345678

    @classmethod
    def _token_bytes(cls) -> bytes:
        return bytes.fromhex(cls.TOKEN_HEX)

    @classmethod
    def _corrupted_padding_ciphertext(cls) -> bytes:
        token = cls._token_bytes()
        key = hashlib.md5(token).digest()
        iv = hashlib.md5(key + token).digest()
        enc = bytearray(_aes_cbc_encrypt(key, iv, b"{" + b"a" * 20 + b"}"))
        enc[15] ^= 0xFF  # Corrupt last byte of decrypted second block so PKCS7 fails.
        return bytes(enc)

    @classmethod
    def _invalid_json_ciphertext(cls) -> bytes:
        token = cls._token_bytes()
        key = hashlib.md5(token).digest()
        iv = hashlib.md5(key + token).digest()
        return _aes_cbc_encrypt(key, iv, b"not-json\x00")

    @classmethod
    def _reply_packet(
        cls,
        payload: dict[str, object],
        *,
        stamp: int = 101,
        token: bytes | None = None,
    ) -> bytes:
        tok = token or cls._token_bytes()
        return build_miio_packet(
            tok, cls.DEVICE_ID, stamp, encrypt_miio_payload(tok, payload)
        )

    @classmethod
    def _hello_reply(cls, stamp: int = 100) -> bytes:
        return build_miio_packet(cls._token_bytes(), cls.DEVICE_ID, stamp, b"")

    def _make_client(self) -> JonrMiIOClient:
        return JonrMiIOClient("192.0.2.10", self.TOKEN_HEX)

    def _read_req_id(self, packet: bytes) -> int:
        _, _, _, _, _, enc = parse_miio_header(packet)
        return int(decrypt_miio_payload(self._token_bytes(), enc)["id"])

    async def test_retry_on_corrupted_padding_after_valid_md5(self) -> None:
        client = self._make_client()
        seen_ids: list[int] = []
        calls = 0

        async def fake_exchange(packet: bytes) -> bytes:
            nonlocal calls
            calls += 1
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            req_id = self._read_req_id(packet)
            seen_ids.append(req_id)
            if len(seen_ids) == 1:
                return build_miio_packet(
                    self._token_bytes(),
                    self.DEVICE_ID,
                    101,
                    self._corrupted_padding_ciphertext(),
                )
            return self._reply_packet(
                {"id": req_id, "result": {"model": "xtl.vacuum.xm2216"}},
                stamp=102,
            )

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            info = await client.async_info()

        self.assertEqual(info, {"model": "xtl.vacuum.xm2216"})
        self.assertEqual(calls, 3)
        self.assertEqual(len(seen_ids), 2)
        self.assertNotEqual(seen_ids[0], seen_ids[1])

    async def test_retry_on_invalid_json_after_valid_md5(self) -> None:
        client = self._make_client()
        send_count = 0

        async def fake_exchange(packet: bytes) -> bytes:
            nonlocal send_count
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            send_count += 1
            req_id = self._read_req_id(packet)
            if send_count == 1:
                return build_miio_packet(
                    self._token_bytes(),
                    self.DEVICE_ID,
                    101,
                    self._invalid_json_ciphertext(),
                )
            return self._reply_packet({"id": req_id, "result": {"fw_ver": "4.5.6"}}, stamp=102)

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            info = await client.async_info()

        self.assertEqual(info, {"fw_ver": "4.5.6"})
        self.assertEqual(send_count, 2)

    async def test_corrupted_payload_exhausted_raises_protocol_error_not_auth_error(self) -> None:
        client = self._make_client()
        send_count = 0

        async def fake_exchange(packet: bytes) -> bytes:
            nonlocal send_count
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            send_count += 1
            return build_miio_packet(
                self._token_bytes(),
                self.DEVICE_ID,
                100 + send_count,
                self._corrupted_padding_ciphertext(),
            )

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
            self.assertRaises(MiIOProtocolError) as ctx,
        ):
            await client.async_info()

        self.assertNotIsInstance(ctx.exception, MiIOAuthError)
        self.assertEqual(send_count, 3)

    async def test_md5_mismatch_raises_auth_error_without_retry(self) -> None:
        client = self._make_client()
        wrong_token = bytes.fromhex(self.WRONG_TOKEN_HEX)
        calls = 0

        async def fake_exchange(packet: bytes) -> bytes:
            nonlocal calls
            calls += 1
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            req_id = self._read_req_id(packet)
            return self._reply_packet(
                {"id": req_id, "result": {}},
                stamp=101,
                token=wrong_token,
            )

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
            self.assertRaises(MiIOAuthError),
        ):
            await client.async_info()

        self.assertEqual(calls, 2)

    async def test_retry_on_empty_stamp_sync_frame(self) -> None:
        client = self._make_client()
        send_stamps: list[int] = []

        async def fake_exchange(packet: bytes) -> bytes:
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            _, _, _, _, req_stamp, _ = parse_miio_header(packet)
            send_stamps.append(req_stamp)
            req_id = self._read_req_id(packet)
            if len(send_stamps) == 1:
                return build_miio_packet(self._token_bytes(), self.DEVICE_ID, 250, b"")
            return self._reply_packet({"id": req_id, "result": {"ok": True}}, stamp=252)

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            info = await client.async_info()

        self.assertEqual(info, {"ok": True})
        self.assertEqual(len(send_stamps), 2)
        self.assertGreaterEqual(send_stamps[1], 251)
        self.assertEqual(client._device_stamp, 252)

    async def test_retry_on_response_id_mismatch(self) -> None:
        client = self._make_client()
        send_count = 0

        async def fake_exchange(packet: bytes) -> bytes:
            nonlocal send_count
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            send_count += 1
            req_id = self._read_req_id(packet)
            if send_count == 1:
                return self._reply_packet({"id": req_id + 999, "result": {"stale": True}})
            return self._reply_packet({"id": req_id, "result": {"fresh": True}}, stamp=102)

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            info = await client.async_info()

        self.assertEqual(info, {"fresh": True})
        self.assertEqual(send_count, 2)

    async def test_device_rpc_error_not_retried(self) -> None:
        client = self._make_client()
        calls = 0

        async def fake_exchange(packet: bytes) -> bytes:
            nonlocal calls
            calls += 1
            if packet == HELLO_PACKET:
                return self._hello_reply(100)
            req_id = self._read_req_id(packet)
            return self._reply_packet(
                {"id": req_id, "error": {"code": -5001, "message": "err"}}
            )

        with (
            patch.object(client, "_udp_exchange", side_effect=fake_exchange),
            patch("asyncio.sleep", new_callable=AsyncMock),
            self.assertRaises(MiIOProtocolError),
        ):
            await client.async_info()

        self.assertEqual(calls, 2)
