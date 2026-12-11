# PoE S3 Mini

A smaller version of PoE Analyzer Rev 4. It uses a Waveshare ESP32-S3-Touch-LCD-1.47 (ESP32-S3R8, 1.47" 172×320 touch LCD, 8 MB PSRAM, 16 MB flash) instead of the ESP32-P4-ETH. It is powered from the PoE line, with the module's USB-C as a second source.

Open `poe-s3-mini.kicad_pro` in KiCad 10. The root schematic is `poe-s3-mini.kicad_sch` (one sheet).

Kept from Rev 4: the PSE and camera RJ45s with the HX6098NLT magnetics, the two FDMQ8205A rectifiers, the two INA228 monitors with their shunts, the I2C pull-ups and the test points.

Removed: the WS2812B status ring and its load switch, the battery UPS sheet and the PoE/battery switch and ideal diodes, the ESP32-P4 and its GPIO/MIPI/RTC headers, the I2C header J2, the M3 pad-via holes H1–H4, the buzzer, and the RJ45 LED drive resistors.

The ESP32-S3 module (U8) plugs in through its 22-pin header P1 and connects only to power and the I2C and alert lines:

| Net | P1 pin | GPIO |
|---|---|---|
| 5V | 1 (VBUS) | |
| 3.3V | 8 (3V3) | |
| GND | 3, 4, 6 | |
| SCL | 10 | IO41 (shared with the touch controller) |
| SDA | 12 | IO42 (shared with the touch controller) |
| Alert_1 | 11 | IO1 |
| Alert_2 | 13 | IO2 |

3D: the U8 footprint shows the two 1×11 female sockets (KiCad's `PinSocket_1x11_P2.54mm_Vertical`, 8.5 mm).

Symbol: `AnalyzerPower:ESP32-S3-Touch-LCD-1.47`. Footprint: `PoeS3Mini:Waveshare_ESP32-S3-Touch-LCD-1.47`. It is drawn from the top with the display facing up: two 1×11 rows 17.78 mm apart and four M2 holes.

## Board

The board is 126.4 × 30 mm and 4 layers, shaped like a pen. From one end to the other: PSE RJ45 (J1), magnetics (K1), rectifiers and shunts, the S3 module on two 1×11 female sockets, then the camera RJ45 (J7). The INA228s and the 5 V supply sit under the module. The 14 test pads are on the bottom: the four M-net pads in a row above K1, the rest under the module.

For the enclosure there are four M3 holes (3.2 mm) at the corners, and a 3.2 mm U-slot beside each one, open to the long edge. All are drawn on Edge.Cuts. Each has a copper keepout for the screw head.

The S3 module's ceramic antenna sits at the end away from the USB-C. A keepout zone under it (x 119–125, y 94–106) forbids copper, vias and parts on all four layers.

## Ethernet routing

Stackup: JLCPCB JLC04161H-7628, 1.6 mm, 4 layers. F.Cu and B.Cu are microstrip over the solid GND planes on In1 and In2, with about 0.21 mm of 7628 prepreg between.

- All eight pairs are 0.22 mm wide with a 0.20 mm gap. That works out to about 100 Ω differential. **Check it in JLC's impedance calculator and order with impedance control.** The net class `ETH_100R` (pattern `/ETH_*`) carries these numbers.
- PSE side (J1 to K1): A, C and D are on F.Cu. B is on B.Cu and comes up through two vias just before K1, with a GND via on each side.
- Camera side (K1 to J7): the pairs run along the bottom strip, at least 1 mm from the edge. C and D are on F.Cu; A and B are on B.Cu, with a GND via at the layer change. GND stitching vias run beside the lanes.
- Skew within each pair is ≤ 0.5 mm, using small tuning bumps on the shorter wire. The A, B, C and D pairs each have their own length. Skew between pairs doesn't matter for Ethernet.
- The planes under the pairs are solid, with no splits or slots, and no other signal crosses them.

See `plots/eth_routing.png` (red F.Cu, blue B.Cu, green GND vias).

## Power and signal routing

The board is fully routed. In1 and In2 are solid GND planes with no splits. Only through-holes and the clearance voids of other nets' vias interrupt them, and none of those voids reach under an Ethernet pair, except at the RJ45 pins the pairs enter.

- **PoE current path** (M\*_IN, VIN+1/2, M3_OUT, M4_OUT): 0.8 mm tracks. Every layer change uses two or three vias.
- **Rectifiers U3/U4:** they reuse Rev 4's proven escape pattern:
  - each GND pin pair drops to a 3-via cluster;
  - each M net enters through a 3-via cluster;
  - the cross-coupled gate pins cross on short B.Cu jumpers.
- **LM5164 (U9),** laid out per datasheet section 7.4.1:
  - C5/C4 sit on the VIN/GND pins, with their ground tied to the GND pin and exposed pad on F.Cu.
  - L1 sits right above SW, and the BST cap goes across pins 7 and 8.
  - The FB, RON and EN parts sit at their pins, with grounds dropping straight to the plane.
  - The six exposed-pad thermal vias connect solidly to In1/In2, without thermal spokes.
- **GND:** every SMD GND pad has its own via next to it, never inside the pad.
- **Antenna keepout:** nothing is routed under the S3 antenna. The Kelvin sense lines (KS1±, KS2±) pass above and below it.
- **Clearances:**
  - 0.2 mm between nets on the outer layers; IPC-2221 B4 allows 0.13 mm for 51–100 V under solder mask.
  - Other nets keep at least 0.45 mm from the Ethernet tracks.
  - Copper keeps 0.5 mm from the board edge, and 1 mm for the Ethernet pairs.
- **Fab notes:**
  - Tent or plug the U9 exposed-pad vias (0.3 mm drill), so solder doesn't wick through. They're the only vias in a pad.
  - Order 1 oz outer copper with impedance control (JLC04161H-7628).

Checks run with KiCad 10's `kicad-cli`, with zones refilled:
- **DRC:** 0 errors, 0 unconnected items and 0 schematic-parity issues. The 21 remaining warnings are `lib_footprint_mismatch`: those footprints were embedded from the KiCad 8 library and differ only in formatting.
- **ERC:** 0 errors. The 10 warnings are library-version notes.
- **Silkscreen:** each reference sits next to its part, clear of pads, other text and the board edge. Values, and the TP references, are on the Fab layer; the TP pads carry their net name instead. The module outline is drawn as four corner brackets, so it doesn't run over parts underneath.
- **Zones:** filled and saved in the board file.
- **Back silkscreen:** between J1 and K1 there is a QR code that reads "Designed by Ahmad Aljoundi", with that caption printed under it. It is a version-2 code, 8.7 mm square including the quiet zone, with 0.3 mm modules. It is mirrored so it reads correctly from the back. The white silk forms the light modules and the green mask forms the dark ones, and the rendered back decodes correctly.

Schematic fixes made during routing:
- The two `power:GND` symbols on the rectifier sources (U3/U4 pins 2, 3, 10, 11 and TP4/TP8) didn't join the board's `GND` net in KiCad's netlist. They're now `GND` global labels, like the other 31 ground connections.
- A PWR_FLAG on VSW clears the "VIN not driven" ERC error. VSW is fed through Q1.
- The U8 courtyard now covers only the two socket rows, so the parts underneath it are allowed: the module sits on 8.5 mm sockets.
- The U9 exposed-pad vias are now 0.3 mm drill on 0.6 mm pads, the fab minimum.

Plots: `plots/routing_full.png`, `plots/routing_poe_frontend.png`, `plots/routing_buck.png`.

`tools/layout/` holds the Python scripts that generated the placement and routing. They're kept for reference. The board file is the source of truth: edit it in KiCad.

## Fabrication files

`fab/` is generated from the board by `kicad-cli`:
- `fab/gerbers/`: Gerbers for the 4 copper layers, mask, paste, silk and edge, plus Excellon drills (PTH and NPTH separate) and drill maps.
- `fab/poe-s3-mini-bom.csv` and `fab/poe-s3-mini-pos.csv`: the full BOM and the placement file.
- `fab/jlc/`: ready to upload to JLCPCB.
  - `poe-s3-mini-gerbers.zip`
  - `BOM_JLC.csv` and `CPL_JLC.csv`. The module (U8) and the test pads aren't included: you plug in the module and solder its two 1×11 female sockets yourself.

Before ordering:
- Fill in the LCSC part numbers in the BOM.
- In JLC's placement preview, check the rotation of the SOT-223, SOT-23, HSOP-8, TSSOP-10 and diode parts. JLC's zero angle doesn't always match KiCad's.
- Choose impedance control with JLC04161H-7628, and tented vias.

## Power

The board makes its own 5 V from the PoE line:

1. D1 and D2 diode-OR the two rectified pairs (VIN+1, VIN+2) into VPOE. This tap is before the INA228 shunts, so the analyzer's own draw doesn't appear in the camera reading. D3 (SMAJ58A) clamps surges.
2. Q1 (BSP317P) is a high-side switch that closes at about 34 V, through the 30 V zener D4 and the driver Q2. That is above PoE detection (2.7–10 V) and classification (up to 20.5 V), so the line only sees the diodes until then. The board adds no PD signature. R14 gives hysteresis, and the Miller cap C3 limits inrush to about 0.2 A.
3. U9 (LM5164, 100 V) makes 5.0 V at about 610 kHz using Type-3 ripple injection. Its UVLO turns on at 31.6 V and off at 29.5 V.
4. D6 (SS14) feeds about 4.7 V into the module's VBUS. When USB is plugged in, the PC's 5 V wins and isn't back-driven.
5. The module's own LDO makes 3V3 for the INA228s and the I2C pull-ups.

Board ground is the PoE negative rail, so a USB cable ties it to the PC's ground. PoE is isolated at the PSE, so this is normally fine.

Project component libraries and models are in `Libraries/` and `Symbol _and_Footprint/`.

Based on PoE Analyzer Rev 4 by Ahmad Aljoundi.
