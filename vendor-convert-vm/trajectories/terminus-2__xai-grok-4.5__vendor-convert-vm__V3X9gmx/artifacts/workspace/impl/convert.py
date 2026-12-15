#!/usr/bin/env python3
import sys, struct

def rotl8(x, n):
    n &= 7
    x &= 0xff
    return ((x << n) | (x >> (8 - n))) & 0xff

def header_cksum(data6):
    s = 0x9d37
    for b in data6:
        x = ((b ^ s) * 0x193d) & 0xffffffff
        x &= 0xffff
        x = ((x << 5) | (x >> 11)) & 0xffff
        s = x
    return s

def crc16_vm(data):
    crc = 0x73ab
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = ((crc >> 1) ^ 0xd6a3) & 0xffff
            else:
                crc >>= 1
    return (crc ^ 0x5c91) & 0xffff

PROGRAMS = [
    bytes.fromhex('18031104011609130d0b171904031a071d1b020700'),
    bytes.fromhex('18051511040d020309080e0f0c17141908031a03531b030700'),
    bytes.fromhex('180714110405100912060a160b0f170c1910031a01971b040700'),
]

def make_sbox(seed):
    return bytearray(rotl8(i, 3) ^ ((i * 0xc5 + seed) & 0xff) for i in range(256))

class ChState:
    __slots__ = ('table', 'cnt', 'val')
    def __init__(self):
        self.table = bytearray(256)
        self.cnt = 0
        self.val = 0
    def clone(self):
        s = ChState()
        s.table = bytearray(self.table)
        s.cnt = self.cnt
        s.val = self.val
        return s
    def clear(self):
        self.table = bytearray(256)
        self.cnt = 0
        self.val = 0

def transform(data, version, st=None):
    data = bytearray(data)
    n = len(data)
    if n == 0:
        return bytes(data)
    ver = version & 0xff
    seed = ((ver * 0x35) + (n & 0xff)) & 0xff
    table = make_sbox(seed)
    r7 = (ver * 0x25) & 0xff
    r12 = n & 0xff
    r13 = (n >> 8) & 0xff
    r6 = 0x63
    r9 = 0
    r10 = 0
    R30 = 0xffffffb5
    R18 = 0xb7
    R19 = 0xad
    prog = PROGRAMS[ver - 1] if 1 <= ver <= 3 else PROGRAMS[0]

    for idx in range(n):
        r4 = data[idx]
        r15 = idx & 0xff
        pc = 0
        while pc < len(prog):
            op = prog[pc]
            pc += 1
            if op > 0x1b:
                continue
            if op == 0x00:
                data[idx] = r4 & 0xff
                break
            elif op == 0x01:
                r4 = (r4 ^ r10 ^ r6) & 0xff
            elif op == 0x02:
                r4 = (r4 * R30) & 0xff
            elif op == 0x03:
                r4 = (r4 ^ (r7 & R19)) & 0xff
            elif op == 0x04:
                r10 = table[r9 & 0xff]
            elif op == 0x05:
                r4 = (r4 - ((r10 + r6) & 0xff)) & 0xff
            elif op == 0x06:
                r4 = (r4 ^ rotl8((r7 + r10) & 0xff, 2)) & 0xff
            elif op == 0x07:
                w1 = r4 + r12 + 0x11
                r12 = w1 & 0xff
                rot = ((w1 << 1) | ((w1 >> 7) & 1)) & 0xff
                r13 = (r13 ^ rot) & 0xff
            elif op == 0x08:
                r4 = (~r4) & 0xff
            elif op == 0x09:
                if r4 & 1:
                    pc += 1
            elif op == 0x0a:
                r4 = (r4 + rotl8(r13, 4)) & 0xff
            elif op == 0x0b:
                r6 = rotl8((r4 ^ r6) & 0xff, 5)
                r6 = (r15 + r6) & 0xff
            elif op == 0x0c:
                r6 = (r6 + r4 + r10) & 0xff
            elif op == 0x0d:
                r4 = (r10 + r4 + r13) & 0xff
            elif op == 0x0e:
                r4 = rotl8(r4, 6)
            elif op == 0x0f:
                tmp = table[r6 & 0xff]
                table[r9 & 0xff] = tmp
                table[r6 & 0xff] = r10 & 0xff
            elif op == 0x10:
                r4 = (r4 ^ (r4 >> 4)) & 0xff
            elif op == 0x11:
                r9 = (r7 ^ ((r12 + r15) & 0xff)) & 0xff
            elif op == 0x12:
                r4 = (((r4 & 0x7f) << 1) + 1) & 0xff
            elif op == 0x13:
                r4 = (r4 ^ R18) & 0xff
            elif op == 0x14:
                r7 = rotl8((r7 + r6) & 0xff, 3)
                r7 = (r7 ^ r12) & 0xff
            elif op == 0x15:
                r12 = (r12 ^ ((r13 + r6) & 0xff)) & 0xff
            elif op == 0x16:
                r4 = rotl8(r4, 3)
            elif op == 0x17:
                table[r9 & 0xff] = (table[r9 & 0xff] + (r4 ^ r7)) & 0xff
            elif op == 0x18:
                imm = prog[pc]; pc += 1
                if st is not None:
                    c = st.cnt; v = st.val
                    r7 = (c + r7) & 0xff
                    w1 = (r15 * imm + c) & 0xff
                    r4 = (r4 ^ ((st.table[w1] + v) & 0xff)) & 0xff
            elif op == 0x19:
                mask = prog[pc]; skip = prog[pc + 1]; pc += 2
                if st is None:
                    pc += skip
                else:
                    if (r4 & mask) != 0:
                        pc += skip
            elif op == 0x1a:
                imm1 = prog[pc]; imm2 = prog[pc + 1]; pc += 2
                if st is not None:
                    w1 = rotl8((r4 + st.val) & 0xff, imm1 & 7) ^ imm2
                    w1 &= 0xff
                    r4 = w1
                    r6 = (st.table[w1] ^ r6) & 0xff
            elif op == 0x1b:
                imm = prog[pc]; pc += 1
                if st is not None:
                    c = st.cnt; v = st.val
                    if imm:
                        for k in range(imm):
                            w2 = (r4 + c + k) & 0xff
                            tb = st.table[w2]
                            w1 = rotl8((tb + r6 + v) & 0xff, 3)
                            v = w1
                            st.table[w2] = (tb ^ ((r7 + w1) & 0xff)) & 0xff
                            r4 = (r4 + w1) & 0xff
                        st.val = v
                    st.cnt = (c + 1 + r4) & 0xff
        else:
            data[idx] = r4 & 0xff
    return bytes(data)

