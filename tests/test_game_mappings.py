import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from src.core.config_manager import CATALOG_BACKUP_FILENAME, CATALOG_FILENAME, ConfigManager


class TestGameMappings(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.data_dir = Path(temp_dir.name) / "user"
        self.bundled_dir = Path(temp_dir.name) / "bundled"
        for directory in (self.data_dir, self.bundled_dir):
            directory.mkdir()
        for name, value in (("CONFIG_DIR", self.bundled_dir), ("USER_DATA_DIR", self.data_dir)):
            patcher = patch(f"src.core.config_manager.{name}", value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.catalog_path = self.bundled_dir / CATALOG_FILENAME
        self.write_json(self.catalog_path, {
            "Game": {"client_id": "base", "executable_path": "before.exe", "cmsId": "42"},
            "Other": {"steam_appid": None},
        })

    @staticmethod
    def write_json(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def new_manager(self):
        return ConfigManager(self.bundled_dir / "config_path.txt")

    def test_selected_game_survives_new_catalog_and_keeps_new_metadata(self):
        manager = self.new_manager()
        running_map = manager.get_game_mapping()
        self.assertTrue(manager.save_game_mapping("Game", {
            "name": "Correct Game", "client_id": "selected", "executable_path": None,
        }))
        self.assertEqual(running_map["Game"]["client_id"], "selected")
        self.assertEqual(json.loads(self.catalog_path.read_text())["Game"]["client_id"], "base")

        self.write_json(self.catalog_path, {
            "Game": {"client_id": "updated", "executable_path": "new.exe", "cmsId": "43"},
        })
        manager = self.new_manager()
        self.assertTrue(manager.verify_games_config())
        self.assertEqual(manager.get_game_mapping()["Game"], {
            "name": "Correct Game", "client_id": "selected", "executable_path": None, "cmsId": "43",
        })

    def test_migration_preserves_legacy_changes_before_install_replaces_catalog(self):
        old_dir = self.data_dir / "legacy_game_catalog"
        old_dir.mkdir()
        self.write_json(old_dir / CATALOG_BACKUP_FILENAME, {
            "Game": {"client_id": "old", "cmsId": "41"},
        })
        self.write_json(old_dir / CATALOG_FILENAME, {
            "Game": {"client_id": "user", "cmsId": "41"},
            "New Game": {"client_id": "new-game", "executable_path": "new.exe"},
        })

        for _ in range(2):
            manager = self.new_manager()
            self.assertEqual(manager.get_game_mapping()["Game"]["client_id"], "user")
            self.assertEqual(manager.get_game_mapping()["Game"]["cmsId"], "42")
            self.assertEqual(manager.get_game_mapping()["New Game"]["client_id"], "new-game")
        self.assertTrue(manager.game_mappings_path.is_file())

    def test_background_discovery_preserves_explicit_fields_and_other_updates(self):
        manager = self.new_manager()
        with ThreadPoolExecutor(max_workers=2) as executor:
            user = executor.submit(manager.save_game_mapping, "Game", {
                "client_id": "selected", "executable_path": None,
            })
            discovery = executor.submit(manager.update_game_catalog, {
                "Game": {"executable_path": "other.exe"},
                "Other": {"steam_appid": "123"},
            })
            self.assertTrue(user.result())
            self.assertEqual(discovery.result(), 1)

        saved = self.new_manager().get_game_mapping()
        self.assertIsNone(saved["Game"]["executable_path"])
        self.assertEqual(saved["Other"]["steam_appid"], "123")

    def test_failed_save_does_not_change_active_mapping(self):
        manager = self.new_manager()
        with patch("src.core.config_manager.save_json", return_value=False):
            self.assertFalse(manager.save_game_mapping("Game", {"client_id": "selected"}))
        self.assertEqual(manager.get_game_mapping()["Game"]["client_id"], "base")

    def test_integrity_recovery_keeps_live_user_mappings(self):
        manager = self.new_manager()
        running_map = manager.get_game_mapping()
        self.assertTrue(manager.save_game_mapping("Game", {"client_id": "selected"}))
        self.catalog_path.unlink()

        with patch("src.core.config_manager.download_from_github", return_value={
            "Game": {"client_id": "recovered", "cmsId": "43"},
        }):
            self.assertTrue(manager.verify_games_config())
        self.assertIs(manager.get_game_mapping(), running_map)
        self.assertEqual(running_map["Game"], {"client_id": "selected", "cmsId": "43"})


if __name__ == "__main__":
    unittest.main()
