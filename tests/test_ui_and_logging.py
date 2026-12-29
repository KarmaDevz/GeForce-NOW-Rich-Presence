import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication, QDialog

from src.core.presence_manager import PresenceManager
from src.core.utils import load_locale
from src.ui import dialogs
from src.ui.dialogs import GamingLogViewerDialog, SteamCookieDialog, SteamCookieGuideDialog
from src.ui.tray_icon.mixins import cookie_handler
from src.ui.tray_icon.mixins.cookie_handler import CookieHandlerMixin


class UIAndLoggingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication([])

    def test_rpc_debug_log_not_repeated_when_payload_unchanged(self):
        with (
            patch.object(PresenceManager, "_connect_rpc"),
            patch.object(PresenceManager, "cleanup_all_fake_processes"),
            patch.object(PresenceManager, "close_fake_executable"),
            patch.object(PresenceManager, "launch_fake_executable"),
            patch.object(PresenceManager, "is_geforce_running", return_value=True),
        ):
            pm = PresenceManager(
                "default-id", {}, SimpleNamespace(env_cookie=None), "", load_locale("es")
            )
            pm.rpc = Mock()
            pm._connected_client_id = "game-1"
            pm.current_game_start_time = 1000
            game = {"name": "Rocket League", "client_id": "game-1", "custom_details": "En partido"}

            with patch.object(dialogs, "logger"), patch("src.core.presence_manager.logger") as pm_logger:
                pm.update_presence(game, preserve_start_time=True)
                pm.update_presence(game, preserve_start_time=True)
                rpc_logs = [
                    call.args[0]
                    for call in pm_logger.debug.call_args_list
                    if "Presencia enviada a Discord RPC" in call.args[0]
                ]
                self.assertEqual(len(rpc_logs), 1)

                game_updated = {**game, "custom_details": "En menú"}
                pm.update_presence(game_updated, preserve_start_time=True)
                rpc_logs = [
                    call.args[0]
                    for call in pm_logger.debug.call_args_list
                    if "Presencia enviada a Discord RPC" in call.args[0]
                ]
                self.assertEqual(len(rpc_logs), 2)

    def test_update_cookie_clears_scraper_cookies_when_empty(self):
        with (
            patch.object(PresenceManager, "_connect_rpc"),
            patch.object(PresenceManager, "cleanup_all_fake_processes"),
        ):
            pm = PresenceManager(
                "default-id", {}, SimpleNamespace(env_cookie="abc123"), "", {}
            )
            self.assertEqual(pm.scraper.session.cookies.get("steamLoginSecure"), "abc123")
            pm.update_cookie(None)
            self.assertIsNone(pm.cookie_manager.env_cookie)
            self.assertIsNone(pm.scraper.session.cookies.get("steamLoginSecure"))

    def test_log_viewer_copy_button_copies_logs_to_clipboard(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        log_file = Path(tmp.name) / "test.log"
        log_file.write_text("line 1\nline 2\n", encoding="utf-8")

        with patch.object(dialogs, "LOG_FILE", log_file):
            dlg = GamingLogViewerDialog(texts=load_locale("es"))
            self.assertFalse(dlg.copy_btn.icon().isNull())
            dlg.copy_btn.click()
            self.assertEqual(QApplication.clipboard().text(), "line 1\nline 2\n")
            self.assertIn("¡Copiado!", dlg.copy_btn.text())
            dlg.close()

    def test_steam_cookie_dialog_normalization_guide_and_handler(self):
        texts = load_locale("es")
        dlg = SteamCookieDialog(current_cookie="", texts=texts)
        self.assertTrue(dlg.lbl.wordWrap())
        dlg.entry.setText('  steamLoginSecure="76561198%7C%7Ctoken"  ')
        self.assertEqual(dlg.get_cookie_value(), "76561198%7C%7Ctoken")

        guide = SteamCookieGuideDialog(texts=texts)
        guide_text = guide.browser.toPlainText()
        self.assertIn("steamLoginSecure", guide_text)
        self.assertIn("¿Para qué usarlo?", guide_text)
        self.assertIn("sincookie.png", guide_text)
        self.assertIn("concookie.png", guide_text)
        guide.close()
        dlg.close()

        handler = CookieHandlerMixin()
        handler.texts = texts
        handler.showMessage = Mock()
        handler.pm = Mock()
        handler.pm.cookie_manager.env_cookie = "old_cookie"
        handler.pm.cookie_manager.validar_cookie.return_value = True

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env_path = Path(tmp.name) / ".env"

        with (
            patch.object(cookie_handler, "ENV_PATH", env_path),
            patch("src.ui.tray_icon.mixins.cookie_handler.SteamCookieDialog") as mock_dlg_cls,
        ):
            mock_dlg_cls.return_value = Mock(
                exec_=Mock(return_value=QDialog.Accepted),
                get_cookie_value=Mock(return_value="new_valid_cookie"),
            )
            handler.obtain_cookie()
            handler.pm.update_cookie.assert_called_once_with("new_valid_cookie")
            self.assertIn("new_valid_cookie", env_path.read_text(encoding="utf-8"))

            mock_dlg_cls.return_value = Mock(
                exec_=Mock(return_value=QDialog.Accepted),
                get_cookie_value=Mock(return_value=""),
            )
            handler.pm.cookie_manager.env_cookie = "new_valid_cookie"
            handler.obtain_cookie()
            handler.pm.update_cookie.assert_called_with(None)


if __name__ == "__main__":
    unittest.main()
