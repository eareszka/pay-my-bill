---
name: Yearnly
description: One person's ask at a time, a white card on a black stage, one tap from a real gift.
colors:
  accent: "#3a7558"
  accent-hover: "#2f6249"
  on-accent: "#ffffff"
  accent-ink-on-ground: "#5fbf8c"
  accent-tint-on-ground: "#13261c"
  accent-tint-on-card: "#e3efe8"
  ground: "#000000"
  card: "#ffffff"
  ink-on-ground: "#ffffff"
  muted-on-ground: "#a1a1a6"
  line-on-ground: "#2c2c2e"
  edge-on-ground: "#6e6e73"
  fill-on-ground: "#1c1c1e"
  nav-fill: "#3a3a3c"
  nav-fill-hover: "#48484a"
  ink-on-card: "#000000"
  muted-on-card: "#6e6e73"
  line-on-card: "#e5e5ea"
  edge-on-card: "#86868b"
  fill-on-card: "#f2f2f7"
  danger: "#c4302b"
  danger-hover: "#a5241e"
  error-text-on-ground: "#ff6961"
  error-stroke-on-ground: "#ff453a"
  error-tint-on-ground: "#3b1411"
  error-text-on-card: "#b0261f"
  error-tint-on-card: "#fbe3e1"
  confirmed-on-ground: "#30d158"
  confirmed-tint-on-ground: "#0f2a1b"
  confirmed-on-card: "#12784a"
  confirmed-tint-on-card: "#dcf1e6"
typography:
  wordmark:
    fontFamily: "League Gothic, Arial Narrow, sans-serif"
    fontSize: "1.625rem"
    fontWeight: 400
    lineHeight: 1
    letterSpacing: "0.02em"
  large-title:
    fontFamily: "-apple-system, BlinkMacSystemFont, SF Pro Text, system-ui, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "2.125rem"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-0.015em"
  section-title:
    fontFamily: "-apple-system, BlinkMacSystemFont, SF Pro Text, system-ui, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, SF Pro Text, system-ui, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  hint:
    fontFamily: "-apple-system, BlinkMacSystemFont, SF Pro Text, system-ui, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, SF Pro Text, system-ui, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    letterSpacing: "0.04em"
rounded:
  card: "30px"
  field: "14px"
  tag: "8px"
  pill: "999px"
  circle: "50%"
spacing:
  card-gap: "6px"
  screen-inset: "8px"
  card-padding: "14px"
  page: "16px"
  page-wide: "28px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.pill}"
    padding: "10px 18px"
    height: "46px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  button-secondary:
    backgroundColor: "{colors.fill-on-ground}"
    textColor: "{colors.ink-on-ground}"
    rounded: "{rounded.pill}"
    padding: "10px 18px"
    height: "46px"
  button-secondary-on-card:
    backgroundColor: "{colors.fill-on-card}"
    textColor: "{colors.ink-on-card}"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.pill}"
    padding: "10px 18px"
    height: "46px"
  button-danger-hover:
    backgroundColor: "{colors.danger-hover}"
  card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink-on-card}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
  icon-button:
    backgroundColor: "{colors.fill-on-ground}"
    textColor: "{colors.ink-on-ground}"
    rounded: "{rounded.circle}"
    size: "44px"
  tag:
    backgroundColor: "{colors.fill-on-ground}"
    textColor: "{colors.muted-on-ground}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "2px 8px"
    height: "24px"
  input:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink-on-ground}"
    rounded: "{rounded.field}"
    padding: "11px 13px"
    height: "48px"
  input-on-card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink-on-card}"
  nav-circle:
    backgroundColor: "{colors.nav-fill}"
    textColor: "{colors.ink-on-ground}"
    rounded: "{rounded.circle}"
    size: "48px"
  nav-circle-hover:
    backgroundColor: "{colors.nav-fill-hover}"
  nav-circle-current:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
  segmented-pill:
    backgroundColor: "{colors.fill-on-ground}"
    textColor: "{colors.muted-on-ground}"
    rounded: "{rounded.pill}"
    padding: "0 18px"
    height: "44px"
  segmented-pill-current:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
---

# Design System: Yearnly

## Overview

**Creative North Star: "The Lit Card on a Dark Stage"**

Yearnly speaks Orb Social's design language with its own brand (owner, 2026-12-05, epic #320). The ground is pure black and every piece of content is a white card set on it: square-cornered rectangles with big 30px rounding, 8px from the screen edges and 6px apart, with no border, shadow or glass. The black is the stage and the card is the thing lit on it; one person's ask at a time owns the screen. Type is the phone's own sans throughout, bold and slightly tight for titles, and the one brand voice left from the old world is the League Gothic "Yearnly" wordmark.

