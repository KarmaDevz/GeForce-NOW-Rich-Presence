import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from src.core.gfn_x11 import read_geforce_window_titles
from src.core.presence_manager import PresenceManager


class X11GameDetectionTests(unittest.TestCase):
    @patch.dict("os.environ", {"DISPLAY": ":7"})
    @patch("src.core.gfn_x11.shutil.which", return_value="/usr/bin/xprop")
    @patch("src.core.gfn_x11.subprocess.run")
    def test_native_game_wins_over_launcher_and_browser(self, run, which):
        run.side_effect = [
            CompletedProcess([], 0, '_NET_CLIENT_LIST(WINDOW): window id # 0x1, 0x2, 0x3\n'),
            CompletedProcess([], 0, 'WM_CLASS(STRING) = "GeForceNOW", "GeForceNOW"\n_NET_WM_NAME(UTF8_STRING) = "GeForce NOW"\n'),
            CompletedProcess([], 0, 'WM_CLASS(STRING) = "chrome", "Google-chrome"\n_NET_WM_NAME(UTF8_STRING) = "Other Game on GeForce NOW"\n'),
            CompletedProcess([], 0, 'WM_CLASS(STRING) = "GeForceNOW", "com.nvidia.geforcenow"\n_NET_WM_NAME(UTF8_STRING) = "Portal 2 on GeForce NOW"\n'),
        ]
        manager = PresenceManager.__new__(PresenceManager)
        with patch.multiple("src.core.presence_manager", IS_WINDOWS=False, IS_MACOS=False, IS_LINUX=True):
            with patch.object(PresenceManager, "is_geforce_running", return_value=True):
                title, from_live_window = manager._read_gfn_window_title()
        self.assertTrue(from_live_window)
        self.assertEqual(manager._game_name_from_title(title), "Portal 2")
        self.assertEqual(run.call_args_list[0].args[0], ["/usr/bin/xprop", "-root", "_NET_CLIENT_LIST"])
        self.assertEqual(run.call_args_list[0].kwargs["env"]["DISPLAY"], ":7")

    @patch.dict("os.environ", {"DISPLAY": ":7"})
    @patch("src.core.gfn_x11.shutil.which", return_value="/usr/bin/xprop")
    @patch("src.core.gfn_x11.subprocess.run")
    def test_lobby_is_not_a_game_and_own_window_is_ignored(self, run, which):
        run.side_effect = [
            CompletedProcess([], 0, '_NET_CLIENT_LIST(WINDOW): window id # 0x1, 0x2\n'),
            CompletedProcess([], 0, 'WM_CLASS(STRING) = "GeForceNOWRichPresence"\n_NET_WM_NAME(UTF8_STRING) = "Details"\n'),
            CompletedProcess([], 0, 'WM_CLASS(STRING) = "GeForceNOW"\n_NET_WM_NAME: not found.\nWM_NAME(STRING) = "GeForce NOW - Games"\n'),
        ]
        titles = read_geforce_window_titles()
        self.assertEqual(titles, ["GeForce NOW - Games"])
        self.assertIsNone(PresenceManager._game_name_from_title(titles[0]))

    @patch.dict("os.environ", {"DISPLAY": ""})
    @patch("src.core.gfn_x11.subprocess.run")
    def test_no_x11_display(self, run):
        self.assertEqual(read_geforce_window_titles(), [])
        run.assert_not_called()
