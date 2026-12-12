<div align="center">
  <img src="assets/asset1.jpg" alt="GeForce NOW Rich Presence Banner" width="100%" style="border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.2);" />
  <br/>
  <h1>🎮 GeForce NOW Rich Presence for Discord</h1>
  <p>
    <strong>Show your real game on Discord while playing on GeForce NOW — automatically and beautifully.</strong>
  </p>
  
  [🇪🇸 Leer en Español](./README.es.md) • [🇷🇺 На русском](./README.ru.md) • [📥 Download Latest](#-installation) • [💬 Support](#-about--support)
  
  <br/>

  <a href="https://github.com/KarmaDevz/GeForce-NOW-Rich-Presence/releases/latest">
    <img src="https://img.shields.io/github/v/release/KarmaDevz/GeForce-NOW-Rich-Presence?style=for-the-badge&color=00C853&logo=github&label=Latest%20Release" alt="Latest Release"/>
  </a>
  <a href="https://github.com/KarmaDevz/GeForce-NOW-Rich-Presence/releases">
    <img src="https://img.shields.io/github/downloads/KarmaDevz/GeForce-NOW-Rich-Presence/total?style=for-the-badge&color=2962FF&logo=github&label=Downloads" alt="Total Downloads"/>
  </a>
  <img src="https://img.shields.io/badge/Platforms-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen?style=for-the-badge" alt="Supported Platforms"/>
  
</div>

---

## 🕹️ What is this?

By default, Discord only displays a generic **"Playing NVIDIA GeForce NOW"** status when you stream games. This application runs quietly in your system tray, scans your active GeForce NOW stream, matches it against a local database, and replaces it with the **actual game name, description, active party size, and matching game artwork** on your Discord profile in real time.

---

## ✨ Features

- 🔍 **Dynamic Game Detection**: Automatically tracks games running on GeForce NOW via active window parsing.
- 🎯 **Quest Mode (Discord Quests)**: Simultaneously queue and simulate multiple game instances to complete Discord Quests (each simulation runs for 16 minutes and 30 seconds before auto-closing).
- 🔑 **Steam Cookie Manager**: Integrate your Steam session (`steamLoginSecure`) to fetch deep Steam lobby details, player counts, and rich game states.
- 🛠️ **Diagnostics Hub**: Built-in, syntax-highlighted log viewer and an automatic crash reporter dialog to copy tracebacks instantly.
- 🔄 **Multi-Platform Silent Updates**: Built-in silent background updater that detects, downloads, and extracts updates dynamically for Windows, macOS, and Linux without prompt loops.
- 🚀 **Autostart Toggles**: Easily configure start-with-OS preferences directly from the system tray menu.
- 💻 **Desktop builds** for Windows, macOS, and Linux. See the platform notes below for game detection support.

---

## 📸 In Action

<div align="center">
  <img src="assets/instructions.png" width="95%" alt="Discord Rich Presence Instructions" style="border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.2);"/>
</div>

---

## ⚙️ Tray Icon Options

Access configuration and features directly from the system tray menu:

| Category | Option | Description |
| :--- | :--- | :--- |
| **Actions** | 🎮 **Force Game...** | Manually override detection and choose a specific game to display. |
| | 📊 **Sync Games** | Fetch the latest game-matching mappings database from the cloud. |
| | 👥 **Quest Mode...** | Open the Quest list panel to add, monitor, and clean up active quest game simulations. |
| **Credentials**| 🔑 **Configure Steam Cookie** | Input and validate your Steam session cookie for deeper game integration. |
| **Preferences**| ⚙️ **Autostart Preferences** | Toggle start-with-OS (Windows startup folder shortcut management). |
| | 📥 **Install Update** | Displayed only when a new version is ready to download. |
| **System** | 📝 **Herramientas de diagnóstico** | Access the live app logs viewer. |
| | ℹ️ **About** | View application information and the current version. |
| | ❌ **Exit** | Fully terminate the application and close all background processes. |

---

## 🛠️ Technology Stack & Architecture

This application is built with modern, efficient Python libraries:
* **UI Framework**: `PyQt5` for a responsive, theme-matching dark gaming style desktop client.
* **Discord Integration**: `pypresence` for low-latency Discord RPC communication.
* **Process Tracking**: `psutil` to safely monitor GeForce NOW and clean up orphaned fake/simulation executables.
* **Web APIs & Integration**: `requests` for cloud updates, sync, and Steam API validation.
* **Packaging**: `PyInstaller` for creating portable, lightweight standalone application packages.
* **CI/CD Build Pipeline**: `GitHub Actions` matrix builds to compile executables natively on Windows, macOS, and Linux runners.

---

## 📥 Installation

### Windows
1. Download the `GeForcePresenceSetupv*.exe` installer or `GeForceNOWRichPresence-Portable-x64.zip` from the [Releases page](https://github.com/KarmaDevz/GeForce-NOW-Rich-Presence/releases/latest).
2. Run the installer or extract the portable ZIP and launch `GeForceNOWRichPresence.exe`. It will appear in the system tray.

### macOS
1. In **About This Mac**, check the chip or processor. Download `GeForceNOWRichPresence-Darwin-arm64.zip` for Apple Silicon or `GeForceNOWRichPresence-Darwin-x86_64.zip` for Intel from Releases when available.
2. Extract the ZIP, move `GeForceNOWRichPresence.app` to Applications, and open it from Finder. The icon appears in the menu bar.
3. GeForce NOW window detection uses System Events. If prompted, allow the app in **System Settings → Privacy & Security → Automation** and enable it in **Accessibility**. macOS controls these permissions separately from app notarization.

The old macOS archive requires a one-time manual upgrade to the `.app` package. If a release has no Darwin ZIP, its macOS build is available from source. GitHub Actions publishes the Darwin ZIPs to Releases once they have been signed and notarized.

### Linux
1. Download `GeForceNOWRichPresence-Linux-x64.tgz`, built on Ubuntu 24.04 for x86-64.
2. Extract the archive and run `./GeForceNOWRichPresence` from the extracted directory. The desktop must support system tray icons.
3. Automatic detection uses `xprop` (`x11-utils` on Ubuntu) with the official NVIDIA GeForce NOW client on X11. It also works with windows exposed to XWayland. Browser sessions and native Wayland windows are outside this detection path. [NVIDIA Linux client](https://www.nvidia.com/en-us/geforce-now/download/)

### Keeping game selections when upgrading

For the first upgrade from an older portable Windows, macOS, or Linux build, keep the old installation folder until you have moved its data. Copy `games_config_merged.json` and `games_config_merged_backup.json`, when present, from its `_internal/config` or `config` folder into `legacy_game_catalog` under the app's user data directory before starting the new version. The Windows installer handles this step for existing installed copies.

| Platform | User data directory |
| --- | --- |
| Windows | `%APPDATA%\geforce_presence` |
| macOS | `~/Library/Application Support/geforce_presence` |
| Linux | `~/.config/geforce_presence` |

After migration, the app reads and writes your selections in `game_mappings.json` in that directory. Updating the executable or bundled game catalog preserves this file.

### Signing macOS builds in GitHub Actions

Set the following repository Actions secrets to let the workflow sign and notarize macOS release assets. Export the Developer ID Application certificate together with its private key. [Apple notarization guide](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/)

| Secret | Value |
| --- | --- |
| `MACOS_CERTIFICATE_P12` | Base64-encoded Developer ID Application `.p12` |
| `MACOS_CERTIFICATE_PASSWORD` | Password used when exporting the `.p12` |
| `MACOS_APPLE_ID` | Apple Account used for notarization |
| `MACOS_TEAM_ID` | Apple Developer Team ID |
| `MACOS_APP_PASSWORD` | App-specific password for that Apple Account |

Run **Build and Release** from the Actions tab to generate CI artifacts and confirm the packaged apps start on both architectures. Without the signing certificate, the workflow keeps macOS ZIPs as CI artifacts and publishes the other platforms normally. Marking a version tag publishes the release artifacts.

---

## 💻 Local Compilation & Development

If you want to run the project from source or compile it locally:

### 1. Requirements
* Python 3.12+
* Google Chrome, Microsoft Edge, or a supported browser (for cookies extraction)

### 2. Setup Virtual Environment
```bash
# Clone the repository
git clone https://github.com/KarmaDevz/GeForce-NOW-Rich-Presence.git
cd GeForce-NOW-Rich-Presence

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
pip install pyinstaller
```

### 3. Run from Source
```bash
python -m src.GeForceNOWRichPresence
```

### 4. Compile Locally
To compile the standalone package with PyInstaller:
```bash
pyinstaller --clean --noconfirm GeForceNOWRichPresence.spec
```
The compiled output will be generated inside the `dist/GeForceNOWRichPresence/` folder.

---

## 💬 About & Support

Created by [**KarmaDevz**](https://github.com/KarmaDevz) to bridge the gap between cloud gaming and Discord profiles.

⭐️ **Love the project?** Give us a star on GitHub! It helps visibility a lot!

<div align="center">
  <a href="https://github.com/KarmaDevz/GeForce-NOW-Rich-Presence/releases/latest">
    <img src="https://img.shields.io/badge/Download%20Now%20➡️-1B5E20?style=for-the-badge&logo=nvidia&logoColor=white" alt="Download now"/>
  </a>
  <a href="https://paypal.me/KarmaDevz" target="_blank">
    <img src="https://img.shields.io/badge/💖%20Sponsor%20this%20Project-0070ba?style=for-the-badge&logo=paypal&logoColor=white" alt="Paypal Donations">
  </a>
</div>

<br/>

<div align="center">
  <h3>🆘 Need Support?</h3>
  <p>Join the official <strong>GeForce NOW by Digevo</strong> Discord server to get help and chat with the community!</p>
  <a href="https://discord.gg/geforce-now-by-digevo-1412524071878525050">
    <img src="https://img.shields.io/badge/Join%20Discord%20Server-2962FF?style=for-the-badge&logo=discord&logoColor=white" alt="GeForce NOW by Digevo"/>
  </a>
</div>
