import logging
import os
import threading
from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QHBoxLayout
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QIcon

from ..constants import ASSETS_DIR
from src.ui.dialogs import GAMING_STYLESHEET, GamingMessageBox
from src.core.utils import get_lang_from_registry, load_locale

logger = logging.getLogger("geforce_presence")

try:
    LANG = get_lang_from_registry()
    TEXTS = load_locale(LANG)
except Exception:
    LANG = os.getenv('GEFORCE_LANG', 'en')
    TEXTS = load_locale(LANG)

class AskGameDialog(QDialog):
    quest_mode_requested = pyqtSignal()
    update_list_requested = pyqtSignal()
    _dl_progress = pyqtSignal(int, int)
    _dl_done = pyqtSignal(bool, int)

    def __init__(self, parent=None, title=TEXTS.get("force_game", "Force Game"),
                 message=TEXTS.get("game_name", "GAME NAME:")):
        super().__init__(parent)
        self.texts = TEXTS
        self._closed = False
        self._is_updating = False
        self._bound_pm = None
        self._update_callback = None

        self.setWindowTitle(title)
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "geforce.ico")))
        self.setFixedSize(460, 280)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setStyleSheet(GAMING_STYLESHEET)

        layout = QVBoxLayout()
        layout.setContentsMargins(25, 25, 25, 15)
        layout.setSpacing(15)

        self.label = QLabel(message)
        self.label.setObjectName("title_label")
        self.label.setAlignment(Qt.AlignCenter)  
        layout.addWidget(self.label)

        self.entry = QLineEdit()
        self.entry.returnPressed.connect(self.accept)
        layout.addWidget(self.entry)

        sec_btns_layout = QVBoxLayout()
        sec_btns_layout.setSpacing(10)

        self.quest_mode_btn = QPushButton(self.texts.get("quest_mode", "Misiones de Discord (Múltiples Juegos)"))
        self.quest_mode_btn.setObjectName("secondary")
        self.quest_mode_btn.setAutoDefault(False)
        self.quest_mode_btn.clicked.connect(self.on_quest_mode_clicked)
        self.quest_mode_btn.setStyleSheet("padding: 10px; font-size: 13px;")
        sec_btns_layout.addWidget(self.quest_mode_btn)

        self.orig_update_text = self.texts.get("update_list", "Actualizar base de datos de juegos")
        self.update_list_btn = QPushButton(self.orig_update_text)
        self.update_list_btn.setObjectName("secondary")
        self.update_list_btn.setAutoDefault(False)
        self.update_list_btn.clicked.connect(self.on_update_list_clicked)
        self.update_list_btn.setStyleSheet("padding: 8px; font-size: 13px;")
        sec_btns_layout.addWidget(self.update_list_btn)

        layout.addLayout(sec_btns_layout)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        self.ok_btn = QPushButton(self.texts.get("ok", "OK"))
        self.ok_btn.setDefault(True)
        self.cancel_btn = QPushButton(self.texts.get("cancel", "Cancel"))
        self.cancel_btn.setObjectName("secondary")

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

        self._dl_progress.connect(self.update_download_progress)
        self._dl_done.connect(self._on_async_update_done)

    def done(self, result):
        self._closed = True
        if self._bound_pm is not None:
            self._bound_pm._suppress_download_dialog = False
            try:
                self._bound_pm.download_progress.disconnect(self._forward_pm_progress)
            except Exception:
                pass
        super().done(result)

    def get_game_name(self):
        return self.entry.text()

    def is_quest_mode(self):
        return False

    def on_quest_mode_clicked(self):
        self.quest_mode_requested.emit()

    def on_update_list_clicked(self):
        self.update_list_requested.emit()

    def _forward_pm_progress(self, current: int, total: int):
        if self._closed:
            return
        try:
            self._dl_progress.emit(current, total)
        except RuntimeError:
            pass

    def bind_discord_update(self, presence_manager, on_finished=None):
        """Conecta la actualización del catálogo de Discord en segundo plano sin bloquear la UI."""
        self._bound_pm = presence_manager
        self._update_callback = on_finished

        def start_async_update():
            if self._is_updating or self._closed:
                return
            self._is_updating = True
            self.set_updating(True)
            presence_manager._suppress_download_dialog = True
            presence_manager.download_progress.connect(self._forward_pm_progress)

            def worker():
                apps = None
                try:
                    apps = presence_manager._fetch_discord_apps_cached(force_download=True)
                except Exception as exc:
                    logger.error(f"Error actualizando lista de Discord: {exc}")
                finally:
                    presence_manager._suppress_download_dialog = False
                    try:
                        presence_manager.download_progress.disconnect(self._forward_pm_progress)
                    except Exception:
                        pass
                if not self._closed:
                    try:
                        self._dl_done.emit(bool(apps), len(apps) if apps else 0)
                    except RuntimeError:
                        pass

            threading.Thread(target=worker, daemon=True).start()

        self.update_list_requested.connect(start_async_update)

    def _on_async_update_done(self, success: bool, count: int):
        self._is_updating = False
        if self._closed:
            return
        self.set_update_result(success, count)
        if callable(self._update_callback):
            self._update_callback(success, count)

    def set_updating(self, is_updating: bool):
        if is_updating:
            self.update_list_btn.setEnabled(False)
            downloading_str = self.texts.get("downloading", "Descargando...")
            self.update_list_btn.setText(f" {downloading_str}")
        else:
            self.update_list_btn.setEnabled(True)
            self.update_list_btn.setText(self.orig_update_text)

    def update_download_progress(self, current: int, total: int):
        if current == -1 and total == -1:
            return
        downloading_str = self.texts.get("downloading", "Descargando...")
        if total > 0 and current > 0:
            def fmt(sz):
                if sz < 1024 * 1024:
                    return f"{sz / 1024:.1f} KB"
                return f"{sz / 1024 / 1024:.1f} MB"
            self.update_list_btn.setText(f" {downloading_str} ({fmt(current)} / {fmt(total)})")
        else:
            self.update_list_btn.setText(f" {downloading_str}")

    def _reset_update_btn_text(self):
        if not self._closed and not self._is_updating:
            self.update_list_btn.setText(self.orig_update_text)

    def set_update_result(self, success: bool, count: int = 0):
        self.update_list_btn.setEnabled(True)
        if success:
            success_text = self.texts.get("updated_success", "¡Base de datos actualizada!")
            msg = f"✅ {success_text} ({count} apps)" if count else f"✅ {success_text}"
            self.update_list_btn.setText(msg)
        else:
            err_text = self.texts.get("update_error", "Error al actualizar")
            self.update_list_btn.setText(f"❌ {err_text}")

        QTimer.singleShot(4000, self._reset_update_btn_text)


