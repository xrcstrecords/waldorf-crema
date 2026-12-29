# Waldorf Crema editor — handoff

**Status:** active. Editor works on the unit; live edits go out as CC where mapped (SysEx edits cause dropouts). Firmware decompiled; hidden FX parameters and types confirmed on hardware. Panel page restyled to match the unit (2026-12-29). Waiting for Peter to try map mode and the synced delay.
**Updated by:** XMBP14 on 2026-12-29

## Goal
A complete web parameter editor for Peter's Waldorf Crema: live two-way editing, librarian, display mirror. Done means it runs on the unit without disturbing playback and every value reads like the unit's screen.

## Where things live
- GitHub (public, owner's choice; the free plan has no Pages for private repos): https://github.com/xrcstrecords/waldorf-crema
- Hosted editor: https://xrcstrecords.github.io/waldorf-crema/ . `.github/workflows/pages.yml` deploys only `crema-editor.html`.
- Gitea mirror (private): http://fidogreen.tail9f4b1.ts.net:9997/aleks/waldorf-crema , remote `gitea`, also in `~/.claude/kit/bin/mirror-sync.sh`. Push to both.
- Local only, ignored: `CREMA.UF2` (only copy of the firmware, never commit), `Chutney.app`, `_old/`, `.venv/`, `*.syx`, `test/hw-out/`.
- Backups of the unit: `~/Documents/CremaBackups/` (139 presets and the edit buffer, 2026-12-29).
- Manual: `Crema_Manual_EN.pdf` from the Manual link on waldorfmusic.com/crema (Nextcloud share; append `/download`). CC mapping is on p. 50, MIDI settings on pp. 45–49.

## Current state (hardware, firmware 1.00)
- SysEx works: sound read and write, one-parameter deltas (~58 ms; the first edit after a load is a full dump by design), 120 rapid edits with no resync, reads in 50–70 ms, preset names and categories for all 139 slots, backup via `12` (does not touch the edit buffer). Display mirror fixed (column-major).
- But every finished SysEx transfer makes the firmware apply the whole sound, which drops notes while the sequencer plays (Peter). Spacing transfers (Protocol page: `gap` 120, `quiet` 1000, `rHot` 200, `rIdle` 1000 ms, localStorage `crema.load`) reduced it but did not cure it.
- CC path (built and pushed, commit e41c9fc): the editor learns tag-to-CC when a CC from the unit is followed by a readback showing which parameter moved (localStorage `crema.cc`, listed on the Protocol page). Edits to mapped parameters go out as CC only; the rest use SysEx. Map mode (Protocol page) sends no SysEx, repeats the next free CC at 64 every 250 ms, and moves on when the unit sends that CC back. `test/test_cc.py` passes on hardware.
- Mapped on the unit: CC 20 = Texture Type (`txvr`). Stepped parameters take CC as `round(cc*(steps-1)/127)`. A CC sweep during sequencer playback had no drops. The Crema takes 50 back-to-back CCs fine.
- The Crema maps a CC to a parameter (tag), not to a dial: CC 70 mapped while a wavetable sound was selected moves `wtp3` even when Type is Streichfett. Continuous parameters take exactly `cc/127` (0, 40, 127 tested on `wtp3`). Mapped on the unit so far: CC 20 = `txvr`, CC 70 = `wtp3`.
- Suggested map (`PLAN` in the template, 54 entries, owner asked for it 2026-12-29): only panel dials and their SHIFT functions, one CC per engine for engine-dependent dials (Variation, Animate, Depth, Attack, Decay, Sustain, Release, Pitch, Volume). Everything else stays on SysEx. Map mode walks PLAN in order, says which engine's sound to select, records tag=CC when the unit sends the CC back, and has Skip. Effect Control/Amount are assumed to be `fxdc`/`fxda`; unverified.
- Panel moves reach the editor within one read (Type, Shape `ton2`, Animate `fan4`, Variation `fmo4` seen).
- After one test the Crema dropped off USB (cause unknown). After a power cycle all 139 presets matched the backup.

## Decisions
- Repo public, editor on Pages (owner, 2026-12-29).
- Ghidra installed via brew for the decompile (owner, 2026-12-29).
- Do not open the case (warranty sticker over the screws; owner). So no ROM download mode, no full flash dump, no offline edit of the CC map. Never flash a UF2.
- The CC map cannot be read or written over MIDI: it lives in the NVS blob `globals` (namespace `default`, next to `sound-000`…`sound-359`). Mappings are made on the unit with Map CC; the editor helps with map mode.
- Live edits during playback go through CC where mapped; SysEx is the fallback.
- Never store (`13`) or delete (`14`) presets without Peter's yes for that slot.

## Next steps
0. FX type menus now list the unit's numbered variants (`FXV` in the template; selecting one writes its preset values, the menu shows "<type> (edited)" when values differ). Check on the unit that its display agrees. On the unit: FX 1 = Delay, Sync on (`dlsy`), ratios via the editor Effects page; confirm it follows the sequencer tempo.
1. Peter tries map mode on a continuous dial (Variation or Filter), then drags it in the editor while the sequencer plays. Verify continuous scaling (assumed cc/127) and bipolar parameters (Pan, Pitch) over CC.
2. Peter runs map mode through PLAN. Check that Effect Control/Amount really map to `fxdc`/`fxda`, and how Ensemble Type and the Lines Variation mode select are stored.
3. Find out why the Crema dropped off USB once (watch for it; it happened right after CC tests mixed with SysEx reads).
4. Value formats (open question 2), Rest and Tie (3).
5. Fix the flaky simulator tests.

## Open questions
1. Does a CC to a continuous parameter set exactly cc/127? Are bipolar and list values handled right (Protein needed firmware 1.03 for that)?
2. Value formats: Lines Attack, Decay, Detune and Glide show 0.00–1.00 because their curves are not decoded. Compare with the unit and fix `FM`.
3. How Rest and Tie are stored in sequencer steps: program them, dump, compare.
4. Do SHIFT functions and preset changes on the unit reach the editor?

## Gotchas
- CC mapping on the unit: the dial moved LAST before Shift+Settings > Map CC gets the next incoming CC. A SysEx edit does not count as "last edited", and any SysEx arriving while Map CC is open closes that page. Mapped dials send their CC on Send Chan (MIDI Out page).
- Each new mapping sets its parameter to the CC value being sent (64), so map with the sequencer stopped.
- Two clients on the Crema at once (two editor tabs, or the editor plus `probe.py` or a test) fight over the transfer ID. Close the others first.
- macOS stretches `time.sleep` in background scripts (a 16 s CC sweep took 53 s); do not read that as the unit being slow.
- Web MIDI needs Chrome or Edge and a secure origin (https or localhost); Playwright cannot grant MIDI to `file://`.
- Opening a file or preset with Live on replaces the unit's unsaved edit buffer.
- Packet `seq = 1` resets every parameter to default.
- `test/test_editor.py`: "Live off isolates both sides" and "Live on sends offline edits" fail now and then (simulator timing, seen before today's changes too).
- Prior art: winihh/protein-editor, pzuzarte/protein-grid (Protein) map CCs the same manual way; nobody avoids it.
- Edit `re/editor.tpl.html`, then `python3 re/build.py`; never edit `crema-editor.html` by hand.

## Firmware decompile (2026-12-29)
- Pipeline: `python3 re/unuf2.py CREMA.UF2 payload.bin`, `python3 re/esp2elf.py payload.bin re/work/crema.elf ~/.espressif/tools/esp-rom-elfs/*/esp32s3_rev0_rom.elf`, then Ghidra 12.2 headless (`brew install ghidra`, JAVA_HOME = brew openjdk) with `-preScript SeedEntry.java -postScript DecompileAll.java re/work/ALL.c`. Takes about 1 minute; 5,436 functions, none failed.
- Stock Ghidra lacks the LX7 SALT/SALTU instructions: `re/ghidra-salt.sinc` is appended to `Ghidra/Processors/Xtensa/data/languages/xtensaInstructions.sinc` and the spec is rebuilt with `support/sleigh xtensa_le.slaspec`. A brew upgrade undoes this.
- `re/work/` holds everything derived from Waldorf's code (ELF, ALL.c, dis.txt, Ghidra project). It is git-ignored; never publish it.
- Hints: BaneCow/BANE-Firmware `Notes.md` and `Functions_Map.csv` decompile the Protein firmware, same "Chutney" codebase. Copies in the scratchpad only.
- Delay process is `FUN_42010b68`. Sync is implemented: delay samples = ratio[RatioL/R] x beat length (double at transport +0x18), ratio table at 0x3c070cb8 (0.125 ... 2.0, 1/4 = 1.0). Free time = 1 + x^2 x 79,998 samples. Both paths clamp at 79,998 samples, so long ratios at slow tempos clip.
- 57 sound parameters are not in the manual (delay sync and ratios, compressor, EQ, chorus and phaser stages, reverb pre-delay and mod rate, FX routing, and others); all reach the unit over SysEx. FX slots accept the full type list (Compressor, EQ) though the unit offers fewer; confirmed on hardware by Peter (2026-12-29). The same type in both slots shares one parameter set and one effect object (per-type tags, per-type DSP object as in the Protein); the editor says so instead of showing FX 2 controls. Lines has no filter parameter at all.
- Editor marks hidden parameters with `*` (set `HID` in the template: FX parameters outside the four panel controls per type, all of Compressor and EQ) and hidden FX types in both type lists. FX 2 type is now selectable.
- Top strip: "Read now" and "Auto read every N s" (default 1 s; `L.follow`, `L.rIdle` in localStorage `crema.load`). The faster read after a panel move (`rHot`) is gone.
- SysEx from the unit is replies only: MidiSysexController sends names, sound dump, response, screen and firmware version, nothing on a parameter change. Panel moves reach the editor only through polling or mapped CCs.
- Custom firmware candidates (owner asked; none started, flashing needs Peter's yes): tremolo tempo sync, longer delay limit, exposing hidden FX types in the menus.
- Patching: `re/patchuf2.py CREMA.UF2 out.UF2 patch.json...` (expected-bytes check, reseals checksum and SHA-256; unpatched output is byte-identical). Test patch `re/patches/version.json` (splash "XRCST 1.00"); not flashed yet, needs Peter's yes.
- Unit menus (see `re/menu-notes.md`, static only): list pages are 16-byte entry tables at 0x3c0a6a54..0x3c0a6e64, capped at 20 entries, no free DROM to grow them. FX display controls per type: table 0x3c0a7198 (10 types x 4 param indices), editable in place. FX Select popup is hard-coded.
- BANE found a tempo-synced tremolo path in the Protein that nothing turns on; not checked in the Crema yet.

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
- Compressor and EQ effect types exist and work (both slots accept all 10 types). The editor hides only the internal voice-mode, voice-count and active flags, which are preserved on load and save.
- Numbered FX variants (Chorus/Flanger/Phaser/Delay 1-3) are a firmware table at 0x3c0a6eb4: 16-byte entries {type, name, list ptr, count}, lists of (param index = JSON order + 100, float). They only preset the hidden parameters. Animate is a fixed-destination LFO per engine, no sync.

## Files

- `crema-editor.html`: the finished editor, one file. Choose Simulated Crema to run it without hardware.
- `re/editor.tpl.html`: its source. Edit this, then run `python3 re/build.py`.
- `probe.py`: hardware check. `--sim` runs it without hardware.
- `test/test_editor.py`: browser test against the simulator (`pip install playwright`, uses installed Chrome). Sets the old fast timings through localStorage.
- `test/test_cc.py`: CC path on the real Crema (needs CC 20 = Type); restores the sound.
- `test/test_hardware.py`: the editor in Chrome against the real Crema over Web MIDI (served on localhost so MIDI can be granted). Edit buffer only; restores the sound. Output in `test/hw-out/` (ignored).
- `re/unuf2.py`: `python3 re/unuf2.py CREMA.UF2 payload.bin`.
- `re/xdis.py`: `python3 re/xdis.py payload.bin 0x420229b8 0x100` (`pip install 'capstone>=6'`). Data between functions can throw it out of step; shift the start by a byte or two.
- Panel page art: `panelPage()` in the template (curves via `line()`, labels `sk()`, buttons `pb()`, screws, wordmark, `xrcst` on the lip; CSS classes silk, pbtn, plab, screw, brand, xlogo). Coordinates are face pixels (1290 x 628). Insert CSS before `.face svg.env`, not inside it.
- `samples/`: seven patches from the unit. `CREMA.UF2` is not included; Peter has it.
