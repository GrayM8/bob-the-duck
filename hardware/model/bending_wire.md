# Wire for the cables that bend at every step

What the shops had on 2026-12-30. Nothing is bought yet. Both wires are on the [build sheet's list](../build-page/parts.toml), the thin one without a price, because the shop doesn't show it to a program. Which cable is made of which wire is in [cables.md](cables.md): there it's called "22 AWG fine".

**Why other wire.** Copper breaks after many bends, and thin strands take more of them than thick ones. Ordinary 22 AWG silicone wire has 60 strands of 0.08 mm. All numbers here are calculated, by [`wire_life.py`](wire_life.py) and `uv run hip_cables.py --worst`. Nobody has tested any of it, and the shop doesn't say how thin the strands of its wire are. **So look at the hip and knee cables about every 20 hours of walking:** kinks, soft spots, worn covers.

Hours of walking until the first strand of a cable breaks, in the worst of nine cases: 3 mm too short, right, or 3 mm too long, and springy, half soft or fully soft.

| Cable | Loops until wiring v5, ordinary wire | Loops of wiring v6, ordinary wire (0.08 mm) | Loops of wiring v6, thin strands (0.05 mm) |
|---|---|---|---|
| To the hip side servo | about 16 | 240 | 2,058 |
| To the hip swing servo | about 2 | 184 | 1,777 |
| To the knee, its loop at the thigh | about 17 | 871 | 3,743 |
| To the knee, its loop at the hip | about 1 | 1,344 | 5,601 |

The last two columns are with walk v3.2, the first is one case with walk v2, not the worst of nine. The goal is 300 hours, better 1,000. These are the careful numbers: by a second, milder curve the cables last several times as long.

**In the tray that lets the head turn** they last this many looks to both sides, 60 degrees each, again by the careful curve. The goal is 100,000. Until wiring v5.4 the tray was 8 mm narrower on the left, and the first cable there lasted 27,000.

| Wire | Looks |
|---|---|
| Second ground wire | 119,000 |
| Regulator, plus | 120,000 |
| To the turn servo | 131,000 |
| Servo board to the computer, 3 thin wires | 139,000 |
| Regulator, minus | 150,000 |
| Motion sensor, 4 thin wires | 166,000 |

The seven thin wires are the 29 AWG wire below, with strands of 0.04 mm. All the others are the 22 AWG wire with strands of 0.05 mm. The wires in the tray stay round: we decided against a flat cable.

**Chosen:** Slot Car Corner SW-10300 for the thick wire. The cables take 10.3 m of it, so we buy four packs, 12.2 m. A pack is two pieces of 5 ft, and cut well, one whole piece is left over. That is enough to make any one cable again, except the longest, the one to the head's turn servo. For the seven thin wires up the neck McMaster 9564T2, about 5 m.

**The ankles' cables may stay the ready-made ones,** although they pass the knee and nobody says how thin their strands are. While he walks, the knee only turns about 9 degrees, and their loop bends a ninth as much as the knee cable's. Even strands of 0.127 mm take that.

How far to trust a number:
- **read:** it stood on the maker's or shop's own page or data sheet on that day.
- **search copy:** the shop didn't let our program in, so the number is from a search engine's copy of its page. Nobody knows how old that copy is. Look at the shop's page before you order.

Not one maker of single wire says how many bends at what radius its wire takes. 0.05 mm is 44 AWG, and 0.04 mm is 46 AWG.

## Thick, 22 AWG

| Wire | Strands | Cover, outside | Price and smallest amount | From |
|---|---|---|---|---|
| **[Slot Car Corner SW-10300](https://slotcarcorner.com/products/sw-10300-slot-car-corner)** | 168, bare copper. The shop doesn't say how thick: 0.05 mm is what 22 AWG in 168 strands comes to | Silicone, 1.4 mm | $7.99 for 10 ft, 5 ft black and 5 ft yellow, in stock. Four packs are 12.2 m for $31.96, shipping not included | **All search copy, and there is no data sheet.** [Another seller](https://gtslotcars.com/sw-10300-slot-car-corner-super-flexible-silicone-motor-lead-wire-1-32-slot-car-part/) says tinned and 1.25 mm |
| [Daburn 2619/22](https://www.daburn.com/2619-Ultra-Flexible-High-Strand-Silicone-Rubber-Wire-300V-150-C.aspx) | 168 x 0.05 mm, tinned | Silicone, 150 °C, 1.575 mm | No price. 1,000 ft at least on the page. The data sheet has rolls of 100 ft: call them | Read, with [data sheet](http://www.daburn.com/specs/2619_Spec_Sheet_12-15-2015.pdf): "designed for continuous flexing applications" |
| [Cooner AS999-22](https://www.coonerwire.com/silicone-hookup-wire/) | 168 x 0.05 mm in the catalog, 150 on the web page. Bare copper; AS155-22 is the same with silver on it | Silicone, 150 °C (AS155: 200 °C), 1.30 mm | Only on request, and no smallest amount named | Read, with [catalog](https://www.coonerwire.com/wp-content/uploads/2024/04/cooner_catalog_rev9-8.pdf) |
| [Daburn 2671/22](https://www.daburn.com/2671UltraFlexibleSub-MiniatureWire-U/LSTYLE15681692.aspx) | 168 x 0.05 mm, bare copper | **PVC,** 105 °C, 1.35 mm. Not for the 12 V cables: they need silicone, which takes the heat of a short | [DigiKey](https://www.digikey.com/en/products/filter/single-conductor-cables-hook-up-wire/daburn-electronics/474?s=N4IgjCBcoLQdIDGUBmBDANgZwKYBoQA3AOygBcAnAV3xAHsoBtEAFgE4QBdAgBzKhABlSgEtiAcxABfGUA) cuts it: $2.56 a foot, so 33 ft for $84.48 | Wire: read. Price: search copy |

If it has to be 20 AWG: [Slot Car Corner](https://slotcarcorner.com/products/scc-20-awg-ultra-flexible-silicone-motor-lead-wire-10-feet) has one with 270 strands, silicone, 1.8 mm, $7.99 for 10 ft (all search copy). The servo plugs' contacts only take up to 22 AWG.

All the 22 AWG wires above fit those contacts (Molex 08-70-1040) by their outside: [Molex](https://www.molex.com/en-us/products/part-detail/08701040) says at most 1.90 mm (search copy).

## Thin, for signals

| Wire | Strands | Cover, outside | Price and smallest amount | From |
|---|---|---|---|---|
| **[McMaster 9564T2](https://www.mcmaster.com/product/9564T2/)**, 29 AWG | 51 x 0.04 mm | Silicone, 204 °C, 0.76 mm. Up to 0.5 A | 10, 25 or 50 ft, in black, green, red or white. **Price not known yet:** the page doesn't show it to a program | Read |
| [McMaster 9564T3](https://www.mcmaster.com/product/9564T3/), 26 AWG | 66 x 0.05 mm | Silicone, 204 °C, 1.0 mm. Up to 1 A | The same | Read |
| [Daburn 2671/28](https://www.daburn.com/2671UltraFlexibleSub-MiniatureWire-U/LSTYLE15681692.aspx), 28 AWG | 42 x 0.05 mm | PVC, 105 °C, 0.89 mm | [DigiKey](https://www.digikey.com/en/products/detail/daburn-electronics/2671-28BK-1000/322167) cuts it: $1.57 a foot, so 17 ft for $26.69 | Wire: read. Price: search copy |
| [Cooner AS999-28 and AS999-30](https://www.coonerwire.com/silicone-hookup-wire/) | 65 and 41 x 0.04 mm | Silicone, 150 °C, 0.89 and 0.81 mm | Only on request | Read |

## Flat cables

We don't use one: the wires up the neck stay round. This is what we found, in case that changes.

- **[Molex Premo-Flex 15167](https://cdn.hackaday.io/files/1956458370475680/Data%20Sheet%20-%20987650-6631.pdf)** (read): 1.0 mm from conductor to conductor, 0.12 mm thick, up to 1.2 A each and 105 °C, standard lengths up to 305 mm. Enough for signals, not for the servos' power. How many bends it takes isn't clear: that sheet says 2.5 million in its table and 900,000 in its text, and another guide of Molex says 5 million (search copy). We found no bend radius with any of these.
- **Its sockets are the gap.** We found none that a beginner can solder and that is surely in stock. Molex 52806-0610, with legs through the board, is [marked as discontinued](https://www.onlinecomponents.com/en/molex-waldom/528060610-11872594.html) at one seller. [Adafruit's adapter board](https://www.adafruit.com/product/1436), $4.95, was out of stock (both read).
- **[Cicoil 969M101-22-3](https://www.cicoil.com/flat-cable/unshielded-cables/hi-flex-unshielded-cable),** flat silicone with three 22 AWG wires: 6.35 x 2.79 mm, thicker than our servo cable with 4.6 x 1.5 mm. Cicoil allows 10 times the height as a radius when it bends all the time, so about 28 mm here. It says 10 million bends about the shielded kind (all search copy).

## Looked at, and out

- igus chainflex CF98, three wires of 0.25 mm²: round and 5 mm thick.
- Stäubli, 256 x 0.05 mm: 2.7 mm thick, and found only in Germany.
- Cal Test (0.07 mm), E-Z-Hook 9504 and McMaster 9620T15 (0.08 mm): strands too thick.
- RS PRO, 128 x 0.05 mm: no longer sold.
- Mueller WI-M-22: no data sheet found.
- Cicoil's single wires: 5.8 mm thick.

## If it isn't what we think

If the strands are thicker than 0.05 mm, the cables tire sooner: with ordinary 0.08 mm the first strand breaks after 125 hours by the careful numbers above. A break takes the force out of a leg, so he falls. When a cable at a hip or knee feels soft or kinked, make it again.
