import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication, QDialog

from src.core import presence_manager
from src.core.presence_manager import PresenceManager
from src.ui.tray_icon.dialogs.force_game_dialog import AskGameDialog
from src.ui.tray_icon.mixins.force_game_handler import ForceGameHandlerMixin
from src.ui.tray_icon.mixins.integrity_handler import IntegrityHandlerMixin


class QuestModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp_dir = Path(tmp.name)

        self.cache_path = self.tmp_dir / "discord_apps_cache.json"
        self.sample_apps = [
            {
                "id": "506950362461110273",
                "name": "Aimlabs",
                "aliases": ["Aim Lab"],
                "executables": [{"name": "aimlab_tb.exe", "os": "win32", "is_launcher": False}],
            },
            {
                "id": "363413894602948608",
                "name": "The Elder Scrolls Online",
                "aliases": ["ESO"],
                "executables": [
                    {"name": "launcher/bethesda.net_launcher.exe", "os": "win32", "is_launcher": True},
                    {"name": "game/client/eso.exe", "os": "win32", "is_launcher": False},
                    {"name": "game/client/eso64.exe", "os": "win32", "is_launcher": False},
                    {"name": "game/client/eso_beta.exe", "os": "win32", "is_launcher": False},
                ],
            },
            {
                "id": "356875762940379136",
                "name": "World of Warcraft",
                "aliases": ["WoW"],
                "executables": [
                    {"name": "_ptr_/wow.exe", "os": "win32", "is_launcher": False},
                    {"name": "_beta_/wow.exe", "os": "win32", "is_launcher": False},
                    {"name": "_retail_/wow.exe", "os": "win32", "is_launcher": False},
                    {"name": "_retail_/world of warcraft.app", "os": "darwin", "is_launcher": False},
                ],
            },
            {
                "id": "700111222333444555",
                "name": "VALORANT",
                "aliases": [],
                "executables": [{"name": "VALORANT-Win64-Shipping.exe", "os": "win32", "is_launcher": False}],
            },
            {
                "id": "999888777666555444",
                "name": "Custom Override",
                "aliases": [],
                "executables": [{"name": "official.exe", "os": "win32", "is_launcher": False}],
            },
        ]
        self.cache_path.write_text(
            json.dumps({"_ts": int(time.time()), "source": "discord", "apps": self.sample_apps}),
            encoding="utf-8",
        )

        patch_cache = patch.object(presence_manager, "DISCORD_CACHE_PATH", self.cache_path)
        patch_rpc = patch.object(PresenceManager, "_connect_rpc")
        patch_cleanup = patch.object(PresenceManager, "cleanup_all_fake_processes")
        patch_cache.start()
        patch_rpc.start()
        patch_cleanup.start()
        self.addCleanup(patch_cache.stop)
        self.addCleanup(patch_rpc.stop)
        self.addCleanup(patch_cleanup.stop)

        self.games_map = {
            "Aimlabs": {"client_id": "", "executable_path": ""},
            "The Elder Scrolls Online": {"client_id": "363413894602948608", "executable_path": None},
            "World of Warcraft": {"client_id": "356875762940379136", "executable_path": "_ptr_/wow.exe"},
            "Custom Override": {"client_id": "custom-id", "executable_path": "custom.exe"},
        }
        self.config_manager = Mock()
        self.config_manager.has_game_override.side_effect = lambda key: key == "Custom Override"
        self.config_manager.update_game_catalog.return_value = 1

        self.pm = PresenceManager(
            "1095416975028650046",
            self.games_map,
            SimpleNamespace(env_cookie=None),
            "",
            {},
            config_manager=self.config_manager,
        )

    def test_search_game_candidates_enriches_incomplete_local_entries(self):
        aimlabs = self.pm.search_game_candidates("Aimlabs")
        self.assertEqual(aimlabs[0]["id"], "506950362461110273")
        self.assertEqual(aimlabs[0]["exe"], "aimlab_tb.exe")

        eso = self.pm.search_game_candidates("The Elder Scrolls Online")
        self.assertEqual(eso[0]["id"], "363413894602948608")
        self.assertEqual(eso[0]["exe"], "game/client/eso.exe")
        self.assertEqual(len(eso[0]["executables"]), 4)

        wow = self.pm.search_game_candidates("World of Warcraft")
        self.assertEqual(wow[0]["exe"], "_retail_/wow.exe")
        self.assertEqual(len(wow[0]["executables"]), 3)

        custom = self.pm.search_game_candidates("Custom Override")
        self.assertEqual(custom[0]["id"], "custom-id")
        self.assertEqual(custom[0]["exe"], "custom.exe")

    def test_find_discord_matches_typo_fallback_and_symbol_stripping(self):
        typo_hits = self.pm._find_discord_matches("valroant", max_candidates=5)
        self.assertTrue(typo_hits)
        self.assertEqual(typo_hits[0]["name"], "VALORANT")

        symbol_hits = self.pm._find_discord_matches("Aimlabs™®", max_candidates=5)
        self.assertTrue(symbol_hits)
        self.assertEqual(symbol_hits[0]["name"], "Aimlabs")

    def test_platform_executables_filters_invalid_and_prioritizes_stable(self):
        app = {
            "executables": [
                {"name": "../evil.exe", "os": "win32", "is_launcher": False},
                {"name": "bad:name.exe", "os": "win32", "is_launcher": False},
                {"name": "launcher.exe", "os": "win32", "is_launcher": True},
                {"name": "_ptr_/game.exe", "os": "win32", "is_launcher": False},
                {"name": "game.exe", "os": "win32", "is_launcher": False},
            ]
        }
        with patch.object(presence_manager, "IS_WINDOWS", True), patch.object(presence_manager, "IS_MACOS", False), patch.object(presence_manager, "IS_LINUX", False):
            exes = PresenceManager._get_platform_executables(app)
        self.assertEqual([e["name"] for e in exes], ["game.exe", "_ptr_/game.exe", "launcher.exe"])

    def test_launch_and_close_stops_all_quests_even_without_rpc(self):
        quest_temp = self.tmp_dir / "temp_root"
        quest_temp.mkdir()
        with patch.object(presence_manager.tempfile, "gettempdir", return_value=str(quest_temp)):
            gid1 = self.pm.launch_quest_game("Aimlabs", "sub/aimlab_test.exe", app_id="506950362461110273")
            self.assertIsNotNone(gid1)
            dup_gid = self.pm.launch_quest_game("Aimlabs", "sub/aimlab_test.exe", app_id="506950362461110273")
            self.assertEqual(dup_gid, gid1)

            gid2 = self.pm.launch_quest_game("Aimlabs", "sub/aimlab_alt.exe", app_id="506950362461110273")
            self.assertIsNotNone(gid2)
            self.assertNotEqual(gid1, gid2)

            exec_path1 = self.pm.active_quests[gid1]["exec_path"]
            self.assertTrue(exec_path1.is_file())
            self.assertEqual(self.pm.active_quests[gid1]["exec_rel_path"], "sub/aimlab_test.exe")
            proc1 = self.pm.active_quests[gid1]["proc"]
            proc2 = self.pm.active_quests[gid2]["proc"]
            self.assertIsNone(proc1.poll())
            self.assertIsNone(proc2.poll())

            if os.name == "nt":
                import ctypes
                import ctypes.wintypes

                user32 = ctypes.windll.user32
                found_unowned = []
                deadline = time.time() + 3.0
                enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

                def check_hwnd(hwnd, _lp):
                    pid = ctypes.wintypes.DWORD()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value == proc1.pid and user32.IsWindowVisible(hwnd) and user32.GetWindow(hwnd, 4) == 0:
                        buf = ctypes.create_unicode_buffer(256)
                        user32.GetWindowTextW(hwnd, buf, 256)
                        found_unowned.append(buf.value)
                    return True

                cb = enum_proc_type(check_hwnd)
                while time.time() < deadline and not found_unowned:
                    user32.EnumWindows(cb, 0)
                    if not found_unowned:
                        time.sleep(0.1)
                self.assertIn("Aimlabs", found_unowned)

            self.pm.rpc = None
            self.pm.close_fake_executable = Mock()
            self.pm.close()

            self.assertEqual(len(self.pm.active_quests), 0)
            self.pm.close_fake_executable.assert_called_once_with()
            self.assertIsNotNone(proc1.poll())
            self.assertIsNotNone(proc2.poll())
            self.assertFalse(exec_path1.exists())

    def test_cleanup_temp_dummy_files_preserves_active_and_recent_files(self):
        quest_temp = self.tmp_dir / "cleanup_root"
        fake_dir = quest_temp / "discord_fake_game" / "old_sub"
        quests_dir = quest_temp / "discord_quests" / "12345"
        fake_dir.mkdir(parents=True)
        quests_dir.mkdir(parents=True)

        old_file = fake_dir / "stale.exe"
        recent_file = quest_temp / "discord_fake_game" / "recent.exe"
        active_file = quests_dir / "active.exe"
        for f in (old_file, recent_file, active_file):
            f.write_bytes(b"dummy")

        old_ts = time.time() - 3600
        os.utime(old_file, (old_ts, old_ts))

        self.pm.active_quests = {
            "active_q": {
                "name": "Active",
                "exec_path": active_file,
                "start_time": time.time(),
                "finished": False,
            }
        }
        with patch.object(presence_manager.tempfile, "gettempdir", return_value=str(quest_temp)):
            removed = self.pm.cleanup_temp_dummy_files(max_age_seconds=1800)

        self.assertEqual(removed, 1)
        self.assertFalse(old_file.exists())
        self.assertFalse(fake_dir.exists())
        self.assertTrue(recent_file.exists())
        self.assertTrue(active_file.exists())

        self.pm.find_active_game = Mock(return_value=None)
        self.pm.update_presence = Mock()
        self.pm._last_temp_cleanup_ts = time.time() - (self.pm.TEMP_CLEANUP_INTERVAL + 10)
        with patch.object(presence_manager.tempfile, "gettempdir", return_value=str(quest_temp)):
            self.pm.check_presence()
            self.assertTrue(active_file.exists())
            self.pm.cleanup_temp_dummy_files(max_age_seconds=0)
        self.assertFalse(recent_file.exists())
        self.assertTrue(active_file.exists())

    def test_check_quests_auto_stops_on_timeout_and_external_exit(self):
        self.pm.stop_quest_game = Mock()
        dead_proc = Mock()
        dead_proc.poll.return_value = 0
        live_proc = Mock()
        live_proc.poll.return_value = None

        self.pm.active_quests = {
            "expired": {"name": "Game1", "start_time": time.time() - 1000, "finished": False, "proc": live_proc},
            "crashed": {"name": "Game2", "start_time": time.time(), "finished": False, "proc": dead_proc},
            "already": {"name": "Game3", "start_time": time.time() - 2000, "finished": True, "proc": None},
        }
        with patch.object(presence_manager, "IS_MACOS", False):
            self.pm.check_quests()

        self.pm.stop_quest_game.assert_any_call("expired", keep_in_list=True)
        self.pm.stop_quest_game.assert_any_call("crashed", keep_in_list=True)
        self.assertEqual(self.pm.stop_quest_game.call_count, 2)

    def test_macos_bundle_preparation_from_binary_and_stop_by_path(self):
        dummy_bin = self.tmp_dir / "dumb"
        dummy_bin.write_bytes(b"#!/bin/sh\nsleep 1\n")
        bundle_path = self.tmp_dir / "quests" / "356875762940379136" / "Game.app"

        self.assertTrue(self.pm._prepare_macos_app_bundle(bundle_path, "Dungeons & Dragons <Test>", dummy_bin))
        target_exe = bundle_path / "Contents" / "MacOS" / "Game"
        self.assertTrue(target_exe.is_file())
        plist = (bundle_path / "Contents" / "Info.plist").read_text(encoding="utf-8")
        self.assertIn("Dungeons &amp; Dragons &lt;Test&gt;", plist)
        self.assertIn("<string>Game</string>", plist)

        fake_proc = Mock()
        fake_proc.pid = 99999
        fake_proc.info = {"pid": 99999, "exe": f"{bundle_path}/Contents/MacOS/Game"}
        self.pm.active_quests = {
            "mac_gid": {"name": "Game", "proc": None, "exec_path": bundle_path, "finished": False}
        }
        with (
            patch.object(presence_manager, "IS_MACOS", True),
            patch.object(presence_manager.psutil, "process_iter", return_value=[fake_proc]),
        ):
            self.pm.stop_quest_game("mac_gid", keep_in_list=False)
        fake_proc.terminate.assert_called_once_with()
        self.assertNotIn("mac_gid", self.pm.active_quests)

    def test_force_game_handler_selects_executable_and_suppresses_global_progress(self):
        handler = ForceGameHandlerMixin()
        handler.pm = self.pm
        handler.showMessage = Mock()
        handler.update_menu = Mock()
        self.pm.launch_quest_game = Mock(return_value="gid")

        with (
            patch(
                "src.ui.tray_icon.mixins.force_game_handler.MatchSelectionDialog",
                return_value=Mock(
                    exec_=Mock(return_value=QDialog.Accepted),
                    selected_match={
                        "name": "The Elder Scrolls Online",
                        "id": "363413894602948608",
                        "exe": "game/client/eso.exe",
                        "executables": [
                            {"name": "game/client/eso.exe", "os": "win32", "is_launcher": False},
                            {"name": "game/client/eso64.exe", "os": "win32", "is_launcher": False},
                        ],
                    },
                ),
            ),
            patch(
                "src.ui.tray_icon.mixins.force_game_handler.ExecutableSelectionDialog",
                return_value=Mock(
                    exec_=Mock(return_value=QDialog.Accepted),
                    selected_exe="game/client/eso64.exe",
                ),
            ),
        ):
            self.assertTrue(handler.process_quest_input("The Elder Scrolls Online"))

        self.pm.launch_quest_game.assert_called_once_with(
            "The Elder Scrolls Online", "game/client/eso64.exe", app_id="363413894602948608"
        )

        integrity = IntegrityHandlerMixin()
        integrity.pm = self.pm
        self.pm._suppress_download_dialog = True
        integrity.on_download_progress(1024, 4096)
        self.assertIsNone(getattr(integrity, "_download_progress_dlg", None))

        dlg = AskGameDialog()
        dlg.update_download_progress(1024, 2048)
        self.assertIn("1.0 KB / 2.0 KB", dlg.update_list_btn.text())
        dlg.set_update_result(True, 10)
        self.assertIn("10 apps", dlg.update_list_btn.text())
        dlg.close()


if __name__ == "__main__":
    unittest.main()
