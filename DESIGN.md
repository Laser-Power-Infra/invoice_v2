---
name: Freight bill desk
description: Laser Power & Infra's transporter-bill check, run as a split-flap dispatch board.
colors:
  ground: "#121417"
  panel: "#16191d"
  tile: "#1d2126"
  tile-hi: "#252a30"
  plate: "#0c0e10"
  split: "#0d0f11"
  line: "rgba(239,236,228,.09)"
  line-2: "rgba(239,236,228,.16)"
  ink: "#efece4"
  ink-2: "#a7adb3"
  ink-3: "#8f969d"
  amber: "#f2b632"
  green: "#3fb37f"
  red: "#ee6b56"
  over: "#1b1a15"
  hover: "#2d333a"
  shade: "rgba(0,0,0,.75)"
  ground-light: "#e9ecef"
  panel-light: "#f7f8f9"
  tile-light: "#e1e5e9"
  tile-hi-light: "#d6dbe0"
  plate-light: "#dde1e5"
  split-light: "#b9c0c7"
  line-light: "rgba(18,20,23,.1)"
  line-2-light: "rgba(18,20,23,.18)"
  ink-light: "#15181b"
  ink-2-light: "#454d55"
  ink-3-light: "#586069"
  amber-light: "#8a5d00"
  green-light: "#17703f"
  red-light: "#b8341f"
  over-light: "#fbf3dc"
  hover-light: "#cdd3d9"
  shade-light: "rgba(18,20,23,.18)"
typography:
  display:
    fontFamily: '"Bahnschrift SemiCondensed","Bahnschrift","DIN Alternate","Roboto Condensed","Arial Narrow",sans-serif'
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.01em"
  headline:
    fontFamily: '"Bahnschrift SemiCondensed","Bahnschrift","DIN Alternate","Roboto Condensed","Arial Narrow",sans-serif'
    fontSize: "1.625rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.08em"
  title:
    fontFamily: '"Bahnschrift SemiCondensed","Bahnschrift","DIN Alternate","Roboto Condensed","Arial Narrow",sans-serif'
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.09em"
  body:
    fontFamily: '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif'
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  body-sm:
    fontFamily: '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif'
    fontSize: "0.85rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  button:
    fontFamily: '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif'
    fontSize: "0.85rem"
    fontWeight: 600
    lineHeight: 1.5
  label-flap:
    fontFamily: '"Bahnschrift SemiCondensed","Bahnschrift","DIN Alternate","Roboto Condensed","Arial Narrow",sans-serif'
    fontSize: "0.8125rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.08em"
  label-column:
    fontFamily: '"Bahnschrift SemiCondensed","Bahnschrift","DIN Alternate","Roboto Condensed","Arial Narrow",sans-serif'
    fontSize: "0.72rem"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.09em"
  label-field:
    fontFamily: '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif'
    fontSize: "0.72rem"
    fontWeight: 400
    lineHeight: 1.5
  code:
    fontFamily: '"Bahnschrift SemiCondensed","Bahnschrift","DIN Alternate","Roboto Condensed","Arial Narrow",sans-serif'
    letterSpacing: "0.03em"
rounded:
  hairline: "2px"
  tile: "3px"
  control: "4px"
  panel: "6px"
spacing:
  xs: "0.25rem"
  sm: "0.5rem"
  md: "0.75rem"
  lg: "1rem"
  xl: "1.25rem"
  2xl: "1.5rem"
