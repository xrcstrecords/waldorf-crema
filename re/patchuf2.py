"""Patch the Crema app image inside a UF2 and write a new UF2.

usage: python3 re/patchuf2.py CREMA.UF2 out.UF2 [patch.json ...]

A patch file is a JSON list of {"addr": "0x3c06...", "old": "hex", "new": "hex", "note": "..."}.
addr is a mapped address (DROM/IROM/DRAM/IRAM) or "file:0x..." for an offset in the image.
"old" must match the current bytes, so a patch never lands on the wrong firmware.
After patching, the image checksum and SHA-256 are recomputed. The UF2 keeps the original
block layout, family ID and flags. With no patch files the output must be byte-identical to
the input, which is the round-trip check.
"""
import hashlib, json, struct, sys

MAGIC = (0x0A324655, 0x9E5D5157, 0x0AB16F30)

def read_uf2(path):
    d = open(path, 'rb').read()
    blocks = []
    for i in range(0, len(d), 512):
        b = d[i:i + 512]
        m0, m1, flags, addr, n, bno, tot, fam = struct.unpack('<8I', b[:32])
        assert (m0, m1) == MAGIC[:2] and struct.unpack('<I', b[508:512])[0] == MAGIC[2], f'bad block {i // 512}'
        blocks.append([flags, addr, n, bno, tot, fam, b[32:32 + n], b[32 + n:508]])
    lo = min(b[1] for b in blocks)
    hi = max(b[1] + b[2] for b in blocks)
    img = bytearray(b'\xff' * (hi - lo))
    for b in blocks:
        img[b[1] - lo:b[1] - lo + b[2]] = b[6]
    return d, blocks, lo, img

def write_uf2(blocks, lo, img):
    out = bytearray()
    for flags, addr, n, bno, tot, fam, _, pad in blocks:
        out += struct.pack('<8I', MAGIC[0], MAGIC[1], flags, addr, n, bno, tot, fam)
        out += img[addr - lo:addr - lo + n] + pad + struct.pack('<I', MAGIC[2])
    return bytes(out)

def segments(img):
    assert img[0] == 0xE9, 'not an ESP image'
    o, segs = 24, []
    for _ in range(img[1]):
        a, l = struct.unpack('<II', img[o:o + 8]); segs.append((a, o + 8, l)); o += 8 + l
    return segs, o

def seal(img):
    """Recompute the checksum byte and the appended SHA-256 in place; return the image length."""
    segs, end = segments(img)
    c = 0xEF
    for _, o, l in segs:
        for x in img[o:o + l]: c ^= x
    end = (end // 16 + 1) * 16          # checksum is the last byte of the 16-byte padded block
    img[end - 1] = c
    if img[23]:                          # hash_appended
        img[end:end + 32] = hashlib.sha256(img[:end]).digest(); end += 32
    return end

def offset(img, a):
    if isinstance(a, str) and a.startswith('file:'): return int(a[5:], 16)
    a = int(a, 16) if isinstance(a, str) else a
    for va, o, l in segments(img)[0]:
        if va <= a < va + l: return o + a - va
    raise ValueError(f'address {a:#x} is in no segment')

def main():
    src, dst, *pfiles = sys.argv[1:]
    raw, blocks, lo, img = read_uf2(src)
    before = bytes(img)
    for pf in pfiles:
        for p in json.load(open(pf)):
            o = offset(img, p['addr']); old = bytes.fromhex(p['old']); new = bytes.fromhex(p['new'])
            assert len(old) == len(new), f"{p['addr']}: old and new differ in length"
            assert img[o:o + len(old)] == old, f"{p['addr']}: bytes are {img[o:o+len(old)].hex()}, expected {p['old']}"
            img[o:o + len(new)] = new
            print(f"patched {p['addr']} ({len(new)} bytes): {p.get('note', '')}")
    n = seal(img)
    out = write_uf2(blocks, lo, img)
    open(dst, 'wb').write(out)
    changed = sum(a != b for a, b in zip(before, img))
    print(f'image {n} bytes, {changed} bytes changed, UF2 {len(out)} bytes, sha256 {hashlib.sha256(out).hexdigest()}')
    if not pfiles: print('round trip identical' if out == raw else 'ROUND TRIP DIFFERS')

if __name__ == '__main__':
    main()
