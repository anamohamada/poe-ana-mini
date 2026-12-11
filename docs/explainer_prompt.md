Build me a single self-contained HTML file, `poe-s3-mini-explainer.html`, that teaches me how my board's power circuit works. Use only inline CSS/JS and SVG: no build step, no CDN. It should open offline in a browser.

I'm an electronics hobbyist and I designed the measurement part myself. I want to deeply understand the **5 V buck converter and the PoE switch in front of it**. The project files are in `/home/ahmada/poe-s3-mini/`: the schematic is `poe-s3-mini.kicad_sch`, and the README has a "Power" section. Read them if you can, but the facts below are taken from the netlist and are authoritative.

## Structure

Two sections, with a sticky top nav.

### Section 1 — PoE measurement (short overview only; I already know it)
One animated block diagram:
- PSE RJ45 (J1) → magnetics K1 (HX6098NLT) → camera RJ45 (J7). The data pairs pass straight through.
- The centre taps feed two FDMQ8205A active bridges: U3 (mode A pairs) and U4 (mode B pairs).
- Each bridge outputs VIN+n through a 15 mΩ shunt (R4, R5) measured by an INA228 (U6 at I2C 0x40, U7 at 0x41).
- The INA228s report to the ESP32-S3 module (U8) over I2C (SCL IO41, SDA IO42), with alerts on IO1 and IO2.

Animate current dots along the power path. Add a toggle "mode A / mode B / both pairs powered" that changes which path lights up. Keep this to one screen.

### Section 2 — The power supply, in detail (the main part)
Split it into steps the reader moves through (stepper or scroll-driven). Each step has:
- an interactive SVG schematic fragment, using correct symbols and the real reference designators and values;
- a plain-language explanation;
- the key equation with my values plugged in;
- a "what if" control (slider or toggle) that updates the waveforms or numbers live.

**Step 1 — Taking power without disturbing the measurement**
- D1/D2 (PMEG10010ELR Schottky) diode-OR VIN+1 and VIN+2 into VPOE.
- This tap sits *before* the shunts, so the board's own consumption doesn't show in the camera reading.
- D3 (SMAJ58A) is a TVS from VPOE to GND.
- Interactive: drag VIN+1 and VIN+2 from 0 to 57 V. Show which diode conducts and what VPOE is, about Vmax − 0.4 V.

**Step 2 — Staying invisible during PoE detection and classification (Q1/Q2 high-side switch)**
- Connections:
  - VPOE → Q1 source (BSP317P, P-MOSFET, −250 V). Q1 drain is VSW.
  - R10 100 kΩ goes from source to gate and holds Q1 off.
  - D5 (MMSZ5242B, 12 V zener) clamps Vgs: its cathode is at VPOE and its anode at the gate.
  - Q1 gate → R11 470 kΩ → Q2 collector (MMBTA42 NPN, emitter at GND).
  - Turn-on sense: VPOE → D4 (MMSZ5256B, 30 V zener: cathode at VPOE, anode at node Q2_Z) → R12 100 kΩ → Q2 base, with R13 100 kΩ from base to GND.
  - Hysteresis: R14 1 MΩ from VSW (Q1 drain) back to Q2 base.
  - Inrush: C3 1 nF C0G is a Miller cap from Q1 gate to drain. It slows the turn-on ramp and limits inrush to about 0.2 A into C4.
- Explain:
  - the PSE's detection range (2.7–10 V) and classification range (up to 20.5 V) per IEEE 802.3af/at;
  - why the board must draw nothing there, so the line only sees the diodes;
  - the turn-on threshold, about 34 V: 30 V zener + base divider + Vbe;
  - Vgs when on: VPOE·R10/(R10+R11) ≈ 8.4 V at 48 V, with D5 as protection;
  - the hysteresis R14 adds once VSW rises;
  - the Miller plateau.
- Interactive:
  - a slider sweeps VPOE from 0 to 57 V and back;
  - show Q2 base voltage, Q2 on/off, Q1 Vgs, Q1 on/off and VSW;
  - draw the hysteresis loop (VSW vs VPOE) with the rising and falling thresholds;
  - animate the inrush: VSW ramp and current spike, with and without C3.
- Compute the exact thresholds from the component values. Show your working and state your assumptions (Vbe ≈ 0.65 V, zener knee).

