import json
import os
import tempfile
import unittest

from powerbill.bill import bill
from powerbill.tariff import (DEFAULT_TARIFF, TARIFF_2026_04, TARIFF_2026_08, TariffError,
                              load_tariff)


class SegmentTests(unittest.TestCase):
    def test_commercial_segments(self):
        c = TARIFF_2026_04.category("commercial")
        self.assertEqual(c.segment_for(1).name, "0-100")
        self.assertEqual(c.segment_for(100).name, "0-100")
        self.assertEqual(c.segment_for(100.5).name, "101-250")
        self.assertEqual(c.segment_for(250).name, "101-250")
        self.assertEqual(c.segment_for(251).name, "251-1000")
        self.assertEqual(c.segment_for(1001).name, "over-1000")

    def test_residential_segments(self):
        c = TARIFF_2026_04.category("residential")
        self.assertEqual(c.segment_for(50).name, "0-50")
        self.assertEqual(c.segment_for(51).name, "51-100")
        self.assertEqual(c.segment_for(101).name, "101-650")
        self.assertEqual(c.segment_for(651).name, "651-1000")
        self.assertEqual(c.segment_for(1200).name, "over-1000")

    def test_unknown_category(self):
        with self.assertRaises(TariffError):
            TARIFF_2026_04.category("space_station")

    def test_service_fee_bands(self):
        c = TARIFF_2026_04.category("commercial")
        self.assertEqual(c.service_fee(40), 5.0)
        self.assertEqual(c.service_fee(100), 5.0)
        self.assertEqual(c.service_fee(101), 15.0)
        self.assertEqual(c.service_fee(250), 15.0)
        self.assertEqual(c.service_fee(251), 20.0)
        self.assertEqual(c.service_fee(1001), 40.0)

    def test_residential_fee_bands(self):
        c = TARIFF_2026_04.category("residential")
        self.assertEqual(c.service_fee(30), 1.0)
        self.assertEqual(c.service_fee(80), 2.0)
        self.assertEqual(c.service_fee(700), 25.0)
        self.assertEqual(c.service_fee(2000), 40.0)

    def test_flat_industrial_rate(self):
        c = TARIFF_2026_04.category("industrial_mv")
        self.assertEqual(c.flat_rate_piastres, 255.0)
        self.assertEqual(c.service_fee(99999), 35.0)


class LoadTests(unittest.TestCase):
    def test_roundtrip(self):
        payload = TARIFF_2026_04.as_dict()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tariff.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False)
            loaded = load_tariff(path)
        self.assertEqual(loaded.version, TARIFF_2026_04.version)
        self.assertEqual(loaded.category("commercial").segment_for(420).name, "251-1000")
        self.assertEqual(loaded.category("industrial_hv").flat_rate_piastres, 205.0)

    def test_source_is_recorded(self):
        self.assertIn("egyptera.org", TARIFF_2026_04.source)


if __name__ == "__main__":
    unittest.main()


class August2026Tests(unittest.TestCase):
    """The residential table in force from the August 2026 invoice."""

    def test_default_tariff_is_the_current_one(self):
        self.assertEqual(DEFAULT_TARIFF.version, "2026-08")
        self.assertIs(DEFAULT_TARIFF, TARIFF_2026_08)

    def test_first_tier_unchanged(self):
        residential = TARIFF_2026_08.category("residential")
        self.assertAlmostEqual(bill(residential, 50).energy_egp, 34.0)

    def test_published_bill_totals(self):
        # Totals published for the August 2026 tariff, energy plus the customer
        # service fee, checked against the bill tables printed on 1 August 2026.
        residential = TARIFF_2026_08.category("residential")
        published = {
            50: 37.00, 100: 83.68, 150: 171.60, 200: 224.80, 250: 319.60,
            300: 406.40, 350: 493.20, 450: 741.60, 650: 1178.40, 651: 1591.15,
            800: 1941.60, 1000: 2412.00, 1001: 2992.89, 1200: 3568.00,
        }
        for kwh, total in published.items():
            self.assertAlmostEqual(bill(residential, kwh).total_egp, total, places=2,
                                   msg="%s kWh" % kwh)

    def test_cliff_at_651_is_still_a_cliff(self):
        residential = TARIFF_2026_08.category("residential")
        self.assertGreater(bill(residential, 651).total_egp - bill(residential, 650).total_egp, 400)

    def test_other_categories_did_not_move(self):
        for key in ("commercial", "industrial_lv", "industrial_mv", "code_meter", "irrigation"):
            old = TARIFF_2026_04.category(key)
            new = TARIFF_2026_08.category(key)
            self.assertEqual([s.as_dict() for s in old.segments],
                             [s.as_dict() for s in new.segments], key)
            self.assertEqual([b.as_dict() if hasattr(b, "as_dict") else b
                              for b in old.service_fee_bands],
                             [b for b in new.service_fee_bands], key)

    def test_json_file_matches_the_code(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "tariffs", "2026-08.json")
        loaded = load_tariff(path)
        self.assertEqual(loaded.version, "2026-08")
        self.assertEqual(loaded.as_dict()["categories"]["residential"],
                         TARIFF_2026_08.as_dict()["categories"]["residential"])
