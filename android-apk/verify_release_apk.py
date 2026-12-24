#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""التحقق من سلامة APK الإصدار قبل رفعه إلى GitHub Releases."""
from __future__ import annotations

import argparse
import hashlib
import io
import struct
import zipfile
from pathlib import Path

# بصمة شهادة التوقيع الأصلية المستخدمة منذ أول إصدار ميداني (18 ديسمبر 2026)
EXPECTED_CERT_SHA256 = "74c19ed492fe6af4f0b05cc3c9322abea834da1bd3d29527d8329e4d4a03e9de"
EXPECTED_PACKAGE = "sa.gov.traffic.alaridah.khafar"
MIN_APK_BYTES = 1_000_000
APK_SIG_BLOCK_MAGIC = b"APK Sig Block 42"
APK_SIGNATURE_SCHEME_V2_BLOCK_ID = 0x7109871A
APK_SIGNATURE_SCHEME_V3_BLOCK_ID = 0xF05368C0


def _u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def _read_utf16_len(buf: bytes, off: int) -> tuple[int, int]:
    n = _u16(buf, off)
    off += 2
    if n & 0x8000:
        n = ((n & 0x7FFF) << 16) | _u16(buf, off)
        off += 2
    return n, off


def _read_utf8_len(buf: bytes, off: int) -> tuple[int, int]:
    n = buf[off]
    off += 1
    if n & 0x80:
        n = ((n & 0x7F) << 8) | buf[off]
        off += 1
    return n, off


def _parse_string_pool(buf: bytes, off: int) -> tuple[list[str], int]:
    if off + 28 > len(buf) or _u16(buf, off) != 0x0001:
        raise ValueError("string pool missing")
    header_size = _u16(buf, off + 2)
    chunk_size = _u32(buf, off + 4)
    string_count = _u32(buf, off + 8)
    flags = _u32(buf, off + 16)
    strings_start = _u32(buf, off + 20)
    utf8 = bool(flags & (1 << 8))
    offsets_off = off + header_size
    strings: list[str] = []
    base = off + strings_start
    for i in range(string_count):
        so = _u32(buf, offsets_off + i * 4)
        p = base + so
        if utf8:
            _, p = _read_utf8_len(buf, p)
            n, p = _read_utf8_len(buf, p)
            strings.append(buf[p : p + n].decode("utf-8", "replace"))
        else:
            n, p = _read_utf16_len(buf, p)
            strings.append(buf[p : p + n * 2].decode("utf-16le", "replace"))
    return strings, off + chunk_size


def parse_manifest(apk_bytes: bytes) -> dict[str, str]:
    out = {
        "package": "",
        "version_name": "",
        "version_code": "",
        "min_sdk": "",
        "target_sdk": "",
    }
    with zipfile.ZipFile(io.BytesIO(apk_bytes)) as zf:
        manifest = zf.read("AndroidManifest.xml")
    if len(manifest) < 8 or _u16(manifest, 0) != 0x0003:
        raise ValueError("AndroidManifest.xml تالف")
    pos = _u16(manifest, 2)
    strings, pos = _parse_string_pool(manifest, pos)
    while pos + 8 <= len(manifest):
        ctype = _u16(manifest, pos)
        chunk_size = _u32(manifest, pos + 4)
        if chunk_size < 8:
            break
        if ctype == 0x0102 and pos + 36 <= len(manifest):
            name_idx = _u32(manifest, pos + 20)
            attr_size = _u16(manifest, pos + 26) or 20
            attr_count = _u16(manifest, pos + 28)
            tag = strings[name_idx] if 0 <= name_idx < len(strings) else ""
            attr_start = pos + 16 + (_u16(manifest, pos + 24) or 20)
            attrs: dict[str, str] = {}
            for i in range(attr_count):
                aoff = attr_start + i * attr_size
                if aoff + 20 > len(manifest):
                    break
                aname = _u32(manifest, aoff + 4)
                raw = _u32(manifest, aoff + 8)
                vtype = manifest[aoff + 15]
                vdata = _u32(manifest, aoff + 16)
                label = strings[aname] if 0 <= aname < len(strings) else ""
                raw_s = strings[raw] if raw != 0xFFFFFFFF and 0 <= raw < len(strings) else ""
                if raw_s:
                    attrs[label] = raw_s
                elif vtype == 3 and 0 <= vdata < len(strings):
                    attrs[label] = strings[vdata]
                elif vtype in (16, 17):
                    attrs[label] = str(vdata)
            if tag == "manifest":
                out["package"] = attrs.get("package", "")
                out["version_name"] = attrs.get("versionName", "")
                out["version_code"] = attrs.get("versionCode", "")
            elif tag == "uses-sdk":
                out["min_sdk"] = attrs.get("minSdkVersion", "")
                out["target_sdk"] = attrs.get("targetSdkVersion", "")
        pos += chunk_size
    return out


