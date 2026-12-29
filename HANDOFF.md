# Waldorf Crema editor — handoff

**Status:** active. Protocol verified on the real unit; Peter is trying the lower-load build (deployed 2026-12-29 10:00) for clicks and lag.
**Updated by:** XMBP14 on 2026-12-29

## Goal
A complete web parameter editor for Peter's Waldorf Crema: live two-way editing, librarian, display mirror. Done means it runs on the unit without disturbing playback and every value reads like the unit's screen.

## Where things live
- GitHub (public, owner's choice; the free plan has no Pages for private repos): https://github.com/xrcstrecords/waldorf-crema
- Hosted editor: https://xrcstrecords.github.io/waldorf-crema/ . `.github/workflows/pages.yml` deploys only `crema-editor.html`.
- Gitea mirror (private): http://fidogreen.tail9f4b1.ts.net:9997/aleks/waldorf-crema , remote `gitea`, also in `~/.claude/kit/bin/mirror-sync.sh`. Push to both.
- Local only, ignored: `CREMA.UF2` (only copy of the firmware, never commit), `Chutney.app`, `_old/`, `.venv/`, `*.syx` backups, `test/hw-out/`.
- Bootloader drive (SHIFT at power-on): FAT16 volume `CREMA` with only `CREMA.UF2` (5.6 MB), byte-identical to our copy (SHA-256 d01ef84e…). So the image labelled `crema_v0.9_b5-3` is what reports 1.00 over MIDI. No INFO_UF2.TXT, and the drive exposes only the 2.75 MB app area. A full flash dump needs ROM download mode (GPIO0 low at reset, likely inside the case) and read-only esptool.
- Backups of the unit: `~/Documents/CremaBackups/` (139 presets and the edit buffer, 2026-12-29).

## Current state (hardware, firmware 1.00)
- Works: sound read and write, one-parameter deltas (one packet, ~58 ms; the first edit after a load is a full dump by design), 120 rapid edits with no resync, Fast off, reads in 50–70 ms, preset names and categories for all 139 slots, backup via `12` (does not touch the edit buffer).
- Fixed: display mirror layout (column-major, see Protocol).
- Panel moves reach the editor within one read: seen for Variation (`fmo4`), Shape (`ton2`), Animate (`fan4`). On FM sounds Variation sometimes moved `fme4 fmd4 fms4 fmr4 fdc4 ffb4` too. No knob sent a CC. SHIFT functions and preset changes were not observed; unknown whether they were tried.
- Load problem (Peter): editor drags were laggy and the sequencer clicked and dropped notes. Every finished transfer makes the firmware push all parameters to the engine. The editor now spaces transfers (`gap` 120 ms), stops reading for `quiet` 1000 ms after its own edits, and polls at `rHot` 200 / `rIdle` 1000 ms. Set on the Protocol page, stored in localStorage `crema.load`, with a switch to stop following the unit. Not yet confirmed on the unit.

## Decisions
- Repo public, editor on Pages: owner's choice 2026-12-29.
- The CC map cannot be pushed: no SysEx message writes settings. Plan instead: Peter sets CCs on the unit, the editor learns tag-to-CC by pairing incoming CCs with readbacks, then sends CC for mapped parameters and SysEx for the rest (7-bit only).
- CC mapping (manual p. 50, verified): turn a dial, Shift+Settings > Map CC > Select, and the next incoming CC is mapped to that dial's parameter. Shift+Settings > Mappings lists and deletes them. Mapped dials send their CC on Send Chan. A SysEx edit does NOT count as the last edited parameter, and any SysEx arriving while the Map CC page is open throws the unit out of it, so the editor must stay silent during mapping. Mappings live in the NVS blob `globals` (namespace `default`, next to `sound-000`…`sound-359`), which no MIDI message reads or writes; offline editing would need ROM download mode and an esptool write.
- CC 20 is mapped to **Texture Type** (`txvr`) on the unit: the dial moved last before Map CC was Type, not Variation. Stepped parameters take CC as `round(cc*(steps-1)/127)` (tested 0, 1, 64, 126, 127 on Type). A CC sweep during sequencer playback gave no drops (Peter). The Crema takes 50 CCs back to back and still answers; an earlier 53 s sweep was macOS stretching the script's sleeps. It once dropped off USB after a test (cause unknown); after a power cycle all 139 presets matched the backup.
- Editor CC path (built 2026-12-29): mappings tag->CC are learned when a CC from the unit is followed by a readback that shows which parameter moved, stored in localStorage `crema.cc`, listed on the Protocol page. Edits to mapped parameters go out as CC (no SysEx); the rest still use SysEx. Map mode (Protocol page) sends no SysEx, repeats the next free CC at value 64 every 250 ms, and moves on when the unit sends that CC back. `test/test_cc.py` (needs CC 20 = Type) passes on hardware. Continuous scaling (assumed cc/127) is not yet verified.
- Do not open the case (screws under the warranty sticker; owner 2026-12-29). So no ROM download mode, no full flash dump and no offline editing of the CC map. CC mappings are made on the unit, with the editor helping (map mode).
- Never store (`13`) or delete (`14`) presets without Peter's yes for that slot. Never flash a UF2.

## Next steps
1. Peter's verdict on the lower-load build. If it still clicks, find out whether sending or reading causes it (raise `gap`, or turn off following) and tune the defaults.
2. Rerun `.venv/bin/python test/test_hardware.py` with no other editor tab open.
3. CC learn and CC sending, once Peter turns CC output on and says where the map is set.
4. Questions 6 and 7 below, then Rest and Tie in the step editor.

## Open questions
1. Does an editor edit audibly change the sound (expected yes; readback confirms the values)?
2. Where is CC output and the CC map set on the unit, and which parameters can be mapped?
3. Value formats: Lines Attack, Decay, Detune and Glide show 0.00–1.00 because their curves are not decoded. Compare with the unit and fix `FM`.
4. How Rest and Tie are stored in sequencer steps: program them, dump, compare.
5. Do SHIFT functions and preset changes on the unit reach the editor?

## Gotchas
- Two clients on the Crema at once (two editor tabs, or the editor plus `probe.py` or a test) fight over the transfer ID: edits get no reply and fall back to full dumps. Close the others first.
- Web MIDI needs Chrome or Edge, and a secure origin (https or localhost); Playwright cannot grant MIDI to `file://`.
- Opening a file or preset with Live on replaces the unit's unsaved edit buffer.
- Packet `seq = 1` resets every parameter to default; a one-parameter dump with seq 1 wipes the sound.
- `test/test_editor.py`: "Live off isolates both sides" and "Live on sends offline edits" fail now and then (simulator timing, seen before the load changes too).
- Librarian drops are only planned until Write is pressed twice; writing saves `crema-before-changes.syx` first.
- Edit `re/editor.tpl.html`, then `python3 re/build.py`; never edit `crema-editor.html` by hand.

## Protocol

Read from the disassembled firmware `crema_v0.9_b5-3-g92038010-dirty`, built 6 October 2026. The unit runs 1.00 and matches everything tested so far.

**[S]** = confirmed by the seven sample patches. **[F]** = read from firmware code only.

`F0 3E 30 <dev> <id> <ref> ... <sum> F7`

- `30` is the Crema (the Protein is `2F`). [S]
- `dev` is the Device ID; `7F` reaches any. [F]
- `sum` is the sum of every byte from `3E` up to the checksum, & 7F. [S]
- `ref` is a 7-bit transfer ID.

| ID | Direction | Bytes after `ref` | Meaning |
|---|---|---|---|
| `10` | both | total, seq, [header], params | Current sound [S] |
| `11` | to Crema | none | Request current sound [F] |
| `12` | to Crema | slot hi, slot lo | Request preset; answered with `10` [F] |
| `13` | to Crema | slot hi, slot lo, total, seq, [header], params | **Store preset** [F] |
| `14` | to Crema | slot hi, slot lo | **Delete preset** [F] |
| `20` | to Crema | start hi, lo, count hi, lo | Request names [F] |
| `21` | from Crema | total, seq, start hi, lo, then 32 bytes per slot: name 24, category 1, zero 7 | Names, up to 31 per message [F] |
| `30` / `31` | to / from | `31`: total 2, seq, then 512 bytes as 128 little-endian 32-bit words, each in the 5-byte split | Screen copy, 128 x 64, 1 bit. Column-major: column x is bytes x*8 to x*8+7, LSB at the top [hardware] |
| `40` / `41` | to / from | `41`: 12 bytes of ASCII | Firmware version [F] |
| `0F` | from Crema | code hi, lo, then 5 bytes | Reply: 0 OK, 2 slot, 3 checksum, 4 ref, 5 sequence, 6 range [F] |

Slots are 0 to 359, sent as 7-bit hi and lo.

**Header**, in packet 1 only, 26 bytes: `0C`, category (0 to 18), name (24 bytes, zero padded). `0C` is constant in every sample; its meaning is unknown, so keep it.

**Parameter**, 10 bytes: a 4-character tag, then a float32. Each is a big-endian 32-bit value split into 5 bytes as `v>>28, v>>21&7F, v>>14&7F, v>>7&7F, v&7F`. Example: `06 63 05 6C 31` `03 7C 00 00 00` is `lav1` = 1.0. [S]

A sound is 353 parameters in 4 packets of 98, 98, 98 and 59. Continuous values run 0 to 1; stepped values are the step index. `crema-params.json` lists them all: `t` tag, `n` name, `l` label, `d` default, `s` number of steps, `e` step names, `f` display format.

### Live edits (the clever part, and the main risk)

- Packet `seq = 1` **resets every parameter to its default** before applying values, so a one-parameter dump with seq 1 wipes the sound.
- The packet counter is not cleared when a dump completes. After packet 4 of 4, a packet with the same `ref` and `total = seq = 5` should be accepted without a reset, then 6, and so on.
- Every request (`11`, `12`, `14`, `20`, `30`, `40`) overwrites the stored `ref` but not the packet counter. Sending the request with the **current** `ref` keeps fast edits valid; the editor does this for its constant reads (`readQuiet`) and the screen copy. After a request with a different `ref`, or after storing a preset, start again with a full dump.
- A sequence error still advances the counter. Recover with a full dump. The editor does this, and also restarts before 127.

### Crema to editor

- A knob turn writes into the same sound object that `11` dumps, so repeated reads see it. No SysEx is sent on its own.
- If a parameter has a mapped CC, a knob turn also sends that CC. The editor uses any incoming CC only as a hint to read sooner.
- Values are taken for sending inside the same lock that guards reads, so a read can never overwrite an edit that is still waiting.

### System settings cannot be reached over MIDI

The SysEx handler has no message for them, and the only code that writes them is the unit's own menu and start-up loading. The Settings tab therefore mirrors the display and lists each setting with its range. Keys: `txch`, `lnch`, `mtxc`, `aout`, `sxid`, `mact`, `sync`, `mtun`, `mpem`, `mpzn`, `mpec`, `mpsp`, `potm`, `oled`, `ledb`. Remote control would need modified firmware.

### Panel knobs

Taken from the manual (pages 21 to 39) and the firmware's knob tables. Shift functions in brackets.

- Texture: Variation `ton1`/`wtp3`/`fmo4`, Animate `ade1`/`ani3`/`fan4`, Depth `pde1`/`wam3` or `fam3`/`fme4`, Attack [Pitch `oct1`/`sem3`/`fsm4`], Ensemble Amount [Type], Volume [Pan]
- Lines: Shape `ton2`, Variation `det2`/`trm2`/`vib2`/`pwm2`, Attack [Pitch `oct2`], Decay [Env mode `env2`], Volume [Pan]
- Effect Control [second] and Amount [second]: see `FXK` in the template
- Shimmer Pitch [Pitch 2], Amount [Mode]; Reverb Decay [Color], Amount [Mod depth]

## Firmware facts

- ESP32-S3, ESP-IDF 5.5.1, project `Chutney_Firmware`. The image is not encrypted and its SHA-256 is valid. UF2 family ID is `0x12e60030`.
- Tag table: file offset `0xaf724`, 353 records of 28 bytes. SysEx dispatcher: around `0x420229b8`. Sound receive: around `0x420222d3`. Sound send: around `0x42021b1b`.
- Texture type picks the engine: 0 strings (tags ending in 1), 1 to 17 wavetable (3), 18 to 23 FM (4). Lines uses 2.
- The firmware also lists Compressor and EQ effect types, but the published specs don't. The editor leaves them out, along with the internal voice-mode, voice-count and active flags. All of these are preserved on load and save.

## Files

- `crema-editor.html`: the finished editor, one file. Choose Simulated Crema to run it without hardware.
- `re/editor.tpl.html`: its source. Edit this, then run `python3 re/build.py`.
- `probe.py`: hardware check. `--sim` runs it without hardware.
- `test/test_editor.py`: browser test against the simulator (`pip install playwright`, uses installed Chrome). Sets the old fast timings through localStorage.
- `test/test_hardware.py`: the editor in Chrome against the real Crema over Web MIDI (served on localhost so MIDI can be granted). Edit buffer only; restores the sound. Output in `test/hw-out/` (ignored).
- `re/unuf2.py`: `python3 re/unuf2.py CREMA.UF2 payload.bin`.
- `re/xdis.py`: `python3 re/xdis.py payload.bin 0x420229b8 0x100` (`pip install 'capstone>=6'`). Data between functions can throw it out of step; shift the start by a byte or two.
- `samples/`: seven patches from the unit. `CREMA.UF2` is not included; Peter has it.
