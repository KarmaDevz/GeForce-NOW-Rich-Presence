import logging
import shutil
import threading
from pathlib import Path

from src.core.utils import (
    CONFIG_DIR,
    USER_DATA_DIR,
    download_from_github,
    get_lang_from_registry,
    load_locale,
    safe_json_load,
    save_json,
    validate_games_config,
)


TEXTS = load_locale(get_lang_from_registry())
logger = logging.getLogger('geforce_presence')
CATALOG_FILENAME = "games_config_merged.json"
CATALOG_BACKUP_FILENAME = "games_config_merged_backup.json"


class ConfigManager:
    def __init__(self, config_path_file: Path):
        self.config_path_file = Path(config_path_file)
        self.games_config_path = CONFIG_DIR / CATALOG_FILENAME
        self.games_config = {}
        self._bundled_games = {}
        self._catalog_additions = {}
        self._game_overrides = {}
        self._game_mappings_readable = True
        self._games_lock = threading.Lock()
        self.game_mappings_path = USER_DATA_DIR / "game_mappings.json"

        self.app_settings = {
            "start_with_windows": False,
            "start_gfn_on_launch": True,
            "start_discord_on_launch": False,
            "get_cookie_on_launch": False,
            "show_lobby_status": True,
        }
        self.app_settings_path = USER_DATA_DIR / "app_settings.json"
        self._load_app_settings()
        self.verify_games_config()
        self._load_game_mappings()
        logger.info(TEXTS.get("games_loaded", "Juegos cargados: {count}").format(count=len(self.games_config)))

    def _load_app_settings(self):
        if not self.app_settings_path.exists():
            legacy_path = CONFIG_DIR / "app_settings.json"
            if legacy_path.exists():
                try:
                    shutil.copy2(legacy_path, self.app_settings_path)
                except OSError as exc:
                    logger.error("No se pudo migrar app_settings.json: %s", exc)

        if self.app_settings_path.exists():
            data = safe_json_load(self.app_settings_path)
            if isinstance(data, dict):
                self.app_settings.update(data)
        else:
            save_json(self.app_settings, self.app_settings_path)

    def verify_games_config(self) -> bool:
        recovery_path = USER_DATA_DIR / CATALOG_BACKUP_FILENAME
        for catalog_path in (
            self.games_config_path,
            recovery_path,
            CONFIG_DIR / CATALOG_BACKUP_FILENAME,
        ):
            if catalog_path.is_file():
                data = safe_json_load(catalog_path)
                if validate_games_config(data):
                    break
        else:
            data = download_from_github(CATALOG_FILENAME)
            if not validate_games_config(data):
                logger.error("No se pudo cargar el catálogo de juegos.")
                return False
            save_json(data, recovery_path)

        with self._games_lock:
            self._bundled_games = data
            self._refresh_games(dict.fromkeys((*data, *self.games_config)))
        return True

    def _load_game_mappings(self):
        if self.game_mappings_path.exists():
            data = safe_json_load(self.game_mappings_path)
            if isinstance(data, dict) and all(
                validate_games_config(data.get(key)) for key in ("catalog", "overrides")
            ):
                self._catalog_additions = data["catalog"]
                self._game_overrides = data["overrides"]
            else:
                self._game_mappings_readable = False
                logger.error("No se pudieron cargar las selecciones guardadas en %s", self.game_mappings_path)
        else:
            self._game_overrides = self._legacy_game_overrides()
            if self._game_overrides:
                self._save_game_mappings(self._catalog_additions, self._game_overrides)

        self._refresh_games(dict.fromkeys((*self._catalog_additions, *self._game_overrides)))

    def _legacy_game_overrides(self) -> dict:
        staged_dir = USER_DATA_DIR / "legacy_game_catalog"
        for directory in (staged_dir, CONFIG_DIR):
            legacy_path = directory / CATALOG_FILENAME
            baseline_path = directory / CATALOG_BACKUP_FILENAME
            if not legacy_path.is_file() or (directory == CONFIG_DIR and not baseline_path.is_file()):
                continue

            legacy = safe_json_load(legacy_path)
            if not validate_games_config(legacy):
                continue
            baseline = safe_json_load(baseline_path) if baseline_path.is_file() else None
            if not validate_games_config(baseline):
                baseline = self._bundled_games

            overrides = {}
            for game_key, entry in legacy.items():
                original = baseline.get(game_key, {})
                changes = {field: value for field, value in entry.items()
                           if field not in original or value != original[field]}
                if changes:
                    overrides[game_key] = changes
            return overrides
        return {}

    def _refresh_games(self, game_keys):
        refreshed = {}
        for game_key in game_keys:
            bundled = self._bundled_games.get(game_key, {})
            learned = self._catalog_additions.get(game_key, {})
            overrides = self._game_overrides.get(game_key, {})
            entry = dict(bundled)
            entry.update({field: value for field, value in learned.items() if not bundled.get(field)})
            entry.update(overrides)
            if entry or game_key in self._bundled_games:
                refreshed[game_key] = entry
            else:
                self.games_config.pop(game_key, None)
        self.games_config.update(refreshed)

    def _save_game_mappings(self, additions: dict, overrides: dict) -> bool:
        return self._game_mappings_readable and save_json(
            {"catalog": additions, "overrides": overrides}, self.game_mappings_path
        )

    def get_game_mapping(self):
        return self.games_config

    def has_game_override(self, game_key: str) -> bool:
        override = self._game_overrides.get(game_key, {})
        return "client_id" in override or "executable_path" in override

    def save_game_mapping(self, game_key: str, mapping: dict) -> bool:
        """Persist the fields selected by the user before making them visible to presence."""
        with self._games_lock:
            overrides = dict(self._game_overrides)
            overrides[game_key] = {**overrides.get(game_key, {}), **mapping}
            if not self._save_game_mappings(self._catalog_additions, overrides):
                return False
            self._game_overrides = overrides
            self._refresh_games((game_key,))
            return True

    def update_game_catalog(self, updates: dict) -> int:
        """Save missing details found by automatic lookup and return the number of changed games."""
        with self._games_lock:
            additions = dict(self._catalog_additions)
            changed_keys = []
            for game_key, mapping in updates.items():
                current = self.games_config.get(game_key, {})
                overrides = self._game_overrides.get(game_key, {})
                missing = {field: value for field, value in mapping.items()
                           if value and not current.get(field) and field not in overrides}
                if missing:
                    additions[game_key] = {**additions.get(game_key, {}), **missing}
                    changed_keys.append(game_key)

            if not changed_keys or not self._save_game_mappings(additions, self._game_overrides):
                return 0
            self._catalog_additions = additions
            self._refresh_games(changed_keys)
            return len(changed_keys)

    def get_setting(self, key: str, default=None):
        return self.app_settings.get(key, default)

    def set_setting(self, key: str, value):
        self.app_settings[key] = value
        save_json(self.app_settings, self.app_settings_path)
