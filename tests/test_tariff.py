import json
import os
import tempfile
import unittest

from powerbill.tariff import TARIFF_2026_04, TariffError, load_tariff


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
