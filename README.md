# Keychron Launcher tray app

An unofficial Windows desktop app for [Keychron Launcher](https://launcher.keychron.com),
the web app that configures Keychron keyboards and mice. It runs the launcher
in its own window with a tray icon, so you don't need a browser tab. It also
adds things the web version doesn't have: themes, alternative layouts, a theme
editor and offline use.

![Native layout with the Nord theme](docs/screenshots/native-nord.png)

> **Not affiliated with Keychron.** This app shows Keychron's own website
> inside a window. Everything that talks to your keyboard is Keychron's code;
> this app never touches the device itself. "Keychron" and the Keychron logo
> are trademarks of Keychron.

## Features

- **A real desktop app:** tray icon, custom title bar, closes to the tray,
  single instance, remembers its size and position, optional start with
  Windows.
- **Themes:** six built-in colour themes, plus a **theme editor** with
  colour pickers and sliders. No CSS needed, live preview.
- **Layouts:** **Native** (a flush, Windows-style sidebar), **Compact rail**
  (icon-only) and **Top tabs**, or Keychron's own.
- **UI size:** fixed text sizes instead of the website's "everything grows
  with the window" scaling. It shrinks to fit when the window is small, so
  nothing gets cut off.
- **App feel:** arrow cursor, no selectable UI text, thin scrollbars, no
  guided-tour pop-ups.
- **Offline use:** a copy of the launcher is saved while you're online. Without
  internet the app runs from it, with an **Offline** label in the title bar.
- **Survives Keychron updates:** keeps the last 3 Keychron versions so you can
  go back if an update breaks something, and switches off a layout instead of
  showing a broken page.
- The icon and title bar follow the active theme's colours.

| Compact rail + Rosé Pine | Top tabs + Midnight |
|---|---|
| ![](docs/screenshots/rail-rose-pine.png) | ![](docs/screenshots/tabs-midnight.png) |

| Appearance flyout | Theme editor |
|---|---|
| ![](docs/screenshots/appearance.png) | ![](docs/screenshots/theme-editor.png) |

## Install

Download `KeychronLauncher-<version>.exe` from the [Releases](../../releases)
page and run it. The exe is portable (about 20 MB, no installer) and uses the WebView2
runtime included with Windows 10 and 11.

Requirements: Windows 10 or 11, 64-bit.

## Using it

- **Palette button** (title bar): the Appearance flyout with theme, layout,
  UI size, App feel and Keychron version.
- **Tray icon:** left-click shows or hides the window. Right-click for Reload,
  the appearance options, Start with Windows (off by default) and Quit.
- **Closing the window** hides it to the tray; **Quit** in the tray menu exits.
  Starting the app again brings the open window to the front.
- **Pin button:** keeps the window on top.
- **Zoom:** Ctrl + mouse wheel, Ctrl +/-, Ctrl 0.
- Links outside keychron.com (tutorials, etc.) open in your browser. Exports
  and downloads open a Save As dialog.

Command-line flags: `--hidden` starts in the tray (Start with Windows uses
it); `--debug` enables DevTools (F12) and the right-click menu.

Everything the app stores is in `%LOCALAPPDATA%\KeychronTray`:

| | |
|---|---|
| `settings.json` | window placement and appearance choices |
| `themes\`, `layouts\` | theme and layout files, yours to edit |
| `offline\` | the saved copies of Keychron's launcher |
| `EBWebView\` | the WebView2 profile (the launcher's own settings) |
| `app.log` | errors |

## Customizing

### Themes

Use the theme editor (palette button › **New theme**, or the pencil on any
theme). You pick four colours (background, surface, accent, text), adjust
contrast, accent tint and secondary-text brightness, and choose a font. The
editor works out Keychron's ~40 colour settings from those and warns about
hard-to-read combinations. Editing a built-in theme makes a copy.

Themes are plain `.css` files in `%LOCALAPPDATA%\KeychronTray\themes`, so
you can also write one by hand. Keychron draws everything from CSS variables,
and a theme overrides some of them:

```css
/* @name: My Theme */
html:root.dark-theme { --bg_1: #101418; --brand_1: #7aa2f7; }
```

The active theme reloads whenever its file is saved. The
[themes README](assets/themes/README.md) lists every variable with its
default value.

### Layouts

Layouts are `.css` files in `%LOCALAPPDATA%\KeychronTray\layouts` that
restyle the page structure. The [layouts README](assets/layouts/README.md)
maps out Keychron's page and the CSS gotchas.

Built-in themes and layouts are kept up to date with the app until you edit
one. After that your version is never overwritten; delete it to get the
original back.

### UI size

Keychron's launcher sets its base font size to window width ÷ 120, like a
mobile web page, so maximizing just makes everything bigger. The app uses a
fixed size instead (Medium, 12 px, by default), and a bigger window shows more.
The chosen size is a maximum: when the window is narrow, the UI shrinks just
enough to fit, down to Keychron's own 10 px minimum. The window can't be made
narrower than about 1270 px, because below 1250 px Keychron hides the keyboard
map.

## Offline use

Whenever the launcher loads with internet, the app saves a complete copy of
it: the page, its code and images (about 15 MB), plus the definition of every
keyboard you connect. Without internet, the app starts from that copy and
shows an **Offline** label in the title bar. When the connection returns, the
label changes to **Back online · reload**.

Offline, everything that talks to the keyboard works: keymaps, lighting,
HE / Rapid Trigger, macros, key test. Firmware updates and the Help Center
need internet. A keyboard model that has never been connected while online
can't be set up offline.

The saved files are Keychron's. They stay on your machine, like a browser
cache, and are never bundled into the exe or uploaded anywhere.

## When Keychron updates their launcher

The launcher is Keychron's live website, so their updates arrive by
themselves, and device features can't break because of this app. What can
break is the styling, which depends on their page:

- **Themes** use Keychron's colour variables. If Keychron renamed them,
  themes would stop applying (nothing else breaks), and a **Theme off** label
  appears.
- **Layouts** depend on the page structure. Each layout lists the elements it
  needs (`/* @requires: ... */`), and the app checks them after every load. If
  one is missing, the layout is switched off for the session and you see
  Keychron's own layout, with a **Layout off** label. Picking the layout again
  retries it.
- **Server problems:** if keychron.com stops serving the launcher's data
  (translations, keyboard definitions), the app uses the saved copy instead
  and shows a **Keychron server issue** label. The app never contacts any
  other server for this.
- **Going back:** the last 3 Keychron versions are kept. When Keychron
  publishes a new one, the tray tells you. The flyout's **Keychron version**
  section can then keep an older one until the app catches up; a grey label
  in the title bar reminds you.

## Known limitation: picking the device after each restart

Some receivers (e.g. the Ultra-Link 8K, `3434:d028`) report no USB serial
number. Chromium (Chrome, Edge and WebView2 alike) only remembers device
permissions for devices that have one. For those, click **Connect** and pick
the device once after the app starts. Because the app stays in the tray,
that's once per reboot.

Electron-based wrappers avoid this with `setDevicePermissionHandler`.
WebView2 has no equivalent.

## Building from source

Requires Python 3.12 on Windows.

```bat
build.bat
```

This creates `.venv`, installs [requirements.txt](requirements.txt) and
PyInstaller, and writes `dist\KeychronLauncher.exe`. To run from source
instead: `.venv\Scripts\pythonw.exe keychron_tray.pyw`.

The version number lives in [version.py](version.py). It's shown in the
flyout, the tray menu and the exe's file properties. Pushing a tag like
`v1.2.0` makes the GitHub Actions workflow build the exe and attach it to a
release as `KeychronLauncher-1.2.0.exe`.

## How it works

| File | |
|---|---|
| [keychron_tray.pyw](keychron_tray.pyw) | the app: window ([pywebview](https://pywebview.flowrl.com/) + WebView2), tray ([pystray](https://github.com/moses-palmer/pystray)), settings, request routing |
| [titlebar.py](titlebar.py) | the custom title bar. Only the caption is removed (`WM_NCCALCSIZE`), so resizing, Aero Snap and the shadow stay native. Also throttles live resizing |
| [themes.py](themes.py) | theme and layout files, and the script injected into the page that applies them and reports the page's colours back |
| [assets/flyout.js](assets/flyout.js) | the Appearance flyout and theme editor, drawn inside the page in a shadow root so the page's CSS can't touch it |
| [offline.py](offline.py) | saves and serves the offline copies |
| [icons.py](icons.py) | the theme-coloured app icon |

WebView2 supports WebHID and WebUSB, so the launcher talks to the keyboard
(and flashes firmware) exactly as it does in Chrome or Edge.

## License

[MIT](LICENSE). This covers this app's code only. Keychron Launcher itself
is Keychron's.
