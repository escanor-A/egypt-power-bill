# egypt-power-bill

Recompute an Egyptian electricity bill from the published tariff, and see where it jumps.

The regulator publishes the tariff as a table of segments, and a segment reprices the
whole month. A shop at 250 kWh pays 216 piastres for every unit; at 251 kWh it pays 264 for
every unit. One extra unit costs EGP 127.64. Most owners never see that line, because the
bill just shows a total.

This tool takes a monthly reading and tells you:

- the bill the tariff says you owe, block by block, plus the customer service fee;
- the effective price per kWh you are actually paying;
- the next cliff, how far away it is, and what crossing it costs;
- the bill at other consumption levels, so a saving can be checked before it is made;
- what a rooftop solar system would save, computed as the difference between two bills
  (dropping a segment is often worth more than the units themselves);
- the gap between the tariff calculation and the bill that actually arrived.

Python standard library only. No install, no account, no internet.

![sample report](docs/preview.jpg)

## Who it is for

A shop, cafe, workshop or small factory owner in Egypt checking a bill that went up; an
accountant pricing a client's electricity; a solar installer who needs the saving to be
right instead of "kWh times the rate".

## Quick start

```bash
python3 -m powerbill bill --category commercial --kwh 420
python3 -m powerbill bill --category commercial --kwh 420 --actual 1250     # compare with the real bill
python3 -m powerbill whatif --category commercial --kwh 420 --steps -30,-10,10,30
python3 -m powerbill solar --category industrial_mv --kwh 60000 --kwp 40
python3 -m powerbill demo --out out/demo            # two example reports
python3 -m powerbill demo --out out/demo --lang ar  # Arabic
```

A shop at 420 kWh:

```
Shops and commercial - 420 kWh - segment 251-1000
  block 1: 420 kWh x 264.0 piastres = 1,109 EGP
  energy charge             1,109 EGP
  customer service fee      20.00 EGP
  total                     1,129 EGP   (268.8 piastres/kWh)
  next kWh costs             2.64 EGP
  next cliff at 1,000 kWh: crossing it costs 125 EGP more (580 kWh away)
```

## The tariff, as published

Rates in piastres per kWh, from the Electricity Utility and Consumer Protection
Regulatory Agency (https://egyptera.org/ar/TarrifApril2026.aspx), with the
residential increase of 31 July 2026 applied.

| Category | Rate |
| --- | --- |
| Ultra high voltage (132-220 kV) | 189 |
| High voltage (33-66 kV) | 205 |
| Medium voltage (11-22 kV) | 255 (irrigation and water companies 255, distribution companies 250) |
| Low voltage (380 V) | 274 (irrigation 265, public lighting 274) |
| Code meters | 274 |

Residential segments, in force from the July 2026 consumption (the August 2026
invoice). Every tier except the first went up 12%; the first tier stayed at 68
piastres: 0-50 at 68; 51-100 at 87.36; 101-650 with blocks 0-200 at 106.4, 201-350
at 173.6, 351-650 at 218.4; 651-1000 at 235.2 for the whole month; above 1000 at
289.

Those residential numbers are the announced 12% applied to the April table,
because the regulator's page still shows April. They match the bill tables the
Egyptian papers published on 1 August 2026 line for line (300 kWh = EGP 406.40,
650 kWh = EGP 1,178.40, 1,001 kWh = EGP 2,992.89, fee included). The commercial,
industrial, code-meter and irrigation rates did not change.

Commercial segments: 0-100 at 162; 101-250 at 216; 251-1000 with 0-600 at 264 and 601-1000
at 274; above 1000 at 279.

Customer service fee (monthly, EGP): residential 3 / 6 / 12 / 20 / 50 / 60 / 100 by band
since the same August 2026 increase (it was 1 / 2 / 6 / 11 / 15 / 25 / 40 before);
commercial 5 / 15 / 20 / 25 / 40 by band; medium, high and ultra high voltage 35; other low
voltage uses 15; low voltage irrigation 4.

Two machine-readable copies ship with the tool: `tariffs/2026-08.json` (the
default, residential up 12%) and `tariffs/2026-04.json` (for bills before that).
Both carry their sources inside the file. For an older month, pass
`--tariff tariffs/2026-04.json`; nothing in the code assumes either table, so
when the regulator publishes the next one, add a JSON file and pass it the same
way.

## The cliff, in one example

A shop using 250 kWh: 250 x 216 = EGP 540, plus the EGP 15 service fee = EGP 555.
The same shop at 251 kWh: 251 x 264 = EGP 662.64, plus EGP 20 = EGP 682.64.

One extra unit, EGP 127.64 more. That is what the tool's `cliff` check is for: it tells you
the boundary above you and the price of crossing it, before you buy the extra freezer.

## What it does not include

- **VAT, stamp duty and other bill lines.** The tariff page does not publish them, so they
  are off by default. Pass `--vat 14` or `--other N` if you know your bill includes them, or
  pass `--actual` and read the gap - that gap is the part of the bill the tariff does not
  explain.
- **Demand charges and the power factor penalty.** The published prices assume a power
  factor of 0.92; industrial meters below that are penalised, and the penalty is not on the
  tariff page either.
- **Time-of-use tariffs, prepaid meter top-ups, and the 20% late-hours penalty's exact
  trigger.** The penalty is a cabinet decision (July 2026) aimed at shops, restaurants and
  cafes open past the official closing hours during daylight saving; the tool applies 20% to
  the energy charge when you pass `--late`, and does not try to decide for you whether it
  applies.

## Context

Electricity prices moved twice in 2026 and the pressure on small businesses is public: the
cabinet applied a 20% increase for commercial activities trading past the official closing
hours (July 2026), and MPs have been pressing to let small and medium businesses pay off
electricity debts in instalments (October 2026). A bill nobody can recompute is a bill
nobody can argue with.

## Tests

```bash
python3 -m unittest discover -s tests
```

36 tests: segment boundaries, block pricing for every category, service fee bands, the
late-hours penalty, VAT and extra charges, marginal cost at a cliff, cliff detection,
flat-rate categories, audit verdicts, solar saving as a bill difference, and a JSON
round-trip of the tariff.

## Roadmap

- Read the consumption straight from a bill PDF or a prepaid-meter export instead of typing it.
- A monthly history mode: show which month crossed which segment.
- Power factor and demand charges for industrial meters.
- A comparison between the published tariff and the tariff in force before it, so a
  increase can be checked line by line.

## Licence

MIT.