def process_vmc(data):
    if len(data) < 10:
        return 1, b''
    if struct.unpack_from('<I', data, 0)[0] != 0x21434d56:
        return 1, b''
    if header_cksum(data[:6]) != ((data[8] << 8) | data[9]):
        return 2, b''
    ver = data[4]; ch = data[5]
    if not (1 <= ver <= 3) or ch > 1:
        return 3, b''
    ln = (data[6] << 8) | data[7]
    if len(data) != ln + 10:
        return 4, b''
    out = transform(data[10:10 + ln], ver, None)
    if ch == 1:
        c = crc16_vm(out)
        out = out + bytes([c & 0xff, (c >> 8) & 0xff])
    return 0, out

def parse_vms_frames(body):
    """Return list of unescaped frame contents (including CRC bytes)."""
    frames = []
    cur = bytearray()
    pos = 0
    while pos < len(body):
        b = body[pos]
        if b == 0x7e:
            frames.append(bytes(cur))
            cur = bytearray()
            pos += 1
        elif b == 0x7d and pos + 1 < len(body):
            cur.append(body[pos + 1] ^ 0x20)
            pos += 2
        else:
            cur.append(b)
            pos += 1
    # trailing incomplete without 7e is ignored? or error?
    return frames

def process_vms(data):
    if len(data) < 4:
        return 1, b''
    if data[:4] != b'VMS!':
        return 1, b''
    if len(data) == 4:
        return 0, b''

    frames = parse_vms_frames(data[4:])
    # history: 4 slots of (seq, state, active)
    hist_state = [ChState() for _ in range(4)]
    hist_seq = [0, 0, 0, 0]
    hist_active = [False, False, False, False]  # whether slot has been saved

    out = bytearray()
    err = 0

    for fr in frames:
        if len(fr) < 2:
            err = max(err, 2)
            continue
        body, crc_bytes = fr[:-2], fr[-2:]
        calc = crc16_vm(body)
        stored = (crc_bytes[0] << 8) | crc_bytes[1]
        if calc != stored:
            err = max(err, 2)
            continue
        if len(body) < 5:
            err = max(err, 2)
            continue

        flags = body[0]
        chmode = body[1]
        seq = body[2]
        ver = (flags >> 4) & 0xf
        slot = flags & 3

        if not (1 <= ver <= 3):
            err = max(err, 3)
            continue
        if flags & 0xc:
            err = max(err, 3)
            continue
        if chmode > 0x3f:
            err = max(err, 3)
            continue
        if (chmode & 6) == 6:
            err = max(err, 3)
            continue

        ln = (body[3] << 8) | body[4]
        if ln > 0x1000:
            err = max(err, 4)
            continue

        # bit0 of chmode: if clear, frame size must be ln+8 (5 hdr + ln payload + 2 crc = ln+7)?
        # From asm: add w0, w26, #8; cmp w0, w22 where w22 is unescaped frame length including crc
        # fr len = body+crc = (5+ln)+2 = ln+7... but check is ln+8.
        # Header might be 6 bytes!
        # body[0..5] header, payload body[6:6+ln], but then body len = 6+ln, fr=6+ln+2=ln+8. YES!
        # So byte5 is also header - looking back, length at [3],[4], payload starts at [5]?
        # For 'one': body=1100000003006f6e65 - if hdr=6: 11 00 00 00 03 00 payload=6f6e65. byte5=00!
        # length from [3]|[4] as BE: [3]=00 [4]=03 -> 3. payload from [6:] if hdr=6 would need byte5 as part of hdr.
        # body len=9 for one: 6 hdr + 3 payload = 9. Yes byte5 is hdr padding/extra!

        # Re-read asm offsets from 3744:
        # [0] flags [1] chmode [2] ?? loaded at 4c4 as seq [3] len_hi [4] len_lo
        # payload from [5]? or [6]?
        # size check: fr_len == ln+8 => body+2 == ln+8 => body == ln+6 => hdr=6, payload=ln starting at [6].

        if not (chmode & 1):
            if len(fr) != ln + 8:
                err = max(err, 4)
                continue
            payload = body[6:6+ln] if len(body) >= 6+ln else body[6:]
        else:
            # compressed/variable: payload is body[6:] (everything after 6-byte hdr)
            if len(body) < 6:
                err = max(err, 4)
                continue
            payload = body[6:]

        # Working state
        st = ChState()
        if chmode & 2:  # bit1: reset
            st.clear()
        else:
            # load from history slot if seq matches
            # byte index 2 is seq - loaded in bit1-clear path
            if hist_active[slot]:
                if hist_seq[slot] != seq:
                    err = max(err, 5)  # guess
                    continue
                st = hist_state[slot].clone()
            else:
                # initial: seq must be 0?
                if seq != 0 and False:
                    pass
                st.clear()

        if chmode & 4:  # bit2: load from another place?
            # earlier: load checkpoint from denser storage indexed by slot
            # for samples maybe same as history
            pass

        # version for transform is `ver` from flags high nibble
        if chmode & 1:
            # compressed path - need special handling
            # For now try: payload is seed/input to expand to ln bytes
            out_data = handle_compressed(payload, ln, ver, st, chmode)
            if out_data is None:
                err = max(err, 4)
                continue
        else:
            if len(payload) != ln:
                err = max(err, 4)
                continue
            out_data = transform(payload, ver, st)

        c = crc16_vm(out_data)

        # bit4: verify against something in frame?
        # skip for now

        # emit output record
        out.append(slot)  # flags & 3
        out.append(seq)
        out.append((ln >> 8) & 0xff)
        out.append(ln & 0xff)
        out.extend(out_data)
        out.append(c & 0xff)
        out.append((c >> 8) & 0xff)

        # bit3: save state to history?
        if chmode & 8:
            hist_state[slot] = st.clone()
            hist_seq[slot] = (seq + 1) & 0xff  # or seq?
            hist_active[slot] = True
        elif chmode & 2:
            # after reset+process, maybe auto-save?
            pass

    return err, bytes(out)

def handle_compressed(payload, ln, ver, st, chmode):
    """Handle chmode bit0 set frames. Return ln bytes or None."""
    # Heuristic exploration - try common patterns
    # Looking at samples 32-34 short payloads producing long outputs
    # May be: run transform on expanded buffer initialized specially
    try:
        # From asm 0x401540: sub w22, w22, #8; add x28, x28, #6
        # then processes remaining input bytes through 0x400bc4 per output byte?
        # Looking at loop 4011a4: for i in 1..ln+1: load from input, store to output, call 0x400bc4
        # That was for NON-compressed (w21=bit0 clear).
        # For compressed, different path at 401540.
        return None
    except Exception:
        return None

def main():
    data = sys.stdin.buffer.read()
    if not data:
        sys.exit(1)
    if data[:4] == b'VMC!':
        code, out = process_vmc(data)
        sys.stdout.buffer.write(out)
        sys.exit(code)
    if data[:4] == b'VMS!':
        code, out = process_vms(data)
        sys.stdout.buffer.write(out)
        sys.exit(code)
    sys.exit(1)

if __name__ == '__main__':
    main()