def _signing_block(data: bytes) -> bytes:
    eocd = data.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise ValueError("APK بلا نهاية ZIP صالحة")
    cd_offset = struct.unpack_from("<I", data, eocd + 16)[0]
    if cd_offset < 32 or data[cd_offset - 16 : cd_offset] != APK_SIG_BLOCK_MAGIC:
        raise ValueError("لا توجد كتلة توقيع APK v2/v3")
    size2 = struct.unpack_from("<Q", data, cd_offset - 24)[0]
    block_start = cd_offset - 8 - size2
    size1 = struct.unpack_from("<Q", data, block_start)[0]
    if size1 != size2:
        raise ValueError("حجم كتلة التوقيع غير متطابق")
    return data[block_start + 8 : cd_offset - 24]


def _id_value_pairs(block: bytes) -> list[tuple[int, bytes]]:
    off = 0
    pairs: list[tuple[int, bytes]] = []
    while off + 8 <= len(block):
        length = struct.unpack_from("<Q", block, off)[0]
        off += 8
        if length < 4 or off + length > len(block):
            break
        pair_id = struct.unpack_from("<I", block, off)[0]
        pairs.append((pair_id, block[off + 4 : off + length]))
        off += length
    return pairs


def _certs_from_scheme_block(val: bytes) -> list[bytes]:
    certs: list[bytes] = []
    if len(val) < 4:
        return certs
    signers_len = _u32(val, 0)
    signers = val[4 : 4 + signers_len]
    offset = 0
    while offset + 4 <= len(signers):
        signer_len = _u32(signers, offset)
        offset += 4
        signer = signers[offset : offset + signer_len]
        offset += signer_len
        if len(signer) < 4:
            continue
        signed_len = _u32(signer, 0)
        signed = signer[4 : 4 + signed_len]
        if len(signed) < 4:
            continue
        digests_len = _u32(signed, 0)
        pos = 4 + digests_len
        if pos + 4 > len(signed):
            continue
        certs_len = _u32(signed, pos)
        pos += 4
        blob = signed[pos : pos + certs_len]
        cpos = 0
        while cpos + 4 <= len(blob):
            clen = _u32(blob, cpos)
            cpos += 4
            certs.append(blob[cpos : cpos + clen])
            cpos += clen
    return certs


def signing_cert_sha256(data: bytes) -> tuple[str, list[str]]:
    pairs = _id_value_pairs(_signing_block(data))
    schemes = []
    certs: list[bytes] = []
    for pair_id, value in pairs:
        if pair_id == APK_SIGNATURE_SCHEME_V2_BLOCK_ID:
            schemes.append("v2")
            certs.extend(_certs_from_scheme_block(value))
        elif pair_id == APK_SIGNATURE_SCHEME_V3_BLOCK_ID:
            schemes.append("v3")
            if not certs:
                certs.extend(_certs_from_scheme_block(value))
    if not certs:
        raise ValueError("APK غير موقّع بتوقيع v2/v3")
    digest = hashlib.sha256(certs[0]).hexdigest()
    return digest, schemes