class MatchSelectionDialog(QDialog):
    def __init__(self, game_key, candidates, parent=None, texts=None):
        super().__init__(parent)
        self.texts = TEXTS if texts is None else texts

        title_text = self.texts.get("match_title", "Matches for: {busqueda}").replace("{busqueda}", game_key)
        self.setWindowTitle(title_text)
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "geforce.ico")))
        self.setMinimumWidth(540)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        self.setStyleSheet(GAMING_STYLESHEET)

        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 15)
        layout.setSpacing(15)

        from PyQt5.QtWidgets import QTableWidget, QAbstractItemView, QHeaderView
        
        self.table_widget = QTableWidget(0, 3)
        self.table_widget.setHorizontalHeaderLabels([
            self.texts.get("match_col_name", "Name"),
            self.texts.get("match_col_score", "Match"),
            self.texts.get("match_col_quests", "Discord Quests")
        ])
        
        self.table_widget.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table_widget.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table_widget.verticalHeader().setVisible(False)
        self.table_widget.horizontalHeader().setStretchLastSection(False)
        self.table_widget.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_widget.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_widget.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)

        self.table_widget.setStyleSheet(GAMING_STYLESHEET + """
            QTableWidget {
                background: #131416;
                border: 1px solid #1f2428;
                border-radius: 8px;
                color: #cfcfcf;
                gridline-color: #2c2f33;
            }
            QHeaderView::section {
                background-color: #1a1b1d;
                color: #ffffff;
                font-weight: bold;
                padding: 4px;
                border: 1px solid #2c2f33;
            }
            QTableWidget::item {
                padding: 4px;
            }
            QTableWidget::item:selected {
                background-color: #00e676;
                color: #0e0f11;
                font-weight: bold;
            }
        """)

        layout.addWidget(self.table_widget)

        btn_layout = QHBoxLayout()

        self.confirm_btn = QPushButton(self.texts.get("confirm", "Confirm"))
        self.confirm_btn.clicked.connect(self.on_confirm)

        self.ignore_btn = QPushButton(self.texts.get("ignore", "Ignore"))
        self.ignore_btn.setObjectName("secondary")
        self.ignore_btn.clicked.connect(self.reject)

        btn_layout.addWidget(self.confirm_btn)
        btn_layout.addWidget(self.ignore_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)
        self.set_candidates(candidates)

    def set_candidates(self, candidates):
        from PyQt5.QtWidgets import QTableWidgetItem

        self.candidates = candidates
        self.selected_match = None
        self.table_widget.clearContents()
        self.table_widget.setCurrentCell(-1, -1)
        self.table_widget.setRowCount(len(candidates))
        self.confirm_btn.setEnabled(bool(candidates))
        for row, c in enumerate(candidates):
            name_item = QTableWidgetItem(c['name'])
            score_item = QTableWidgetItem(f"{c['score'] * 100:.1f}%")
            score_item.setTextAlignment(Qt.AlignCenter)
            
            has_id = bool(c.get('id'))
            has_exe = bool(c.get('exe'))
            eligible = has_id and has_exe
            quests_str = "✅" if eligible else "❌"
            quests_item = QTableWidgetItem(quests_str)
            quests_item.setTextAlignment(Qt.AlignCenter)
            
            self.table_widget.setItem(row, 0, name_item)
            self.table_widget.setItem(row, 1, score_item)
            self.table_widget.setItem(row, 2, quests_item)

    def on_confirm(self):
        row = self.table_widget.currentRow()
        if row >= 0:
            self.selected_match = self.candidates[row]
            self.accept()
        else:
            GamingMessageBox.show_warning(
                self,
                self.texts.get("selection_required", "Selection required"),
                self.texts.get("selection_required_msg", "Please select an option from the list.")
            )


