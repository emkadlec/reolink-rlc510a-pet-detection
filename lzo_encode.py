from collections import defaultdict
import struct
from ubifs_lzo import decompress_lzo

def extension(total, base):
    quotient, last = divmod(total - base - 1, 255)
    return bytes(quotient) + bytes([last + 1])

def literal_header(length, initial):
    if initial and length <= 3:
        return bytes([17 + length])
    if length <= 18:
        return bytes([length - 3])
    return b"\x00" + extension(length, 18)

def match_header(length, distance, trail, long_form=False):
    offset = distance - 1
    if not long_form and length <= 8 and distance <= 2048:
        return bytes([((length - 1) << 5) | ((offset & 7) << 2) | trail, offset >> 3])
    attr = struct.pack("<H", (offset << 2) | trail)
    if length <= 33:
        return bytes([32 | (length - 2)]) + attr
    return b"\x20" + extension(length, 33) + attr

def match_choices(data):
    positions = defaultdict(list)
    recent_pairs = {}
    size = len(data)
    for pos in range(size):
        key = data[pos:pos + 3]
        distances = []
        if len(key) == 3:
            for prev in reversed(positions[key]):
                distance = pos - prev
                k = max(3, len(distances) + 3)
                if data[pos:pos + k] != data[prev:prev + k]:
                    continue
                while pos + k < size and data[pos + k] == data[pos + k - distance]:
                    k += 1
                distances.extend([distance] * (k - len(distances) - 2))
                if pos + k == size:
                    break
            positions[key].append(pos)
        pair = key[:2]
        prev = recent_pairs.get(pair)
        recent_pairs[pair] = pos
        repeat_distance = pos - prev if len(pair) == 2 and prev is not None and pos - prev <= 1024 else 0
        yield distances, repeat_distance

def plan(data):
    size = len(data)
    unavailable = 1000000
    costs = [[unavailable] * 3 for _ in range(size + 1)]
    history = [[None] * 3 for _ in range(size + 1)]
    costs[0][0] = 0

    def update(end, dest_state, value, step):
        if value < costs[end][dest_state]:
            costs[end][dest_state] = value
            history[end][dest_state] = step

    for pos, (distances, repeat_distance) in enumerate(match_choices(data)):
        idle, active, after_literals = costs[pos]
        if idle < unavailable:
            minimum = 1 if pos == 0 else 4
            for length in range(minimum, size - pos + 1):
                overhead = 1 if length <= 18 else 2 + (length - 19) // 255
                dest_state = 1 if length <= 3 else 2
                value = idle + overhead + length
                end = pos + length
                if value < costs[end][dest_state]:
                    update(end, dest_state, value, (pos, 0, length, 0, 0, False))

        state = min(range(3), key=costs[pos].__getitem__)
        current = costs[pos][state]
        if current == unavailable:
            continue
        choices = [(length, distance, state, False) for length, distance in enumerate(distances, 3)]
        if repeat_distance and active < unavailable:
            choices.append((2, repeat_distance, 1, True))
        if distances and 2049 <= distances[0] <= 3072 and after_literals < unavailable:
            choices.append((3, distances[0], 2, True))
        for length, distance, prev_state, short_form in choices:
            overhead = 2 if short_form else len(match_header(length, distance, 0))
            base = costs[pos][prev_state] + overhead
            for trail in range(min(3, size - pos - length) + 1):
                update(pos + length + trail, int(trail > 0), base + trail,
                       (pos, prev_state, length, distance, trail, short_form))

    end = size
    state = min(range(3), key=costs[size].__getitem__)
    steps = []
    while end:
        step = history[end][state]
        steps.append(step)
        end, state = step[:2]
    return reversed(steps), min(costs[size]) + 3


def compress_lzo(data, size):
    steps, shortest = plan(data)
    slack = size - shortest
    if slack < 0:
        raise ValueError(f"shortest stream {shortest} exceeds target size {size}")
    output = bytearray()

    for pos, _, length, distance, trail, short_form in steps:
        if distance == 0:
            output += literal_header(length, pos == 0) + data[pos:pos + length]
        elif short_form:
            offset = distance - (1 if length == 2 else 2049)
            output += bytes([((offset & 3) << 2) | trail, offset >> 2])
            output += data[pos + length:pos + length + trail]
        else:
            long_form = slack > 0 and length <= 8 and distance <= 2048
            output += match_header(length, distance, trail, long_form)
            output += data[pos + length:pos + length + trail]
            slack -= long_form

    output += b"\x11\x00\x00"
    if slack or len(output) != size:
        raise ValueError("could not preserve compressed length")
    decoded, _ = decompress_lzo(output, len(data))
    if decoded != data:
        raise ValueError("LZO round trip did not preserve data")
    return bytes(output), shortest
