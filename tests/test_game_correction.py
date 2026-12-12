import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QDialog

from src.core import config_manager, presence_manager
from src.core.config_manager import ConfigManager
from src.core.presence_manager import PresenceManager
from src.ui.tray_icon.mixins.presence_handler import PresenceHandlerMixin


class GameCorrectionTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bundled = directory / "bundled"
        bundled.mkdir()
        (bundled / "games_config_merged.json").write_text(
            json.dumps({"Detected Game": {
                "client_id": "wrong-id", "executable_path": "wrong.exe", "steam_appid": "123"
            }}),
            encoding="utf-8",
        )
        self.enterContext(patch.object(config_manager, "CONFIG_DIR", bundled))
        self.enterContext(patch.object(config_manager, "USER_DATA_DIR", directory / "user"))
        self.config_path = bundled / "config_path.txt"
        self.config = ConfigManager(self.config_path)
        self.enterContext(patch.object(PresenceManager, "cleanup_all_fake_processes"))
        self.connect_rpc = self.enterContext(patch.object(PresenceManager, "_connect_rpc"))
        self.manager = PresenceManager(
            "default-id", self.config.get_game_mapping(), SimpleNamespace(env_cookie=None), "", {},
            config_manager=self.config,
        )

    def test_correction_replaces_existing_match_for_detected_title(self):
        manager = self.manager
        manager._read_gfn_window_title = Mock(return_value=("detected game on GeForce NOW", True))
        manager.last_game = manager.find_active_game()
        manager.current_game_start_time = 123
        manager.close_fake_executable = Mock()
        manager.launch_fake_executable = Mock()

        self.assertEqual(manager.correctable_game_key, "Detected Game")
        self.assertTrue(manager.is_active_game("Detected Game"))
        self.assertTrue(manager.on_match_selected("Detected Game", {
            "name": "Correct Game", "id": "right-id", "exe": "right.exe",
        }))
        manager.close_fake_executable.assert_called_once_with()
        manager.launch_fake_executable.assert_called_once_with("right.exe", "Correct Game")
        self.connect_rpc.assert_called_with("right-id")
        self.assertEqual(manager.current_game_start_time, 123)

        reloaded = ConfigManager(self.config_path).get_game_mapping()
        self.assertEqual(reloaded["Detected Game"]["name"], "Correct Game")
        self.assertEqual(reloaded["Detected Game"]["client_id"], "right-id")
        self.assertEqual(reloaded["Detected Game"]["executable_path"], "right.exe")
        self.assertIsNone(reloaded["Detected Game"]["steam_appid"])
        self.assertEqual(manager.find_active_game()["name"], "Correct Game")

    def test_same_game_selection_keeps_steam_metadata_and_clears_old_executable(self):
        self.assertTrue(self.manager.on_match_selected("Detected Game", {
            "name": "Detected Game", "id": "right-id", "exe": None,
        }))
        game = self.config.get_game_mapping()["Detected Game"]
        self.assertEqual(game["steam_appid"], "123")
        self.assertIsNone(game["executable_path"])

    def test_case_variant_in_updated_catalog_does_not_shadow_saved_mapping(self):
        self.config.save_game_mapping("Detected Game", {"client_id": "chosen-id"})
        bundled = self.config.games_config_path
        catalog = json.loads(bundled.read_text(encoding="utf-8"))
        catalog["detected game"] = {"client_id": "bundled-id"}
        bundled.write_text(json.dumps(catalog), encoding="utf-8")
        self.assertTrue(self.config.verify_games_config())

        self.manager._read_gfn_window_title = Mock(return_value=("detected game on GeForce NOW", True))
        game = self.manager.find_active_game()
        self.assertEqual(game["client_id"], "chosen-id")
        self.assertEqual(self.manager.correctable_game_key, "Detected Game")

    def test_local_steam_candidate_uses_metadata_from_its_catalog_key(self):
        self.config.save_game_mapping("Steam Catalog Key", {
            "name": "Steam Display Name", "steam_appid": "456", "image": "steam-art",
        })
        self.manager._find_discord_matches = Mock(return_value=[])
        candidates = self.manager.search_game_corrections("steam display")
        self.assertEqual(len(candidates), 1)

        self.assertTrue(self.manager.on_match_selected("Detected Game", candidates[0]))
        game = self.config.get_game_mapping()["Detected Game"]
        self.assertEqual(game["name"], "Steam Display Name")
        self.assertEqual(game["steam_appid"], "456")
        self.assertEqual(game["image"], "steam-art")
        self.assertIsNone(game["client_id"])

    def test_lobby_and_log_history_do_not_make_game_correctable(self):
        manager = self.manager
        manager._read_gfn_window_title = Mock(side_effect=[
            ("Detected Game on GeForce NOW", False),
            ("GeForce NOW", True),
        ])
        self.assertEqual(manager.find_active_game()["name"], "Detected Game")
        self.assertIsNone(manager.correctable_game_key)
        self.assertIsNone(manager.find_active_game())
        self.assertIsNone(manager.correctable_game_key)

    def test_macos_prefers_the_streaming_window_to_the_launcher(self):
        with (
            patch.object(presence_manager, "IS_WINDOWS", False),
            patch.object(presence_manager, "IS_MACOS", True),
            patch.object(presence_manager.subprocess, "run", return_value=SimpleNamespace(
                returncode=0,
                stdout="GeForce NOW\nDetected Game on GeForce NOW\n",
            )) as run,
        ):
            self.assertEqual(self.manager.find_active_game()["name"], "Detected Game")
        self.assertEqual(self.manager.correctable_game_key, "Detected Game")
        self.assertIn("unix id is not", run.call_args.args[0][2])

    def test_no_repeat_steam_lookup_until_next_session(self):
        self.manager._read_gfn_window_title = Mock(side_effect=[
            ("Unlisted Game on GeForce NOW", True),
            ("Unlisted Game on GeForce NOW", True),
            ("GeForce NOW", True),
            ("Unlisted Game on GeForce NOW", True),
        ])
        with patch.object(presence_manager, "find_steam_appid_by_name", return_value=None) as search_steam:
            self.assertEqual(self.manager.find_active_game()["name"], "Unlisted Game")
            self.assertEqual(self.manager.find_active_game()["name"], "Unlisted Game")
            search_steam.assert_called_once_with("Unlisted Game")
            self.assertIsNone(self.manager.find_active_game())
            self.manager.find_active_game()
            self.assertEqual(search_steam.call_count, 2)

    def test_selection_is_discarded_if_game_changes_while_dialog_is_open(self):
        tray = PresenceHandlerMixin()
        tray.pm = Mock()
        tray.pm.correctable_game_key = "Detected Game"
        tray.pm.is_active_game.side_effect = [True, False]
        tray.showMessage = Mock()
        tray.texts = {}
        with patch(
            "src.ui.tray_icon.mixins.presence_handler.GameCorrectionDialog",
            return_value=Mock(exec_=Mock(return_value=QDialog.Accepted), selected_match={"name": "Correct Game"}),
        ):
            tray.open_game_correction()
        tray.pm.on_match_selected.assert_not_called()
        tray.showMessage.assert_called_once()
