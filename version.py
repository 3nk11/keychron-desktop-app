"""The app's version: the one place it is defined.

Shown in the Appearance flyout, the tray menu and tooltip, and in the exe's
file properties (build.bat runs this file to write the version resource).
Keychron's own launcher (the website inside the window) has its own version,
which the flyout reads from the page.
"""

APP_VERSION = "1.1.0"


def write_version_file(path="version_info.txt"):
    """PyInstaller --version-file for the exe's Properties > Details tab."""
    nums = tuple(int(x) for x in APP_VERSION.split(".")) + (0,) * (4 - len(APP_VERSION.split(".")))
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', 'Keychron Launcher (tray app)'),
      StringStruct('ProductName', 'Keychron Launcher tray app'),
      StringStruct('FileVersion', '{APP_VERSION}'),
      StringStruct('ProductVersion', '{APP_VERSION}'),
      StringStruct('OriginalFilename', 'KeychronLauncher.exe'),
      StringStruct('Comments', 'Unofficial desktop wrapper for launcher.keychron.com')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    write_version_file()
