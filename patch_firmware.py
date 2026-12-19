"""Enable experimental pet detection in one known Reolink RLC-510A image."""

import argparse
import hashlib
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import zlib

from lzo_encode import compress_lzo
from ubifs_lzo import decompress_lzo, raw_crc


OUTPUT_NAME = "IPC_523128M5MP.952_24022167.RLC-510A.OV05A10.5MP.REOLINK.pak"
SOURCE_SHA256 = "0f11d5cae82cde34819917ba5b99b978560409089b602652eb6176f09ed61d82"
OUTPUT_SHA256 = "9a91a9905bc664da3ab175a71d8d4ad1bf4ae633353188cbc367f2878a4dd749"
IMAGE_SIZE = 45_983_039
# Absolute offsets in the exact input image identified by SOURCE_SHA256.
DATA_NODES = (0x1EC10B7, 0x1EC18A7)


def uint32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def package_crc(data):
    # This package format covers these regions in this order.
    return raw_crc(data[0x728:], data[8:9] + b"\x00" + data[10:12], data[12:0x34C])


def node_crc(data, start, end):
    return zlib.crc32(data[start + 8:end]) ^ 0xFFFFFFFF


def read_camera_profile(data):
    chunks = []
    regions = []
    for start in DATA_NODES:
        end = start + uint32(data, start + 16)
        payload = start + 48
        if data[start:start + 4] != b"\x31\x18\x10\x06" or data[start + 20] != 1:
            raise ValueError("Unexpected UBIFS data node")
        if data[start + 44:start + 48] != b"\x01\x00\x00\x00":
            raise ValueError("Unexpected UBIFS compression metadata")
        if node_crc(data, start, end) != uint32(data, start + 4):
            raise ValueError("UBIFS data node CRC mismatch")

        logical_size = uint32(data, start + 40)
        chunk, _ = decompress_lzo(data[payload:end], logical_size)
        chunks.append(chunk)
        regions.append((start, payload, end, len(chunk)))
    return b"".join(chunks), regions


def patch_image(original):
    if hashlib.sha256(original).hexdigest() != SOURCE_SHA256:
        raise ValueError("Input SHA-256 differs from the supported stock firmware. See README.md.")
    if package_crc(original) != uint32(original, 4):
        raise ValueError("Input package CRC mismatch")

    profile, regions = read_camera_profile(original)
    if profile.count(b'\nai_type="7"\n') != 1 or not profile.endswith(b"\n/>\n"):
        raise ValueError("Unexpected camera profile layout")
    # Remove one redundant newline to preserve the file's logical size.
    edited = profile.replace(b'\nai_type="7"\n', b'\nai_type="23"\n')[:-4] + b"/>\n"
    expected_xml = ET.fromstring(profile)
    expected_xml.set("ai_type", "23")
    actual_xml = ET.fromstring(edited)
    if len(edited) != len(profile) or ET.tostring(expected_xml) != ET.tostring(actual_xml):
        raise ValueError("Unexpected change to the XML profile")

    output = bytearray(original)
    position = 0
    for start, payload, end, logical_size in regions:
        chunk = edited[position:position + logical_size]
        compressed, _ = compress_lzo(chunk, end - payload)
        output[payload:end] = compressed
        struct.pack_into("<I", output, start + 4, node_crc(output, start, end))
        position += logical_size
    struct.pack_into("<I", output, 4, package_crc(output))

    if read_camera_profile(output)[0] != edited or package_crc(output) != uint32(output, 4):
        raise ValueError("Output failed its profile or CRC verification")
    if hashlib.sha256(output).hexdigest() != OUTPUT_SHA256:
        raise ValueError("Output differs from the firmware tested on the camera")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Extracted official .pak file")
    parser.add_argument(
        "--output-dir", type=Path,
        help="Existing output directory. Defaults to the directory containing the source.",
    )
    args = parser.parse_args()
    output_dir = args.output_dir if args.output_dir is not None else args.source.parent
    output_path = output_dir / OUTPUT_NAME
    try:
        if args.source.stat().st_size != IMAGE_SIZE:
            raise ValueError("Input size differs from the supported stock firmware. See README.md.")
        if output_path.exists():
            raise FileExistsError(f"Output already exists: {output_path}")
        output = patch_image(args.source.read_bytes())
        with output_path.open("xb") as file:
            file.write(output)
    except (OSError, ValueError, ET.ParseError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(f"Created {output_path}")
    print(f"SHA-256 {OUTPUT_SHA256}")


if __name__ == "__main__":
    main()
