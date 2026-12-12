import os
import psutil
import subprocess
import logging
import json
import sys
from pathlib import Path
from typing import Optional
from src.core.utils import get_lang_from_registry, load_locale, save_json

try:
    LANG = get_lang_from_registry()
    TEXTS = load_locale(LANG)
except Exception:
    LANG = os.getenv('GEFORCE_LANG', 'en')
    TEXTS = load_locale(LANG)

logger = logging.getLogger('geforce_presence')

class AppLauncher:
    @staticmethod
    def find_geforce_now() -> Optional[str]:
        if sys.platform == "win32":
            possible = [
                Path(os.getenv("LOCALAPPDATA", "")) / "NVIDIA Corporation" / "GeForceNOW" / "CEF" / "GeForceNOW.exe"
            ]
            for p in possible:
                if p.exists():
                    return str(p)
        elif sys.platform == "darwin":
            p = Path("/Applications/GeForceNOW.app")
            if p.exists():
                return str(p)
        return None

    @staticmethod
    def _is_process_running_by_name(target_name: str) -> bool:
        try:
            for proc in psutil.process_iter(attrs=['name']):
                name = (proc.info.get('name') or "").lower()
                if name == target_name.lower() or target_name.lower() in name:
                    return True
        except Exception:
            pass
        return False

    @staticmethod
    def is_geforce_now_running() -> bool:
        if sys.platform == "win32":
            return AppLauncher._is_process_running_by_name("GeForceNOW.exe")
        return AppLauncher._is_process_running_by_name("GeForceNOW") or (
            sys.platform == "darwin" and AppLauncher._is_process_running_by_name("GeForce NOW")
        )

    @staticmethod
    def _geforce_now_rich_presence_paths() -> tuple[Path, Path]:
        root = Path(os.environ["LOCALAPPDATA"]) / "NVIDIA Corporation" / "GeForceNOW"
        return root / "sharedstorage.json", root / "CEF" / "cef" / "GeForceNOW" / "Discord.dll"

    @staticmethod
    def _read_geforce_now_settings(config_path: Path) -> dict:
        data = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.setdefault("appSettingsConfig", {}), dict):
            raise ValueError("Invalid GeForce NOW settings")
        return data

    @staticmethod
    def needs_rich_presence_setup() -> bool:
        if sys.platform != "win32" or not os.environ.get("LOCALAPPDATA"):
            return False
        config_path, dll_path = AppLauncher._geforce_now_rich_presence_paths()
        try:
            if dll_path.is_file():
                return True
            if config_path.is_file():
                settings = AppLauncher._read_geforce_now_settings(config_path)["appSettingsConfig"]
                return settings.get("discordRpEnabled") is not False
        except (OSError, ValueError) as exc:
            logger.warning("Could not inspect GeForce NOW settings: %s", exc)
        return False

    @staticmethod
    def prepare_geforce_now() -> bool:
        if sys.platform != "win32" or not os.environ.get("LOCALAPPDATA"):
            return True
        if AppLauncher.is_geforce_now_running():
            return False

        config_path, dll_path = AppLauncher._geforce_now_rich_presence_paths()
        success = True
        try:
            if config_path.is_file():
                data = AppLauncher._read_geforce_now_settings(config_path)
                settings = data["appSettingsConfig"]
                if settings.get("discordRpEnabled") is not False:
                    settings["discordRpEnabled"] = False
                    success = save_json(data, config_path)
        except (OSError, ValueError) as exc:
            logger.error("Could not update GeForce NOW settings: %s", exc)
            success = False

        try:
            if dll_path.is_file():
                dll_path.replace(dll_path.with_suffix(".dll.disabled"))
        except OSError as exc:
            logger.error("Could not disable GeForce NOW's native Discord integration: %s", exc)
            success = False
        return success

    @staticmethod
    def _open_geforce_now(path: str) -> bool:
        logger.info(TEXTS.get("launching", "🚀 Launching GeForce NOW..."))
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-a", path])
            else:
                subprocess.Popen([path])
            return True
        except OSError as exc:
            logger.error("Could not launch GeForce NOW: %s", exc)
            return False

    @staticmethod
    def launch_geforce_now() -> bool:
        if AppLauncher.is_geforce_now_running():
            logger.info(TEXTS.get("already_running", "💡 GeForce NOW is already running"))
            return True

        path = AppLauncher.find_geforce_now()
        if not path:
            logger.error(TEXTS.get("geforce_not_found", "GeForce NOW not found in the default installation path."))
            return False
        AppLauncher.prepare_geforce_now()
        if AppLauncher.is_geforce_now_running():
            return True
        return AppLauncher._open_geforce_now(path)

    @staticmethod
    def restart_geforce_now() -> bool:
        if sys.platform != "win32":
            return False
        if not AppLauncher.needs_rich_presence_setup():
            return AppLauncher.launch_geforce_now()
        path = AppLauncher.find_geforce_now()
        if not path:
            return False

        processes = []
        try:
            for proc in psutil.process_iter(attrs=["name"]):
                if (proc.info.get("name") or "").lower() == "geforcenow.exe":
                    try:
                        proc.kill()
                        processes.append(proc)
                    except psutil.NoSuchProcess:
                        continue
            _, running = psutil.wait_procs(processes, timeout=3)
            if running or AppLauncher.is_geforce_now_running():
                logger.warning("GeForce NOW did not exit after the restart request")
                return False
        except psutil.Error as exc:
            logger.error("Could not close GeForce NOW: %s", exc)
            return False

        prepared = AppLauncher.prepare_geforce_now()
        return (AppLauncher.is_geforce_now_running() or AppLauncher._open_geforce_now(path)) and prepared

    @staticmethod
    def find_discord() -> Optional[str]:
        if sys.platform == "win32":
            p = Path(os.getenv("LOCALAPPDATA", "")) / "Discord" / "Update.exe"
            if p.exists():
                return str(p)
        elif sys.platform == "darwin":
            p = Path("/Applications/Discord.app")
            if p.exists():
                return str(p)
        return None

    @staticmethod
    def launch_discord():
        for proc in psutil.process_iter(attrs=['name']):
            name = (proc.info.get('name') or "").lower()
            if "discord" in name and "update" not in name:
                logger.info(TEXTS.get("already_running_discord", "💡 Discord ya está en ejecución"))
                return
        updater = AppLauncher.find_discord()
        if updater:
            logger.info(TEXTS.get("launching_discord", "🚀 Iniciando Discord..."))
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-a", updater])
            else:
                subprocess.Popen([updater, "--processStart", "Discord.exe"])
        else:
            logger.warning("⚠️ No se encontró Discord instalado en la ruta por defecto.")
