import os
import logging
import time
import threading
from typing import TYPE_CHECKING

from PyQt5.QtWidgets import QDialog, QSystemTrayIcon, QApplication
from src.core.utils import IS_WINDOWS, get_lang_from_registry, load_locale
from ..dialogs import QuestListDialog, AskGameDialog, MatchSelectionDialog, ExecutableSelectionDialog

try:
    LANG = get_lang_from_registry()
    TEXTS = load_locale(LANG)
except Exception:
    LANG = os.getenv('GEFORCE_LANG', 'en')
    TEXTS = load_locale(LANG)

logger = logging.getLogger('geforce_presence')

if TYPE_CHECKING:
    from ..tray_icon import SystemTrayIcon
    Base = SystemTrayIcon
else:
    Base = object

class ForceGameHandlerMixin(Base):
    def toggle_force_game(self):
        # 0. Check for running quests
        if getattr(self.pm, "active_quests", None):
            dlg = QuestListDialog(self.pm)
            dlg.set_add_game_callback(self.process_quest_input)
            dlg.exec_()
            return

        if self.pm.forced_game:
            self.pm.stop_force_game()
            self.showMessage("OK", "Forzado de juego detenido.", QSystemTrayIcon.Information, 3000)
            self.update_menu()
            return

        dialog = AskGameDialog(title=TEXTS.get("force_game", "Force Game"), message=TEXTS.get("game_name", "Game Name:"))
        
        def on_quest_opened():
            dialog.reject()
            dlg = QuestListDialog(self.pm)
            dlg.set_add_game_callback(self.process_quest_input)
            dlg.exec_()

        def on_update_finished(success, count):
            if success:
                self.showMessage("Info", f"Lista de juegos actualizada exitosamente ({count} apps).", QSystemTrayIcon.Information, 3000)
            else:
                self.showMessage("Error", "No se pudo actualizar la lista de juegos de Discord.", QSystemTrayIcon.Warning, 4000)

        dialog.quest_mode_requested.connect(on_quest_opened)
        dialog.bind_discord_update(self.pm, on_finished=on_update_finished)

        if dialog.exec_() == QDialog.Accepted:
            game_name = dialog.get_game_name()
            if not game_name:
                return
            
            # Normal force game
            self.process_force_game(game_name)

    def _select_game_candidate(self, game_name: str, dialog_title: str, empty_message: str):
        """Busca candidatos combinando catálogo local y Discord, y muestra la selección."""
        options = self.pm.search_game_candidates(game_name, max_candidates=50)

        best_score = options[0].get("score", 0) if options else 0
        has_viable_quest_match = any(o.get("id") and o.get("exe") for o in options[:3])
        if not options or best_score < 0.85 or not has_viable_quest_match:
            status = self.pm.check_discord_cache_status()
            if status["status"] in ("MISSING", "STALE") or status.get("source") != "discord" or status.get("hours", 0) > 24:
                self.showMessage("Buscando...", f"Buscando datos actualizados en Discord para '{game_name}'...", QSystemTrayIcon.Information, 4000)
                QApplication.processEvents()
                if self.pm._fetch_discord_apps_cached(force_download=True):
                    options = self.pm.search_game_candidates(game_name, max_candidates=50)

        if not options:
            self.showMessage("Info", empty_message, QSystemTrayIcon.Information, 3000)
            return None

        sel_dialog = MatchSelectionDialog(dialog_title, options)
        if sel_dialog.exec_() == QDialog.Accepted and sel_dialog.selected_match:
            return sel_dialog.selected_match
        return None

    def process_quest_input(self, game_name):
        """
        Similar to process_force_game but for quests.
        Returns True if a game was successfully queued/started.
        """
        match = self._select_game_candidate(
            game_name,
            "Seleccionar Juego (Quest)",
            "Sin coincidencias encontradas.",
        )
        if not match:
            return False
        self.apply_quest_game(match)
        return True

    def apply_quest_game(self, match):
        name = match["name"]
        app_id = match.get("id")
        
        # Si el juego tiene múltiples ejecutables registrados en Discord, permitir elegir cuál lanzar
        executables = match.get("executables") or []
        if not executables and app_id:
            # Si vino del catálogo local, intentar recuperar lista de ejecutables desde el caché de Discord
            for item in self.pm._get_normalized_apps():
                if str(item["original"].get("id")) == str(app_id):
                    executables = self.pm._get_platform_executables(item["original"])
                    break

        exe = match.get("exe")
        if len(executables) > 1:
            exe_dlg = ExecutableSelectionDialog(name, executables)
            if exe_dlg.exec_() == QDialog.Accepted and exe_dlg.selected_exe:
                exe = exe_dlg.selected_exe
            else:
                return

        if not exe:
            local_entry = (self.pm.games_map or {}).get(name) or {}
            exe = local_entry.get("executable_path")
        if not exe:
            exe = f"{name}.exe" if IS_WINDOWS else name
        
        # Save cache with selected exe
        match_to_save = dict(match)
        match_to_save["exe"] = exe
        self.pm._apply_discord_match(name, match_to_save)
        
        # Launch using PM with app_id for clean isolation
        self.pm.launch_quest_game(name, exe, app_id=app_id)

    def process_force_game(self, game_name):
        match = self._select_game_candidate(
            game_name,
            "Seleccionar juego",
            "Sin coincidencias en JSON ni Discord (incluso tras actualizar).",
        )
        if match:
            self.apply_force_game(match)

    def apply_force_game(self, match):
        name = match["name"]
        cid = match.get("id")
        
        # Resolve exe: Discord match -> Local database config -> Generic fallback
        exe = match.get("exe")
        if not exe:
            local_entry = (self.pm.games_map or {}).get(name) or {}
            exe = local_entry.get("executable_path")
        if not exe:
            exe = f"{name}.exe" if IS_WINDOWS else name
        
        # PERSISTENCE: Save the match to games_config_merged.json
        self.pm._apply_discord_match(name, match)
        
        self.pm.forced_game = {
            "name": name,
            "client_id": cid,
            "executable_path": exe
        }
        self.pm.last_game = dict(self.pm.forced_game)
        self.pm.current_game_start_time = int(time.time())
        logger.info(f"🎮 Juego forzado activado: {name} (id={cid})")

        if cid:
            try:
                def reconnect_after_delay():
                    time.sleep(11)
                
                self.pm._disconnect_rpc_temporarily()
                
                self.pm.client_id = cid
                self.pm._connect_rpc(cid)
                logger.info(f"🔁 RPC reON con client_id forzado: {cid}")
            except Exception as e:
                logger.error(f"❌ Error reconectando RPC tras forzar juego: {e}")
                threading.Thread(target=reconnect_after_delay, daemon=True).start()

        if exe:
            try:
                self.pm.close_fake_executable()
            except Exception as e:
                logger.debug(f"No se pudo cerrar ejecutable previo: {e}")
            self.pm.launch_fake_executable(exe, name)
        
        self.showMessage("OK", f"{TEXTS.get('tray_forced_game', 'Forced game')}: {name}", QSystemTrayIcon.Information, 3000)
        self.update_menu()
