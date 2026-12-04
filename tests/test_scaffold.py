import importlib
import unittest


class ScaffoldTests(unittest.TestCase):
    def test_imports_modular_packages(self):
        for module in (
            "jas.applications",
            "jas.auth",
            "jas.storage",
            "jas.web",
            "jas.integrations.gmail",
        ):
            with self.subTest(module=module):
                self.assertEqual(importlib.import_module(module).__name__, module)
