#!/usr/bin/env python3
"""Reimplementation of /workspace/vendor/convert"""
import sys

PROGS = {
    1: bytes.fromhex("18031104011609130d0b171904031a071d1b020700"),
    2: bytes.fromhex("18051511040d020309080e0f0c17141908031a03531b030700"),
    3: bytes.fromhex("180714110405100912060a160b0f170c1910031a01971b040700"),
}

def crc16(data: bytes) -> int:
    crc = 0x73ab
    poly = 0xd6a3
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = ((crc >> 1) ^ poly) & 0xffff
            else:
                crc = (crc >> 1) & 0xffff
    return crc ^ 0x5c91

def hdr_crc(data6: bytes) -> int:
    c = 0x9d37
    mul = 0x193d
    for b in data6:
        x = (b ^ c) & 0xffffffff
        x = (x * mul) & 0xffffffff
        x = ((x >> 11) & 0x1f) | ((x << 5) & 0xffffffff)
        c = x & 0xffff
    return c

def build_table(key_byte: int) -> bytearray:
    t = bytearray(256)
    for i in range(256):
        rot = ((i << 3) | (i >> 5)) & 0xff
        t[i] = rot ^ ((key_byte + i * 0xc5) & 0xff)
    return t

class ChannelState:
    def __init__(self):
        self.hist = bytearray(1024)
        self.hist_pos = 0
        self.hist_len = 0
        self.score = 0
        self.recent = bytearray(16)  # MRU list
        self.table = bytearray(256)
        self.s1 = 0
        self.s2 = 0

    def copy(self):
        c = ChannelState()
        c.hist = bytearray(self.hist)
        c.hist_pos = self.hist_pos
        c.hist_len = self.hist_len
        c.score = self.score
        c.recent = bytearray(self.recent)
        c.table = bytearray(self.table)
        c.s1 = self.s1
        c.s2 = self.s2
        return c

    def hist_add(self, byte):
        byte &= 0xff
        prev_b = self.hist[(self.hist_pos - 1) & 0x3ff]
        delta = (byte - prev_b) & 0xff
        if delta & 0x80:
            dist = (0x100 - delta) & 0xff
        else:
            dist = delta
        s = self.score
        s = s - ((s + 7) >> 3) + dist
        self.score = s & 0xffffffff
        # recent MRU: find in [0,15), memmove(rec+1, rec, found), rec[0]=byte
        rec = self.recent
        found = 15
        for i in range(15):
            if rec[i] == byte:
                found = i
                break
        # memmove(rec+1, rec, found)
        if found:
            tmp = bytes(rec[:found])
            rec[1:found+1] = tmp
        rec[0] = byte
        self.hist[self.hist_pos] = byte
        self.hist_pos = (self.hist_pos + 1) & 0x3ff
        if self.hist_len < 0x400:
            self.hist_len += 1

