import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QToolButton

from src.core import config_manager
from src.core.config_manager import ConfigManager
from src.core.presence_manager import PresenceManager
from src.core.utils import load_locale
from src.ui.tray_icon.dialogs.custom_presence_dialog import CustomPresenceDialog
from src.ui.tray_icon.mixins.presence_handler import PresenceHandlerMixin


class CustomPresenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bundled = directory / "bundled"
        bundled.mkdir()
        (bundled / "games_config_merged.json").write_text(
            json.dumps({"Demo de EXODUS": {
                "name": "EXODUS", "client_id": "game-id", "steam_appid": "3259420",
            }}),
            encoding="utf-8",
        )
        self.enterContext(patch.object(config_manager, "CONFIG_DIR", bundled))
        self.enterContext(patch.object(config_manager, "USER_DATA_DIR", directory / "user"))
        self.enterContext(patch.object(PresenceManager, "_connect_rpc"))
        self.enterContext(patch.object(PresenceManager, "cleanup_all_fake_processes"))
        self.enterContext(patch.object(PresenceManager, "close_fake_executable"))
        self.enterContext(patch.object(PresenceManager, "is_geforce_running", return_value=True))
        self.config_path = bundled / "config_path.txt"
        self.texts = load_locale("es")
        self.config = ConfigManager(self.config_path)
        self.manager = self.make_manager(self.config)

    def make_manager(self, config, steam_presence=(None, None)):
        manager = PresenceManager(
            "default-id", config.get_game_mapping(), SimpleNamespace(env_cookie=None), "", self.texts,
            config_manager=config,
        )
        manager.rpc = Mock()
        manager._connected_client_id = "game-id"
        manager._read_gfn_window_title = Mock(return_value=("Demo de EXODUS on GeForce NOW", True))
        manager.scraper.get_rich_presence = Mock(return_value=steam_presence)
        return manager

    def update(self, manager=None):
        manager = self.manager if manager is None else manager
        manager.update_presence(manager.find_active_game())
        return manager.rpc.update.call_args.kwargs

    def save_from_editor(self, edit, manager=None):
        tray = PresenceHandlerMixin()
        tray.pm = self.manager if manager is None else manager
        tray.texts = self.texts
        tray.showMessage = Mock()

        def exec_dialog(dialog):
            edit(dialog)
            dialog.save_btn.click()
            return dialog.result()

        with patch.object(CustomPresenceDialog, "exec_", exec_dialog):
            tray.open_custom_presence_dialog()

    @staticmethod
    def replace_text(editor, value):
        editor.selectAll()
        QTest.keyClick(editor, Qt.Key_Backspace)
        if value:
            QTest.keyClicks(editor, value)

    def test_no_default_text_when_steam_and_custom_details_are_empty(self):
        payload = self.update()
        self.assertNotIn("details", payload)
        self.assertNotIn("state", payload)
        self.assertEqual(payload["large_text"], "EXODUS")
        self.assertEqual(payload["start"], self.manager.current_game_start_time)

        def check_editor(dialog):
            self.assertEqual(dialog.details_edit.text(), "")
            self.assertEqual(dialog.state_edit.text(), "")

        self.save_from_editor(check_editor)
        self.manager.scraper.get_rich_presence.return_value = ("Explorando", None)
        self.assertEqual(self.update()["details"], "Explorando")

    def test_deleting_steam_details_preserves_game_and_stays_hidden_after_reload(self):
        self.manager.scraper.get_rich_presence.return_value = ("Steam: Explorando", None)
        self.assertEqual(self.update()["details"], "Steam: Explorando")
        started_at = self.manager.current_game_start_time

        def click_clear_button(dialog):
            dialog.show()
            self.app.processEvents()
            clear_button = next(
                (button for button in dialog.details_edit.findChildren(QToolButton) if button.isVisible()),
                None,
            )
            self.assertIsNotNone(clear_button)
            QTest.mouseClick(clear_button, Qt.LeftButton)

        self.save_from_editor(click_clear_button)

        payload = self.manager.rpc.update.call_args.kwargs
        self.assertNotIn("details", payload)
        self.assertNotIn("state", payload)
        self.assertEqual(payload["large_text"], "EXODUS")
        self.assertEqual(payload["start"], started_at)

        reloaded = self.make_manager(ConfigManager(self.config_path), ("Steam: Explorando", None))
        payload = self.update(reloaded)
        self.assertNotIn("details", payload)
        self.assertNotIn("state", payload)
        self.assertEqual(payload["large_text"], "EXODUS")
        self.save_from_editor(lambda dialog: self.assertEqual(dialog.details_edit.text(), ""), reloaded)

    def test_explicit_text_and_empty_state_take_precedence_over_steam(self):
        self.manager.scraper.get_rich_presence.return_value = ("Steam: Explorando", 1)
        initial = self.update()

        def edit(dialog):
            self.assertEqual(dialog.details_edit.text(), initial["details"])
            self.assertEqual(dialog.state_edit.text(), initial["state"])
            self.replace_text(dialog.details_edit, "Jugando la demo")
            self.replace_text(dialog.state_edit, "")

        self.save_from_editor(edit)
        reloaded = self.make_manager(ConfigManager(self.config_path), ("Steam: Otra partida", 2))
        payload = self.update(reloaded)
        self.assertEqual(payload["details"], "Jugando la demo")
        self.assertNotIn("state", payload)

    def test_old_empty_settings_still_allow_automatic_text(self):
        self.assertTrue(self.config.save_game_mapping("Demo de EXODUS", {
            "custom_details": "", "custom_state": "",
        }))
        payload = self.update()
        self.assertNotIn("details", payload)
        self.assertNotIn("state", payload)
        self.manager.scraper.get_rich_presence.return_value = ("Explorando", None)
        self.assertEqual(self.update()["details"], "Explorando")

    def test_open_editor_does_not_modify_the_next_game(self):
        self.assertTrue(self.config.save_game_mapping("Otro juego", {
            "name": "Otro juego", "client_id": "game-id", "steam_appid": "21",
        }))
        self.update()

        def switch_games_while_editing(dialog):
            self.replace_text(dialog.details_edit, "Editando EXODUS")
            self.manager._read_gfn_window_title.return_value = ("Otro juego on GeForce NOW", True)
            self.update()

        self.save_from_editor(switch_games_while_editing)
        games = ConfigManager(self.config_path).get_game_mapping()
        self.assertNotIn("custom_details", games["Demo de EXODUS"])
        self.assertNotIn("custom_details", games["Otro juego"])

    def test_forcing_a_new_game_does_not_show_the_previous_games_details(self):
        self.manager.scraper.get_rich_presence.return_value = ("Explorando EXODUS", None)
        self.update()
        self.manager.forced_game = {"name": "Forced Game", "client_id": "forced-id"}
        self.manager.last_game = dict(self.manager.forced_game)

        def check_editor(dialog):
            self.assertNotEqual(dialog.details_edit.text(), "Explorando EXODUS")

        self.save_from_editor(check_editor)


if __name__ == "__main__":
    unittest.main()
