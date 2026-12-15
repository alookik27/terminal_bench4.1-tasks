"""Portable replacement. The three VM programs are expanded inline."""
import sys


def rotate(x, bits):
    x &= 255
    return ((x << bits) | (x >> (8 - bits))) & 255


def check(prefix):
    h = 0x9D37
    for b in prefix:
        h = ((h ^ b) * 6461) & 65535
        h = ((h << 5) & 65535) | (h >> 11)
    return h.to_bytes(2, "big")


def trailer(data):
    crc = 0x73AB
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0xD6A3 if crc & 1 else 0)
    return (crc ^ 0x5C91).to_bytes(2, "little")


def transform(payload, version, ctx=None):
    n = len(payload)
    state = [((197 * i + n + 53 * version) & 255) ^ rotate(i, 3)
             for i in range(256)]
    a, b, acc, key = n & 255, n >> 8, 99, version * 37
    result = bytearray()
    for i, x in enumerate(payload):
        if ctx:
            x ^= (ctx.table[(i * (2*version+1) + ctx.phase) & 255] + ctx.feedback) & 255
            key = (key + ctx.phase) & 255
        if version == 2:
            a ^= (b + acc) & 255
        elif version == 3:
            key = rotate(key + acc, 3) ^ a
        pos = ((a + i) & 255) ^ key
        old = state[pos]
        if version == 1:
            x = rotate(x ^ old ^ acc, 3)
            if x % 2 == 0:
                x ^= 183
            x = (x + b + old) & 255
        elif version == 2:
            x = ((x + b + old) * 181 & 255) ^ (key & 173)
            if x % 2 == 0:
                x ^= 255
            x = rotate(x, 6)
        else:
            x = (x - old - acc) & 255
            x ^= x >> 4
            if x % 2 == 0:
                x = 2 * x + 1
            x ^= rotate(key + old, 2)
            x = rotate(x + rotate(b, 4), 3)

        if version != 2:
            acc = (rotate(acc ^ x, 5) + i) & 255
        if version != 1:
            state[pos], state[acc] = state[acc], old
            acc = (acc + x + old) & 255
        state[pos] = (state[pos] + (x ^ key)) & 255
        if version == 2:
            key = rotate(key + acc, 3) ^ a
        if ctx:
            if not x & (2 << version):
                x = rotate(x + ctx.feedback, (7, 3, 1)[version-1]) ^ (29, 83, 151)[version-1]
                acc ^= ctx.table[x]
            for j in range(version + 1):
                k = (ctx.phase + x + j) & 255
                ctx.feedback = rotate(ctx.feedback + ctx.table[k] + acc, 3)
                ctx.table[k] ^= (key + ctx.feedback) & 255
                x = (x + ctx.feedback) & 255
            ctx.phase = (ctx.phase + 1 + x) & 255
        a = (a + x + 17) & 255
        b ^= rotate(a, 1)
        result.append(x)
    return result


def legacy(data):
    if len(data) < 10 or data[:4] != b"VMC!":
        return 1, b""
    if check(data[:6]) != data[8:10]:
        return 2, b""
    version, flags = data[4:6]
    if version not in (1, 2, 3) or flags > 1:
        return 3, b""
    if len(data) - 10 != int.from_bytes(data[6:8], "big"):
        return 4, b""
    output = transform(data[10:], version)
    if flags:
        output.extend(trailer(output))
    return 0, output


class History:
    def __init__(self):
        self.window = bytearray(1024)
        self.recent = bytearray(16)
        self.table = bytearray(256)
        self.phase = self.feedback = self.avg = self.pos = 0

    def clone(self):
        new = History()
        new.__dict__.update(vars(self))
        new.window = self.window.copy()
        new.recent = self.recent.copy()
        new.table = self.table.copy()
        return new

    def back(self, d):
        return self.window[(self.pos - d) % 1024]

    def push(self, x):
        diff = (x - self.back(1)) % 256
        self.avg += min(diff, 256-diff) - (self.avg+7)//8
        ix = self.recent.find(bytes([x]))
        self.recent.pop(ix)
        self.recent.insert(0, x)
        self.window[self.pos % 1024] = x
        self.pos += 1


