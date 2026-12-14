"""The tariff table, as published, with nothing rounded away.

Rates are in piastres per kWh exactly as the regulator prints them (274.0 means
EGP 2.74).

Two tables ship here. TARIFF_2026_04 is the full April 2026 table from the
regulator: https://egyptera.org/ar/TarrifApril2026.aspx

TARIFF_2026_08 is the current one. The Ministry of Electricity raised every
residential tier by 12% from the July 2026 consumption (the August 2026
invoice), leaving the first tier at 68 piastres; the commercial, industrial,
code-meter and irrigation rates did not change. The regulator's page still
shows the April table, so the residential numbers here are the announced 12%
applied to it, checked against the bill tables the newspapers published on
1 August 2026.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional


class TariffError(ValueError):
    """Raised when a tariff table or a category lookup is wrong."""


@dataclass(frozen=True)
class Block:
    """A slice of consumption priced at one rate (piastres/kWh)."""

    upto_kwh: Optional[float]  # None means "and above"
    rate_piastres: float

    def as_dict(self) -> dict:
        return {"upto_kwh": self.upto_kwh, "rate_piastres": self.rate_piastres}


@dataclass(frozen=True)
class Segment:
    """The segment a monthly consumption falls into.

    In the Egyptian table a segment carries its own block structure, and the
    whole month is repriced when the segment changes. That is why the boundary
    matters more than the rate.
    """

    name: str
    min_kwh: float
    max_kwh: Optional[float]
    blocks: List[Block]

    def contains(self, kwh: float) -> bool:
        if kwh < self.min_kwh:
            return False
        return self.max_kwh is None or kwh <= self.max_kwh

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "min_kwh": self.min_kwh,
            "max_kwh": self.max_kwh,
            "blocks": [b.as_dict() for b in self.blocks],
        }


@dataclass(frozen=True)
class ServiceFeeBand:
    upto_kwh: Optional[float]
    fee_egp: float


@dataclass(frozen=True)
class Category:
    key: str
    label_en: str
    label_ar: str
    segments: List[Segment] = field(default_factory=list)
    service_fee_bands: List[ServiceFeeBand] = field(default_factory=list)
    flat_rate_piastres: Optional[float] = None
    notes: str = ""

    def segment_for(self, kwh: float) -> Segment:
        for segment in self.segments:
            if segment.contains(kwh):
                return segment
        raise TariffError(
            "no %s segment covers %.1f kWh (segments: %s)"
            % (self.key, kwh, ", ".join("%s..%s" % (s.min_kwh, s.max_kwh) for s in self.segments))
        )

    def service_fee(self, kwh: float) -> float:
        if not self.service_fee_bands:
            return 0.0
        for band in self.service_fee_bands:
            if band.upto_kwh is None or kwh <= band.upto_kwh:
                return band.fee_egp
        return self.service_fee_bands[-1].fee_egp

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label_en": self.label_en,
            "label_ar": self.label_ar,
            "flat_rate_piastres": self.flat_rate_piastres,
            "segments": [s.as_dict() for s in self.segments],
            "service_fee_bands": [
                {"upto_kwh": b.upto_kwh, "fee_egp": b.fee_egp} for b in self.service_fee_bands
            ],
            "notes": self.notes,
        }


@dataclass(frozen=True)
class Tariff:
    version: str
    source: str
    categories: Dict[str, Category]

    def category(self, key: str) -> Category:
        try:
            return self.categories[key]
        except KeyError:
            raise TariffError(
                "unknown category %r (have: %s)" % (key, ", ".join(sorted(self.categories)))
            ) from None

    def as_dict(self) -> dict:
        return {
            "version": self.version,
            "source": self.source,
            "unit": "piastre_per_kwh",
            "categories": {k: c.as_dict() for k, c in self.categories.items()},
        }


def _fee_bands(pairs) -> List[ServiceFeeBand]:
    return [ServiceFeeBand(upto_kwh=u, fee_egp=f) for u, f in pairs]


# Customer service fee (مقابل خدمة العملاء), EGP per subscriber per month.
_RES_FEE = _fee_bands([(50, 1.0), (100, 2.0), (200, 6.0), (350, 11.0), (650, 15.0), (1000, 25.0), (None, 40.0)])
# The August 2026 residential tariff raised the customer service fee bands too.
_RES_FEE_2026_08 = _fee_bands([(50, 3.0), (100, 6.0), (200, 12.0), (350, 20.0), (650, 50.0), (1000, 60.0), (None, 100.0)])
_COM_FEE = _fee_bands([(100, 5.0), (250, 15.0), (600, 20.0), (1000, 25.0), (None, 40.0)])
_HV_FEE = _fee_bands([(None, 35.0)])
_LV_FEE = _fee_bands([(None, 15.0)])
_IRRIGATION_FEE = _fee_bands([(None, 4.0)])

TARIFF_2026_04 = Tariff(
    version="2026-04",
    source="https://egyptera.org/ar/TarrifApril2026.aspx",
    categories={
        "residential": Category(
            key="residential",
            label_en="Residential",
            label_ar="منزلي",
            service_fee_bands=_RES_FEE,
            notes="Segments reprice the whole month when the consumption crosses into the next one.",
            segments=[
                Segment("0-50", 0, 50, [Block(50, 68.0)]),
                Segment("51-100", 50.0001, 100, [Block(50, 68.0), Block(100, 78.0)]),
                Segment("101-650", 100.0001, 650, [Block(200, 95.0), Block(350, 155.0), Block(650, 195.0)]),
                Segment("651-1000", 650.0001, 1000, [Block(1000, 210.0)]),
                Segment("over-1000", 1000.0001, None, [Block(None, 258.0)]),
            ],
        ),
        "commercial": Category(
            key="commercial",
            label_en="Shops and commercial",
            label_ar="محلات وتجاري",
            service_fee_bands=_COM_FEE,
            notes="A shop that stays open past the official closing hours during daylight saving is billed 20% higher on the energy charge (cabinet decision, July 2026).",
            segments=[
                Segment("0-100", 0, 100, [Block(100, 162.0)]),
                Segment("101-250", 100.0001, 250, [Block(250, 216.0)]),
                Segment("251-1000", 250.0001, 1000, [Block(600, 264.0), Block(1000, 274.0)]),
                Segment("over-1000", 1000.0001, None, [Block(None, 279.0)]),
            ],
        ),
        "code_meter": Category(
            key="code_meter",
            label_en="Code meters (unregistered)",
            label_ar="عدادات كودية",
            flat_rate_piastres=274.0,
            service_fee_bands=_COM_FEE,
            segments=[Segment("all", 0, None, [Block(None, 274.0)])],
        ),
        "industrial_lv": Category(
            key="industrial_lv",
            label_en="Industrial, low voltage (380 V)",
            label_ar="صناعي جهد منخفض",
            flat_rate_piastres=274.0,
            service_fee_bands=_LV_FEE,
            segments=[Segment("all", 0, None, [Block(None, 274.0)])],
        ),
        "industrial_mv": Category(
            key="industrial_mv",
            label_en="Industrial, medium voltage (11-22 kV)",
            label_ar="صناعي جهد متوسط",
            flat_rate_piastres=255.0,
            service_fee_bands=_HV_FEE,
            segments=[Segment("all", 0, None, [Block(None, 255.0)])],
        ),
        "industrial_hv": Category(
            key="industrial_hv",
            label_en="Industrial, high voltage (33-66 kV)",
            label_ar="صناعي جهد عالي",
            flat_rate_piastres=205.0,
            service_fee_bands=_HV_FEE,
            segments=[Segment("all", 0, None, [Block(None, 205.0)])],
        ),
        "industrial_uhv": Category(
            key="industrial_uhv",
            label_en="Industrial, ultra high voltage (132-220 kV)",
            label_ar="صناعي جهد فائق",
            flat_rate_piastres=189.0,
            service_fee_bands=_HV_FEE,
            segments=[Segment("all", 0, None, [Block(None, 189.0)])],
        ),
        "irrigation": Category(
            key="irrigation",
            label_en="Irrigation, low voltage",
            label_ar="ري جهد منخفض",
            flat_rate_piastres=265.0,
            service_fee_bands=_IRRIGATION_FEE,
            segments=[Segment("all", 0, None, [Block(None, 265.0)])],
        ),
    },
)


# Residential rates up 12% from the July 2026 consumption, first tier unchanged.
# Commercial, industrial, code meters and irrigation are unchanged from April.
TARIFF_2026_08 = Tariff(
    version="2026-08",
    source="https://egyptera.org/ar/TarrifApril2026.aspx + Ministry of Electricity statement, 31 July 2026",
    categories=dict(
        TARIFF_2026_04.categories,
        residential=Category(
            key="residential",
            label_en="Residential",
            label_ar="منزلي",
            service_fee_bands=_RES_FEE_2026_08,
            notes="Residential rates rose 12% from the July 2026 consumption (August 2026 invoice); "
                  "the first tier is unchanged. Segments reprice the whole month when the "
                  "consumption crosses into the next one.",
            segments=[
                Segment("0-50", 0, 50, [Block(50, 68.0)]),
                Segment("51-100", 50.0001, 100, [Block(50, 68.0), Block(100, 87.36)]),
                Segment("101-650", 100.0001, 650, [Block(200, 106.4), Block(350, 173.6), Block(650, 218.4)]),
                Segment("651-1000", 650.0001, 1000, [Block(1000, 235.2)]),
                Segment("over-1000", 1000.0001, None, [Block(None, 289.0)]),
            ],
        ),
    ),
)

# The table the command line uses when --tariff is not given.
DEFAULT_TARIFF = TARIFF_2026_08


def load_tariff(path: str) -> Tariff:
    """Read a tariff table from JSON (same shape as Tariff.as_dict())."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    categories: Dict[str, Category] = {}
    for key, cfg in raw["categories"].items():
        segments = [
            Segment(
                name=s.get("name", key),
                min_kwh=float(s["min_kwh"]),
                max_kwh=None if s.get("max_kwh") is None else float(s["max_kwh"]),
                blocks=[
                    Block(
                        upto_kwh=None if b.get("upto_kwh") is None else float(b["upto_kwh"]),
                        rate_piastres=float(b["rate_piastres"]),
                    )
                    for b in s["blocks"]
                ],
            )
            for s in cfg.get("segments", [])
        ]
        categories[key] = Category(
            key=key,
            label_en=cfg.get("label_en", key),
            label_ar=cfg.get("label_ar", key),
            segments=segments,
            service_fee_bands=[
                ServiceFeeBand(
                    upto_kwh=None if b.get("upto_kwh") is None else float(b["upto_kwh"]),
                    fee_egp=float(b["fee_egp"]),
                )
                for b in cfg.get("service_fee_bands", [])
            ],
            flat_rate_piastres=None if cfg.get("flat_rate_piastres") is None else float(cfg["flat_rate_piastres"]),
            notes=cfg.get("notes", ""),
        )
    return Tariff(version=raw.get("version", "unknown"), source=raw.get("source", ""), categories=categories)
