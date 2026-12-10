"""Turning a monthly kWh reading into the bill the tariff says you owe."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .tariff import TARIFF_2026_04, Category, Tariff, TariffError

LATE_HOURS_PENALTY_PCT = 20.0


@dataclass
class BlockCharge:
    kwh: float
    rate_piastres: float
    egp: float

    def as_dict(self) -> dict:
        return {"kwh": self.kwh, "rate_piastres": self.rate_piastres, "egp": self.egp}


@dataclass
class Bill:
    category: str
    label_en: str
    label_ar: str
    kwh: float
    segment: str
    blocks: List[BlockCharge] = field(default_factory=list)
    energy_egp: float = 0.0
    late_penalty_egp: float = 0.0
    service_fee_egp: float = 0.0
    vat_pct: float = 0.0
    vat_egp: float = 0.0
    other_egp: float = 0.0
    total_egp: float = 0.0
    effective_piastres: float = 0.0

    def as_dict(self) -> dict:
        return {
            "category": self.category,
            "label_en": self.label_en,
            "label_ar": self.label_ar,
            "kwh": self.kwh,
            "segment": self.segment,
            "blocks": [b.as_dict() for b in self.blocks],
            "energy_egp": round(self.energy_egp, 2),
            "late_penalty_egp": round(self.late_penalty_egp, 2),
            "service_fee_egp": round(self.service_fee_egp, 2),
            "vat_pct": self.vat_pct,
            "vat_egp": round(self.vat_egp, 2),
            "other_egp": round(self.other_egp, 2),
            "total_egp": round(self.total_egp, 2),
            "effective_piastres": round(self.effective_piastres, 2),
        }


def energy_charge(category: Category, kwh: float) -> Tuple[str, List[BlockCharge], float]:
    """Energy charge in EGP, with the block split that produced it."""
    if kwh < 0:
        raise TariffError("consumption cannot be negative")
    if kwh == 0:
        return ("zero", [], 0.0)
    segment = category.segment_for(kwh)
    remaining = kwh
    previous = 0.0
    charges: List[BlockCharge] = []
    for block in segment.blocks:
        if remaining <= 0:
            break
        ceiling = block.upto_kwh if block.upto_kwh is not None else float("inf")
        width = ceiling - previous
        take = min(remaining, width) if width != float("inf") else remaining
        if take > 0:
            charges.append(BlockCharge(kwh=take, rate_piastres=block.rate_piastres,
                                       egp=take * block.rate_piastres / 100.0))
            remaining -= take
        previous = ceiling if ceiling != float("inf") else previous
    return (segment.name, charges, sum(c.egp for c in charges))


def bill(
    category: Category,
    kwh: float,
    late_hours: bool = False,
    vat_pct: float = 0.0,
    other_egp: float = 0.0,
) -> Bill:
    """The whole monthly bill: energy, late-hours penalty, service fee, VAT."""
    segment, blocks, energy = energy_charge(category, kwh)
    penalty = energy * LATE_HOURS_PENALTY_PCT / 100.0 if late_hours else 0.0
    fee = category.service_fee(kwh) if kwh > 0 else 0.0
    subtotal = energy + penalty + fee
    vat = subtotal * vat_pct / 100.0
    total = subtotal + vat + other_egp
    effective = (total / kwh * 100.0) if kwh > 0 else 0.0
    return Bill(
        category=category.key,
        label_en=category.label_en,
        label_ar=category.label_ar,
        kwh=kwh,
        segment=segment,
        blocks=blocks,
        energy_egp=energy,
        late_penalty_egp=penalty,
        service_fee_egp=fee,
        vat_pct=vat_pct,
        vat_egp=vat,
        other_egp=other_egp,
        total_egp=total,
        effective_piastres=effective,
    )


def marginal_cost(
    category: Category,
    kwh: float,
    step: float = 1.0,
    late_hours: bool = False,
    vat_pct: float = 0.0,
) -> float:
    """What the next `step` kWh cost, in EGP - cliffs included."""
    if step <= 0:
        raise ValueError("step must be positive")
    before = bill(category, kwh, late_hours=late_hours, vat_pct=vat_pct).total_egp
    after = bill(category, kwh + step, late_hours=late_hours, vat_pct=vat_pct).total_egp
    return after - before


def cliff(
    category: Category,
    kwh: float,
    late_hours: bool = False,
    vat_pct: float = 0.0,
) -> Optional[Dict[str, float]]:
    """The next segment boundary above `kwh`, and what crossing it costs.

    Returns None when the category has a single segment or there is no boundary
    left above this consumption.
    """
    boundaries = sorted(s.max_kwh for s in category.segments if s.max_kwh is not None)
    for boundary in boundaries:
        if boundary >= kwh:
            before = bill(category, boundary, late_hours=late_hours, vat_pct=vat_pct).total_egp
            after = bill(category, boundary + 0.01, late_hours=late_hours, vat_pct=vat_pct).total_egp
            jump = after - before
            if jump <= 0:
                return None
            return {
                "at_kwh": boundary,
                "jump_egp": jump,
                "before_egp": before,
                "after_egp": after,
                "kwh_to_boundary": boundary - kwh,
            }
    return None


@dataclass
class Audit:
    actual_total_egp: float
    computed_total_egp: float
    difference_egp: float
    difference_pct: float
    verdict: str

    def as_dict(self) -> dict:
        return {
            "actual_total_egp": round(self.actual_total_egp, 2),
            "computed_total_egp": round(self.computed_total_egp, 2),
            "difference_egp": round(self.difference_egp, 2),
            "difference_pct": round(self.difference_pct, 2),
            "verdict": self.verdict,
        }


def audit(computed: Bill, actual_total_egp: float, tolerance_pct: float = 2.0) -> Audit:
    """Compare the tariff calculation with the bill that actually arrived.

    The tariff page does not list every line on a real bill (stamp duty and
    other charges are set elsewhere), so a small positive gap is normal. A big
    gap, or a negative one, is worth a phone call.
    """
    difference = actual_total_egp - computed.total_egp
    pct = (difference / computed.total_egp * 100.0) if computed.total_egp else 0.0
    if abs(pct) <= tolerance_pct:
        verdict = "matches"
    elif difference > 0:
        verdict = "charged_more_than_tariff"
    else:
        verdict = "charged_less_than_tariff"
    return Audit(actual_total_egp=actual_total_egp, computed_total_egp=computed.total_egp,
                 difference_egp=difference, difference_pct=pct, verdict=verdict)