components:
  flap:
    backgroundColor: "{colors.tile}"
    textColor: "{colors.ink-2}"
    typography: "{typography.label-flap}"
    rounded: "{rounded.tile}"
    padding: "0.28rem 0.55rem"
  flap-reading:
    textColor: "{colors.amber}"
  flap-cleared:
    textColor: "{colors.green}"
  flap-query:
    textColor: "{colors.red}"
  flap-approved:
    backgroundColor: "{colors.green}"
    textColor: "{colors.panel}"
  flap-rejected:
    textColor: "{colors.red}"
  flap-tally:
    backgroundColor: "{colors.tile}"
    textColor: "{colors.ink}"
    typography: "{typography.headline}"
    rounded: "{rounded.tile}"
    padding: "0.35rem 0.6rem"
  check-mark-pass:
    backgroundColor: "{colors.green}"
    textColor: "{colors.panel}"
    rounded: "{rounded.tile}"
    size: "1.35rem"
  check-mark-fail:
    backgroundColor: "{colors.red}"
    textColor: "{colors.panel}"
    rounded: "{rounded.tile}"
    size: "1.35rem"
  button:
    backgroundColor: "{colors.tile-hi}"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "0.42rem 0.85rem"
  button-hover:
    backgroundColor: "{colors.hover}"
  button-approve:
    backgroundColor: "{colors.green}"
    textColor: "{colors.panel}"
    rounded: "{rounded.control}"
    padding: "0.42rem 0.85rem"
  button-reject:
    backgroundColor: "transparent"
    textColor: "{colors.red}"
    rounded: "{rounded.control}"
    padding: "0.42rem 0.85rem"
  button-choose-files:
    backgroundColor: "#f2b632"
    textColor: "#121417"
    rounded: "{rounded.control}"
    padding: "0.5rem 1rem"
  gate:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "1rem 1.25rem"
    height: "4.75rem"
  gate-over:
    backgroundColor: "{colors.over}"
  board-row:
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    padding: "0.55rem 0.75rem"
  board-row-open:
    backgroundColor: "{colors.tile-hi}"
  sheet:
    backgroundColor: "{colors.tile}"
    padding: "1.25rem 1.5rem 1.5rem"
  field-cell:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    padding: "0.5rem 0.7rem"
  scan-plate:
    backgroundColor: "{colors.plate}"
    rounded: "{rounded.control}"
    padding: "0.5rem"
---

# Design System: Freight bill desk

## Overview

**Creative North Star: "The Dispatch Board"**

The desk is a split-flap departure board in a transport yard. Every uploaded bill is a departure row. Its status tile flaps from QUEUED to READING, then to CLEARED, QUERY or ERROR, and finally to APPROVED or REJECTED once a person decides. The board is dark and dense, built for a month-end batch of 10 to 50 rows scanned in one pass. Hierarchy comes from size, weight and case, never from ornament. The only full-colour object on screen is the scanned bill, which sits in a dimmed plate the board frames.

The board is ruled, not stacked. The header strip, the drop gate, the board, the sheet and its field blocks are flat panels cut by 1px hairlines, and the bill's detail opens inline as a sheet under its own row. The build refuses two things outright: the card-per-upload feed, and the admin template with a side drawer. Motion happens only on a state change, and a pending state is always a flap, never a spinner.

The board has a light sheet for daylight offices. It is the same board printed on cool white, with the state inks darkened to hold 4.5:1. Both themes come from one set of custom properties, and the dark board is the default.

**Key Characteristics:**
- One board row per bill, with the check results set as marks in fixed columns.
- Split-flap tiles carry every status and count, with the same tile in the header tallies, the rows, the verdict and the decision stamp.
- Three state inks (amber, green, red) on a neutral board, and nothing decorative.
- Condensed caps for codes, status and headings, system sans for prose, tabular numerals everywhere.
- Detail opens inline under its row. The selected row lifts and the rest of the board dims.
- Dark default, plus a token-for-token light sheet.

## Colors

A near-black, blue-grey board with warm off-white ink and three signal colours. Green and red mean outcome; amber means motion and the live control.

### Primary
- **Departure Amber** (`amber`): the board's live colour. It marks what is in motion (the READING tile, the ticking seconds tile, the In queue tally), the one primary action (Choose files), the drop gate while files hover over it, the focus ring and the text selection. In the light sheet it darkens to a bronze (`amber-light`) so it can be read as text.

### Secondary
- **Cleared Green** (`green`): a check that passes, a CLEARED row, the Approved tally, the Approve button and the solid APPROVED stamp. The light sheet uses a deeper signal green (`green-light`).
- **Query Red** (`red`): a check that fails, QUERY, ERROR and REJECTED tiles, the Rejected tally, the reason bullets, the "check failed" field labels and the "not read" nulls. The build ships a lifted coral-red instead of the contract's #e5533d. The light sheet uses a brick red (`red-light`).

