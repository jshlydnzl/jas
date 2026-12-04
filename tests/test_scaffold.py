import importlib
import unittest


class ScaffoldTests(unittest.TestCase):
    def test_imports_modular_packages(self):
        for module in (
            "jasid.applications",
            "jasid.auth",
            "jasid.storage",
            "jasid.web",
            "jasid.integrations.gmail",
        ):
            with self.subTest(module=module):
                self.assertEqual(importlib.import_module(module).__name__, module)
