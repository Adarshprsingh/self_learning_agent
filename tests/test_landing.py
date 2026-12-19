"""Check the registered ThreeUI source and binary assets against the export."""

from hashlib import sha256
from pathlib import Path
from unittest import TestCase


class LandingSourceTest(TestCase):
    def test_registered_files(self):
        root = Path(__file__).resolve().parents[1] / "landing"
        records = (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(records), 20)
        for record in records:
            digest, name = record.split("  ", 1)
            with self.subTest(name=name):
                self.assertEqual(sha256((root / name).read_bytes()).hexdigest(), digest)
