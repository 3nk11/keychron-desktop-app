# Changelog

## 1.1.1

- Keychron server problems: if launcher.keychron.com fails to serve the
  launcher's data (translations, keyboard definitions, the product API), the
  app now uses its saved offline copy instead and shows a **Keychron server
  issue** label. Before, the launcher showed raw translation keys and got
  stuck on "connecting". Reported by @DEX-zha in #1.

## 1.1.0

- Offline use: a copy of Keychron's launcher is saved while online, and the
  app runs from it without internet (**Offline** label in the title bar).
- Keychron updates: the last 3 Keychron versions are kept and can be chosen in
  the flyout; the tray says when Keychron publishes a new one.
- Layouts declare the page elements they need and are switched off, with a
  **Layout off** label, if Keychron's page changes under them.
- The window can't be narrower than Keychron's 1250 px keyboard-map minimum.

## 1.0.1

- The theme editor's font choice now changes the page's text (Keychron
  ignores its own font variable). New font list.

## 1.0.0

- Theme editor: colour pickers and sliders, live preview, saved as editable
  theme files.
- UI size shrinks to fit narrow windows instead of cutting content off; the
  window has a matching minimum width, including when zoomed.
- Version shown in the flyout, the tray menu and the exe's properties.
- Earlier work (unversioned): tray app, custom title bar, throttled resizing,
  themes, layouts, UI size, App feel, Appearance flyout, theme-coloured icon.
