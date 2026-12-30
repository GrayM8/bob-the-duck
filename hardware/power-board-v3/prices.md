# What power board v3 costs

US dollars, without sales tax. **Nothing has been ordered.** Prices in *italics* are guesses. "Search result" means that a web search showed the shop's price; the shop's own page wasn't opened, because most refuse automated reading. This page is made by `python design.py`.

**About $58 for one robot, or $67 with the main switch board (Pololu 2815).** Guesses make up $20 of it, and $12 of that is the boards.

## Buying the bare boards

| Where | What you get | Price |
|---|---|---|
| [JLCPCB](https://jlcpcb.com/), China | 5 boards | *$12*, a guess. The real sum, with shipping and duty, shows at the checkout before you pay |
| [OSH Park](https://oshpark.com/), USA | 3 boards | $28.64: $5 for each square inch, shipping free, no duty |

**Take JLCPCB if its checkout shows less than $25, otherwise OSH Park.** For this simple board both are good enough. Order the slow shipping: the fast courier alone costs more than the boards.

What others paid JLCPCB in 2026: $9.59 for ten small boards without any import fee ([forum](https://tinkerdifferent.com/posts/48551/)), or about $31 with a fast courier and customs handling ([guide](https://pamfinds.pages.dev/guides/pcb-tariffs-us-makers-2026/)). To order, upload `fabrication.zip` from [handout/](handout/): 2 layers, 1.6 mm, 1 oz copper, lead-free finish.

## Parts

| | Part | Where on the board | Each | Together | Price from |
|---|---|---|---|---|---|
| 1 | Switch board, 4.5 to 32 V, blocks a backward battery: Pololu [2815](https://www.pololu.com/product/2815) | U1 | 8.49 | 8.49 | maker's page, Dec 29, 2026 |
| 1 | P-channel transistor 55 V, 20 milliohm, TO-220: Infineon [IRF4905PBF](https://www.digikey.com/en/products/detail/infineon-technologies/IRF4905PBF/812139) | Q1 | 3.70 | 3.70 | search result, Dec 29, 2026 |
| 1 | P-channel transistor 60 V, 70 milliohm, TO-220: UMW or onsemi [FQP27P06](https://www.digikey.com/en/products/detail/umw/FQP27P06/24890186) | Q3 | 1.76 | 1.76 | search result, Dec 29, 2026 |
| 1 | Two timers that every pulse starts again, 16 legs: Texas Instruments [CD74HCT123E](https://www.digikey.com/en/products/detail/texas-instruments/CD74HCT123E/38252) | U2 | 0.88 | 0.88 | search result, Dec 29, 2026 |
| 1 | 5 V regulator 0.1 A, TO-92: Texas Instruments [LM78L05ACZ/NOPB](https://www.digikey.com/en/products/detail/texas-instruments/LM78L05ACZ-NOPB/6333). Or: any 78L05 in TO-92 | U3 | 0.61 | 0.61 | search result, Dec 29, 2026 |
| 1 | Small N-channel transistor, TO-92. Not a BS170: its legs are the other way round: onsemi [2N7000](https://www.onsemi.com/products/discrete-power-modules/mosfets/2n7000) | Q2 | *0.40* | *0.40* | *guess* |
| 1 | Small PNP transistor, TO-92: onsemi [2N3906](https://www.onsemi.com/products/discrete-power-modules/general-purpose-and-low-vcesat-transistors/2n3906) | Q4 | *0.35* | *0.35* | *guess* |
| 2 | MINI blade fuse 7.5 A, brown: Littelfuse [029707.5WXNV](https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/automotive-aftermarket-products-fuses/blade-fuses-shunts-automotive-aftermarket/mini). Or: any 7.5 A MINI fuse from a car parts shop |  + 1 spare | 0.40 | 0.80 | our list of Dec 29, 2026 |
| 1 | Holder for a MINI blade fuse: Keystone [3568](https://www.digikey.com/en/products/detail/keystone-electronics/3568/2137306) | F1 | 1.17 | 1.17 | search result, Dec 29, 2026 |
| 8 | Fast fuse 4 A with wire legs, 125 V: Littelfuse [0251004.MXL](https://www.littelfuse.com/products/fuses/axial-radial-thru-hole-fuses/pico-fuses/251.aspx). Or: 0251004.NRT1L or .MRT1L, the same fuse on tape | F3 F4 F5 F6 F7 + 3 spare | 0.96 | 7.68 | search result, Dec 29, 2026 |
| 1 | Fuse that resets itself: holds 0.1 A, opens at 0.2 A, 60 V: Bourns [MF-R010](https://www.bourns.com/products/circuit-protection/resettable-fuses-multifuse-pptc). Or: Littelfuse 60R010 | F8 | *0.40* | *0.40* | *guess* |
| 1 | Fuse that resets itself: holds 0.05 A, opens at 0.1 A, 60 V: Bourns [MF-R005-0](https://www.digikey.com/en/products/detail/bourns-inc/MF-R005-0/1232764) | F2 | 0.38 | 0.38 | search result, Dec 29, 2026 |
| 1 | Spike absorber, starts at 14.3 to 15.8 V, one way: Littelfuse [1.5KE15A](https://www.digikey.com/en/products/detail/littelfuse-inc/1-5KE15A/285854). Or: STMicroelectronics or Yageo 1.5KE15A | D1 | 0.70 | 0.70 | our list of Dec 29, 2026 |
| 1 | Schottky diode 40 V, 5 A: SMC or Vishay [SB540](https://www.vishay.com/en/product/88721/). Or: SB560, 1N5822 | D2 | 0.54 | 0.54 | search result, Dec 29, 2026 |
| 1 | Zener diode 13 V, 0.5 W: onsemi or Vishay [1N5243B](https://www.onsemi.com/products/discrete-power-modules/zener-diodes/1n5243b) | D3 | *0.20* | *0.20* | *guess* |
| 1 | Small diode: onsemi or Vishay [1N4148](https://www.vishay.com/en/product/81857/) | D5 | *0.10* | *0.10* | *guess* |
| 1 | Capacitor 330 uF 25 V, 8 x 11.5 mm: Panasonic [EEU-FR1E331](https://industrial.panasonic.com/ww/products/pt/aluminum-cap-lead/models/EEUFR1E331). Or: any 330 uF, 25 V, 8 mm wide and at most 12 tall, for switching supplies | C2 | *0.50* | *0.50* | *guess* |
| 1 | Capacitor 220 uF 25 V, 6.3 x 11.2 mm: Panasonic [EEU-FR1E221](https://industrial.panasonic.com/ww/products/pt/aluminum-cap-lead/models/EEUFR1E221). Or: any 220 uF, 25 V, 6.3 mm wide, for switching supplies | C1 | *0.40* | *0.40* | *guess* |
| 2 | Capacitor 47 uF 25 V, 5 x 11 mm: Panasonic [ECA-1EM470](https://industrial.panasonic.com/ww/products/pt/aluminum-cap-lead). Or: any 47 uF, 25 V or more, 5 mm wide and at most 11.5 tall | C9 C5 | *0.25* | *0.50* | *guess* |
| 1 | Ceramic capacitor 4.7 uF 25 V, legs 5 mm apart: TDK [FG28X5R1E475KRT06](https://product.tdk.com/en/search/capacitor/ceramic/lead-mlcc/list). Or: 4.7 uF film or ceramic, 25 V. No electrolytic: it would make the time vary | C8 | *0.45* | *0.45* | *guess* |
| 1 | Ceramic capacitor 1 uF 50 V, legs 5 mm apart: TDK [FG28X7R1H105KRT06](https://product.tdk.com/en/search/capacitor/ceramic/lead-mlcc/list). Or: any 1 uF 50 V X7R with legs | C4 | *0.35* | *0.35* | *guess* |
| 2 | Ceramic capacitor, legs 5 mm apart: 100 nF 50 V X7R | C6 C3 | *0.15* | *0.30* | *guess* |
| 1 | Ceramic capacitor, legs 5 mm apart: 47 pF 50 V C0G | C7 | *0.15* | *0.15* | *guess* |
| 1 | Light, 3 mm: 3 mm, green | D4 | *0.15* | *0.15* | *guess* |
| 5 | Small body, 6.3 mm long: 330 ohm 1/2 W metal film | R3 R4 R5 R6 R7 | *0.15* | *0.75* | *guess* |
| 1 | Resistor: 100 ohm 1/4 W 1 percent | R20 | *0.08* | *0.08* | *guess* |
| 2 | Resistor: 2.2 k 1/4 W 1 percent | R8 R21 | *0.08* | *0.16* | *guess* |
| 1 | Resistor: 3.3 k 1/4 W 1 percent | R9 | *0.08* | *0.08* | *guess* |
| 3 | Resistor: 4.7 k 1/4 W 1 percent | R19 R10 R16 | *0.08* | *0.24* | *guess* |
| 2 | Resistor: 10 k 1/4 W 1 percent | R18 R14 | *0.08* | *0.16* | *guess* |
| 2 | Resistor: 100 k 1/4 W 1 percent | R11 R13 | *0.08* | *0.16* | *guess* |
| 1 | Resistor: 220 k 1/4 W 1 percent | R12 | *0.08* | *0.08* | *guess* |
| 2 | Resistor: 1 M 1/4 W 1 percent | R17 R15 | *0.08* | *0.16* | *guess* |
| 5 | Servo socket, 3 pins 2.5 mm apart: Molex [22-03-5035](https://www.molex.com/en-us/products/part-detail/22035035) | J3 J4 J5 J6 J7 | 0.21 | 1.05 | search result, Dec 29, 2026 |
| 1 | Micro-Fit socket, 4 pins, lying down, locks: Molex [43045-0400](https://www.molex.com/en-us/products/part-detail/430450400) | J2 | 1.15 | 1.15 | our list of Dec 29, 2026 |
| 1 | Micro-Fit socket, 6 pins, lying down, locks: Molex [43045-0600](https://www.molex.com/en-us/products/part-detail/430450600) | J8 | 1.65 | 1.65 | our list of Dec 29, 2026 |
| 1 | Socket, 4 pins 2 mm apart: JST [B4B-PH-K-S(LF)(SN)](https://www.digikey.com/en/products/detail/jst-sales-america-inc/B4B-PH-K-S-LF-SN/926613) | J9 | 0.20 | 0.20 | search result, Dec 30, 2026 |
| 1 | Socket, 2 pins 2 mm apart: JST [B2B-PH-K-S(LF)(SN)](https://www.digikey.com/en/products/detail/jst-sales-america-inc/B2B-PH-K-S-LF-SN/926611) | J12 | 0.10 | 0.10 | search result, Dec 30, 2026 |
| 1 | Battery wires with the robot's half of the plug: made by you: XT30U-M on 120 mm of 18 AWG | J1 | 1.80 | 1.80 | our list of Dec 29, 2026 |
| 1 | Five bare boards with the slow shipping: JLCPCB [2 layers, 84 x 44 mm, 1.6 mm, 1 oz](https://jlcpcb.com/). Or: OSH Park: three boards for $28.64, shipping free, no duty |  | *12.00* | *12.00* | *guess* |
| 1 | Joins the computer's serial port to the servos' data wire: Waveshare [Bus Servo Adapter (A)](https://www.waveshare.com/bus-servo-adapter-a.htm) |  | 4.99 | 4.99 | maker's page, Dec 29, 2026 |
| 1 | Plug with four 200 mm wires for J9. Sold out there on that day, DigiKey has it too: Adafruit [3955](https://www.adafruit.com/product/3955) |  | 1.50 | 1.50 | maker's page, Dec 30, 2026 |
| 1 | Servo plug for that cable's other end: Molex [50-37-5033 with 3 contacts](https://www.digikey.com/en/products/detail/molex/0050375033/280419) |  | *0.30* | *0.30* | *guess* |
| 1 | Closes the adapter's second servo socket: Molex [50-37-5033, empty](https://www.digikey.com/en/products/detail/molex/0050375033/280419) |  | 0.13 | 0.13 | search result, Dec 29, 2026 |
| 1 | Plug with 100 mm of wire for J12: Adafruit [261](https://www.adafruit.com/product/261) |  | 0.75 | 0.75 | maker's page in a search result, Dec 30, 2026 |
| 1 | Lengthen it to the serial cable at the adapter: 2 thin silicone wires, 30 AWG, 200 mm |  | *0.30* | *0.30* | *guess* |
| 1 | Joins the 2815 to the board: pins, 2 x 6, and 100 mm of bare 1 mm copper wire |  | *0.60* | *0.60* | *guess* |
| 1 | Shipping the parts: DigiKey [UPS Ground](https://www.digikey.com/en/help/same-day-shipping) |  | 6.99 | 6.99 | shop's page, Dec 30, 2026 |
| 1 | Hold the battery wires and Q1: cable tie 2.5 mm, nylon screw M3 x 8 with nut |  | *0.50* | *0.50* | *guess* |
| | | **All** | | **$66.84** | |

Can be left out: the 3 spare fuses ($2.88), the light "SERVOS ON" with its resistor ($0.23). Tools aren't counted: a soldering iron with solder (about *$40*), a meter (about *$20*).

## Having it assembled

**Two boards by JLCPCB, the fewest they assemble: about $125 or about $260.** Their [price page](https://jlcpcb.com/help/article/pcb-assembly-price) (read December 30, 2026) doesn't say whether the fee for each kind of part also counts for parts with wire legs. One guide says no, a forum answer of theirs says yes. Their checkout shows it.

| Two boards | |
|---|---|
| Bare boards | *4* |
| Setup 8.18, stencil 1.53, labor for hand-soldering 3.58 | 13 |
| 2 x 137 solder joints at $0.0164 | 4 |
| Parts at US shop prices | *48* |
| Fee for 33 kinds of parts at $3.07 | 0 or 101 |
| Import duty, 35 percent | 24 or 60 |
| Courier | *30* |
| **In all** | **about 125 or 260** |

You'd still solder the 2815 (they don't stock it), the battery wires and the ground wire yourself, and buy those parts, the servo adapter and the spare fuses on top. The timer chip had no stock at their sister shop LCSC when we looked. We couldn't check their own list of parts.

A version with small surface parts from their free list would cost roughly *$130 to 160* for two. It needs a new layout, and a blown part is hard to change at home. Not worth it for one robot.
