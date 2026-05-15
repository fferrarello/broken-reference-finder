# 🔍 Broken Reference Finder & Health Bridge

A powerful, cross-platform pipeline tool designed to detect and fix broken references, textures, and naming convention issues across **Autodesk Maya** and **Unreal Engine**.

![Main Dashboard](https://img.shields.io/badge/Status-Active-brightgreen)
![Python](https://img.shields.io/badge/Python-3.9+-blue)
![Maya](https://img.shields.io/badge/Maya-2022+-orange)
![Unreal Engine](https://img.shields.io/badge/Unreal_Engine-5.0+-white)

## 🚀 Overview

The **Broken Reference Finder** acts as a "Health Bridge" between your DCC applications and Game Engine. It provides a unified web-based dashboard to scan your production files and scenes for common issues that break pipelines, such as missing files, incorrect naming, and long paths.

## ✨ Key Features

### 🟦 Maya Integration
- **Live Scene Scan**: Analyzes the active Maya scene for broken references and textures.
- **Standalone `.ma` Scan**: Parses Maya ASCII files via regex without needing to open Maya.
- **Naming Enforcement**: Automatically detects nodes that violate naming conventions (e.g., `geo_`, `jnt_`).
- **Automated Fixes**: Rename nodes and relink textures directly from the dashboard.

### 🟥 Unreal Engine Integration
- **Asset Registry Scan**: Scans the `/Game` folder for naming convention violations (`SM_`, `T_`, etc.).
- **Scene Actor Scan**: Identifies actors in the current level with improper labels.
- **Redirector Cleanup**: Automatically runs "Fix Up Redirectors" after renaming assets to prevent ghost files.
- **Path Length Validation**: Detects files exceeding the Windows path limit (260 chars) which often cause sync errors.

### 🌐 Central Dashboard
- **Web Interface**: A clean, modern UI to manage all connected instances of Maya and Unreal.
- **Real-time Communication**: Uses lightweight HTTP servers (Bridges) to communicate between the dashboard and the applications.

## 🛠 Architecture

The project is divided into several "Bridges" that communicate via HTTP:

| Component | Port | Description |
|-----------|------|-------------|
| **Standalone Bridge** | `8000` | Handles offline file parsing (`.ma`, Unreal project folders). |
| **Maya Bridge** | `8001` | Interacts with a live Maya session via `maya.cmds`. |
| **Unreal Bridge** | `8003` | Interacts with Unreal Engine via the `unreal` Python API. |
| **Web App** | - | The frontend dashboard (`index.html`) that aggregates all data. |

## 📦 Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/fferrarello/broken-reference-finder.git
   cd broken-reference-finder
   ```

2. **Python Dependencies**:
   The bridges use standard libraries, but `bridge.py` (optional example) requires Flask:
   ```bash
   pip install flask
   ```

## 🎮 How to Use

### 1. In Maya
- Open Maya.
- Run the `maya_launcher.py` script in the Maya Script Editor (Python tab):
  ```python
  exec(open(r"C:/path/to/broken-reference-finder/maya_launcher.py").read())
  ```
- This will start the bridge on port `8001` and automatically open the **Health Bridge Dashboard** in your browser.

### 2. In Unreal Engine
- Enable the **Python Editor Script Plugin** in Unreal.
- Run `unreal_launcher.py` from the Python console or via the "Execute Python Script" menu.
- The bridge will start on port `8003`.

### 3. Standalone Mode
- If you want to scan files without opening the software, run:
  ```bash
  python standalone_bridge.py
  ```
- Navigate to `web_app/index.html` to start scanning.

## 📜 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

**Developed for Technical Art Pipelines.**
*Ensuring your assets stay linked and your project stays clean.*