def transform(payload, typ, cs=None):
    length = len(payload)
    key = (typ * 0x35 + (length & 0xff)) & 0xff
    table = build_table(key)
    out = bytearray(payload)
    w7 = (typ * 0x25) & 0xff
    w12 = length & 0xff
    w13 = (length >> 8) & 0xff
    w6 = 0x63
    w10 = 0
    w9 = 0
    w30 = 0xb5
    w18 = 0xb7
    w19c = 0xad
    prog = PROGS[typ]
    use_cs = cs is not None
    for idx in range(length):
        w4 = out[idx]
        w15 = idx & 0xff
        pc = 0
        while True:
            while True:
                op = prog[pc]; pc += 1
                if op <= 0x1b:
                    break
            if op == 0:
                out[idx] = w4 & 0xff
                break
            elif op == 1:
                w4 = (w4 ^ w10 ^ w6) & 0xff
            elif op == 2:
                w4 = (w4 * w30) & 0xff
            elif op == 3:
                w4 = (w4 ^ (w7 & w19c)) & 0xff
            elif op == 4:
                w10 = table[w9 & 0xff]
            elif op == 5:
                w4 = (w4 - ((w10 + w6) & 0xff)) & 0xff
            elif op == 6:
                t = (w7 + w10) & 0xff
                t2 = (((t >> 6) & 3) | ((t << 2) & 0xff)) & 0xff
                w4 = (w4 ^ t2) & 0xff
            elif op == 7:
                s = w4 + w12 + 0x11
                w12 = s & 0xff
                r = (((s >> 7) & 1) | ((s << 1) & 0xff)) & 0xff
                w13 = (w13 ^ r) & 0xff
            elif op == 8:
                w4 = (~w4) & 0xff
            elif op == 9:
                pc += (w4 & 1)
            elif op == 10:
                r = (((w13 >> 4) | ((w13 << 4) & 0xff))) & 0xff
                w4 = (w4 + r) & 0xff
            elif op == 11:
                w6 = (w4 ^ w6) & 0xff
                r = (((w6 >> 3) & 0x1f) | ((w6 << 5) & 0xff)) & 0xff
                w6 = (w15 + r) & 0xff
            elif op == 12:
                w6 = (w6 + w4 + w10) & 0xff
            elif op == 13:
                w4 = (w10 + w4 + w13) & 0xff
            elif op == 14:
                w4 = (((w4 & 3) << 6) | (w4 >> 2)) & 0xff
            elif op == 15:
                t = table[w6 & 0xff]
                table[w9 & 0xff] = t
                table[w6 & 0xff] = w10 & 0xff
            elif op == 16:
                w4 = (w4 ^ (w4 >> 4)) & 0xff
            elif op == 17:
                w9 = (w7 ^ ((w12 + w15) & 0xff)) & 0xff
            elif op == 18:
                w4 = ((((w4 & 0x7f) << 1) + 1)) & 0xff
            elif op == 19:
                w4 = (w4 ^ w18) & 0xff
            elif op == 20:
                w7 = (w7 + w6) & 0xff
                r = (((w7 >> 5) & 7) | ((w7 << 3) & 0xff)) & 0xff
                w7 = (w12 ^ r) & 0xff
            elif op == 21:
                w12 = (w12 ^ ((w13 + w6) & 0xff)) & 0xff
            elif op == 22:
                w4 = (((w4 >> 5) | ((w4 << 3) & 0xff))) & 0xff
            elif op == 23:
                t = table[w9 & 0xff]
                table[w9 & 0xff] = ((w4 ^ w7) + t) & 0xff
            elif op == 24:
                arg = prog[pc]; pc += 1
                if use_cs:
                    s1, s2 = cs.s1, cs.s2
                    w7 = (s1 + w7) & 0xff
                    t = cs.table[((w15 * arg) + s1) & 0xff]
                    w4 = (w4 ^ ((t + s2) & 0xff)) & 0xff
            elif op == 25:
                arg1 = prog[pc]; pc += 1
                arg2 = prog[pc]; pc += 1
                if not use_cs:
                    pc += arg2
                elif (w4 & arg1) != 0:
                    pc += arg2
            elif op == 26:
                arg1 = prog[pc]; pc += 1
                arg2 = prog[pc]; pc += 1
                if use_cs:
                    w1 = w4 + cs.s2
                    t = w1 & 0xff
                    rsh = (-arg1) & 7
                    rot = ((w1 << (arg1 & 63)) | (t >> rsh)) ^ arg2
                    w4 = rot & 0xff
                    w6 = (cs.table[rot & 0xff] ^ w6) & 0xff
            elif op == 27:
                arg1 = prog[pc]; pc += 1
                if use_cs:
                    n = arg1
                    s1 = cs.s1
                    s2 = cs.s2
                    if n:
                        for k in range(n):
                            i2 = (w4 + s1 + k) & 0xff
                            v = cs.table[i2]
                            s = v + w6 + s2
                            hi = (s >> 5) & 7
                            rot = (hi | (s << 3)) & 0xff
                            s2 = rot
                            cs.table[i2] = (v ^ ((w7 + rot) & 0xff)) & 0xff
                            w4 = (w4 + rot) & 0xff
                        cs.s2 = s2 & 0xff
                    cs.s1 = (s1 + 1 + w4) & 0xff
    return bytes(out)

class BitReader:
    def __init__(self, data, nbits=None):
        self.data = data
        self.bitpos = 0
        self.nbits = nbits if nbits is not None else len(data)*8
    def get(self, n):
        if n <= 0:
            return 0
        res = 0
        for i in range(n):
            if self.bitpos < len(self.data)*8:
                by = self.data[self.bitpos >> 3]
                bit = (by >> (self.bitpos & 7)) & 1
            else:
                bit = 0
            res |= (bit << i)
            self.bitpos += 1
        return res

