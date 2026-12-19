from dataclasses import dataclass
import struct
import zlib

@dataclass(frozen=True)
class Token:
    offset: int
    end: int
    length: int
    distance: int = 0

def decompress_lzo(data, expected):
    result = bytearray()
    tokens = []
    pos = 0

    def read_extended_length(base):
        nonlocal pos
        while data[pos] == 0:
            pos += 1
            base += 255
        base += data[pos]
        pos += 1
        return base

    def copy_literals(count):
        nonlocal pos
        if pos + count > len(data):
            raise ValueError("truncated literal run")
        if count:
            tokens.append(Token(pos, len(result) + count, count))
        result.extend(data[pos:pos + count])
        pos += count

    state = 0
    if data[0] > 17:
        state = data[0] - 17
        pos = 1
        copy_literals(state)
        state = min(state, 4)

    while len(result) <= expected:
        start = pos
        head = data[pos]
        pos += 1
        if head < 16 and state == 0:
            length = head + 3 if head else read_extended_length(18)
            copy_literals(length)
            state = 4
            continue
        if head < 16:
            trail = head & 3
            length = 3 if state == 4 else 2
            distance = (2049 if state == 4 else 1) + (head >> 2) + (data[pos] << 2)
            pos += 1
        elif head >= 64:
            trail = head & 3
            length = (head >> 5) + 1
            distance = 1 + ((head >> 2) & 7) + (data[pos] << 3)
            pos += 1
        else:
            short = head < 32
            length_bits = head & (7 if short else 31)
            length = length_bits + 2 if length_bits else read_extended_length(9 if short else 33)
            attr = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            trail = attr & 3
            distance = attr >> 2
            if short:
                distance += (head & 8) << 11
                if distance == 0:
                    if length != 3 or len(result) != expected or pos != len(data):
                        raise ValueError("invalid EOF marker or output length")
                    return bytes(result), tokens
                distance += 16384
            else:
                distance += 1
        if distance > len(result) or len(result) + length > expected:
            raise ValueError("invalid match bounds")
        tokens.append(Token(start, len(result) + length, length, distance))
        for _ in range(length):
            result.append(result[-distance])
        copy_literals(trail)
        state = trail
    raise ValueError("invalid output")

def raw_crc(*parts):
    result = 0xffffffff
    for part in parts:
        result = zlib.crc32(part, result)
    return result ^ 0xffffffff
