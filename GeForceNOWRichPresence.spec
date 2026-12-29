# -*- mode: python ; coding: utf-8 -*-
import os
import runpy
import sys

is_windows = sys.platform == 'win32'
is_macos = sys.platform == 'darwin'
codesign_identity = os.environ.get('MACOS_CODESIGN_IDENTITY') if is_macos else None
data_files = [
    ('lang', 'lang'),
    ('config/games_config_merged.json', 'config'),
    ('config/discord_apps_cache.json', 'config'),
    ('assets', 'assets'),
    ('STEAM_COOKIE.md', '.'),
]
binary_files = []
if is_windows:
    data_files.append(('tools/dumb.exe', 'tools'))
elif os.path.exists('tools/dumb'):
    binary_files.append(('tools/dumb', 'tools'))


a = Analysis(
    ['src/GeForceNOWRichPresence.py'],
    pathex=[SPECPATH],
    binaries=binary_files,
    datas=data_files,
    hiddenimports=['PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtSvg'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GeForceNOWRichPresence',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=is_windows,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=os.environ.get('MACOS_TARGET_ARCH') if is_macos else None,
    codesign_identity=codesign_identity,
    entitlements_file='packaging/macos.entitlements' if is_macos else None,
    version='version.txt' if is_windows else None,
    icon=['assets/gfn.ico'] if is_windows else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=is_windows,
    upx_exclude=[],
    name='GeForceNOWRichPresence',
)

if is_macos:
    app_version = runpy.run_path('src/version.py')['VERSION'].lstrip('v')
    app = BUNDLE(
        coll,
        name='GeForceNOWRichPresence.app',
        bundle_identifier='com.karmadevz.geforcenowrichpresence',
        version=app_version,
        info_plist={
            'CFBundleDisplayName': 'GeForce NOW Rich Presence',
            'LSUIElement': True,
            'NSAppleEventsUsageDescription': 'GeForce NOW Rich Presence reads the GeForce NOW window title to show your current game on Discord.',
        },
    )