def decode_delta(val):
    """Sign-magnitude: LSB is sign."""
    if val & 1:
        return -((val >> 1) + 1)
    else:
        return val >> 1


def decompress(comp, out_len, cs):
    br_data = comp
    bitpos = 0
    nbits = len(comp) * 8

    def get(n):
        nonlocal bitpos
        if n <= 0:
            return 0
        res = 0
        for i in range(n):
            if bitpos < len(br_data) * 8:
                by = br_data[bitpos >> 3]
                bit = (by >> (bitpos & 7)) & 1
            else:
                bit = 0
            res |= (bit << i)
            bitpos += 1
        return res

    def hist_get(dist):
        return cs.hist[(cs.hist_pos - dist) & 0x3ff]

    def emit(b):
        b &= 0xff
        out.append(b)
        cs.hist_add(b)

    def decode_delta(val):
        if val & 1:
            return -((val >> 1) + 1)
        else:
            return val >> 1

    out = bytearray()
    while len(out) < out_len:
        # unary mode
        mode = 0
        while mode < 6:
            bit = get(1)
            if bit == 0:
                break
            mode += 1
        else:
            # six 1s extended: get(5)+1 as A, get(4)+1 as B
            # Looking at 4015d0-4015fc then 401600 with mode still 6
            a = get(5) + 1  # w9
            b = get(4) + 1  # w0 length-like
            # Use mode 6 emit for `b` bytes with distance related to a?
            # From six-ones path falling into 401600 with w9=a, w0=b, w8=0, w26=6
            length = b
            # mode 6+ emit at 4016a4: uses distance from sp+136 which is w9
            dist = a
            for _ in range(length):
                if len(out) >= out_len:
                    break
                # get 1 bit; if 0 emit hist[dist]; if 1 emit hist[dist] xor get(8)
                flag = get(1)
                base = hist_get(dist) if cs.hist_len >= dist else 0
                if flag == 0:
                    emit(base)
                else:
                    lit = get(8)
                    emit((base ^ lit) & 0xff)
            continue

        if mode == 0:
            emit(get(8) & 0xff)
        elif mode == 1:
            idx = get(4) & 0xf
            emit(cs.recent[idx])
        elif mode == 2:
            nbits_d = get(2) + 2
            length = get(3) + 1
            for _ in range(length):
                if len(out) >= out_len: break
                val = get(nbits_d)
                delta = decode_delta(val)
                last = hist_get(1) if cs.hist_len >= 1 else 0
                prev2 = hist_get(2) if cs.hist_len >= 2 else 0
                pred = ((last & 0x7f) << 1) - prev2 + delta
                emit(pred & 0xff)
        elif mode == 3:
            dist = get(10) + 1
            length = get(5) + 3
            if dist > cs.hist_len and dist > 0:
                # may still work with ring
                pass
            for _ in range(length):
                if len(out) >= out_len: break
                emit(hist_get(dist))
        elif mode == 4:
            length = get(6) + 2
            for _ in range(length):
                if len(out) >= out_len: break
                emit(hist_get(1))
        elif mode == 5:
            length = get(4) + 1
            for _ in range(length):
                if len(out) >= out_len: break
                # width from score
                score = cs.score & 0xffffffff
                width = 0
                for w in range(7):
                    if (8 << w) >= score or (8 << w) > 0x7fffffff:
                        width = w
                        break
                    width = w
                else:
                    width = 6
                # also handle signed score? score is unsigned-ish
                # unary count of 1s max 15
                u = 0
                while u < 15:
                    # peek next bit via get(1) which advances
                    bit = get(1)
                    if bit == 0:
                        break
                    u += 1
                else:
                    # 15 ones: val = get(8) raw
                    val = get(8)
                    last = hist_get(1) if cs.hist_len >= 1 else 0
                    emit((last + decode_delta(val)) & 0xff)
                    continue
                # normal: val = (u << width) | get(width)
                # NOTE: the 0 bit was already consumed by the failing get(1)
                extra = get(width)
                val = (u << width) | extra
                last = hist_get(1) if cs.hist_len >= 1 else 0
                emit((last + decode_delta(val)) & 0xff)
        else:
            return None

    if len(out) != out_len:
        return None
    return bytes(out)