def verify_apk(path: Path, *, min_version_code: int) -> None:
    if not path.is_file():
        raise SystemExit(f"ملف APK غير موجود: {path}")
    data = path.read_bytes()
    if len(data) < MIN_APK_BYTES:
        raise SystemExit(f"حجم APK أصغر من المتوقع: {len(data)}")
    if data[:2] != b"PK":
        raise SystemExit("الملف ليس حزمة ZIP/APK")
    with zipfile.ZipFile(path) as zf:
        bad = zf.testzip()
        if bad:
            raise SystemExit(f"ملف تالف داخل APK: {bad}")
        names = set(zf.namelist())
        for required in ("AndroidManifest.xml", "classes.dex", "resources.arsc"):
            if required not in names:
                raise SystemExit(f"عنصر ناقص داخل APK: {required}")
        v1 = [n for n in names if n.startswith("META-INF/") and n.endswith((".RSA", ".DSA", ".EC"))]
        abis = sorted({n.split("/")[1] for n in names if n.startswith("lib/") and n.count("/") >= 2})
        dex = b"".join(zf.read(n) for n in names if n.startswith("classes") and n.endswith(".dex"))
        native_libs = {n for n in names if n.endswith(".so")}
    info = parse_manifest(data)
    cert, schemes = signing_cert_sha256(data)
    print(f"file={path}")
    print(f"size={len(data)}")
    print(f"sha256={hashlib.sha256(data).hexdigest()}")
    print(f"package={info['package']}")
    print(f"versionName={info['version_name']}")
    print(f"versionCode={info['version_code']}")
    print(f"minSdk={info['min_sdk']}")
    print(f"targetSdk={info['target_sdk']}")
    print(f"abis={','.join(abis)}")
    print(f"schemes={','.join(schemes)}")
    print(f"v1_signature_files={','.join(v1) if v1 else 'MISSING'}")
    print(f"certSha256={cert}")
    errors: list[str] = []
    if info["package"] != EXPECTED_PACKAGE:
        errors.append(f"applicationId غير متوقع: {info['package']}")
    try:
        version_code = int(info["version_code"] or "0")
    except ValueError:
        version_code = 0
    if version_code < min_version_code:
        errors.append(f"versionCode {version_code} أقل من {min_version_code}")
    if info["min_sdk"] and int(info["min_sdk"]) > 24:
        errors.append(f"minSdk مرتفع بشكل غير متوقع: {info['min_sdk']}")
    if "arm64-v8a" not in abis or "armeabi-v7a" not in abis:
        errors.append(f"معماريات ناقصة: {abis}")
    if "v2" not in schemes:
        errors.append("توقيع APK v2 مفقود")
    if not v1:
        errors.append("توقيع JAR v1 مفقود؛ بعض أجهزة Honor ترفض التثبيت بدونه")
    required_types = (
        b"Lcom/alcorlink/camera/AlDevManager;",
        b"LSecuGen/FDxSDKPro/JSGFPLib;",
    )
    for marker in required_types:
        if marker not in dex:
            errors.append(f"الكلاس مفقود من classes.dex: {marker.decode('ascii')}")
    for abi in ("arm64-v8a", "armeabi-v7a"):
        for so_file in ("libAlCamera.so", "libjnisgfplib.so"):
            so_name = f"lib/{abi}/{so_file}"
            if so_name not in native_libs:
                errors.append(f"المكتبة الأصلية مفقودة: {so_name}")
    if cert != EXPECTED_CERT_SHA256:
        errors.append(
            "شهادة التوقيع لا تطابق إصدارات ميدان الخفر السابقة: "
            f"{cert} != {EXPECTED_CERT_SHA256}"
        )
    if errors:
        raise SystemExit("فشل التحقق من APK:\n- " + "\n- ".join(errors))
    print("APK verification passed.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("apk")
    parser.add_argument("--min-version-code", type=int, default=15)
    args = parser.parse_args()
    verify_apk(Path(args.apk), min_version_code=args.min_version_code)


if __name__ == "__main__":
    main()
