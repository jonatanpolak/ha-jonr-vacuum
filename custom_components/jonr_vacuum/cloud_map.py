"""Optional Xiaomi Cloud map fetcher, XTL LZ4 decoder, and pure-Python PNG renderer."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
import gzip
import hashlib
import json
import os
import struct
import time
from typing import Any
import urllib.parse
import zlib

import aiohttp


class XiaomiCloudError(Exception):
    """Error communicating with Xiaomi Cloud interim file API."""


def api_base_url(region: str) -> str:
    norm = region.strip().lower() or "de"
    if norm == "cn":
        return "https://api.io.mi.com/app"
    return f"https://{norm}.api.io.mi.com/app"


def generate_nonce(millis: int | None = None) -> str:
    ms = millis if millis is not None else int(time.time() * 1000)
    rand8 = os.urandom(8)
    mins = struct.pack(">I", ms // 60_000)
    return base64.b64encode(rand8 + mins).decode("ascii")


def signed_nonce(ssecurity: str, nonce: str) -> str:
    sec_bytes = base64.b64decode(ssecurity)
    nonce_bytes = base64.b64decode(nonce)
    digest = hashlib.sha256(sec_bytes + nonce_bytes).digest()
    return base64.b64encode(digest).decode("ascii")


def _normalize_api_path(url: str) -> str:
    path = urllib.parse.urlparse(url).path or url
    if path.startswith("/app/"):
        return "/" + path[5:]
    return path


def generate_enc_signature(
    url: str,
    method: str,
    s_nonce: str,
    ordered_params: list[tuple[str, str]],
) -> str:
    parts = [method.upper(), _normalize_api_path(url)]
    for k, v in ordered_params:
        parts.append(f"{k}={v}")
    parts.append(s_nonce)
    digest = hashlib.sha1("&".join(parts).encode("utf-8")).digest()
    return base64.b64encode(digest).decode("ascii")


def rc4_transform(key: bytes, data: bytes) -> bytes:
    """Xiaomi RC4 cipher (discards first 1024 keystream bytes)."""
    if not key:
        return data
    s = list(range(256))
    j = 0
    key_len = len(key)
    for i in range(256):
        j = (j + s[i] + key[i % key_len]) & 0xFF
        s[i], s[j] = s[j], s[i]

    i = 0
    j = 0
    for _ in range(1024):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]

    out = bytearray(len(data))
    for idx, b in enumerate(data):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        out[idx] = b ^ s[(s[i] + s[j]) & 0xFF]
    return bytes(out)


def encrypt_rc4(password_b64: str, payload: bytes) -> str:
    key = base64.b64decode(password_b64)
    return base64.b64encode(rc4_transform(key, payload)).decode("ascii")


def decrypt_rc4(password_b64: str, payload_b64: str) -> bytes:
    key = base64.b64decode(password_b64)
    cipher = base64.b64decode(payload_b64)
    return rc4_transform(key, cipher)


def decode_lz4_block(src: bytes, expected_length: int | None = None) -> bytes | None:
    """Decode raw LZ4 block without external C libraries."""
    n = len(src)
    if n == 0:
        return None
    max_limit = 4 * 1024 * 1024
    out = bytearray()
    i = 0
    while i < n:
        token = src[i]
        i += 1
        lit_len = token >> 4
        if lit_len == 15:
            while i < n:
                b = src[i]
                i += 1
                lit_len += b
                if b != 255:
                    break
        if lit_len < 0 or i + lit_len > n or len(out) + lit_len > max_limit:
            return None
        if lit_len > 0:
            out.extend(src[i : i + lit_len])
            i += lit_len
        if i >= n:
            break
        if i + 2 > n:
            return None
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset <= 0 or offset > len(out):
            return None
        match_len = (token & 0x0F) + 4
        if (token & 0x0F) == 15:
            while i < n:
                b = src[i]
                i += 1
                match_len += b
                if b != 255:
                    break
        if len(out) + match_len > max_limit:
            return None
        for _ in range(match_len):
            out.append(out[-offset])
        if expected_length is not None and len(out) > expected_length:
            return None
    return bytes(out)


def _decode_b64(text: str) -> bytes | None:
    cleaned = "".join(text.split()).replace("-", "+").replace("_", "/")
    if len(cleaned) < 4:
        return None
    if rem := len(cleaned) % 4:
        cleaned += "=" * (4 - rem)
    try:
        return base64.b64decode(cleaned, validate=True)
    except Exception:
        return None


def _decode_json_container(raw: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    if not isinstance(raw, str):
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    if (stripped.startswith("{") and stripped.endswith("}")) or (
        stripped.startswith("[") and stripped.endswith("]")
    ):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass
    if b := _decode_b64(stripped):
        try:
            return json.loads(b.decode("utf-8"))
        except Exception:
            pass
    return None


def _expand_candidates(raw_bytes: bytes) -> list[bytes]:
    candidates: list[bytes] = [raw_bytes]
    for fn in (
        gzip.decompress,
        zlib.decompress,
        lambda d: zlib.decompress(d, -zlib.MAX_WBITS),
        decode_lz4_block,
    ):
        try:
            res = fn(raw_bytes)
            if res:
                candidates.append(res)
        except Exception:
            pass
    return candidates


@dataclass(slots=True)
class DecodedRoom:
    room_id: int
    name: str


@dataclass(slots=True)
class ParsedXTLMap:
    """Decoded Jonr P20 Pro floor plan."""

    width: int
    height: int
    grid_pixels: bytes  # 0=unknown, 1=floor, 2=wall, >=10 => room_id = px - 10
    rooms: list[DecodedRoom] = field(default_factory=list)
    charger_pos: tuple[float, float] | None = None
    robot_pos: tuple[float, float] | None = None
    clean_path: list[tuple[float, float]] = field(default_factory=list)
    clean_path_flags: list[int] = field(default_factory=list)
    map_name: str | None = None


def _parse_point(raw: Any) -> tuple[float, float] | None:
    obj = _decode_json_container(raw) if isinstance(raw, str) else raw
    if isinstance(obj, dict):
        x = obj.get("x")
        y = obj.get("y")
        if x is not None and y is not None:
            return float(x), float(y)
    elif isinstance(obj, (list, tuple)) and len(obj) >= 2:
        return float(obj[0]), float(obj[1])
    return None


def parse_xtl_map_bundle(
    map_data: bytes | None, map_infos: bytes | None = None
) -> ParsedXTLMap | None:
    """Parse XTL JSON+LZ4 map bundle (and optional 17.13 map-infos)."""
    room_names: dict[int, str] = {}
    active_map_name: str | None = None

    if map_infos:
        for cand in _expand_candidates(map_infos):
            try:
                info_obj = json.loads(cand.decode("utf-8"))
            except Exception:
                continue
            entries = info_obj if isinstance(info_obj, list) else [info_obj]
            for item in entries:
                if not isinstance(item, dict):
                    continue
                if isinstance(item.get("mapName"), str) and item.get("isCurrent"):
                    active_map_name = item["mapName"]
                for key in ("areas", "rooms", "roomInfos"):
                    areas = _decode_json_container(item.get(key))
                    if isinstance(areas, list):
                        for r in areas:
                            if not isinstance(r, dict):
                                continue
                            rid = r.get("room_id") or r.get("roomId") or r.get("id")
                            rname = r.get("name") or r.get("roomName")
                            if rid is not None and isinstance(rname, str) and rname.strip():
                                room_names[int(rid)] = rname.strip()

    if not map_data:
        return None

    root_dict: dict[str, Any] | None = None
    for cand in _expand_candidates(map_data):
        try:
            obj = json.loads(cand.decode("utf-8"))
            if isinstance(obj, dict) and isinstance(obj.get("fields"), list):
                root_dict = obj
                break
        except Exception:
            continue
    if root_dict is None:
        return None

    fields = root_dict["fields"]
    if not fields:
        return None
    f0 = _decode_json_container(fields[0])
    if not isinstance(f0, dict):
        return None

    width = int(f0.get("width") or 0)
    height = int(f0.get("height") or 0)
    if width <= 0 or height <= 0:
        return None

    x_min = float(f0.get("xMin") or 0.0)
    y_max = float(f0.get("yMax") or 0.0)
    total_height = float(f0.get("totalHeight") or 0.0)
    map_b64 = f0.get("map")
    if not isinstance(map_b64, str) or not (map_comp := _decode_b64(map_b64)):
        return None
    expected = width * height
    pixels_raw = decode_lz4_block(map_comp, expected_length=expected)
    if pixels_raw is None or len(pixels_raw) != expected:
        return None

    grid = bytearray(expected)
    for y in range(height):
        src_row = (height - 1 - y) * width
        dst_row = y * width
        for x in range(width):
            px = pixels_raw[src_row + x]
            if px == 0:
                grid[dst_row + x] = 0
            elif px == 1:
                grid[dst_row + x] = 2
            elif px == 2:
                grid[dst_row + x] = 1
            else:
                grid[dst_row + x] = min(255, 10 + px)

    x_origin = y_max
    y_origin = (total_height - x_min - float(height)) if total_height > 0 else x_min

    def to_local(pt: tuple[float, float] | None) -> tuple[float, float] | None:
        if pt is None:
            return None
        return (pt[0] - x_origin, pt[1] - y_origin)

    charger = to_local(_parse_point(f0.get("chargePos")))
    robot = to_local(_parse_point(fields[2])) if len(fields) > 2 else None

    clean_path: list[tuple[float, float]] = []
    clean_path_flags: list[int] = []
    if len(fields) > 1 and isinstance(f1 := _decode_json_container(fields[1]), dict):
        if isinstance(trace_b64 := f1.get("trace"), str) and (
            trace_comp := _decode_b64(trace_b64)
        ):
            lz4_len = int(f1["lz4Len"]) if f1.get("lz4Len") is not None else None
            if trace_raw := decode_lz4_block(trace_comp, expected_length=lz4_len):
                for idx in range(0, len(trace_raw) - 6, 7):
                    wx, wy, _angle, flag = struct.unpack_from("<HHhB", trace_raw, idx)
                    clean_path.append((float(wx) - x_origin, float(wy) - y_origin))
                    clean_path_flags.append(flag)

    rooms: list[DecodedRoom] = []
    seen_ids: set[int] = set()
    if len(fields) > 3 and isinstance(areas := _decode_json_container(fields[3]), list):
        for r in areas:
            if not isinstance(r, dict):
                continue
            rid_raw = r.get("room_id") or r.get("roomId") or r.get("id")
            if rid_raw is None:
                continue
            rid = int(rid_raw)
            name = (
                (r.get("name") or r.get("roomName") or "").strip()
                or room_names.get(rid)
                or f"Room {rid}"
            )
            if rid not in seen_ids:
                seen_ids.add(rid)
                rooms.append(DecodedRoom(room_id=rid, name=name))

    for rid, rname in sorted(room_names.items()):
        if rid not in seen_ids:
            seen_ids.add(rid)
            rooms.append(DecodedRoom(room_id=rid, name=rname))

    return ParsedXTLMap(
        width=width,
        height=height,
        grid_pixels=bytes(grid),
        rooms=rooms,
        charger_pos=charger,
        robot_pos=robot,
        clean_path=clean_path,
        clean_path_flags=clean_path_flags,
        map_name=active_map_name,
    )


_ROOM_PALETTE: tuple[tuple[int, int, int], ...] = (
    (74, 144, 226),
    (46, 204, 113),
    (241, 196, 15),
    (230, 126, 34),
    (155, 89, 182),
    (26, 188, 156),
    (231, 76, 60),
    (52, 152, 219),
)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def render_map_png(parsed: ParsedXTLMap, *, scale: int = 2) -> bytes:
    """Render ParsedXTLMap into an RGB PNG using stdlib zlib (zero Pillow dep)."""
    s = max(1, min(4, scale))
    w, h = parsed.width * s, parsed.height * s
    rgb = bytearray(w * h * 3)

    # Background & room fill
    for y in range(parsed.height):
        src_row = y * parsed.width
        for x in range(parsed.width):
            px = parsed.grid_pixels[src_row + x]
            if px == 0:
                color = (18, 22, 28)
            elif px == 1:
                color = (62, 74, 92)
            elif px == 2:
                color = (220, 228, 238)
            else:
                color = _ROOM_PALETTE[(px - 10) % len(_ROOM_PALETTE)]

            for sy in range(s):
                base = ((y * s + sy) * w + x * s) * 3
                for sx in range(s):
                    off = base + sx * 3
                    rgb[off] = color[0]
                    rgb[off + 1] = color[1]
                    rgb[off + 2] = color[2]

    def draw_dot(pt: tuple[float, float] | None, color: tuple[int, int, int], radius: int) -> None:
        if pt is None:
            return
        cx, cy = int(round(pt[0] * s)), int(round(pt[1] * s))
        r2 = radius * radius
        for dy in range(-radius, radius + 1):
            py = cy + dy
            if not 0 <= py < h:
                continue
            for dx in range(-radius, radius + 1):
                px_x = cx + dx
                if not 0 <= px_x < w or dx * dx + dy * dy > r2:
                    continue
                off = (py * w + px_x) * 3
                rgb[off] = color[0]
                rgb[off + 1] = color[1]
                rgb[off + 2] = color[2]

    def blend_px(px_x: int, py: int, color: tuple[int, int, int], alpha: float) -> None:
        if 0 <= px_x < w and 0 <= py < h:
            off = (py * w + px_x) * 3
            inv = 1.0 - alpha
            rgb[off] = int(rgb[off] * inv + color[0] * alpha)
            rgb[off + 1] = int(rgb[off + 1] * inv + color[1] * alpha)
            rgb[off + 2] = int(rgb[off + 2] * inv + color[2] * alpha)

    def draw_line(
        p0: tuple[float, float],
        p1: tuple[float, float],
        color: tuple[int, int, int],
        alpha: float,
    ) -> None:
        x0, y0 = int(round(p0[0] * s)), int(round(p0[1] * s))
        x1, y1 = int(round(p1[0] * s)), int(round(p1[1] * s))
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            blend_px(x0, y0, color, alpha)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    if len(parsed.clean_path) == 1:
        draw_dot(parsed.clean_path[0], (255, 255, 255), max(1, s // 2))
    else:
        for i in range(1, len(parsed.clean_path)):
            p0 = parsed.clean_path[i - 1]
            p1 = parsed.clean_path[i]
            if (p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 > 144:
                continue
            flag = parsed.clean_path_flags[i] if i < len(parsed.clean_path_flags) else 0
            if flag & 0x80:
                draw_line(p0, p1, (220, 230, 245), 0.35)
            else:
                draw_line(p0, p1, (255, 255, 255), 0.85)

    draw_dot(parsed.charger_pos, (46, 204, 113), max(3, s * 2 + 1))
    draw_dot(parsed.robot_pos, (255, 255, 255), max(2, s * 2))
    draw_dot(parsed.robot_pos, (255, 72, 88), max(2, s * 2 - 1))

    scanlines = bytearray()
    row_stride = w * 3
    for y in range(h):
        scanlines.append(0)
        start = y * row_stride
        scanlines.extend(rgb[start : start + row_stride])

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(scanlines), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


class XiaomiCloudMapClient:
    """Async client to download interim map/info blobs from Xiaomi Cloud."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        region: str,
        user_id: str,
        ssecurity: str,
        service_token: str,
    ) -> None:
        self._session = session
        self.region = region
        self.user_id = user_id
        self.ssecurity = ssecurity
        self.service_token = service_token

    async def _execute_encrypted_api(
        self, api_path: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        url = api_base_url(self.region) + api_path
        payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        nonce = generate_nonce()
        s_nonce = signed_nonce(self.ssecurity, nonce)

        work = [("data", payload_json)]
        rc4_hash = generate_enc_signature(url, "POST", s_nonce, work)
        work.append(("rc4_hash__", rc4_hash))
        encrypted = [(k, encrypt_rc4(s_nonce, v.encode("utf-8"))) for k, v in work]
        sig = generate_enc_signature(url, "POST", s_nonce, encrypted)
        encrypted.extend(
            [("signature", sig), ("ssecurity", self.ssecurity), ("_nonce", nonce)]
        )

        cookies = "; ".join(
            [
                f"userId={self.user_id}",
                f"yetAnotherServiceToken={self.service_token}",
                f"serviceToken={self.service_token}",
                "locale=en_GB",
                "channel=MI_APP_STORE",
            ]
        )
        headers = {
            "Accept-Encoding": "identity",
            "User-Agent": "homeassistant-jonr/1.0 APP/com.xiaomi.mihome APPV/10.5.201",
            "Content-Type": "application/x-www-form-urlencoded",
            "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2",
            "MIOT-ENCRYPT-ALGORITHM": "ENCRYPT-RC4",
            "Cookie": cookies,
        }
        body = urllib.parse.urlencode(encrypted)
        timeout = aiohttp.ClientTimeout(total=15)
        async with self._session.post(
            url, data=body.encode("utf-8"), headers=headers, timeout=timeout
        ) as resp:
            if resp.status in (401, 403):
                raise XiaomiCloudError(f"Xiaomi Cloud auth rejected ({resp.status})")
            if resp.status != 200:
                raise XiaomiCloudError(f"Xiaomi Cloud HTTP {resp.status}")
            raw_text = (await resp.text()).strip()

        if raw_text.startswith("{"):
            return json.loads(raw_text)
        decrypted = decrypt_rc4(s_nonce, raw_text)
        return json.loads(decrypted.decode("utf-8"))

    async def _fetch_object(self, obj_name: str | None) -> bytes | None:
        if not obj_name:
            return None
        clean = obj_name.strip()
        if not clean:
            return None
        if clean.startswith("{") or clean.startswith("["):
            return clean.encode("utf-8")

        for endpoint in (
            "/v2/home/get_interim_file_url_pro",
            "/v2/home/get_interim_file_url",
            "/home/getmapfileurl",
        ):
            try:
                resp = await self._execute_encrypted_api(endpoint, {"obj_name": clean})
            except Exception:
                continue
            if resp.get("code") != 0:
                continue
            result = resp.get("result")
            url: str | None = None
            if isinstance(result, dict):
                url = result.get("url") or (
                    result.get("url_list")[0] if result.get("url_list") else None
                )
            elif isinstance(result, list) and result:
                url = result[0]
            elif isinstance(result, str):
                url = result
            if url:
                async with self._session.get(
                    url, timeout=aiohttp.ClientTimeout(total=15)
                ) as dl:
                    if dl.status == 200:
                        return await dl.read()
        return None

    async def async_fetch_and_render(
        self, data_obj: str | None, info_obj: str | None
    ) -> tuple[ParsedXTLMap | None, bytes | None]:
        data_bytes = await self._fetch_object(data_obj)
        info_bytes = await self._fetch_object(info_obj)
        parsed = parse_xtl_map_bundle(data_bytes, info_bytes)
        if parsed is None:
            return None, None
        return parsed, render_map_png(parsed)
