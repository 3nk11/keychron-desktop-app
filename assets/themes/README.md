# Keychron Launcher themes

Each `.css` file in this folder is a theme; pick one from the palette button in
the title bar or from the tray menu. The active theme reloads live whenever you
save its file. Built-in themes are kept up to date with the app until you
edit one; after that your version is never overwritten (delete it to get the
current original back on next start).

## How it works

Keychron's launcher draws everything from CSS custom properties ("tokens")
defined on `:root.dark-theme` and `:root.light-theme`. A theme redefines some of
them with a more specific selector, so it always wins:

```css
/* @name: My Theme */          <- name shown in the menu (optional)

html:root.dark-theme {         /* Keychron's dark mode */
  --bg_1: #101418;
  --brand_1: #7aa2f7;
}
html:root.light-theme { }      /* Keychron's light mode */
html:root { }                  /* both */
```

Plain CSS works too (fonts, hiding things, spacing). Element classes are less
stable than tokens across launcher updates, so prefer tokens where you can.

Title bar: it follows `--bg_1`, `--text_5`, `--text_4`, `--control_8`,
`--gray_5` and `--brand_1` automatically. To style it separately, set
`--kt-titlebar-bg`, `--kt-titlebar-fg`, `--kt-titlebar-fg-strong`,
`--kt-titlebar-hover`, `--kt-titlebar-border` or `--kt-titlebar-accent`.

Debugging: start the app with `--debug` and press F12 to inspect the page.

## The tokens that matter most

| Token | Used for |
|---|---|
| `--bg_1` | page background |
| `--card_1`, `--control_11` | panels / cards |
| `--card_3`, `--card_4`, `--control_6`, `--control_14` | raised surfaces, inputs, keycaps |
| `--brand_1`, `--text_1`, `--control_1` | accent (Keychron orange) |
| `--brand_2`, `--control_15` | darker accent, accent tint |
| `--shadow_3` | bevel of the selected key (accent-tinted) |
| `--text_2`, `--text_4`, `--gray_1`, `--control_9` | primary text |
| `--text_5` ... `--text_9` | secondary / muted text |
| `--control_7`, `--control_8`, `--gray_5`, `--card_2` | translucent overlays (hover, borders) |
| `--function_1` ... `--function_18` | status colours (green, red, blue, ...) |
| `--font_family`, `--font_size_*` | typography (`:root`) |

## Every token, with Keychron's dark-mode defaults

### brand

```css
--brand_1: #E55F2E;
--brand_2: #9c5033;
```

### text

```css
--text_1: #E55F2E;
--text_2: #FFFFFF;
--text_3: #000000;
--text_4: #FFFFFF;
--text_5: rgba(255, 255, 255, 0.6);
--text_6: rgba(255, 255, 255, 0.4);
--text_7: rgba(255, 255, 255, 0.3);
--text_8: rgba(255, 255, 255, 0.2);
--text_9: rgba(255, 255, 255, 0.6);
--text_10: #2cc36b;
```

### card

```css
--card_1: #1F1F1F;
--card_2: rgba(255, 255, 255, 0.06);
--card_3: #3B3B3B;
--card_4: #333;
```

### control

```css
--control_1: #E55F2E;
--control_2: #C9C9C9;
--control_3: rgba(255, 255, 255, 0.3);
--control_4: rgba(255, 255, 255, 0.3);
--control_5: rgba(255, 255, 255, 0.2);
--control_6: #2B2B2B;
--control_7: rgba(255, 255, 255, 0.06);
--control_8: rgba(255, 255, 255, 0.1);
--control_9: #FFFFFF;
--control_10: #ABABAB;
--control_11: #1F1F1F;
--control_12: rgba(0, 0, 0, 0.3);
--control_13: rgba(0, 0, 0, 0.2);
--control_14: rgb(78,78,78);
--control_15: rgb(229, 95, 46, 0.14);
--control_16: rgb(17, 196, 104, 0.1);
```

### gray