### Neutral
- **Board Black** (`ground`): the page behind everything.
- **Panel** (`panel`): the header strip, gate, board, gatebar, grids and field blocks. It is also the ink colour on solid green or red fills.
- **Flap Tile** (`tile`): the face of every split-flap tile, the open sheet's ground, and the ghost-row placeholder bars. It sits one step above the panel (the contract named #1c2024 and the build ships #1d2126).
- **Lifted Tile** (`tile-hi`): the open row, the secondary button and the scrollbar thumb.
- **Plate Black** (`plate`): the frame around the scan and the header band of each data grid.
- **Split Line** (`split`): the 1px horizontal cut across the middle of every flap tile.
- **Flap Ink** (`ink`): primary text, the tally numerals and bill values.
- **Muted Ink** (`ink-2`): the vendor column, supporting prose, the company line in the header, and resting flap text.
- **Dim Ink** (`ink-3`): column heads, section heads, row numbers, field labels, and the text of rows dimmed while a sheet is open.
- **Hairline** (`line`) and **Rule** (`line-2`): translucent ink rules. The hairline divides rows and cells; the rule draws the header underline, the gate's dashed outline, button borders and the hollow check mark.
- **Gate Glow** (`over`), **Hover** (`hover`), **Shade** (`shade`): the gate's fill while dragging over it, the hover fill for secondary buttons, and the colour of the open row's drop shadow.

Every neutral and state token has a `-light` sibling used under `:root[data-theme=light]`.

### Named Rules
**The State Ink Rule.** Green and red mean passed and failed. They colour tiles, marks, tallies, decision buttons, failure call-outs and the outcome phrase after a section head, never decoration or prose emphasis. Amber means in motion, and also marks the one primary action, the drop gate, focus and selection.

**The Two Sheets Rule.** Every theme colour is a custom property with a dark value and a light value. A value written straight into a rule does not follow the theme switch; the Choose files fill is the one shipped literal kept the same in both sheets.

## Typography

**Display Font:** Bahnschrift SemiCondensed (with Bahnschrift, DIN Alternate, Roboto Condensed and Arial Narrow as fallbacks)
**Body Font:** Segoe UI Variable Text (with Segoe UI, system-ui and -apple-system as fallbacks)
**Label/Mono Font:** the condensed board face again, for codes and status

**Character:** a DIN-style condensed face, the lettering of transport signage, carries everything the board announces. The OS sans carries everything a person reads as a sentence. Both faces run with tabular numerals, so amounts line up down a column.

### Hierarchy
- **Display** (600, 1.5rem, 1.1): the "Freight bill desk" wordmark in the header strip, in mixed case and semi-condensed.
- **Headline** (600, 1.625rem, 1.1, 0.08em): the numerals in the four header tally tiles.
- **Title** (600, 0.75rem, 1, 0.09em, uppercase): section heads inside the sheet (Checks, Bill, Bill rows, Freight order). Each head is followed by a status phrase in sentence case, tinted green or red.
- **Body** (400, 0.9375rem, 1.5): row cells, reasons and field values. Field values are set at weight 600.
- **Body small** (400, 0.85rem): the gate's helper line, gatebar copy and buttons (600). Data grids drop to 0.8125rem.
- **Label, flap** (600, 0.8125rem, 1.2, 0.08em, uppercase): status words on the tiles. The verdict tile grows to 0.95rem.
- **Label, column** (600, 0.72rem, 1, 0.09em, uppercase): board column heads. Grid column heads use 0.7rem and 0.08em, and the tally captions are uppercase at 0.72rem.
- **Label, field** (400, 0.72rem, sentence case): the small label above each value in a field block.
- **Code** (board face, 0.03em, case as read): bill numbers, FO numbers, CN and lorry numbers, GSTIN, PAN and dates. They are never uppercased by CSS, so the value matches the scan exactly.

### Named Rules
**The Board Face Rule.** What the board announces (status, counts, column and section heads, codes) is set in the condensed board face. What a person reads as a sentence (reasons, helper text, buttons, field labels) is set in the system sans. Uppercase is reserved for the board face.

**The Tabular Rule.** Numerals are tabular everywhere (`font-variant-numeric: tabular-nums` on the body). Money is right-aligned and formatted en-IN to two decimals.

## Layout

The page is a single column capped at 120rem: a header strip, then the drop gate, then the board. The main column uses 1.25rem top padding, 1.5rem side padding and a 1rem gap. The board is a full-width table with fixed columns: No., Bill file, Vendor, Bill no, FO no, Amount, the FO, Rate and Totals check columns, Status, and Remove. Row cells use 0.55rem by 0.75rem padding and do not wrap. Spacing follows a quarter-rem rhythm (0.25, 0.5, 0.75, 1, 1.25, 1.5rem).

