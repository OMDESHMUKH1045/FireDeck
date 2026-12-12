"""Synthetic Android binary XML fixture; no third-party APK is redistributed."""

from pathlib import Path
from struct import pack
from zipfile import ZipFile

from firedeck.apk import inspect_apk


def _pool(strings):
    encoded = []
    offsets = []
    size = 0
    for value in strings:
        raw = value.encode()
        item = bytes([len(value), len(raw)]) + raw + b"\0"
        offsets.append(size)
        encoded.append(item)
        size += len(item)
    payload = b"".join(encoded)
    header_size = 28
    string_start = header_size + 4 * len(strings)
    return (
        pack("<HHI", 1, header_size, string_start + len(payload))
        + pack("<IIIII", len(strings), 0, 0x100, string_start, 0)
        + b"".join(pack("<I", x) for x in offsets)
        + payload
    )


def _element(name_index, attrs):
    attr_data = b""
    for key_index, raw_index, data_type, value in attrs:
        attr_data += pack("<IIIHBBI", 0xFFFFFFFF, key_index, raw_index, 8, 0, data_type, value)
    header = pack("<HHIII", 0x0102, 16, 36 + len(attr_data), 0, 0xFFFFFFFF)
    ext = pack("<IIHHHHHH", 0xFFFFFFFF, name_index, 20, 20, len(attrs), 0, 0, 0)
    return header + ext + attr_data


def test_binary_manifest_and_abi(tmp_path: Path):
    strings = [
        "manifest",
        "package",
        "versionName",
        "versionCode",
        "uses-sdk",
        "minSdkVersion",
        "targetSdkVersion",
        "application",
        "label",
        "org.example.firedeck",
        "1.2",
        "Test App",
    ]
    chunks = (
        _pool(strings)
        + _element(0, [(1, 9, 3, 9), (2, 10, 3, 10), (3, 0xFFFFFFFF, 0x10, 12)])
        + _element(4, [(5, 0xFFFFFFFF, 0x10, 26), (6, 0xFFFFFFFF, 0x10, 35)])
        + _element(7, [(8, 11, 3, 11)])
    )
    manifest = pack("<HHI", 3, 8, 8 + len(chunks)) + chunks
    path = tmp_path / "test.apk"
    with ZipFile(path, "w") as z:
        z.writestr("AndroidManifest.xml", manifest)
        z.writestr("lib/armeabi-v7a/libtest.so", b"test")
    info = inspect_apk(path)
    assert (info.package, info.version_name, info.version_code) == (
        "org.example.firedeck",
        "1.2",
        12,
    )
    assert (info.min_sdk, info.target_sdk, info.label) == (26, 35, "Test App")
    assert info.abis == ("armeabi-v7a",)