**Step 3 — The LM5164 buck (U9), the core of the page**
- Pins and nets:

  | Pin | Name | Net | Connected parts |
  |---|---|---|---|
  | 2 | VIN | VSW | C4 2.2 µF 100 V bulk, C5 100 nF 100 V HF decoupling |
  | 1, 9 (EP) | GND | GND | |
  | 8 | SW | BUCK_SW | L1 33 µH; C6 2.2 nF bootstrap cap between SW and BST (pin 7) |
  | 3 | EN/UVLO | BUCK_EN | divider R15 1 MΩ (from VSW) / R16 49.9 kΩ (to GND) |
  | 4 | RON | BUCK_RON | R17 20.5 kΩ to GND |
  | 5 | FB | BUCK_FB | divider R18 453 kΩ (from 5V_BUCK) / R19 143 kΩ (to GND) |
  | 6 | PGOOD | | not connected |

- Type-3 ripple injection: R20 365 kΩ goes from SW to node BUCK_RIP. C7 1 nF goes from BUCK_RIP to 5V_BUCK, and C8 56 pF couples BUCK_RIP into FB.
- Output: L1 → 5V_BUCK with C9 22 µF 16 V. Then D6 (SS14 Schottky) → net 5V, with C20 4.7 µF, into the module's VBUS (U8 pin 1). The module's own LDO makes 3.3 V for the INA228s.

Sub-steps, each with an animation:
1. **The buck idea:** high-side switch on, current ramps up in L1; switch off, the synchronous low-side FET freewheels. Animate current loops in two colours.
   - Show the "hot loop" C5 → VIN → SW FET → GND → C5, and explain why C5 must sit right at the pins.
   - Animated waveforms, synced to a slow-motion clock: SW node voltage, inductor current (triangle), output ripple.
2. **Constant on-time (COT) control:** tON is set by RON and VIN. Here fSW = VOUT·2500/RON(kΩ) ≈ 610 kHz.
   - At 48 V, tON = VOUT/(VIN·fSW) ≈ 171 ns.
   - A new on-pulse starts when FB falls below the 1.2 V reference.
   - Slider for VIN (31–57 V): show tON shrinking and the frequency staying about constant.
3. **Bootstrap (C6):** how the high-side NMOS gate is driven above VIN. Animate C6 charging while SW is low, then riding up with SW.
4. **Output voltage:** VOUT = 1.2 V·(1 + R18/R19) = 1.2·(1 + 453/143) ≈ 5.0 V.
   - Interactive: edit R18/R19 and see VOUT change.
5. **Ripple injection (R20/C7/C8):** why COT needs a ramp at FB, and why the ceramic C9 has too little ESR ripple to provide one.
   - R20·C7 integrates the SW waveform into a triangle of about (VIN−VOUT)·D/(fSW·R20·C7) ≈ 20 mV at 48 V. C8 AC-couples it into FB.
   - Toggle "ripple injection off" to show the jitter or instability that results, animated qualitatively.
6. **Inductor and current:** ΔIL = (VIN−VOUT)·D/(L·fSW) ≈ 0.22 A peak-to-peak at 48 V.
   - Slider for load current (0–0.5 A): show the triangle shifting up, and point out when the LM5164 enters diode-emulation / light-load mode.
   - Note the LM5164's 1 A limit.
7. **UVLO (R15/R16):** on at 1.5 V·(1 + R15/R16) ≈ 31.6 V and off at 1.4 V·(…) ≈ 29.5 V. Explain why this sits just below the Q1 switch threshold.
8. **Power budget:** slider for the module's load (100–500 mA at 5 V). Show the input current from the PoE line, assuming about 85 % efficiency, and the losses in D6.
   - Explain D6: with USB plugged into the module, the PC's 5 V wins and isn't back-fed into the buck. VBUS ends up about 4.6–4.7 V from PoE.

**Step 4 — Startup timeline**
- One animated timeline from 0 to about 5 ms after the PSE applies 48 V: detection → classification → VPOE rises → Q1 turns on (inrush ramp) → VSW crosses UVLO → soft-start → 5V_BUCK reaches regulation → module boots.
- Draw stacked traces for VPOE, VSW, 5V_BUCK and IIN. Add play/pause and scrub.

## Quality bar
- Verify every LM5164 number against the TI datasheet (https://www.ti.com/lit/ds/symlink/lm5164.pdf): VREF, EN thresholds, the RON equation, the recommended bootstrap value, minimum on/off time. Where my values differ from a datasheet recommendation, say so clearly in a callout. Don't silently "fix" them.
- Mark anything you approximate ("qualitative animation", "assumed 85 % efficiency").
- Readable dark theme, legible at 1080p. Hovering any component highlights it in the schematic and shows its role in one line.
- Animations run at a slow, adjustable speed: the real 610 kHz is shown in slow motion with a "real time ×1/1,000,000" label.
- No external assets. One file, under about 300 KB.
- Finish with a short "how to probe this on the real board" panel:
  - test points: VIN+1 TP3, VIN+2 TP7, GND TP4/TP8/TP10;
  - nets to scope: SW, 5V_BUCK and VBUS;
  - what each should look like.
