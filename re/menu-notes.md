# Waldorf Crema: how on-screen menus define their parameters (static RE)

Address conversion: DROM file offset = va - 0x3c060000; IROM file offset = va - 0x41fb0000.
Parameter index: >= 100 is absolute (JSON index + 100). Below 100 is a per-layer "virtual"
index that the code remaps with FUN_4201ef08(idx, current layer) (see FUN_4202eb34).
UI parameter info tables: idx < 100 uses PTR_DAT_42001410 (0x1c bytes per entry);
idx 100..352 uses PTR_DAT_42001414 + (idx-100)*0x1c (FUN_4201f1b4 and FUN_4201f224 reject idx-100 > 0xfc).

## 1. Generic menu list pages are data-driven

Entry format (16 bytes, DROM):
  +0 char* label
  +4 int kind: 0 = sound parameter (absolute or virtual idx), 1 = global setting, 2 = Load action,
               3 = Split action (arg passed to FUN_420274c4), 4 = Close
  +8 int arg: parameter index (kind 0/1), -1 for actions
  +c byte flag (always 0 in stock lists; only 13 bytes are copied)
There is no terminator. The list is counted: the count is passed by the constructor.
Close is simply the last entry.

Loader: FUN_42026cc0(page, list, count). It clamps count to 20 (0x14) and stores it at page+0x24.
It memcpy's 13 bytes per entry into page+0x34 + i*0x10 (room for exactly 20 entries, up to page+0x174).
Page constructor: FUN_42026d0c(page, ui, owner, x, title, list, count) calls FUN_42026cc0.
Page objects are 0x1a8 bytes apart (ui-side at +0x64, +0x20c, +0x3b4; FUN at ALL.c 151100), so 20 is a hard cap.

Readers: input FUN_42027718 (Details vtable 0x3c0a69b4) and FUN_42027908 (Mods vtable 0x3c0a69ec):
  - kind 4: close, kind 2: load, kind 3: split.
  - kind 0: FUN_42026d90 gives the step count via FUN_4201f1b4/FUN_4201f224. Two-step params toggle
    directly (FUN_42026dc4, FUN_4202e6d0). Others enter edit mode and the encoder goes through
    FUN_42026f6c, then FUN_4202eb34(page, idx, delta, ...).
  - FUN_4202eb34 remaps only idx < 100, so FX params (100..182) work as is.
Draw: FUN_42027b28 shows 3 rows. The label is entry+0 and the value text comes from FUN_42026f20.
Generic value text: FUN_4201f288(idx, value, buf, len).

## 2. Lists (DROM 0x3c0a6a54 .. 0x3c0a6e64, contiguous, 65 entries)

| list | addr | count | literal (IROM) | count instruction |
|---|---|---|---|---|
| FM Mods (TextureType >= 18) | 0x3c0a6a54 | 10 | 0x420018f8 | movi.n a12,10 @0x42026ec5 (0c ac) |
| Strings Mods (TextureType 0) | 0x3c0a6af4 | 7 | 0x420018e8 | movi.n a12,7 @0x42026e90 (0c 7c) |
| Poly Mods (TextureType 1..17) | 0x3c0a6b64 | 16 | 0x420018f0 | movi a12,16 @0x42026ead (c2 a0 10); ctor movi.n a8,16 @0x42027ccb (1c 08) |
| Lines Details | 0x3c0a6c64 | 17 | 0x4200195c | ctor FUN_42027cf4 movi.n a8,17 @0x42027cf7 (1c 18) |
| Texture Details | 0x3c0a6d74 | 15 | 0x4200194c | ctor FUN_42027ca8 movi.n a8,15 @0x42027cab (0c f8) |

The Mods page re-selects its list when it opens: FUN_42026e68 reads param 103 (TextureType) and
uses threshold movi a9,17 at 0x42026e9e. The title pointer is stored at page+0x30.
Details: Texture uses Arp/Seq 335, Send To 330, Velo 11*, Bend 6*, F.Amount 59*, Min/Max 345/346,
Split, Transpose 347, PB/MW/AT/Sus 337/338/340/339 (* = virtual index < 100).
Lines uses 336, 331, 34*, 30*, 38*, 36*, 37*, 348, 349, Split, 350, 341, 342, 344, 343.

Adding entries: each list sits directly against its neighbours, so a list cannot grow in place.
To grow one:
  1. Copy it to a new 16-byte-aligned DROM area of up to 20*16 = 320 bytes.
  2. Repoint the literal word.
  3. Change the movi count. Encoding of movi.n: byte0 = (imm>>4)<<4 | 0x0c, byte1 = (imm&15)<<4 | t.
     So a8 = 20 is "1c 48" and a12 = 20 is "1c 4c".
