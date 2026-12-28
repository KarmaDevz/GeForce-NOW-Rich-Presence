import sys
import tkinter as tk
import ctypes

try:
    app_id = "NVIDIA.GeForceNOW"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
except Exception as e:
    print(f"⚠️ No se pudo establecer AppID: {e}")

title = "GeForce NOW Game"
for i, arg in enumerate(sys.argv[1:], start=1):
    if arg == "--title" and i + 1 < len(sys.argv):
        title = sys.argv[i + 1]
        break

root = tk.Tk()
root.title(title)
root.geometry("1x1+-32000+-32000")
root.overrideredirect(True)

root.mainloop()