Selecting a row opens its sheet as the next table row, sized to the board and not to its contents. The sheet is a two-column grid (1.3fr fields, 1fr scan) with a 1.5rem gap. Field blocks are auto-fill grids of ruled cells, each at least 11.5rem wide. The scan plate sticks to the top of the viewport and stands about one viewport tall.

Responsive behaviour:
- **Above 70rem:** the board does not scroll sideways, so the column header and the scan plate can stick to the page.
- **At 70rem and below:** the board scrolls sideways (minimum 62rem), the sheet stacks into one column, and the plate stops sticking and is 80vh tall.
- **At 48rem and below:** side padding drops to 1rem. The Vendor, Bill no, FO no and Amount columns and the Remove column are hidden (Remove stays in the sheet). Tiles shrink to a 4.2rem minimum. While a row is being read, its ticking seconds tile stands in for the READING tile. The scan plate is hidden; Open scan remains.

When the board is empty it shows a centred one-line prompt over four ghost rows: placeholder bars, hollow marks and blank tiles.

### Named Rules
**The Fixed Cell Rule.** Each check result lives in its own column as a mark, present on every row from the moment the bill is queued. A floating badge or a status pill never replaces it.

**The Inline Sheet Rule.** A bill's detail opens under its own row, inside the board. It never opens as a modal or a side drawer.

## Elevation & Depth

The board is flat and ruled. Depth comes from tonal steps (ground, then panel, then tile, then lifted tile) and from 1px hairlines, not from shadows. There is one shadow: the open row lifts with a short, soft drop shadow toward its sheet. While a sheet is open, every other row dims a step by switching its text to dim ink, which keeps dimmed text at 4.5:1. Only the check marks of dimmed rows lose opacity (to 0.6). A row that is still being read stays lit.

### Shadow Vocabulary
- **Row lift** (`box-shadow: 0 6px 14px -8px var(--shade)`): the open row only.
- **Rejected ring** (`box-shadow: inset 0 0 0 1px var(--red)`): the outline on a REJECTED tile. It is a stroke drawn as a shadow, not an elevation.

### Named Rules
**The Lift and Dim Rule.** Focus is shown in space: the selected row lifts and the rest of the board dims. Nothing else on the board casts a shadow.

## Shapes

Corners stay nearly square, with four radii: 2px for placeholder bars and the scan iframe, 3px for tiles, marks, keycaps and the remove cross, 4px for buttons, grids, field blocks, the gatebar and the plate, and 6px for the two large panels (gate and board). Borders are 1px hairlines throughout. Dashed strokes mean "not yet": the drop gate at rest, and a check mark that has not been run. The gate turns solid amber when a file is held over it. The flap tile's silhouette is its signature: a filled tile cut across the middle by a 1px split line.

## Components

### Split-flap Tile
The board's one component, used for every status and count.
- **Shape:** a filled tile (3px radius) with a 1px horizontal split line drawn as a hard-stop gradient through its middle. Status tiles are at least 5.6rem wide; tally tiles are 3.4rem.
- **States:** QUEUED in muted ink, READING in amber, CLEARED in green, and QUERY, ERROR and REJECTED in red. REJECTED adds a 1px inset red ring. APPROVED is a solid green fill with panel ink, and that fill replaces the split line.
- **Flip:** on every change of text, the old word's top half falls away (110ms, accelerating) and the new word's bottom half drops into place (140ms, exponential ease-out). Both halves sit behind a 240px perspective. The outgoing word keeps its old colour while it falls. Reduced motion swaps the text instantly.
- **Ticking seconds:** while a bill is read, a second, narrower tile beside the status counts elapsed seconds in amber. After the read it stays as the time taken, in dim ink.
- **Tallies:** In queue (amber), To review (ink), Approved (green) and Rejected (red) sit in the header as headline-size tiles under small caps captions.

### Check Marks
- **Style:** a 1.35rem square (3px radius) with a 1px rule border. Pass is a solid green fill with a stroked tick. Fail is a solid red fill with a stroked cross. Waiting is a dashed hairline with no glyph. "Not checked" is a hollow rule-border square.
- **Behaviour:** when a read lands, the three marks scale in from 0.55, 70ms apart. Each mark carries an accessible label such as "Rate check fails". The same marks repeat in the Checks grid inside the sheet.

