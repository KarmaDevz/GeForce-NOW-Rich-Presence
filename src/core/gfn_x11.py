import os
import re
import shutil
import subprocess
import sys


def read_geforce_window_titles() -> list[str]:
    """Read titles for the native NVIDIA client on X11 or XWayland."""
    if not os.environ.get("DISPLAY"):
        return []
    xprop = shutil.which("xprop")
    if not xprop:
        return []

    env = os.environ.copy()
    if getattr(sys, "frozen", False):
        original_library_path = env.get("LD_LIBRARY_PATH_ORIG")
        if original_library_path is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original_library_path

    def read_properties(*args):
        try:
            result = subprocess.run(
                [xprop, *args], capture_output=True, encoding="utf-8", errors="replace", env=env, timeout=0.5,
            )
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return result.stdout if result.returncode == 0 else ""

    window_ids = re.findall(r"\b0x[0-9a-f]+\b", read_properties("-root", "_NET_CLIENT_LIST"), re.IGNORECASE)
    client_classes = {"geforcenow", "nvidiageforcenow", "comnvidiageforcenow"}
    titles = []
    for window_id in window_ids:
        raw = read_properties("-id", window_id, "WM_CLASS", "_NET_WM_NAME", "WM_NAME")
        properties = {}
        for line in raw.splitlines():
            header, separator, value = line.partition(" = ")
            if separator:
                properties[header.split("(", 1)[0]] = value

        classes = re.findall(r'"([^"\n]+)"', properties.get("WM_CLASS", ""))
        if not any(re.sub(r"[^a-z0-9]", "", name.lower()) in client_classes for name in classes):
            continue

        for key in ("_NET_WM_NAME", "WM_NAME"):
            title = properties.get(key, "").strip().strip('"').strip()
            if title:
                titles.append(re.sub(r'\\(["\\])', r'\1', title))
                break
    return titles
