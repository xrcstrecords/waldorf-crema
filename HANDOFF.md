# Handoff: Waldorf Crema editor

**Goal:** a complete web-based parameter editor for Peter's Waldorf Crema. The editor is built and passes tests against a simulator. **It has never been connected to a real Crema.** Your job is to verify it on hardware and fix what differs.

**Status:** active. Hardware tests run on 2026-12-29: the protocol works on firmware 1.00. Checks that need ears and hands are still open (see Hardware results).
**Updated by:** XMBP14 on 2026-12-29

## Where things live

- GitHub (public): https://github.com/xrcstrecords/waldorf-crema. Public by the owner's choice on 2026-12-29, because the free plan has no Pages for private repos.
- Hosted editor: https://xrcstrecords.github.io/waldorf-crema/ (HTTPS, so Web MIDI works). `.github/workflows/pages.yml` deploys only `crema-editor.html` on each push to main that changes it.
- Gitea mirror (private): http://fidogreen.tail9f4b1.ts.net:9997/aleks/waldorf-crema. Remote `gitea`; also listed in `~/.claude/kit/bin/mirror-sync.sh`, so pushes to GitHub reach Gitea.
- Local only, git-ignored: `CREMA.UF2` (the only copy of the firmware, never commit), `Chutney.app`, `_old/` (the earlier editor build and zip).

## Hardware results (2026-12-29, firmware 1.00)

The unit reports firmware **1.00**; the protocol was read from 0.9 and still matches.

- `probe.py`: 353 parameters, 139 presets, no unknown tags.
- `probe.py --backup`: 139 sounds, all checksums good. Copies in `~/Documents/CremaBackups/`. Requesting presets with `12` does not change the edit buffer.
- `probe.py --edit`: full dump OK, readback identical, one-parameter delta (seq 5) OK in 47 ms, restore OK.
- `test/test_hardware.py` (new; Playwright drives installed Chrome over Web MIDI on localhost, edit buffer only, restores the sound): all pass.
  - The first edit after loading is a full dump (4 packets, ~350 ms), as designed; after that each edit is one delta packet (~58 ms).
  - 120 rapid edits arrive as 49 delta packets with no resync. Full-dump mode (Fast off) also works.
  - A quiet read (`11`) takes 50 to 70 ms.
  - The preset names from `21` match the backup's names and categories for all 139 slots.
- **Fixed: display mirror.** The `31` buffer is column-major: 8 bytes per column, column x at bytes x*8 to x*8+7, least significant bit at the top. The old SSD1306 page layout was wrong. `draw()` and the simulator now use the real layout.
- `test/test_editor.py` (simulator): "Live on sends offline edits" fails now and then, also on the previous build. It is a timing flake in the test, not a hardware issue.

- Panel moves (question 2, partly answered): a monitor that read the sound with `11` about 7 times a second saw Texture Variation (`fmo4`, an FM sound), Lines Shape (`ton2`) and Texture Animate (`fan4`) within one read. The first Variation turns also changed `fme4`, `fmd4`, `fms4`, `fmr4`, `fdc4` and `ffb4` together, so on FM sounds Variation may drive several parameters. No CC arrived from any knob. Neither a SHIFT function nor a preset change showed up; it is not yet known whether they were tried.

- **Load problem (question 3, confirmed by Peter):** editing from the editor felt laggy and the sequencer dropped notes and clicked. Every finished transfer makes the firmware push all parameters to the engine, and the old editor sent up to ~17 transfers a second during a drag and read the whole sound up to 20 times a second. The editor now waits `gap` ms between transfers (default 120), does not read for `quiet` ms after its own edits (default 1000), and reads every `rHot` ms (200) after a knob move on the unit or `rIdle` ms (1000) otherwise. All are set on the Protocol page, together with a switch to stop following the unit, and kept in localStorage (`crema.load`). Peter has not yet tried this build on the unit.
- Two editors (or the editor and `probe.py`) talking to the Crema at once fight over the transfer ID: replies go missing and the editor falls back to full dumps. Close other editor tabs before testing.
- Planned: CC for live edits. The firmware has no SysEx message that writes settings, so the CC map cannot be pushed. Instead, Peter sets the map on the unit and the editor learns it from incoming CCs paired with readbacks, then sends CC for mapped parameters and SysEx for the rest (CC is 7-bit only). No knob sent a CC during the monitor, so CC output is probably off on the unit.
- `test/test_editor.py` sets the old fast timings through localStorage. "Live off isolates both sides" and "Live on sends offline edits" fail now and then in the simulator; this was seen before these changes too.

