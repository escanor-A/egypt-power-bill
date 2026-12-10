import unittest

from powerbill.bill import audit, bill, cliff, energy_charge, marginal_cost
from powerbill.tariff import TARIFF_2026_04

COMMERCIAL = TARIFF_2026_04.category("commercial")
RESIDENTIAL = TARIFF_2026_04.category("residential")
FACTORY = TARIFF_2026_04.category("industrial_mv")


class EnergyChargeTests(unittest.TestCase):
    def test_commercial_single_block(self):
        segment, blocks, total = energy_charge(COMMERCIAL, 80)
        self.assertEqual(segment, "0-100")
        self.assertAlmostEqual(total, 80 * 1.62)

    def test_commercial_mid_segment(self):
        _, _, total = energy_charge(COMMERCIAL, 250)
        self.assertAlmostEqual(total, 250 * 2.16)

    def test_commercial_two_blocks(self):
        segment, blocks, total = energy_charge(COMMERCIAL, 700)
        self.assertEqual(segment, "251-1000")
        self.assertEqual(len(blocks), 2)
        self.assertAlmostEqual(total, 600 * 2.64 + 100 * 2.74)

    def test_residential_three_blocks(self):
        _, blocks, total = energy_charge(RESIDENTIAL, 300)
        self.assertEqual(len(blocks), 2)
        self.assertAlmostEqual(total, 200 * 0.95 + 100 * 1.55)

    def test_flat_rate(self):
        _, _, total = energy_charge(FACTORY, 1000)
        self.assertAlmostEqual(total, 1000 * 2.55)

    def test_zero(self):
        segment, blocks, total = energy_charge(COMMERCIAL, 0)
        self.assertEqual(segment, "zero")
        self.assertEqual(blocks, [])
        self.assertEqual(total, 0.0)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            energy_charge(COMMERCIAL, -5)


class BillTests(unittest.TestCase):
    def test_service_fee_added(self):
        b = bill(COMMERCIAL, 420)
        self.assertAlmostEqual(b.energy_egp, 420 * 2.64)
        self.assertAlmostEqual(b.service_fee_egp, 20.0)
        self.assertAlmostEqual(b.total_egp, 420 * 2.64 + 20.0)

    def test_late_hours_penalty_is_twenty_percent_of_energy(self):
        base = bill(COMMERCIAL, 420)
        late = bill(COMMERCIAL, 420, late_hours=True)
        self.assertAlmostEqual(late.late_penalty_egp, base.energy_egp * 0.20)
        self.assertAlmostEqual(late.total_egp, base.total_egp + base.energy_egp * 0.20)

    def test_vat_applies_to_subtotal(self):
        b = bill(COMMERCIAL, 420, vat_pct=14)
        self.assertAlmostEqual(b.vat_egp, (b.energy_egp + b.service_fee_egp) * 0.14)

    def test_other_charges_added(self):
        b = bill(COMMERCIAL, 420, other_egp=30)
        self.assertAlmostEqual(b.total_egp, b.energy_egp + b.service_fee_egp + 30)

    def test_effective_rate(self):
        b = bill(COMMERCIAL, 420)
        self.assertAlmostEqual(b.effective_piastres, b.total_egp / 420 * 100)

    def test_zero_consumption_has_no_fee(self):
        b = bill(COMMERCIAL, 0)
        self.assertEqual(b.total_egp, 0.0)


class MarginalTests(unittest.TestCase):
    def test_marginal_inside_segment(self):
        self.assertAlmostEqual(marginal_cost(COMMERCIAL, 420), 2.64)

    def test_marginal_at_the_cliff_includes_repricing(self):
        # 250 kWh costs 555 EGP; 251 kWh costs 682.64 EGP
        self.assertAlmostEqual(marginal_cost(COMMERCIAL, 250), 682.64 - 555.0)

    def test_marginal_at_fee_band(self):
        self.assertAlmostEqual(marginal_cost(COMMERCIAL, 100), 101 * 2.16 + 15.0 - (100 * 1.62 + 5.0))


class CliffTests(unittest.TestCase):
    def test_next_cliff_for_a_shop(self):
        c = cliff(COMMERCIAL, 420)
        self.assertEqual(c["at_kwh"], 1000)
        self.assertGreater(c["jump_egp"], 0)

    def test_cliff_at_250(self):
        c = cliff(COMMERCIAL, 200)
        self.assertEqual(c["at_kwh"], 250)
        self.assertAlmostEqual(c["jump_egp"], 250.01 * 2.64 + 20.0 - (250 * 2.16 + 15.0))

    def test_no_cliff_for_flat_tariff(self):
        self.assertIsNone(cliff(FACTORY, 5000))

    def test_no_cliff_past_last_boundary(self):
        self.assertIsNone(cliff(COMMERCIAL, 5000))


class AuditTests(unittest.TestCase):
    def test_match_within_tolerance(self):
        b = bill(COMMERCIAL, 420)
        a = audit(b, b.total_egp * 1.01)
        self.assertEqual(a.verdict, "matches")

    def test_charged_more(self):
        b = bill(COMMERCIAL, 420)
        a = audit(b, b.total_egp * 1.30)
        self.assertEqual(a.verdict, "charged_more_than_tariff")
        self.assertGreater(a.difference_egp, 0)

    def test_charged_less(self):
        b = bill(COMMERCIAL, 420)
        a = audit(b, b.total_egp * 0.80)
        self.assertEqual(a.verdict, "charged_less_than_tariff")


if __name__ == "__main__":
    unittest.main()
