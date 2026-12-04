import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from jas.config import default_database, setting


class ConfigurationTests(unittest.TestCase):
    def test_new_settings_take_precedence_over_legacy_settings(self):
        with patch.dict(os.environ, {"JASID_DB_PATH": "/old/custom.sqlite3"}, clear=True):
            self.assertEqual(default_database(), Path("/old/custom.sqlite3"))
            with patch.dict(os.environ, {"JAS_DB_PATH": "/new/custom.sqlite3"}):
                self.assertEqual(default_database(), Path("/new/custom.sqlite3"))
                self.assertEqual(setting("DB_PATH"), "/new/custom.sqlite3")

    def test_finds_legacy_database_until_it_is_moved(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            home = Path(directory)
            current = home / ".jas" / "applications.sqlite3"
            legacy = home / ".jasid" / current.name
            with patch("jas.config.Path.home", return_value=home):
                self.assertEqual(default_database(), current)
                legacy.parent.mkdir()
                legacy.touch()
                self.assertEqual(default_database(), legacy)
                legacy.parent.rename(current.parent)
                self.assertEqual(default_database(), current)