def unpack(ctx, src, size):
    pos = 0
    data = bytearray()

    def read(n):
        nonlocal pos
        if pos + n > 8 * len(src):
            raise ValueError
        i, offset = divmod(pos, 8)
        pos += n
        return int.from_bytes(src[i:i+3], 'little') >> offset & ((1 << n) - 1)

    def unary(limit):
        num = 0
        while num < limit and read(1):
            num += 1
        return num

    def signed(z):
        return (z >> 1) ^ -(z & 1)

    while len(data) < size:
        op = unary(6)
        run = 1
        if op == 2:
            width, run = read(2)+2, read(3)+1
        elif op in (3, 6):
            dist, run = ((read(10)+1, read(5)+3) if op == 3
                         else (read(5)+1, read(4)+1))
            if dist > ctx.pos:
                raise ValueError
        elif op == 4:
            run = read(6)+2
            if not ctx.pos:
                raise ValueError
        elif op == 5:
            run = read(4)+1
        if len(data)+run > size:
            raise ValueError
        for _ in range(run):
            if op == 0:
                x = read(8)
            elif op == 1:
                x = ctx.recent[read(4)]
            elif op == 2:
                x = 2*ctx.back(1)-ctx.back(2)+signed(read(width))
            elif op == 3:
                x = ctx.back(dist)
            elif op == 4:
                x = ctx.back(1)
            elif op == 5:
                k = min(7, max(0, (ctx.avg-1).bit_length()-3))
                q = unary(15)
                z = read(8) if q == 15 else (q << k) + read(k)
                x = ctx.back(1) + signed(z)
            else:
                x = ctx.back(dist) ^ (read(8) if read(1) else 0)
            ctx.push(x & 255)
            data.append(x & 255)
    left = 8*len(src)-pos
    if left >= 8 or read(left):
        raise ValueError
    return data


class Stream:
    def __init__(self):
        self.live = [History() for _ in range(4)]
        self.saved = [None] * 4
        self.seq = [0] * 4
        self.output = bytearray()

    def accept(self, packet):
        if len(packet) < 8:
            return 1
        if trailer(packet[:-2]) != packet[-2:][::-1]:
            return 2
        kind, flags, seq, hi, lo, guard = packet[:6]
        version, ch = divmod(kind, 16)
        if not 1 <= version <= 3 or ch > 3 or flags > 63 or flags & 6 == 6:
            return 3
        n = hi*256 + lo
        data = packet[6:-2]
        if n > 4096 or not flags & 1 and len(data) != n:
            return 4
        if flags & 2:
            ctx = History()
        else:
            base = self.saved[ch] if flags & 4 else self.live[ch]
            if seq != self.seq[ch] or base is None:
                return 5
            ctx = base.clone()
        if flags & 1:
            try:
                data = unpack(ctx, data, n)
            except ValueError:
                return 6
        else:
            for x in data:
                ctx.push(x)
        converted = transform(data, version, ctx)
        tag = trailer(converted)
        if flags & 16 and tag[0] != guard:
            return 7
        if len(self.output) + n + 6 > 262144:
            return 8
        if flags & 2:
            self.saved[ch] = None
        if flags & 8:
            self.saved[ch] = ctx
        if not flags & 32:
            self.live[ch] = ctx
        self.seq[ch] = (seq + 1) % 256
        self.output.extend(bytes([ch, seq, hi, lo]) + converted + tag)
        return 0


def convert(data):
    if not data.startswith(b'VMS!'):
        return legacy(data)
    if len(data) > 65545:
        return 4, b''
    stream = Stream()
    packets = data[4:].split(b'~')
    first = 0
    for raw in packets[:-1]:
        if not raw:
            continue
        it = iter(raw)
        packet = bytearray()
        try:
            for x in it:
                packet.append(next(it) ^ 32 if x == 125 else x)
        except StopIteration:
            code = 1
        else:
            code = stream.accept(packet)
        first = first or code
        if code == 8:
            break
    return first or (4 if packets[-1] else 0), stream.output


if __name__ == "__main__":
    code, output = convert(sys.stdin.buffer.read(65546))
    sys.stdout.buffer.write(output)
    sys.exit(code)
