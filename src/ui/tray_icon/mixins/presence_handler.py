import os
from typing import TYPE_CHECKING
from PyQt5.QtWidgets import QSystemTrayIcon, QDialog

from src.core.utils import get_lang_from_registry, load_locale
from ..dialogs import CustomPresenceDialog, MatchSelectionDialog
from ..dialogs.force_game_dialog import GameCorrectionDialog

try:
    LANG = get_lang_from_registry()
    TEXTS = load_locale(LANG)
except Exception:
    LANG = os.getenv('GEFORCE_LANG', 'en')
    TEXTS = load_locale(LANG)

if TYPE_CHECKING:
    from ..tray_icon import SystemTrayIcon
    Base = SystemTrayIcon
else:
    Base = object

class PresenceHandlerMixin(Base):
    def open_custom_presence_dialog(self):
        current_presence = self.pm.get_custom_presence()
        if current_presence is None:
            self.showMessage("Error", "No hay juego activo.", QSystemTrayIcon.Warning)
            return

        game_key, game = current_presence
        name = game.get("name", "Unknown")
        dlg = CustomPresenceDialog(name, game, texts=self.texts)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            title = self.texts["tray_sec_custom_presence"]
            if self.pm.set_custom_presence(dlg.result_data, expected_game_key=game_key):
                message = self.texts["custom_presence_saved"].format(game=name)
                self.showMessage(title, message, QSystemTrayIcon.Information, 2000)
            else:
                self.showMessage(title, self.texts["custom_presence_save_failed"], QSystemTrayIcon.Warning, 4000)

    def on_presence_updated(self, state, text, discord_connected=False, gfn_running=False):
        self.game_correction_action.setVisible(bool(self.pm.correctable_game_key))
        if getattr(self, "status_action", None):
            try:
                self.status_action.update_status(state, text, discord_connected, gfn_running)
            except RuntimeError:
                pass

    def on_menu_show(self):
        self.update_menu()
        if getattr(self, "status_action", None):
            self.status_action.start_animation()

    def on_menu_hide(self):
        if getattr(self, "status_action", None):
            self.status_action.stop_animation()

    def on_match_selection_requested(self, game_key, candidates):
        if (getattr(self, "_match_selection_open", False)
                or self.config_manager.has_game_override(game_key)
                or not self.pm.is_active_game(game_key)):
            return
        self._show_game_match_dialog(MatchSelectionDialog(game_key, candidates, texts=self.texts), game_key)

    def open_game_correction(self):
        game_key = self.pm.correctable_game_key
        if (not game_key or getattr(self, "_match_selection_open", False)
                or not self.pm.is_active_game(game_key)):
            return
        dialog = GameCorrectionDialog(game_key, self.pm.search_game_corrections, self.texts)
        self._show_game_match_dialog(dialog, game_key)

    def _show_game_match_dialog(self, dialog, game_key):
        self._match_selection_open = True
        try:
            if dialog.exec_() != QDialog.Accepted or not dialog.selected_match:
                return

            title = self.texts.get("game_correction_title", "Choose the correct game")
            if not self.pm.is_active_game(game_key):
                message = self.texts.get("game_correction_game_changed", "The current game changed. Open the menu to try again.")
                self.showMessage(title, message, QSystemTrayIcon.Warning, 4000)
            elif not self.pm.on_match_selected(game_key, dialog.selected_match):
                message = self.texts.get("game_correction_save_failed", "The game selection could not be saved.")
                self.showMessage(title, message, QSystemTrayIcon.Warning, 4000)
            else:
                message = self.texts.get("game_correction_saved", "Selected game: {game}").format(
                    game=dialog.selected_match["name"]
                )
                self.showMessage(title, message, QSystemTrayIcon.Information, 2500)
        finally:
            self._match_selection_open = False
