# Keychron Launcher layouts

Each `.css` file here is a layout, which changes the structure of the page
rather than its colors (those are themes). Pick one from the palette button in
the title bar (Layout ▸) or from the tray menu. The active layout reloads live
when you save its file. Built-ins are kept up to date with the app until you
edit one; after that your version is never overwritten (delete it to get the
current original back on next start).

Layouts combine with any theme, UI size and the App feel switch.

## The page skeleton

```
.layout-container                 whole page (flex row)
├─ .layout-left                   sidebar card
│  └─ .aside-container
│     ├─ .aside-header            Keychron logo
│     ├─ .aside-body
│     │  ├─ .aside-body-top
│     │  │  ├─ .connect-wrapper   connected devices (.keymap-connected > .connected-device)
│     │  │  └─ div[style*=overflow]   the section list
│     │  │     └─ .aside-menu (.aside-menu-active)   one section: .icon + <span>label</span>
│     │  └─ .aside-body-bottom    Settings (.aside-menu)
│     └─ .version                 "Launcher - V1.x"
└─ .layout-right > .layout-right-body   the current section
   .title-btn-wrapper             top-right buttons (multi-screen, language, light/dark)
app-onboarding                    the guided tour overlay
```

## Gotchas

- **Use `!important`.** Keychron's component rules have long selectors
  (`.aside-container > .aside-body > .aside-body-top .aside-menu`) that beat
  short ones. They never use `!important`, so yours always win with it.
- **`.aside-menu::after`** is Keychron's hover/active glow (a gradient over the
  whole item). Hide it with `display: none !important` if you draw your own
  highlight, and use `::before` for indicators.
- **Sizes:** most of the page is in `rem`. The UI size menu fixes `rem`; use
  `px` for things that shouldn't scale with it.
- **Requirements:** list the elements the layout depends on, e.g.
  `/* @requires: .layout-container, .layout-left, .aside-menu */`. If
  Keychron changes their page and one is gone, the app turns the layout off
  instead of showing a broken page.
- **Fit:** declare how much room the layout needs, so the UI shrinks instead
  of cutting content off in small windows:
  `:root { --kt-fit-fixed: 240px; --kt-fit-rem: 94; }` means 240 px beside
  the content (a sidebar plus padding) and 94 rem of content. The app also
  uses these for the window's minimum width.
- To inspect the page, start the app with `--debug` and press F12.