Still open, needs a person at the unit: question 1 (does the sound audibly change), 2 (panel moves reaching the editor), 3 (clicks or dropped notes), 6 (value formats), 7 (Rest and Tie).

## Start here

1. Quit Chutney and any DAW. Connect the Crema by USB and turn it on normally, without holding SHIFT.
2. `python3 -m venv .venv && .venv/bin/pip install python-rtmidi`
3. `.venv/bin/python probe.py` (read only). Expect a firmware version, 353 parameters and the preset list.
4. `.venv/bin/python probe.py --backup` and keep `crema-backup.syx` somewhere safe.
5. Ask Peter first, because this changes the current sound: `.venv/bin/python probe.py --edit`. It changes the edit buffer only, reads it back, then restores it.
6. Open `crema-editor.html` in Chrome or Edge, press Connect MIDI, and allow MIDI with SysEx. Safari has no Web MIDI.

## Safety

- Do not store (`0x13`) or delete (`0x14`) presets without Peter's explicit yes for that slot, and only after the backup exists.
- Never copy a UF2 onto the Crema's bootloader drive. No official Crema update file was available when this was written, so `CREMA.UF2`, read from this unit, is the only copy. The Protein's UF2 has a different family ID and must not be flashed.
- Opening a file or preset in the editor with Live on replaces the Crema's unsaved edit buffer.
- Librarian drops are only planned until **Write** is pressed twice. Writing first downloads the affected originals as `crema-before-changes.syx`, then reads every slot back to compare.

## Open questions, in priority order

| # | Question | How to check | If it fails |
|---|---|---|---|
| 1 | Do on-screen edits change the sound? The code says yes: a finished transfer posts event `0x19`, which pushes every parameter to the engine. | `--edit` should print PASS. Then hold a note and turn Variation on the Panel tab. | Untick Fast mode on the Protocol page. If that works, make it the default (`L.fast`). |
| 2 | Do panel moves reach the editor, and how fast? The editor re-reads the sound with `11`, pausing 50 ms between reads while things change and 350 ms when idle. | Turn knobs on the unit and watch the Panel tab. | Read the Protocol page log. Adjust the pauses in `follow()`. |
| 3 | Does constant reading, or a transfer, cause clicks, dropped notes or a sluggish panel? | Hold a pad for a minute with Live on, then turn knobs on both sides. | Lengthen the pauses in `follow()`; throttle `pump()`. |
| 4 | Is the display mirror drawn correctly? The byte layout is assumed (SSD1306 pages). | Settings tab, compare with the unit. | Try "Picture looks scrambled", then fix `draw()` in `setPage`. |
| 5 | Does the preset list decode correctly? | Compare names in the Librarian with the unit. | Recheck message `21`. |
| 6 | Do displayed values match the Crema's screen? Lines Attack, Decay, Detune and Glide show 0.00 to 1.00 because their curves were not decoded. | Compare several of each type. | Fix the formatter in `FM`. |
| 7 | How are Rest and Tie stored in sequencer steps? | Program them on the unit, dump, compare. | Then add them to the step editor. |

## Protocol

Read from the disassembled firmware `crema_v0.9_b5-3-g92038010-dirty`, built 6 October 2026.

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
| `30` / `31` | to / from | `31`: total 2, seq, then 512 bytes as 128 little-endian 32-bit words, each in the 5-byte split | Screen copy, 128 x 64, 1 bit [F] |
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
- `test/test_editor.py`: browser test (`pip install playwright`, uses installed Chrome).
- `re/unuf2.py`: `python3 re/unuf2.py CREMA.UF2 payload.bin`.
- `re/xdis.py`: `python3 re/xdis.py payload.bin 0x420229b8 0x100` (`pip install 'capstone>=6'`). Data between functions can throw it out of step; shift the start by a byte or two.
- `samples/`: seven patches from the unit. `CREMA.UF2` is not included; Peter has it.

## Already verified

- All seven patches decode, fit the extracted ranges, and rebuild byte for byte.
- `test/test_editor.py`, in Chrome against the simulator: sound transfer, edits from both sides at once, mouse drags, lost-sync recovery, librarian drag and drop, a write that fails halfway and its retry, the display mirror, and reload. The simulator was written from the same reading of the firmware, so it cannot catch a misreading.