### Buttons
- **Shape:** gently squared (4px radius), 1px rule border, 0.42rem by 0.85rem padding, sans 600 at 0.85rem.
- **Secondary (default):** lifted tile fill with flap ink. Hover moves to the hover fill, and press scales to 0.97. Used for Open scan, Download JSON, Read again, Remove, Undo and the theme toggle.
- **Approve:** solid green with panel ink, labelled "Approve anyway" when the bill carries problems. Hover brightens it by 8%.
- **Reject:** transparent with a red border and red text.
- **Choose files:** the one amber-filled button (0.5rem by 1rem padding, weight 650). It sits inside the drop gate and has the same fill in both themes.
- **Remove cross:** a bare 0.85rem stroked cross in dim ink at the end of each row. It gains ink and a lifted-tile fill on hover.

### Drop Gate
- **Style:** a full-width panel (6px radius) with a dashed rule outline, at least 4.75rem tall, with a bold line and a muted helper line on the left and Choose files on the right. The whole band is a button.
- **States:** the dashed outline warms toward amber on hover. While files are dragged over it the outline turns solid amber, the fill becomes Gate Glow, and the line reads "Release to queue N files".

### Board Rows
- **Style:** hairline-ruled table rows. The row number is in the board face in dim ink. The file name is weight 600, the vendor is in muted ink, codes are in the board face, and the amount is right-aligned at weight 600.
- **States:** hover tints the row very faintly. A new row arrives by unclipping downward over 240ms. The open row takes the lifted tile fill and the row lift shadow, and all other rows dim. Rows take keyboard focus: Enter or Space opens the row, the arrow keys move between rows, Delete removes, and A or R decides.

### Sheet
- **Structure:** a verdict line (a larger tile plus red-bulleted reasons or a single sentence, with actions to the right), then the gatebar, then the sections Checks, Bill, Bill rows, Freight order and Freight order rows, with the scan plate in the right column.
- **Open and close:** the row height unfolds from 0fr to 1fr over 250ms. Content is clipped rather than hidden, so the sticky plate keeps working.
- **Gatebar (human approval):** a ruled panel strip holding Approve, Reject and a keycap hint (A approve, R reject). Once a decision is made, the strip shows the decision tile, the time of the decision, a sentence about ERP entry, and Undo. After an approval or rejection the next unreviewed bill opens on its own.
- **Field blocks:** ruled cells, each with a small sans label above a weight-600 value. A cell that failed a check or was not read takes a faint red tint and a red label suffix such as ", check failed". A missing value reads "not read" in red italics.
- **Data grids:** ruled tables with a plate-black header band of small board-face caps. Numbers are right-aligned. A failed check row takes a faint red tint.

### Scan Plate
The only full-colour object. The PDF sits in an iframe inside a plate-black frame with 0.5rem padding, dimmed to 94% brightness so the white page does not glare against the board.

### Header Strip
A panel band ruled underneath. On the left is the wordmark in the display face, followed by the company name "Laser Power & Infra" in small, tracked, uppercase muted ink. The tally tiles and the theme toggle sit on the right.

## Do's and Don'ts

### Do:
- **Do** route every status and count through the split-flap tile, and flip it on every change of state.
- **Do** keep check results as marks in their fixed FO, Rate and Totals columns, dashed until the bill has been read.
- **Do** show pending as an amber READING tile with a ticking seconds tile beside it.
- **Do** open a bill's detail inline under its row: lift the row and dim the rest of the board by switching text to dim ink.
- **Do** define every new colour as a token pair under `:root` and `:root[data-theme=light]`, with light state inks at 4.5:1 or better.
- **Do** set codes, status and headings in the condensed board face, and prose in the system sans, with tabular numerals throughout.
- **Do** keep motion to state changes: 100 to 250ms (the flip is 110ms out plus 140ms in) with the exponential ease-out `cubic-bezier(.16,1,.3,1)`, and remove it under reduced motion.

### Don't:
- **Don't** turn bills into a card-per-upload feed, or open a bill in a side drawer or a modal.
- **Don't** use a spinner for a bill being read.
- **Don't** leave a check cell blank or green when the check was not run. Not run is a hollow or dashed mark.
- **Don't** add icons beyond the tick, the cross and the remove cross.
- **Don't** use amber, green or red as decoration.
- **Don't** dim row text with opacity. Dim it to dim ink so it keeps 4.5:1.
- **Don't** uppercase prose, reasons, field values or button labels.
- **Don't** load fonts or assets from a CDN. The desk runs on the office LAN.
