"""powerbill - the Egyptian electricity bill, recomputed from the official tariff.

The regulator publishes the tariff as a table of segments: for a shop using 250
kWh a month every unit costs 216 piastres, and at 251 kWh every unit costs 264.
Crossing that line costs more than the extra unit. This package turns the
official table into a bill you can check, forecast and compare.
"""

from .tariff import TARIFF_2026_04, Category, Segment, Block, load_tariff
from .bill import Bill, bill, energy_charge, marginal_cost, cliff
from .solar import SolarCase, solar_case

__version__ = "0.1.0"

__all__ = [
    "TARIFF_2026_04",
    "Category",
    "Segment",
    "Block",
    "load_tariff",
    "Bill",
    "bill",
    "energy_charge",
    "marginal_cost",
    "cliff",
    "SolarCase",
    "solar_case",
    "__version__",
]
