# Building Dungeons Designer

How to make `DungeonsDesigner.exe` from this source, and what the program does, for anyone checking the download.

## Tools

- Windows 11, 64-bit
- [Python](https://www.python.org/downloads/) 3.13.15, 64-bit. Tick **Add python.exe to PATH** when installing
- [Git](https://git-scm.com/), or **Code > Download ZIP** on GitHub
- PyInstaller 6.22.3 and pywebview 6.2.1, with the versions below

## Build the .exe

In PowerShell:

```powershell
git clone https://github.com/DubiousDuo/DungeonsDesigner.git
cd DungeonsDesigner
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pyinstaller==6.22.3 pyinstaller-hooks-contrib==2026.11 pywebview==6.2.1 pythonnet==3.2.1 clr_loader==0.3.1 cffi==2.1.1 pycparser==3.12 bottle==0.13.5 proxy_tools==0.1.0 typing_extensions==4.16.0 altgraph==0.17.5 packaging==26.4 pefile==2024.8.26 pywin32-ctypes==0.2.3 setuptools==84.2.1
.\build.bat
```

If PowerShell will not run `Activate.ps1`, use a Command Prompt and `.venv\Scripts\activate.bat` instead.

The result is `dist\DungeonsDesigner.exe` (a copy is also put next to `build.bat`).

The program is the Python in `Editor\`, packed with its web page (`Editor\web`) into one file by PyInstaller.

## Build RewardFix.dll (the one compiled part)

The .exe carries `Editor\gamemod\RewardFix\main.dll`, built from `Native\RewardFix\fix.cpp`. To build it yourself
you need Visual Studio 2022 Community with **Desktop development with C++** (made with MSVC 14.44.35207):

```powershell
.\Native\RewardFix\build.bat
```

The result is `Native\RewardFix\main.dll`. To put your own build in the .exe, copy it over
`Editor\gamemod\RewardFix\main.dll` before running the root `build.bat`. A line saying `vswhere.exe` is not recognized
can be ignored.

A rebuild of the DLL had the same program code as the shipped one; 6 bytes of time stamps differed, so its SHA-256 will
not match. The shipped DLL's SHA-256 is in [Native/RewardFix/README.md](Native/RewardFix/README.md).

## Comparing with the released file

The released `DungeonsDesigner.exe` has SHA-256:

`2AC53E09572838AB71E8437B6F2B773B156278FFFF6D933964768190E2F691FE`

A build of your own will **not** have the same SHA-256: PyInstaller stores times in the file, and Git may change line
endings on checkout. To compare what is inside, unpack both with `pyi-archive_viewer` (it comes with PyInstaller).

Checked on 2026-12-25: a build from a clean copy of this source held the same parts as the released file, with the same
contents apart from build times. One part is only in the released file: `web\guide.md`, the text behind the **Guide** button.

## Why a scanner may flag it

- It is an unsigned, one-file PyInstaller program, which unpacks itself to a temporary folder when run. Some scanners
  flag that packaging whatever is inside.
- It carries `RewardFix.dll`, which is loaded into the game by UE4SS. It sets CPU hardware breakpoints on the game's
  threads so that a custom map can give an end reward. It does not change the game's code or files. Details and source:
  [Native/RewardFix](Native/RewardFix).

## What it does on your PC

- Serves its editor page on `127.0.0.1` only (this PC), and shows it in an Edge WebView2 window.
- Makes no connections to the internet.
- Reads the game's `.pak` files and unpacks them beside the program (the folder can be changed), using the AES key you give it. The key is saved in
  `settings.json` beside the program and is not sent anywhere.
- Writes mod files into the game: `.pak` files in `Paks\~mods`, and, for a map of its own, the CustomRealms script and
  RewardFix into UE4SS's `Mods` folder. **Uninstall mod** removes them.