class GameCorrectionDialog(MatchSelectionDialog):
    search_finished = pyqtSignal(list)

    def __init__(self, game_key, search_games, texts):
        super().__init__(game_key, [], texts=texts)
        self.search_games = search_games
        self.setWindowTitle(texts.get("game_correction_title", "Choose the correct game"))
        self.confirm_btn.setText(texts.get("game_correction_save", "Save selection"))
        self.confirm_btn.setAutoDefault(False)
        self.ignore_btn.setText(texts.get("cancel", "Cancel"))
        self.ignore_btn.setAutoDefault(False)

        source_label = QLabel(texts.get("game_correction_detected", "GeForce NOW detected: {game}").format(game=game_key))
        source_label.setTextFormat(Qt.PlainText)
        source_label.setWordWrap(True)
        self.layout().insertWidget(0, source_label)

        search_layout = QHBoxLayout()
        self.search_entry = QLineEdit(game_key, self)
        self.search_entry.setPlaceholderText(texts.get("game_correction_search_hint", "Game name"))
        self.search_entry.returnPressed.connect(self.start_search)
        self.search_entry.textEdited.connect(self.clear_results)
        search_layout.addWidget(self.search_entry)

        self.search_button = QPushButton(texts.get("game_correction_search", "Search"))
        self.search_button.setAutoDefault(False)
        self.search_button.clicked.connect(self.start_search)
        search_layout.addWidget(self.search_button)

        self.refresh_button = QPushButton(texts.get("update_list", "Update games database"))
        self.refresh_button.setObjectName("secondary")
        self.refresh_button.setAutoDefault(False)
        self.refresh_button.clicked.connect(lambda: self.start_search(refresh=True))
        search_layout.addWidget(self.refresh_button)
        self.layout().insertLayout(1, search_layout)

        self.search_status = QLabel()
        self.search_status.setWordWrap(True)
        self.layout().insertWidget(2, self.search_status)
        self.search_finished.connect(self.show_results)
        self.search_entry.setFocus()
        self.search_entry.selectAll()
        self.start_search()

    def clear_results(self):
        self.set_candidates([])
        self.search_status.clear()

    def start_search(self, refresh=False):
        query = self.search_entry.text().strip()
        if not query or not self.search_entry.isEnabled():
            return

        self.set_candidates([])
        self.search_status.setText(self.texts.get("game_correction_searching", "Searching for games…"))
        for widget in (self.search_entry, self.search_button, self.refresh_button):
            widget.setEnabled(False)

        def run_search():
            try:
                candidates = self.search_games(query, refresh)
            except Exception:
                logger.exception("Game correction search failed")
                candidates = []
            self.search_finished.emit(candidates)

        threading.Thread(target=run_search, daemon=True).start()

    def show_results(self, candidates):
        self.set_candidates(candidates)
        self.search_status.setText("" if candidates else self.texts.get(
            "game_correction_no_results", "No games found. Try another name or update the games database."
        ))
        for widget in (self.search_entry, self.search_button, self.refresh_button):
            widget.setEnabled(True)
        self.search_entry.setFocus()


