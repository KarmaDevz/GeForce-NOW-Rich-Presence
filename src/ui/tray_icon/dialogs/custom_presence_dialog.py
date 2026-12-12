from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import Qt
from src.core.utils import ASSETS_DIR
from src.ui.dialogs import GAMING_STYLESHEET

class CustomPresenceDialog(QDialog):
    def __init__(self, game_name, current_data, parent=None, texts=None):
        super().__init__(parent)
        texts = texts or {}
        title = texts.get("tray_sec_custom_presence", "Presencia personalizada")
        self.setWindowTitle(f"{title} · {game_name}")
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "geforce.ico")))
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setStyleSheet(GAMING_STYLESHEET)
        
        self.game_name = game_name
        self.result_data = None
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Helper to create rows
        def add_row(label_txt, widget):
            r = QVBoxLayout()
            r.setSpacing(5)
            l = QLabel(label_txt)
            r.addWidget(l)
            r.addWidget(widget)
            layout.addLayout(r)
            return widget

        self.details_edit = add_row(texts.get("custom_presence_details", "Detalles (línea 1)"), QLineEdit())
        self.details_edit.setText(str(current_data.get("details", current_data.get("custom_details")) or ""))
        self.details_edit.setClearButtonEnabled(True)

        self.state_edit = add_row(texts.get("custom_presence_state", "Estado (línea 2)"), QLineEdit())
        self.state_edit.setText(str(current_data.get("state", current_data.get("custom_state")) or ""))
        self.state_edit.setClearButtonEnabled(True)

        hide_hint = QLabel(texts.get("custom_presence_hide_line", "Borra el texto de una línea y guarda para ocultarla."))
        hide_hint.setWordWrap(True)
        layout.addWidget(hide_hint)

        # Party Size Row
        party_layout = QHBoxLayout()
        
        self.party_current = QSpinBox()
        self.party_current.setRange(0, 100)
        self.party_current.setMinimumHeight(36)
        self.party_current.setValue(current_data.get("custom_party_size_current") or 0)
        
        self.party_max = QSpinBox()
        self.party_max.setRange(0, 100)
        self.party_max.setMinimumHeight(36)
        self.party_max.setValue(current_data.get("custom_party_size_max") or 0)
        
        p_sub = QVBoxLayout()
        p_sub.addWidget(QLabel(texts.get("custom_presence_party_current", "Personas (actual)")))
        p_sub.addWidget(self.party_current)
        party_layout.addLayout(p_sub)
        
        p_sub2 = QVBoxLayout()
        p_sub2.addWidget(QLabel(texts.get("custom_presence_party_max", "Personas (máximo)")))
        p_sub2.addWidget(self.party_max)
        party_layout.addLayout(p_sub2)
        
        layout.addLayout(party_layout)
        
        party_hint = QLabel(texts.get("custom_presence_party_hint", "Usa 0 como máximo para quitar el tamaño de grupo personalizado."))
        party_hint.setWordWrap(True)
        layout.addWidget(party_hint)

        # Buttons
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton(texts.get("custom_presence_save", "Guardar"))
        self.save_btn.clicked.connect(self.on_save)
        
        self.cancel_btn = QPushButton(texts.get("cancel", "Cancelar"))
        self.cancel_btn.setObjectName("secondary")
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)
        self.adjustSize()
        self._initial_values = self._form_values()

    def _form_values(self):
        return {
            "custom_details": self.details_edit.text().strip(),
            "custom_state": self.state_edit.text().strip(),
            "custom_party_size_current": self.party_current.value(),
            "custom_party_size_max": self.party_max.value()
        }

    def on_save(self):
        self.result_data = {
            field: value for field, value in self._form_values().items()
            if value != self._initial_values[field]
        }
        self.accept()