Colour is almost absent by design. Grays do the structural work (dark fills on black, light fills inside cards), and Yearnly green is the single accent: the filled action, the section you are in, what you picked, and how far an ask has come. Red appears only when something is wrong or destructive. Everything you press is round, a pill or a circle, and at least 44px.

This file records phase 1 of six (#321): tokens, type, shape, the shared components and the shell. Screen anatomies (feed card, post sheet, posting, profile, front door, admin and legal) land in phases 2 to 6 (#322 to #326); where those screens still carry interim styling it is named below and not specified.

Confirmed departures from the Orb reference: no dotted grid, no dot-matrix type and no Orb logo (App Store guideline 4.1); no monospace numerals; the feed filter stays visible segmented pills rather than a title dropdown; no bell; flash messages stay in the page flow; emoji stay in the post fact pills and category choices because the owner asked for them (#295, #119).

**Key Characteristics:**
- Black ground, white cards, no third surface tone except gray fills.
- One accent, Yearnly green; red reserved for errors and destructive acts.
- Platform sans everywhere; League Gothic only in the wordmark.
- 30px square-cornered cards, pills and circles for everything pressable.
- Flat: no shadows, no glass, no gradients except photo fades.
- Every tap target at least 44px; current state never shown by colour alone.

## Colors

A monochrome stage, black and white with an Apple-like gray ramp, broken by one green.

### Primary
- **Yearnly Green** (#3a7558): the only accent. Filled primary pills, the current nav circle and current segmented pill, selected choice pills and checked boxes, meter fills, story progress. White on it measures 5.43:1. On black it measures 3.87:1, so on the ground it is for fills, large type and UI marks only, never small words.
- **Deep Green** (#2f6249): hover and pressed state of every green fill.
- **Small-Words Green** (#5fbf8c): green text at body size on black (9.32:1). Inside a card the light scope swaps this role back to Yearnly Green, which reads on white.

### Neutral
- **Stage Black** (#000000): the page ground, the top bar, the foot nav band, browser chrome (`theme-color`, manifest `theme_color` and `background_color`), inputs on the ground.
- **Card White** (#ffffff): every content surface; also ink on the ground.
- **Ground Muted** (#a1a1a6): secondary text on black (8.16:1).
- **Ground Line** (#2c2c2e): hairlines on black; also the secondary-fill hover.
- **Ground Edge** (#6e6e73): control strokes on black, the outline of inputs and outlined pills (4.14:1).
- **Ground Fill** (#1c1c1e): secondary pills, tags, icon buttons and segmented pills on black.
- **Nav Gray** (#3a3a3c), hover **#48484a**: the section circles and your circle in the shell.
- **Card Ink** (#000000): text inside cards.
- **Card Muted** (#6e6e73): secondary text inside cards (5.07:1 on white, 4.54:1 on #f2f2f7).
- **Card Line** (#e5e5ea): hairlines and fill hover inside cards.
- **Card Edge** (#86868b): control strokes inside cards (3.62:1 on white).
- **Card Fill** (#f2f2f7): secondary pills, info tints and the in-card page tone.

### Status
- **Danger Red** (#c4302b), hover **#a5241e**: the fill of destructive buttons, on either ground. On the ground, error words take **#ff6961** (7.45:1), invalid-field strokes **#ff453a** and error notices **#3b1411**; inside cards, **#b0261f** words and **#fbe3e1** notices.
- **Confirmed Green** (#30d158 on black, #12784a in cards) with tints #0f2a1b and #dcf1e6: the confirmed-gift mark and success flashes only. It is a status colour, not a second accent.

### Named Rules
**The One Accent Rule.** Yearnly green is the only accent: fills, the current nav circle, selected states and meter fills. A selected or "you" row that needs a quieter mark takes the accent tint (#13261c on the ground, #e3efe8 in a card), never the confirmed-gift green. Nothing else on a screen is coloured except a red error or a confirmed-gift mark.

**The Light Scope Rule.** Colour tokens are named by role, not by value. The root declares them for the black ground; every white surface re-declares the same names (ink, muted, line, edge, fill, fill-hover, input background, info tint, empty mark, accent ink, good, bad, field track) with light values and `color-scheme: light`. A new white surface joins that scope list; it never hard-codes dark ink.

**The Red Means Wrong Rule.** Red marks errors, invalid fields and destructive acts (delete, block, dispute), nothing else: never emphasis, never a count, never a brand note.

## Typography

**Display Font:** League Gothic (with Arial Narrow), wordmark only
**Body Font:** the platform sans (-apple-system, BlinkMacSystemFont, SF Pro Text, system-ui, Segoe UI, Roboto, Helvetica Neue, Arial)

**Character:** The phone's own voice, bold where it names and plain where it explains, with one condensed uppercase brand mark at the top.

### Hierarchy
- **Wordmark** (400, 1.625rem in the bar and 1.875rem on the front door, line-height 1, uppercase, 0.02em): "Yearnly" and nothing else. Loaded with `font-display: block` so the brand never flickers from fallback (#297).
- **Large title** (700, 2.125rem, 1.12, -0.015em): page titles and empty-state titles, sentence case, balanced wrap. Screen-specific display sizes (card titles, story lines) are clamps of this voice, up to 2.75rem, and belong to their phases.
- **Section title** (700, 1.125rem, 1.3; 1rem at h3): section heads and panel legends.
- **Body** (400, 1rem, 1.5): everything else; long text holds near 68ch. Pretty wrap on paragraphs and list items.
- **Hint** (400, 0.9375rem): help text and secondary lines, in the muted tone.
- **Label** (600, 0.75rem, 0.04em, uppercase): the tag only, for bylines and metadata.

### Named Rules
**The One Face Rule.** The platform sans sets everything; League Gothic sets only the "Yearnly" wordmark. No other webfont and no condensed display type for titles.

**The Tabular Figures Rule.** Amounts, counts, ranks and badges use `font-variant-numeric: tabular-nums` in the same sans. No monospace numerals.

## Layout

Phone first. The shell is two black bands: a top bar (52px plus the top safe inset) with the wordmark at the left and your 44px circle fixed at the top right, and a foot nav band (64px plus the bottom safe inset) with the section circles at the left and "+" for Post at the right, in thumb reach. On phones the bars never move: `html` is locked and the page scrolls inside `body` between them, with overscroll off. The front door (logged-out home, How stories, sign-up and log-in) has no bar and no nav.

Content sits in a single 640px column with 16px padding. Cards sit 8px from the screen edge and 6px apart. Every page works at 360px with no sideways scroll; at 380px and below, gaps tighten.

At 960px and up the nav moves into the top bar (60px): one row of labeled pills, centred in a 1120px measure, the foot band gone, and page padding grows to 28px.

**The Fixed Bars Rule.** Both bars hold still through every page change (named view transitions with no animation); only the page between them moves.

## Elevation & Depth

Flat. There are no shadows, no blur or glass, and no borders on cards. Depth is tonal and binary: black ground, white card, with gray fills marking secondary controls on either. Layering is shown by placement and by motion (a post slides up over the feed as a sheet, the next card waits under the one you drag), never by a cast shadow. In forced-colours mode cards and circles gain a 1px CanvasText border so their edges survive.

### Named Rules
**The No Lift Rule.** No `box-shadow`, no `backdrop-filter`, no gradients, with one exception: a photo may fade into the surface it sits on so words stay on solid colour.

## Shapes

Cards are rectangles with big even corners (30px) on all four sides; the old speech-bubble tails are gone, and any remaining "tail" radius token now resolves to the same 30px. Media inside a card takes a smaller corner (16px is declared for the phase 2 cover photo and not consumed yet). Text fields and notices use 14px. Tags use 8px. Everything you press is a pill (999px) or a circle; checkboxes are 7px-rounded boxes and radios are circles. Icons are Lucide line icons, 24px with a 2px round-capped stroke (20px inside icon buttons), drawn from one inline sprite.

## Components

### Buttons
Round, filled for the one action, gray for the rest.
- **Shape:** full pill (999px), at least 46px tall, 700 weight.
- **Primary:** Yearnly Green fill, white text, 10px 18px padding. Hover Deep Green.
- **Secondary:** gray fill with ink text (dark gray on black, light gray in a card), no stroke. Hover one step lighter or darker.
- **Danger:** Danger Red fill, white text, hover #a5241e, on either ground.
- **Press:** pills give to 98% on press, circles to 92%; with reduced motion nothing scales, colour still answers.
- **Disabled:** 50% opacity, not-allowed cursor.

### Chips and tags
- **Tag:** small uppercase metadata label (0.75rem, 600, 0.04em) in the muted tone on the gray fill, 8px corners, 24px tall. A strong segment inside it takes the accent ink. Defined in phase 1, first consumed in phase 2.
- **Choice pills** (category choices, tip row): outlined pill with a 1.5px edge stroke, at least 44px; hover darkens the stroke to ink; selected fills Yearnly Green with white text, so selection is fill versus outline, not hue alone.
- **State marks** (confirmed, disputed, expired): a small shape and a word, never a pill.

### Cards / Containers
- **Corner Style:** 30px all round.
- **Background:** Card White, with the light scope applied.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Border:** none.
- **Internal Padding:** 14px for the shared card; panels run 18px 16px.
- **Spacing:** 6px between stacked cards.

### Inputs / Fields
- **Style:** 1.5px edge stroke, 14px corners, 48px minimum height, 11px 13px padding, background of the ground they sit on (black on the ground, white in a card). Labels are 700 weight above the field; help text is the hint style.
- **Focus:** the stroke turns ink and a 2px ink ring sits 1px outside.
- **Error:** a 2px red stroke and red 700-weight message; `aria-invalid` drives it.

### Icon buttons
- **Style:** 44px circle, gray fill, ink glyph at 20px. Hover one fill step; press scales to 92%. Defined in phase 1, first consumed in phase 2.

### Navigation
- **Phone:** section circles (Feed, Leaders, Admin for admins) are 48px Nav Gray circles at the foot's left with the name for screen readers only; "+" for Post sits at the right. Your circle (44px) sits top right showing your initial, or Log in and Sign up pills while logged out. A pending gift count is a small white badge on your circle; there is no bell.
- **Current:** the current circle is Yearnly Green with a 2px white ring inset 6px and a heavier 2.5px glyph stroke, so it never rests on colour alone. The green circle is the link's own `::before`, so it slides from the section you left to the one you open.
- **Desktop:** one row of labeled pills in the black bar, transparent at rest, gray fill on hover, the current one a green pill with the heavier glyph.
- **Segmented pills** (feed filter, leader tabs): gray pills with muted 700-weight text, at least 44px; the current one fills Yearnly Green with white text.

### Flash messages
In the page flow at the top of main, never toasts: 14px corners, 12px 14px padding, info tint by default, confirmed tint for success, error tint for errors, `role="alert"` for errors.

### Interim screens (not yet the system)
- The feed ticket's cover photo still fades into the white card behind the words, with the rail as a white pill on it: interim until phase 2.
- The post hero's full-bleed photo fading into the card, the joined desktop stage and Chip in panel with its scroll fade, the ask strip, chat and post facts: interim until phase 2.
- The one-question-per-screen posting flow: interim until phase 3.
- Profile rewards, gifts, leaders and reports, including the accent-tint "you" row and badge pills: interim until phase 4.
- The front door's photo-mosaic doors and the How story's darkened mosaic band: interim until phase 5.
- Admin, legal, error and offline pages: interim until phase 6.
- Old token names (shell, press, deep, action, field, need, want, bubble, panel, tail) remain as aliases into the new palette until each phase replaces them; new code uses the new names.

## Do's and Don'ts

### Do:
- **Do** put every piece of content on a white card on the black ground, 30px corners, 8px from the screen edge, 6px apart.
- **Do** add any new white surface to the light scope so ink, muted, line, edge and fill read correctly on it.
- **Do** use Yearnly Green (#3a7558) for the one filled action, the current section, selected states and meter fills; use #5fbf8c for small green words on black.
- **Do** keep every tap target at least 44px, padding inline links rather than enlarging their text.
- **Do** pair every current or selected state with a non-colour cue: an inner ring, a heavier glyph, a fill versus an outline.
- **Do** let focus rings follow context: white where the ring falls on black, black where it falls inside a card.
- **Do** set amounts and counts in tabular sans figures.
- **Do** keep flash messages in the page flow.

### Don't:
- **Don't** add a second accent colour; red is for errors and destructive acts only.
- **Don't** use shadows, glass or blur, or gradients other than a photo fading into its surface.
- **Don't** set anything but the "Yearnly" wordmark in League Gothic, and don't add another webfont.
- **Don't** bring back speech-bubble tails or pastel fields; cards are 30px all round.
- **Don't** use a dotted grid, dot-matrix type, monospace numerals or the Orb logo.
- **Don't** replace the visible segmented filter pills with a title dropdown, or add a bell.
- **Don't** use an uppercase label as a kicker above a heading; the tag is metadata only.
