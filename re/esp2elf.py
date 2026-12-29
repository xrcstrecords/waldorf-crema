"""Turn an ESP32-S3 app image (from re/unuf2.py) into an ELF for Ghidra or objdump.

usage: python3 re/esp2elf.py payload.bin out.elf [rom.elf]

Each image segment becomes a section. If the ESP32-S3 ROM ELF from ~/.espressif/tools/esp-rom-elfs
is given, its code sections and function symbols are added too, so calls into ROM resolve.
The output is derived from Waldorf's firmware: keep it out of the public repo (re/work/ is ignored).
"""
import struct, sys

def segments(p):
    assert p[0] == 0xE9, 'not an ESP image'
    o, out = 24, []
    for _ in range(p[1]):
        a, l = struct.unpack('<II', p[o:o + 8]); out.append((a, p[o + 8:o + 8 + l])); o += 8 + l
    return out

def secname(a):
    if 0x42000000 <= a < 0x44000000: return '.irom', 6       # AX
    if 0x3C000000 <= a < 0x3E000000: return '.drom', 2       # A
    if 0x40370000 <= a < 0x403E0000: return '.iram', 7       # WAX
    if 0x3FC80000 <= a < 0x3FD00000: return '.dram', 3       # WA
    if 0x50000000 <= a < 0x50002000: return '.rtc', 3
    return '.seg', 3

def rom(path):
    d = open(path, 'rb').read()
    shoff, = struct.unpack('<I', d[32:36]); shn, shstr = struct.unpack('<HH', d[48:52])
    sh = [struct.unpack('<10I', d[shoff + i * 40:shoff + i * 40 + 40]) for i in range(shn)]
    names = sh[shstr]
    nm = lambda o: d[names[4] + o:d.index(b'\0', names[4] + o)].decode()
    secs, syms = [], []
    for s in sh:
        if s[1] == 1 and s[2] & 4: secs.append((s[3], d[s[4]:s[4] + s[5]]))
        if s[1] == 2:
            st = sh[s[6]]
            for i in range(s[5] // 16):
                n, v, sz, info, oth, idx = struct.unpack('<IIIBBH', d[s[4] + i * 16:s[4] + i * 16 + 16])
                if n and (info & 15) in (1, 2) and v:
                    syms.append((d[st[4] + n:d.index(b'\0', st[4] + n)].decode(), v, sz, info & 15))
    return secs, syms

def main():
    p = open(sys.argv[1], 'rb').read()
    segs = [(a, b) + secname(a) for a, b in segments(p)]
    syms = []
    if len(sys.argv) > 3:
        rs, syms = rom(sys.argv[3])
        segs += [(a, b, '.rom', 6) for a, b in rs]
    names = sorted({s[2] for s in segs})
    # Number duplicate section names (.iram.0, .iram.1, ...)
    cnt = {}; sec = []
    for a, b, n, f in segs:
        k = cnt.get(n, 0); cnt[n] = k + 1; sec.append((a, b, f'{n}.{k}', f))
    shstr = b'\0' + b''.join(n.encode() + b'\0' for _, _, n, _ in sec) + b'.symtab\0.strtab\0.shstrtab\0'
    def soff(s): return shstr.index(b'\0' + s.encode() + b'\0') + 1
    strtab = b'\0'; symtab = b'\0' * 16
    secidx = lambda v: next((i + 1 for i, (a, b, _, _) in enumerate(sec) if a <= v < a + len(b)), 0xFFF1)
    for n, v, sz, t in syms:
        symtab += struct.pack('<IIIBBH', len(strtab), v, sz, 0x10 | t, 0, secidx(v)); strtab += n.encode() + b'\0'
    data = b''; offs = []; base = 52 + 32 * len(sec)
    for a, b, n, f in sec:
        offs.append(base + len(data)); data += b + b'\0' * (-len(b) % 4)
    extra = [symtab, strtab, shstr]; eoffs = []
    for x in extra:
        eoffs.append(base + len(data)); data += x + b'\0' * (-len(x) % 4)
    shoff = base + len(data)
    entry, = struct.unpack('<I', p[4:8])
    hdr = b'\x7fELF\x01\x01\x01' + b'\0' * 9 + struct.pack('<HHIIIIIHHHHHH', 2, 94, 1, entry, 52, shoff, 0x300, 52, 32,
                                                          len(sec), 40, len(sec) + 4, len(sec) + 3)
    ph = b''.join(struct.pack('<8I', 1, o, a, a, len(b), len(b), {6: 5, 2: 4, 7: 7, 3: 6}[f], 4)
                  for (a, b, n, f), o in zip(sec, offs))
    sh = b'\0' * 40
    for (a, b, n, f), o in zip(sec, offs):
        sh += struct.pack('<10I', soff(n), 1, f, a, o, len(b), 0, 0, 4, 0)
    sh += struct.pack('<10I', soff('.symtab'), 2, 0, 0, eoffs[0], len(symtab), len(sec) + 2, 1, 4, 16)
    sh += struct.pack('<10I', soff('.strtab'), 3, 0, 0, eoffs[1], len(strtab), 0, 0, 1, 0)
    sh += struct.pack('<10I', soff('.shstrtab'), 3, 0, 0, eoffs[2], len(shstr), 0, 0, 1, 0)
    open(sys.argv[2], 'wb').write(hdr + ph + data + sh)
    print(f'{len(sec)} sections, {len(syms)} ROM symbols, entry {entry:#x}')

if __name__ == '__main__':
    main()
