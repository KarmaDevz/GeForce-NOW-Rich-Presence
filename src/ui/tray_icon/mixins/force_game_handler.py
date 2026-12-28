import os
import logging
import time
import threading
from typing import TYPE_CHECKING

from PyQt5.QtWidgets import QDialog, QSystemTrayIcon, QApplication
from src.core.utils import get_lang_from_registry, load_locale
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
            
        def on_update_list_opened():
            dialog.set_updating(True)
            self.showMessage("Info", TEXTS.get("downloading", "Descargando lista de juegos de Discord..."), QSystemTrayIcon.Information, 4000)
            QApplication.processEvents()

            def on_progress(cur, tot):
                dialog.update_download_progress(cur, tot)
                QApplication.processEvents()

            self.pm.download_progress.connect(on_progress)
            try:
                apps = self.pm._fetch_discord_apps_cached(force_download=True)
            finally:
                try:
                    self.pm.download_progress.disconnect(on_progress)
                except Exception:
                    pass

            if apps:
                dialog.set_update_result(True, len(apps))
                self.showMessage("Info", f"Lista de juegos actualizada exitosamente ({len(apps)} apps).", QSystemTrayIcon.Information, 3000)
            else:
                dialog.set_update_result(False)
                self.showMessage("Error", "No se pudo actualizar la lista de juegos de Discord.", QSystemTrayIcon.Warning, 4000)

        dialog.quest_mode_requested.connect(on_quest_opened)
        dialog.update_list_requested.connect(on_update_list_opened)

        if dialog.exec_() == QDialog.Accepted:
            game_name = dialog.get_game_name()
            if not game_name:
                return
            
            # Normal force game
            self.process_force_game(game_name)

    def process_quest_input(self, game_name):
        """
        Similar to process_force_game but for quests.
        Returns True if a game was successfully queued/started.
        """
        # Reuse search logic
        gm = self.pm.games_map or {}
        local_candidates = [k for k in gm if game_name.lower() in k.lower()]
        
        options = []
        if local_candidates:
            for k in local_candidates:
                score = 1.0 if k.lower() == game_name.lower() else 0.8
                options.append({"name": k, "id": gm[k].get("client_id"), "exe": gm[k].get("executable_path"), "score": score})
        
        discord_options = self.pm._find_discord_matches(game_name, max_candidates=50)
        for d_opt in discord_options:
            if not any(o["name"].lower() == d_opt["name"].lower() for o in options):
                options.append(d_opt)

        options.sort(key=lambda x: x.get("score", 0), reverse=True)
        options = options[:50]

        best_score = options[0].get("score", 0) if options else 0
        if not options or best_score < 0.85:
            status = self.pm.check_discord_cache_status()
            if status["status"] in ("MISSING", "STALE") or status.get("source") != "discord" or status.get("hours", 0) > 24:
                self.showMessage("Buscando...", f"Buscando datos actualizados en Discord para '{game_name}'...", QSystemTrayIcon.Information, 4000)
                QApplication.processEvents() 
                apps = self.pm._fetch_discord_apps_cached(force_download=True)
                
                if apps:
                    discord_options2 = self.pm._find_discord_matches(game_name, max_candidates=50)
                    for d_opt in discord_options2:
                        if not any(o["name"].lower() == d_opt["name"].lower() for o in options):
                            options.append(d_opt)
                
                options.sort(key=lambda x: x.get("score", 0), reverse=True)
                options = options[:50]
        
        if not options:
            self.showMessage("Info", "Sin coincidencias encontradas.", QSystemTrayIcon.Information, 3000)
            return False

        # Show selection dialog
        sel_dialog = MatchSelectionDialog("Seleccionar Juego (Quest)", options)
        if sel_dialog.exec_() == QDialog.Accepted and sel_dialog.selected_match:
            match = sel_dialog.selected_match
            self.apply_quest_game(match)
            return True
        return False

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
            exe = f"{name}.exe"
        
        # Save cache with selected exe
        match_to_save = dict(match)
        match_to_save["exe"] = exe
        self.pm._apply_discord_match(name, match_to_save)
        
        # Launch using PM with app_id for clean isolation
        self.pm.launch_quest_game(name, exe, app_id=app_id)

    def process_force_game(self, game_name):
        gm = self.pm.games_map or {}
        local_candidates = [k for k in gm if game_name.lower() in k.lower()]
        
        options = []
        if local_candidates:
            for k in local_candidates:
                score = 1.0 if k.lower() == game_name.lower() else 0.8
                options.append({"name": k, "id": gm[k].get("client_id"), "exe": gm[k].get("executable_path"), "score": score})
        
        # 1. Search in Discord (Local Cache First)
        discord_options = self.pm._find_discord_matches(game_name, max_candidates=50)
        for d_opt in discord_options:
            if not any(o["name"].lower() == d_opt["name"].lower() for o in options):
                options.append(d_opt)

        options.sort(key=lambda x: x.get("score", 0), reverse=True)
        options = options[:50]

        # 2. If no matches or best match is low confidence, check Discord API
        best_score = options[0].get("score", 0) if options else 0
        if not options or best_score < 0.85:
            status = self.pm.check_discord_cache_status()
            if status["status"] in ("MISSING", "STALE") or status.get("source") != "discord" or status.get("hours", 0) > 24:
                self.showMessage("Buscando...", f"Buscando datos actualizados en Discord para '{game_name}'...", QSystemTrayIcon.Information, 4000)
                QApplication.processEvents() # Keep UI responsive (mostly)
                
                # Update cache
                apps = self.pm._fetch_discord_apps_cached(force_download=True)
                
                # Search again
                if apps:
                    discord_options2 = self.pm._find_discord_matches(game_name, max_candidates=50)
                    for d_opt in discord_options2:
                        if not any(o["name"].lower() == d_opt["name"].lower() for o in options):
                            options.append(d_opt)
                
                options.sort(key=lambda x: x.get("score", 0), reverse=True)
                options = options[:50]

        if not options:
            self.showMessage("Info", "Sin coincidencias en JSON ni Discord (incluso tras actualizar).", QSystemTrayIcon.Information, 3000)
            return

        # Show selection dialog
        sel_dialog = MatchSelectionDialog("Seleccionar juego", options)
        if sel_dialog.exec_() == QDialog.Accepted and sel_dialog.selected_match:
            match = sel_dialog.selected_match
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
            exe = f"{name}.exe"
        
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
