"""What a rooftop system would actually save on this tariff.

The saving is not "kWh x rate". Dropping consumption can move the meter into a
cheaper segment, and that jump is often worth more than the units themselves.
So the saving is computed as bill(before) - bill(after), never as a rate.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .bill import Bill, bill
from .tariff import Category

DEFAULT_YIELD_KWH_PER_KWP_YEAR = 1750.0  # Egypt, conservative for a clean south-facing roof
DEFAULT_COST_PER_KWP_EGP = 20000.0


@dataclass
class SolarCase:
    kwp: float
    monthly_kwh: float
    monthly_generation_kwh: float
    self_consumption_pct: float
    offset_kwh: float
    bill_before: Bill
    bill_after: Bill
    monthly_saving_egp: float
    annual_saving_egp: float
    capex_egp: float
    payback_years: Optional[float]
    segment_before: str
    segment_after: str

    def as_dict(self) -> dict:
        return {
            "kwp": self.kwp,
            "monthly_kwh": self.monthly_kwh,
            "monthly_generation_kwh": round(self.monthly_generation_kwh, 1),
            "self_consumption_pct": self.self_consumption_pct,
            "offset_kwh": round(self.offset_kwh, 1),
            "bill_before_egp": round(self.bill_before.total_egp, 2),
            "bill_after_egp": round(self.bill_after.total_egp, 2),
            "monthly_saving_egp": round(self.monthly_saving_egp, 2),
            "annual_saving_egp": round(self.annual_saving_egp, 2),
            "capex_egp": round(self.capex_egp, 2),
            "payback_years": None if self.payback_years is None else round(self.payback_years, 1),
            "segment_before": self.segment_before,
            "segment_after": self.segment_after,
        }


def solar_case(
    category: Category,
    monthly_kwh: float,
    kwp: float,
    yield_kwh_per_kwp_year: float = DEFAULT_YIELD_KWH_PER_KWP_YEAR,
    self_consumption_pct: float = 85.0,
    cost_per_kwp_egp: float = DEFAULT_COST_PER_KWP_EGP,
    late_hours: bool = False,
    vat_pct: float = 0.0,
) -> SolarCase:
    if kwp <= 0:
        raise ValueError("system size must be positive")
    if not 0 < self_consumption_pct <= 100:
        raise ValueError("self_consumption_pct must be in (0, 100]")
    monthly_generation = kwp * yield_kwh_per_kwp_year / 12.0
    offset = min(monthly_kwh, monthly_generation * self_consumption_pct / 100.0)
    before = bill(category, monthly_kwh, late_hours=late_hours, vat_pct=vat_pct)
    after = bill(category, max(0.0, monthly_kwh - offset), late_hours=late_hours, vat_pct=vat_pct)
    monthly_saving = before.total_egp - after.total_egp
    annual = monthly_saving * 12.0
    capex = kwp * cost_per_kwp_egp
    payback = (capex / annual) if annual > 0 else None
    return SolarCase(
        kwp=kwp,
        monthly_kwh=monthly_kwh,
        monthly_generation_kwh=monthly_generation,
        self_consumption_pct=self_consumption_pct,
        offset_kwh=offset,
        bill_before=before,
        bill_after=after,
        monthly_saving_egp=monthly_saving,
        annual_saving_egp=annual,
        capex_egp=capex,
        payback_years=payback,
        segment_before=before.segment,
        segment_after=after.segment,
    )
