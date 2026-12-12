"""Read Android APK metadata without executing the APK or requiring an SDK."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from struct import unpack_from
from zipfile import BadZipFile, ZipFile


class ApkError(ValueError):
    pass


@dataclass(frozen=True)
class ApkInfo:
    path: Path
    package: str | None
    version_name: str | None
    version_code: int | None
    min_sdk: int | None
    target_sdk: int | None
    label: str | None
    abis: tuple[str, ...]
    size_bytes: int


def _string(data: bytes, off: int, utf8: bool) -> str:
    def length8(i):
        x = data[i]
        return (((x & 0x7F) << 8) | data[i + 1], i + 2) if x & 0x80 else (x, i + 1)

    def length16(i):
        x = unpack_from("<H", data, i)[0]
        return (
            (((x & 0x7FFF) << 16) | unpack_from("<H", data, i + 2)[0], i + 4)
            if x & 0x8000
            else (x, i + 2)
        )

    if utf8:
        _, off = length8(off)
        size, off = length8(off)
        return data[off : off + size].decode("utf-8", "replace")
    size, off = length16(off)
    return data[off : off + size * 2].decode("utf-16le", "replace")


def parse_manifest(data: bytes) -> dict[str, str | int]:
    if len(data) < 8 or unpack_from("<H", data, 0)[0] != 0x0003:
        raise ApkError("AndroidManifest.xml is not binary Android XML")
    result = {}
    strings = []
    off = 8
    try:
        while off + 8 <= len(data):
            kind, header, size = unpack_from("<HHI", data, off)
            if size < 8 or off + size > len(data):
                raise ApkError("Malformed manifest chunk")
            if kind == 0x0001:
                count, _, flags, strings_start, _ = unpack_from("<IIIII", data, off + 8)
                if count > 100000:
                    raise ApkError("Manifest string pool is too large")
                utf8 = bool(flags & 0x100)
                strings = [
                    _string(
                        data,
                        off + strings_start + unpack_from("<I", data, off + header + i * 4)[0],
                        utf8,
                    )
                    for i in range(count)
                ]
            elif kind == 0x0102 and strings:
                name_index = unpack_from("<I", data, off + 20)[0]
                name = strings[name_index] if name_index < len(strings) else ""
                if name in ("manifest", "uses-sdk", "application"):
                    attr_start, attr_size, attr_count = unpack_from("<HHH", data, off + 24)
                    if attr_count > 1000 or attr_size < 20:
                        raise ApkError("Malformed manifest attributes")
                    for i in range(attr_count):
                        a = off + 16 + attr_start + i * attr_size
                        if a + 20 > off + size:
                            raise ApkError("Malformed manifest attribute")
                        key_index, raw_index = unpack_from("<II", data, a + 4)
                        key = strings[key_index] if key_index < len(strings) else ""
                        dtype = data[a + 15]
                        value = unpack_from("<I", data, a + 16)[0]
                        if raw_index < len(strings):
                            val = strings[raw_index]
                        elif dtype == 0x03 and value < len(strings):
                            val = strings[value]
                        elif dtype in (0x10, 0x11):
                            val = value
                        else:
                            continue
                        if name == "manifest" and key in ("package", "versionName", "versionCode"):
                            result[key] = val
                        elif name == "uses-sdk" and key in ("minSdkVersion", "targetSdkVersion"):
                            result[key] = val
                        elif name == "application" and key == "label" and isinstance(val, str):
                            result[key] = val
            off += size
    except (IndexError, UnicodeError, ValueError) as exc:
        raise ApkError("Malformed AndroidManifest.xml") from exc
    return result


def inspect_apk(path: Path) -> ApkInfo:
    path = path.expanduser().resolve()
    if not path.is_file() or path.suffix.lower() != ".apk":
        raise ApkError("Select an APK file")
    try:
        with ZipFile(path) as z:
            names = z.namelist()
            if len(names) > 50000:
                raise ApkError("APK has too many archive entries")
            if "AndroidManifest.xml" not in names:
                raise ApkError("APK has no AndroidManifest.xml")
            if z.getinfo("AndroidManifest.xml").file_size > 4 * 1024 * 1024:
                raise ApkError("APK manifest is too large")
            data = z.read("AndroidManifest.xml")
            abis = tuple(
                sorted(
                    {n.split("/")[1] for n in names if n.startswith("lib/") and n.count("/") >= 2}
                )
            )
    except (BadZipFile, KeyError) as exc:
        raise ApkError("Invalid APK archive") from exc
    meta = parse_manifest(data)

    def number(k):
        try:
            return int(meta[k])
        except (KeyError, ValueError, TypeError):
            return None

    return ApkInfo(
        path,
        str(meta["package"]) if "package" in meta else None,
        str(meta["versionName"]) if "versionName" in meta else None,
        number("versionCode"),
        number("minSdkVersion"),
        number("targetSdkVersion"),
        str(meta["label"]) if "label" in meta else None,
        abis,
        path.stat().st_size,
    )


def compatibility(
    info: ApkInfo, sdk: int, device_abis: list[str], available_kib: int | None
) -> list[str]:
    problems = []
    if info.min_sdk is not None and info.min_sdk > sdk:
        problems.append(f"Requires Android API {info.min_sdk}; device has {sdk}")
    if info.abis and not set(info.abis).intersection(device_abis):
        problems.append("APK native libraries do not match device ABIs")
    if available_kib is not None and info.size_bytes > available_kib * 1024:
        problems.append("APK file exceeds available /data space")
    return problems