```css
--gray_1: #ffffff;
--gray_2: rgba(255, 255, 255, 0.8);
--gray_3: #6B6B6B;
--gray_4: #000000;
--gray_5: rgba(255, 255, 255, 0.1);
--gray_6: rgba(255, 255, 255, 0.04);
--gray_7: rgba(255, 255, 255, 0.6);
--gray_8: #CACBCD;
--gray_9: rgba(255, 255, 255, 0.30);
--gray_10: rgba(0, 0, 0, 0.50);
```

### bg

```css
--bg_1: #111111;
```

### function

```css
--function_1: #C9C9C9;
--function_2: #984DFF;
--function_3: #0D99FF;
--function_4: #11C468;
--function_5: #FFD12E;
--function_6: #FA8328;
--function_7: #F54242;
--function_8: #00BFFF;
--function_9: #67FF9A;
--function_10: #224C6A;
--function_11: #4B356A;
--function_12: rgba(152, 77, 255, 0.5);
--function_13: rgba(13, 153, 255, 0.5);
--function_14: rgba(17, 196, 104, 0.5);
--function_15: rgba(255, 255, 255, 0.5);
--function_16: rgba(0, 0, 0, 0.5);
--function_17: rgba(255, 204, 204, 0.5);
--function_18: rgba(255, 209, 163, 0.5);
```

### mask

```css
--mask_1: rgba(0, 0, 0, 0.3);
```

### special

```css
--special_1: linear-gradient(90deg, #1C365B -11.57%, #3950AE 53.32%, #713A7E 114.58%);
--special_2: linear-gradient(180deg, rgba(239, 241, 255, 0.10) 0%, rgba(255, 255, 255, 0.00) 100%);
--special_3: linear-gradient(180deg, #11C468 0%, #67FF9A 97.92%);
--special_4: linear-gradient(90deg, #67FF9A 0%, #0D99FF 100%);
--special_5: linear-gradient(180deg, #00BFFF 0%, #0D99FF 100%);
--special_6: linear-gradient(180deg, rgba(255, 255, 255, 0.10) 0%, rgba(255, 255, 255, 0.00) 100%);
--special_7: linear-gradient(180deg, #8E8E8E 0%, #4C4C4C 3.62%, #1D1D1D 100%);
--special_8: linear-gradient(#fff, #cfcfcf);
```

### shadow

```css
--shadow_1: 0.125rem 0.125rem 0.25rem 0 #FFF inset, -0.125rem -0.125rem 0.375rem 0 #747474 inset, 0.5rem 0.375rem 0.9375rem 0 rgba(0, 0, 0, 0.60), -0.25rem -0.25rem 0.625rem 0 rgba(255, 255, 255, 0.10);
--shadow_2: 0.0938rem 0.0938rem 0.125rem 0 #737373 inset, -0.125rem -0.125rem 0.5rem 0 #2B2B2B inset, 0.125rem 0.125rem 0.25rem 0 rgba(0, 0, 0, 0.30), 0.375rem 0.375rem 0.75rem 0 rgba(0, 0, 0, 0.25);
--shadow_3: 0.0938rem 0.0938rem 0.125rem 0 #F5B997 inset, -0.1875rem -0.1875rem 0.5rem 0 #9C5338 inset, 0.125rem 0.125rem 0.25rem 0 rgba(0, 0, 0, 0.30), 0.25rem 0.25rem 0.75rem 0 rgba(0, 0, 0, 0.25);
--shadow_4: 0.25rem -0.25rem 0.5rem 0 rgba(0, 0, 0, 0.50) inset, 0.0625rem 0.1875rem 0.5rem 0 rgba(210, 210, 210, 0.50) inset;
--shadow_5: 0.0313rem 0.0625rem 0.125rem 0 #FFF inset, -0.0625rem -0.0625rem 0.0625rem 0 rgba(0, 0, 0, 0.50) inset, 0 0.3125rem 0.375rem 0 rgba(0, 0, 0, 0.40);
--shadow_6: 0.1875rem 0.1875rem 0.375rem 0 rgba(0, 0, 0, 0.40) inset, -0.0625rem -0.0625rem 0.125rem 0 rgba(255, 255, 255, 0.20) inset;
--shadow_7: 0 0 0.625rem 0 rgba(0, 0, 0, 0.25) inset;
--shadow_8: 0 0 1.25rem 0 rgba(0, 0, 0, 0.50);
```