Free space: none found in DROM. The largest zero run is 131 bytes at 0x3c0afa81, and that is the
upper half of the libc _ctype_ table, so it is in use. The DRAM data zero runs are buffers in use.
So new tables need a rebuilt image: grow the DROM segment.
  - IROM occupies MMU pages 0..5 (0x42000000..0x4205f050) and DROM starts at page 6 (0x3c060000),
    so DROM pages 0x0b and up are free in virtual space.
  - The image has 6 segments, ends at file 0xcaf48, and has a SHA-256 appended (header byte 23 = 1).
  - Growing DROM means moving the IROM data to the next 64 KiB-congruent file offset (+0x10000),
    fixing the segment headers, and recomputing the checksum and the SHA-256.
  - Adding a second DROM segment instead is risky: the IDF bootloader keeps a single drom mapping.
    This is unverified for this bootloader version.

## 3. FX display (vtable 0x3c0a6e78, input handler FUN_42027fb4, draw FUN_4202826c / FUN_42028400)

Pot controls per FX1 type: table at 0x3c0a7198 (literal 0x42001978, file 0x47198).
10 entries x 16 bytes, indexed by round(param 100 FX1Type), clamped 0..9.
Entry = {pot 9 idx, Shift+pot 9 idx, pot 8 idx, Shift+pot 8 idx}. Shift = byte *(page->ui).
  0 Bypass 180 180 181 181 | 1 Chorus 104 105 106 107 | 2 Flanger 114 115 116 117
  3 Phaser 121 122 123 124 | 4 Tremolo 131 135 132 134 | 5 Drive 136 138 137 139
  6 Compr 140 143 141 146 | 7 EQ 153 151 152 159 | 8 Delay 160 168 167 161 | 9 Reverb 170 172 171 175
Other pots are hard-coded in code:
  - pot 10: 0xb1 + shift (177/178); pot 11: 0xb0 or 0xb3 (176/179); pot 12: 0xab + shift (171/172);
    pot 13: 0xaa or 0xad (170/173).
  - param 0x15f (351, Shimmer Pitch Step) is edited from the encoder in mode 1.
Types 6 (Compr), 7 (EQ) and 9 (Reverb) do not appear in the 14-entry FX1 preset table, so their
rows are unreachable for FX1.

Select popup: the param array is at 0x3c0a6ea0 = {330, 331, 332, -1} (literal 0x42001980).
The labels "Texture", "Lines", "Routing", "Close" are code literals 0x42001998..0x420019a4.
The draw calls FUN_42028390 three times, with fixed y 0/0x10/0x20 and Close at 0x30.
The cursor (page+0x2c) is clamped to 3 in FUN_42027fb4, and slot 3 is Close.
So the popup is hard-coded: 3 params and fixed rows. Only the 3 indices are data.

## 4. Patch options

A. Data only, in place (smallest; strong): rewrite slots of 0x3c0a7198. Any absolute index works,
   because the same path edits and shows them (FUN_4202e750, FUN_4201f288).
   Example, Delay row at file 0x47218, stock a0 a8 a7 a1:
   set shift slots to dlsy 164 / dlrl 165, giving "a0000000 a4000000 a7000000 a5000000".
   Limit: 4 params per type, and the stock shift functions are lost.
B. Popup: change the 3 words at 0x3c0a6ea0 (file 0x46ea0) to other params. The labels stay
   "Texture/Lines/Routing" unless the literals 0x42001998..0x420019a0 are repointed to other
   strings. This is global, not per type.
C. Lists (need image rebuild for space): copy the Texture Details list (15 entries) plus 5 FX
   entries {label ptr, 0, idx, 0} to the new space. Set literal 0x4200194c (file 0x5194c) to the
   new address, and set 0x42027cab to "1c 48". Lines: +3 entries, the same way through 0x4200195c
   and 0x42027cf7. That gives only 8 extra rows in total.
D. Code (best UX, medium effort): build a per-FX-type list. For example, give the Mods page a
   fourth branch, or add a new list page whose open method picks list[FX1Type]. The 24 hidden
   FX params (chorus 108-113, flanger 118-120, phaser 125-130, tremolo 133, delay 162-166/169,
   reverb 174/175) fit in per-type lists of 7 or fewer entries each.
Every patch must recompute the image checksum and the SHA-256. Whether the updater checks a
signature is unknown.
