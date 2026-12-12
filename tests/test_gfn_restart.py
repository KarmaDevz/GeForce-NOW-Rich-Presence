import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QDialog

from src.core import app_launcher
from src.core.app_launcher import AppLauncher
from src.ui.tray_icon.mixins import integrity_handler, navigation_handler


class AppLauncherRestartTests(unittest.TestCase):
    def setUp(self):
        temp_dir = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(app_launcher.os.environ, {"LOCALAPPDATA": temp_dir}))
        self.enterContext(patch.object(app_launcher, "sys", SimpleNamespace(platform="win32")))
        self.config_path, self.dll_path = AppLauncher._geforce_now_rich_presence_paths()
        self.dll_path.parent.mkdir(parents=True)
        self.dll_path.write_bytes(b"native plugin")
        self.config_path.write_text('{"appSettingsConfig":{"discordRpEnabled":true}}', encoding="utf-8")

    def test_launch_with_geforce_now_running_leaves_its_files_alone(self):
        with (
            patch.object(AppLauncher, "is_geforce_now_running", return_value=True),
            patch.object(app_launcher.subprocess, "Popen") as open_process,
        ):
            self.assertTrue(AppLauncher.launch_geforce_now())
            open_process.assert_not_called()

        self.assertTrue(self.dll_path.is_file())
        self.assertTrue(json.loads(self.config_path.read_text())["appSettingsConfig"]["discordRpEnabled"])

    def test_confirmed_restart_waits_for_geforce_now_and_then_applies_changes(self):
        executable = self.config_path.parent / "CEF" / "GeForceNOW.exe"
        executable.touch()
        geforce = Mock(info={"name": "GeForceNOW.exe"})
        discord = Mock(info={"name": "Discord.exe"})

        def running_processes(*args, **kwargs):
            return [discord] if geforce.kill.called else [geforce, discord]

        def wait_for_exit(processes, timeout):
            self.assertEqual(processes, [geforce])
            self.assertGreater(timeout, 0)
            self.assertTrue(self.dll_path.is_file())
            return processes, []

        def open_geforce(args):
            self.assertEqual(args, [str(executable)])
            self.assertFalse(self.dll_path.exists())
            self.assertEqual(self.dll_path.with_suffix(".dll.disabled").read_bytes(), b"native plugin")
            self.assertFalse(json.loads(self.config_path.read_text())["appSettingsConfig"]["discordRpEnabled"])

        with (
            patch.object(app_launcher.psutil, "process_iter", side_effect=running_processes),
            patch.object(app_launcher.psutil, "wait_procs", side_effect=wait_for_exit) as wait,
            patch.object(app_launcher.subprocess, "Popen", side_effect=open_geforce) as open_process,
        ):
            self.assertTrue(AppLauncher.restart_geforce_now())
            geforce.kill.assert_called_once_with()
            discord.kill.assert_not_called()
            wait.assert_called_once()
            open_process.assert_called_once()


class RestartDialogTests(unittest.TestCase):
    def setUp(self):
        self.tray = navigation_handler.NavigationHandlerMixin()
        self.tray.texts = {}
        self.enterContext(patch.object(navigation_handler, "IS_WINDOWS", True))
        self.launcher = self.enterContext(patch.object(navigation_handler, "AppLauncher"))
        self.launcher.is_geforce_now_running.return_value = True
        self.launcher.needs_rich_presence_setup.return_value = True
        self.dialog = self.enterContext(patch.object(navigation_handler, "GamingMessageBox")).return_value
        self.timer = self.enterContext(patch.object(navigation_handler, "QTimer")).return_value

    def test_defer_applies_after_manual_exit_without_relaunching(self):
        self.dialog.exec_.return_value = QDialog.Rejected
        self.assertTrue(self.tray.launch_geforce_now())
        self.timer.start.assert_called_once_with()
        self.tray._finish_deferred_gfn_setup()
        self.launcher.prepare_geforce_now.assert_not_called()

        self.launcher.is_geforce_now_running.return_value = False
        self.tray._finish_deferred_gfn_setup()
        self.launcher.prepare_geforce_now.assert_called_once_with()
        self.timer.stop.assert_called_once_with()
        self.launcher.restart_geforce_now.assert_not_called()
        self.launcher.launch_geforce_now.assert_not_called()

    def test_accepting_dialog_requests_the_restart(self):
        self.dialog.exec_.return_value = QDialog.Accepted
        self.assertTrue(self.tray.launch_geforce_now())
        self.launcher.restart_geforce_now.assert_called_once_with()
        self.timer.start.assert_not_called()


class RepairPlatformTests(unittest.TestCase):
    def test_macos_and_linux_do_not_start_the_windows_repair_worker(self):
        tray = integrity_handler.IntegrityHandlerMixin()
        tray.texts = {"gfn_corrupted_title": "GeForce NOW Error", "gfn_repair_manual": "Check GeForce NOW"}
        tray.showMessage = Mock()
        with (
            patch.object(integrity_handler, "IS_WINDOWS", False),
            patch.object(integrity_handler, "GFNReinstallerWorker") as repair,
        ):
            tray.on_gfn_error_detected()
        tray.showMessage.assert_called_once()
        repair.assert_not_called()


if __name__ == "__main__":
    unittest.main()
