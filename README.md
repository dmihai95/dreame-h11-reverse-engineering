# Dreame H11 wet/dry vacuum — reverse engineering & E3 fault (need help)

TL;DR: A **Dreame H11** cordless wet/dry floor washer throws **error E3** and won't
self-clean, even with a **healthy, full battery (25.2 V)**. I've dumped and reverse
engineered both the **main board (GigaDevice GD32F303RCT6)** and the **battery BMS
(Nuvoton MS51TC0AE)**. I've found the exact firmware mechanism behind E3 and a second
blocker (dock detection), but can't get a clean, permanent fix. **Looking for anyone
who has worked on Dreame/Nuvoton BMS or this platform.** Dumps are included.

> Everything here is from my own unit, for repair/research. Dumps are OEM firmware,
> shared only to help diagnose a dead appliance.

---

## Hardware

| Part | Chip | Notes |
|------|------|-------|
| Main board | **GD32F303RCT6** (Cortex-M4, 256 KB flash, LQFP64) | SWD open, readout protection OFF, fully dumpable/flashable |
| Battery BMS | **Nuvoton MS51TC0AE** (8051-1T) | ICP readable, security **UNLOCKED**, cells healthy & balanced (~25.2 V, 6S) |
| Link | **UART4** on GD32: **PC12 = TX, PD2 = RX, 9600 8N1** | battery/handle serial, TTL (3.3 V at MCU) |

Tools used: clone J-Link + OpenOCD (GD32), Arduino + `nuvo51icp`/`nuvoispy` (MS51),
custom 8051 disassembler (`dis8051.py`).

## Symptom
- On the base: shows **100%**, asks for **self-cleaning** → pressing it gives **E3**.
- Battery is physically **full and healthy** (25.2 V, cells balanced). Charging draws
  only ~60 mA because the pack is actually full (normal).
- The mop does **not** run with this battery.

## What is confirmed GOOD
- **Main board**: healthy, no CPU fault, firmware intact, flash readable/writable.
- **Battery**: full, healthy cells, BMS firmware intact (unlocked, dumped & verified).
- So neither the board nor the cells are "dead" — it's a **firmware/telemetry/logic** issue.

## E3 mechanism (GD32 main board) — FOUND
Firmware keeps a status struct at RAM `0x20002AC0`. Two bytes `[+0xF]` and `[+0x10]`
are battery telemetry "fault" values. E3 is set when either is `>= 10`:

```
0x08007860  ldrb r0,[r5,#0xf]   ; r5 = 0x20002AC0
0x08007862  cmp  r0,#0xa
0x08007864  bge  set_E3
0x08007866  ldrb r0,[r5,#0x10]
0x08007868  cmp  r0,#0xa
0x0800786a  blt  clear_E3
0x0800786e  orrs r0,#0x200      ; set bit9 = E3
```
A second path at `0x08002394` sets the same bit when `[+0xF] >= 0x32`, and
`0x080023ac` sets another flag `[+0x14] |= 4` on the same condition.

**Key problem:** live, `[+0xF]` and `[+0x10]` stay at **0xFF** (default). The telemetry
parser that would write real (low) values **never updates them**, even with a
communicating battery — so they stay 0xFF → E3. It looks like the board never parses
this battery's telemetry into those fields (protocol/handshake gap?).

Patching the 4 read sites to `movs r0,#0` (force telemetry read as 0) **does remove E3**
— tested: the mop then charged and reached the self-clean prompt. But that only masks it.

## Second blocker: dock detection (PA4) — hardware signal absent
Self-clean needs "on base" = GPIO **PA4** high (debounced, EXTI4). PA4 **never goes high**,
even when seated on the base (charging is detected via a separate signal, state machine
goes to charge-state 4/5). So after E3 is masked, self-clean says *"please take your
vacuum on the base"*. Forcing the dock flag in firmware breaks the charge state machine
("contact customer service" error) because dock state is deeply integrated. PA4 seems to
be a genuine base/dock signal that isn't being asserted.

## BMS (MS51) serial protocol — decoded
- Frame (board→battery): `[addr] [len] [payload×len] [00] [checksum]`, checksum = 8-bit
  additive sum of all preceding bytes. Board polls with e.g. `03 05 00 02 00 00 00 00 0a`
  and `04 0a 01 64 00 02 01 01 01 02 02 00 00 7c`.
- Battery→board response seen (from one unit): `AC 01 0A 0F FF FF 56 00 40 E9 00 00 XX 03 <csum>`,
  where response checksum = `(sum[0..13] + 0x51) & 0xFF`.
- The reference BMS firmware's only TX frame builder (`0x3E73`) emits `AC 05 0A ...`
  (type 05), not type 01 — so there may be >1 firmware variant / frame type in the wild.

## BMS FET control (MS51) — found, but couldn't force "always on"
- Operational FET control is inline: **enable @0x7BB9** (`ORL 0x9F,#1` + `ORL 0xA5,#1`,
  TA-unlocked via `0xC7`), **disable @0x7BD9** (`ANL 0xA5,#0xFE` + `ANL 0x9F,#0xFE`).
- A second, secondary pair exists at `0x52E9`/`0x5309` (callers `0x42EF`/`0x4398`).
- Converting the primary disable to enable (ANL→ORL) did **not** turn the output FET on
  (output stayed 0 V, ~4 V on charger). So either those SFR bits aren't the power FET, or
  enable is never reached / the pack enters a sleep/latch after ICP resets. **This is one
  thing I'd love input on.**

## Open questions / where I'm stuck
1. Why does the GD32 never parse this battery's telemetry into `[+0xF]/[+0x10]`
   (they stay 0xFF → E3)? Frame-type mismatch (AC 05 vs AC 01)? Checksum/handshake?
2. What exactly drives **PA4** (dock-detect) on the H11 — a base contact, a microswitch,
   or a signal that needs the full assembly / original self-clean base?
3. On the MS51, which SFR/pins actually gate the discharge FET, and what's the correct
   way to keep it enabled? (`0x9F`/`0xA5` bit0 didn't do it.)

## Files
- `gd32_flash_0x08000000.bin` — full main board dump (256 KB, @0x08000000)
- `dreame_h11_MS51_firmware_VERIFIED.bin` — BMS dump (32 KB, verified by 2 identical reads)
- `dis8051.py` — minimal MCS-51 disassembler used for the BMS
- `bms_disasm.txt` — full BMS disassembly

Any ideas appreciated — thanks!