class ExecutableSelectionDialog(QDialog):
    """Permite elegir qué ejecutable de Discord usar cuando un juego tiene varios."""
    def __init__(self, game_name, executables, parent=None, texts=None):
        super().__init__(parent)
        self.texts = TEXTS if texts is None else texts
        self.executables = executables or []
        self.selected_exe = None

        self.setWindowTitle(f"Seleccionar ejecutable - {game_name}")
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "geforce.ico")))
        self.setMinimumWidth(520)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setStyleSheet(GAMING_STYLESHEET)

        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 15)
        layout.setSpacing(12)

        info_lbl = QLabel(
            f"<b>{game_name}</b> tiene varios ejecutables registrados en Discord.<br>"
            "El primero suele ser el recomendado (no launcher). Si Discord no detecta la Quest, prueba otro:"
        )
        info_lbl.setWordWrap(True)
        layout.addWidget(info_lbl)

        from PyQt5.QtWidgets import QTableWidget, QTableWidgetItem, QAbstractItemView, QHeaderView

        self.table = QTableWidget(len(self.executables), 3)
        self.table.setHorizontalHeaderLabels(["Ejecutable", "OS", "Tipo"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setStyleSheet(GAMING_STYLESHEET + """
            QTableWidget {
                background: #131416;
                border: 1px solid #1f2428;
                border-radius: 8px;
                color: #cfcfcf;
                gridline-color: #2c2f33;
            }
            QHeaderView::section {
                background-color: #1a1b1d;
                color: #ffffff;
                font-weight: bold;
                padding: 4px;
                border: 1px solid #2c2f33;
            }
            QTableWidget::item {
                padding: 4px;
            }
            QTableWidget::item:selected {
                background-color: #00e676;
                color: #0e0f11;
                font-weight: bold;
            }
        """)

        for row, exe_info in enumerate(self.executables):
            if isinstance(exe_info, dict):
                exe_name = exe_info.get("name", "")
                exe_os = exe_info.get("os", "")
                is_launcher = bool(exe_info.get("is_launcher", False))
            else:
                exe_name = str(exe_info)
                exe_os = ""
                is_launcher = False

            name_item = QTableWidgetItem(exe_name)
            os_item = QTableWidgetItem(exe_os)
            os_item.setTextAlignment(Qt.AlignCenter)
            type_item = QTableWidgetItem("Launcher" if is_launcher else "Juego")
            type_item.setTextAlignment(Qt.AlignCenter)

            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, os_item)
            self.table.setItem(row, 2, type_item)

        if self.executables:
            self.table.selectRow(0)

        self.table.cellDoubleClicked.connect(lambda _r, _c: self.on_confirm())
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        confirm_btn = QPushButton(self.texts.get("confirm", "Confirm"))
        confirm_btn.setDefault(True)
        confirm_btn.clicked.connect(self.on_confirm)

        cancel_btn = QPushButton(self.texts.get("cancel", "Cancel"))
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)

        btn_layout.addWidget(confirm_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def on_confirm(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.executables):
            item = self.executables[row]
            self.selected_exe = item.get("name") if isinstance(item, dict) else str(item)
            self.accept()
        else:
            GamingMessageBox.show_warning(
                self,
                self.texts.get("selection_required", "Selection required"),
                self.texts.get("selection_required_msg", "Please select an option from the list.")
            )
