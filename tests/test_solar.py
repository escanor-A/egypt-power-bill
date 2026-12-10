import unittest

from powerbill.bill import bill
from powerbill.solar import solar_case
from powerbill.tariff import TARIFF_2026_04

COMMERCIAL = TARIFF_2026_04.category("commercial")
FACTORY = TARIFF_2026_04.category("industrial_mv")


class SolarTests(unittest.TestCase):
    def test_saving_is_the_difference_of_two_bills(self):
        case = solar_case(COMMERCIAL, 600, 5, yield_kwh_per_kwp_year=1750, self_consumption_pct=100,
                          cost_per_kwp_egp=20000)
        expected = case.bill_before.total_egp - case.bill_after.total_egp
        self.assertAlmostEqual(case.monthly_saving_egp, expected)

    def test_offset_cannot_exceed_consumption(self):
        case = solar_case(COMMERCIAL, 100, 50, yield_kwh_per_kwp_year=1750)
        self.assertAlmostEqual(case.offset_kwh, 100.0)
        self.assertAlmostEqual(case.bill_after.total_egp, 0.0)

    def test_dropping_a_segment_is_worth_more_than_the_units(self):
        # 300 kWh is in the 251-1000 segment; a small offset can drop it under 250
        case = solar_case(COMMERCIAL, 300, 2, yield_kwh_per_kwp_year=1750, self_consumption_pct=100)
        self.assertEqual(case.segment_before, "251-1000")
        self.assertEqual(case.segment_after, "0-100")
        flat_value = case.offset_kwh * 2.16
        self.assertGreater(case.monthly_saving_egp, flat_value)

    def test_payback(self):
        case = solar_case(FACTORY, 60000, 40, yield_kwh_per_kwp_year=1750, cost_per_kwp_egp=20000)
        self.assertAlmostEqual(case.capex_egp, 800000.0)
        self.assertAlmostEqual(case.payback_years, 800000.0 / (case.monthly_saving_egp * 12))

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            solar_case(COMMERCIAL, 100, 0)
        with self.assertRaises(ValueError):
            solar_case(COMMERCIAL, 100, 5, self_consumption_pct=0)


if __name__ == "__main__":
    unittest.main()