def process_vmc(data):
    # Order matches vendor: size, magic, hdr crc, type/flag, length
    if len(data) <= 9:
        return b"", 1
    if data[:4] != b"VMC!":
        return b"", 1
    if hdr_crc(data[:6]) != ((data[8] << 8) | data[9]):
        return b"", 2
    typ, flag = data[4], data[5]
    if not (1 <= typ <= 3) or flag > 1:
        return b"", 3
    ln = (data[6] << 8) | data[7]
    if len(data) != ln + 10:
        return b"", 4
    out = bytearray(transform(data[10:10+ln], typ, None))
    if flag:
        if ln == 0:
            out.append(0x2f); out.append(0x3a)
        else:
            c = crc16(bytes(out))
            out.append(c & 0xff); out.append((c >> 8) & 0xff)
    return bytes(out), 0


def process_vms(data):
    if len(data) < 4 or data[:4] != b"VMS!":
        return process_vmc(data)
    body = data[4:]
    channels = [None] * 4
    checkpoints = [None] * 4
    output = bytearray()
    err_code = 0

    def ensure(slot):
        if channels[slot] is None:
            channels[slot] = ChannelState()
        return channels[slot]

    def handle_frame(frame):
        nonlocal err_code, output
        if len(frame) < 8:
            err_code = err_code or 5
            return
        if crc16(frame[:-2]) != ((frame[-2] << 8) | frame[-1]):
            err_code = err_code or 2
            return
        b0, flags = frame[0], frame[1]
        ch = frame[2] | (frame[3] << 8)
        ln = frame[4] | (frame[5] << 8)
        typ = b0 >> 4
        slot = b0 & 3
        if typ < 1 or typ > 3 or (b0 & 0xc) or flags > 0x3f or (flags & 6) == 6:
            err_code = err_code or 6
            return
        if ln > 0x1000:
            err_code = err_code or 8
            return
        payload = frame[6:-2]

        if flags & 0x02:
            channels[slot] = ChannelState()

        if flags & 0x04:
            if checkpoints[slot] is not None:
                channels[slot] = checkpoints[slot].copy()

        cs = ensure(slot)

        # Preview: save state to revert after
        preview = bool(flags & 0x20)
        saved = cs.copy() if preview else None

        if flags & 0x01:
            plain = decompress(payload, ln, cs)
            if plain is None or len(plain) != ln:
                err_code = err_code or 8
                return
        else:
            if len(payload) != ln:
                err_code = err_code or 8
                return
            plain = payload
            for b in plain:
                cs.hist_add(b)

        # For compressed, hist_add already done in decompress
        # For uncompressed, hist_add done above
        # Transform
        out_payload = transform(plain, typ, cs)

        if preview:
            # restore state
            channels[slot] = saved

        c = crc16(out_payload) if ln else 0x2f3a
        rec = bytearray()
        rec.append(slot & 0xff)
        rec.append(ch & 0xff)
        rec.append((ln >> 8) & 0xff)
        rec.append(ln & 0xff)
        rec.extend(out_payload)
        if ln == 0:
            rec.append(0x2f); rec.append(0x3a)
        else:
            rec.append(c & 0xff); rec.append((c >> 8) & 0xff)
        output.extend(rec)

        if flags & 0x08:
            checkpoints[slot] = channels[slot].copy()
        # 0x20 already handled as preview; does it also checkpoint?
        # From sample 39, 0x08 saves, 0x20 previews without save needed

    # Parse frames
    buf = bytearray()
    esc = False
    for b in body:
        if esc:
            buf.append(b ^ 0x20)
            esc = False
            continue
        if b == 0x7d:
            esc = True
            continue
        if b == 0x7e:
            if buf:
                if len(buf) <= 7:
                    err_code = err_code or 5
                else:
                    handle_frame(bytes(buf))
                buf.clear()
            continue
        buf.append(b)
    return bytes(output), err_code

def main():
    data = sys.stdin.buffer.read()
    if len(data) >= 4 and data[:4] == b"VMS!":
        out, code = process_vms(data)
    else:
        out, code = process_vmc(data)
    sys.stdout.buffer.write(out)
    sys.exit(code)

if __name__ == "__main__":
    main()