### special_shadow

```css
--special_shadow_1: 0.0938rem 0.0938rem 0.125rem 0rem rgba(223, 255, 239, 1) inset, 0.25rem 0.25rem 0.75rem 0rem rgba(0, 0, 0, 0.25), 0.125rem 0.125rem 0.25rem 0rem rgba(0, 0, 0, 0.3);
--special_shadow_2: 0.0938rem 0.0938rem 0.125rem 0rem rgba(79, 121, 151, 1) inset, 0.25rem 0.25rem 0.75rem 0rem rgba(0, 0, 0, 0.25), 0.125rem 0.125rem 0.25rem 0rem rgba(0, 0, 0, 0.3);
--special_shadow_3: 0.0938rem 0.0938rem 0.125rem 0rem rgba(119, 97, 150, 1) inset, 0.375rem 0.375rem 0.75rem 0rem rgba(0, 0, 0, 0.25), 0.125rem 0.125rem 0.25rem 0rem rgba(0, 0, 0, 0.3);
--special_shadow_4: -0.125rem -0.125rem 0.375rem 0rem rgba(19, 71, 109, 1) inset, 0.125rem 0.125rem 0.25rem 0rem rgba(144, 208, 255, 1) inset, -0.25rem -0.25rem 0.625rem 0rem rgba(255, 255, 255, 0.1), 0.5rem 0.375rem 0.9375rem 0rem rgba(0, 0, 0, 0.6);
--special_shadow_5: -0.125rem -0.125rem 0.375rem 0rem rgba(90, 21, 186, 1) inset, 0.125rem 0.125rem 0.25rem 0rem rgba(194, 149, 255, 1) inset, -0.25rem -0.25rem 0.625rem 0rem rgba(255, 255, 255, 0.1), 0.5rem 0.375rem 0.9375rem 0rem rgba(0, 0, 0, 0.6);
```

### tooltip_arrow_url

```css
--tooltip_arrow_url: url(/assets/tooltip/guide-arrow.svg);
```

### tooltip_bubble_bg

```css
--tooltip_bubble_bg: url(/assets/slider/bubble.svg);
```

### typography (`:root`, both modes)

```css
--font_size_32: 2rem;
--font_size_24: 1.5rem;
--font_size_20: 1.25rem;
--font_size_18: 1.125rem;
--font_size_16: 1rem;
--font_size_14: 0.875rem;
--font_size_12: 0.75rem;
--font_size_11: 0.6875rem;
--font_size_10: 0.625rem;
--font_size_9: 0.5625rem;
--font_weight_bold: 700;
--font_weight_semiBold: 600;
--font_weight_medium: 500;
--font_weight_regular: 400;
--font_family: Roboto;
--headline_1: var(--font_weight_bold) var(--font_size_32) var(--font_family);
--headline_2: var(--font_weight_medium) var(--font_size_24) var(--font_family);
--headline_3: var(--font_weight_medium) var(--font_size_20) var(--font_family);
--title_1: var(--font_weight_semiBold) var(--font_size_18) var(--font_family);
--title_2: var(--font_weight_medium) var(--font_size_18) var(--font_family);
--title_3: var(--font_weight_regular) var(--font_size_18) var(--font_family);
--title_4: var(--font_weight_medium) var(--font_size_16) var(--font_family);
--title_5: var(--font_weight_regular) var(--font_size_16) var(--font_family);
--body_1: var(--font_weight_medium) var(--font_size_14) var(--font_family);
--body_2: var(--font_weight_regular) var(--font_size_14) var(--font_family);
--body_3: var(--font_weight_medium) var(--font_size_12) var(--font_family);
--body_4: var(--font_weight_regular) var(--font_size_12) var(--font_family);
--caption_1: var(--font_weight_regular) var(--font_size_10) var(--font_family);
--caption_2: var(--font_weight_regular) var(--font_size_10) var(--font_family);
--caption_3: var(--font_weight_semiBold) var(--font_size_9) var(--font_family);
--caption_4: var(--font_weight_regular) var(--font_size_9) var(--font_family);
```
