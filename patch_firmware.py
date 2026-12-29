import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

SOURCE_SHA256 = "178d280716b83b11180e8c333ae6d97c816661f8afead216bfe571289bad4780"
PATCHED_SHA256 = "02ff0a8a78f7e5fffc278fe4ef95703fc80fc24f911790857fbfc83c1d643ec6"


def image_layout(data: bytes) -> tuple[list[tuple[int, int, int]], int]:
    if len(data) < 24 or data[0] != 0xE9 or data[23] != 1:
        raise ValueError("Expected an ESP app image with an appended SHA-256 digest")
    segments = []
    offset = 24
    checksum = 0xEF
    for _ in range(data[1]):
        address, length = struct.unpack_from("<II", data, offset)
        offset += 8
        if offset + length > len(data):
            raise ValueError("Truncated image segment")
        segments.append((address, offset, length))
        for value in data[offset : offset + length]:
            checksum ^= value
        offset += length
    checksum_at = ((offset + 16) // 16) * 16 - 1
    if len(data) != checksum_at + 33:
        raise ValueError("Unexpected image trailer; signed images are not supported")
    if data[checksum_at] != checksum:
        raise ValueError("Invalid ESP segment checksum")
    if data[checksum_at + 1 :] != hashlib.sha256(data[: checksum_at + 1]).digest():
        raise ValueError("Invalid appended image SHA-256")
    return segments, checksum_at


def file_offset(segments: list[tuple[int, int, int]], address: int, size: int) -> int:
    for base, offset, length in segments:
        if base <= address and address + size <= base + length:
            return offset + address - base
    raise ValueError(f"Address {address:#x} is outside the image")


def temperature(microvolts: int, *, original: bool) -> float:
    voltage = microvolts // 1000 if original else microvolts
    supply = 3300.0 if original else 3300000.0
    return (1000.0 * voltage / (supply - voltage) - 100.0) / 0.38


def build(source: bytes) -> tuple[bytes, dict]:
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("Source fingerprint differs from the analyzed firmware")
    segments, checksum_at = image_layout(source)
    patches = [
        (
            0x420025CE,
            struct.pack("<I", 0x02854533),
            struct.pack("<I", 0x00050513),
            "BT: preserve filtered microvolts instead of dividing by 1000",
        ),
        (
            0x4200268E,
            struct.pack("<I", 0x02854533),
            struct.pack("<I", 0x00050513),
            "ET: preserve filtered microvolts instead of dividing by 1000",
        ),
        (
            0x3C1316A0,
            struct.pack("<d", 3300.0),
            struct.pack("<d", 3300000.0),
            "Express the shared divider supply constant in microvolts",
        ),
    ]
    candidate = bytearray(source)
    records = []
    allowed = set(range(checksum_at, len(source)))
    for address, expected, replacement, reason in patches:
        offset = file_offset(segments, address, len(expected))
        if source[offset : offset + len(expected)] != expected:
            raise ValueError(f"Unexpected preimage at {address:#x}")
        candidate[offset : offset + len(expected)] = replacement
        allowed.update(range(offset, offset + len(expected)))
        records.append(
            {
                "address": hex(address),
                "file_offset": hex(offset),
                "before": expected.hex(),
                "after": replacement.hex(),
                "reason": reason,
            }
        )
    checksum = 0xEF
    for _, offset, length in segments:
        for value in candidate[offset : offset + length]:
            checksum ^= value
    candidate[checksum_at] = checksum
    candidate[checksum_at + 1 :] = hashlib.sha256(candidate[: checksum_at + 1]).digest()
    result = bytes(candidate)
    image_layout(result)
    changed = [i for i, (old, new) in enumerate(zip(source, result, strict=True)) if old != new]
    if any(i not in allowed for i in changed):
        raise ValueError("Unexpected byte change outside the patch and integrity fields")
    if 2048000 * 1000 >= 2**31:
        raise ValueError("The conversion numerator would exceed signed 32-bit range")
    for microvolts in range(300000, 580001, 250):
        expected = (1000.0 * (microvolts / 1000.0) / (3300.0 - microvolts / 1000.0) - 100) / 0.38
        if not math.isclose(temperature(microvolts, original=False), expected, abs_tol=1e-10):
            raise ValueError("Patched conversion differs from the full-precision divider model")
    if hashlib.sha256(result).hexdigest() != PATCHED_SHA256:
        raise ValueError("Patched image differs from the tested build")
    manifest = {
        "source_sha256": SOURCE_SHA256,
        "patched_sha256": hashlib.sha256(result).hexdigest(),
        "size_bytes": len(result),
        "changed_byte_count": len(changed),
        "patches": records,
        "esp_checksum_verified": True,
        "appended_digest_verified": True,
        "change": "Temperature precision only; original PID gains, filtering and output mapping retained",
        "adc_configuration": {"BT_bits": 14, "ET_bits": 16, "gain": 1},
    }
    return result, manifest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Apply the temperature-precision patch to your own copy of the H7 firmware"
    )
    parser.add_argument("source", type=Path, help="the original firmware .bin")
    parser.add_argument("--output", type=Path, default=Path("h7-precision.bin"))
    args = parser.parse_args()
    if args.output.exists() and args.output.samefile(args.source):
        parser.error("the output would overwrite the original firmware")
    try:
        candidate, manifest = build(args.source.read_bytes())
    except (OSError, ValueError) as error:
        raise SystemExit(f"Not patched: {error}") from error
    args.output.write_bytes(candidate)
    if args.output.read_bytes() != candidate:
        raise SystemExit(f"Saved image differs: {args.output}")
    print(json.dumps(manifest, indent=2))
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
