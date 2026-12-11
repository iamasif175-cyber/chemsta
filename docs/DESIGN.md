# Chemsta design system

World: the periodic-table wall chart of a chemistry lab. Chapters are element cells; studying fills them.

## Colour (light / dark)
- Ground #E9EDF1 / #0E1317 · Surface #FFFFFF / #161C21 · Surface 2 #F5F7F9 / #1C2329
- Ink #172026 / #E5E9ED · Muted #56616B / #A2ACB6 · Line #D3DAE1 / #2E3740
- Branch blocks (strong / tint): Organic p #4C7A1F / #E2EFD2; Inorganic d #2F62A6 / #DCE7F6; Organometallic f #7B3F8F / #EFE0F3; Spectroscopy s #B9412D / #F7DED8 (dark: #A9D277, #8DB8EE, #D3A1E3, #F29A85 on tints #233019, #1B2A3E, #2E2134, #3A221D)
- States: good #23774A / #6FCC98, bad #B3261E / #F2847C, warn #8A5A00 / #E9B45A, accent #1F4E8C / #8DB8EE
- Strategy: restrained neutrals; branch colour carries meaning (legend, cell number, progress strip, cell tint, reading progress bar).

## Type
Roboto / Noto Sans / Noto Sans Devanagari, tabular numerals. Base 16px (15 / 18 with the text-size setting). Screen title 1.5rem 700; chapter title 1.35rem 700; reader title 1.45rem 700; body 1rem/1.6; meta .82rem. Cell symbol 1.55rem 800 (large cell 2.6rem).

## Components
- Element cell: 1:1.08, 6px radius, 1px line border, number top-left in block colour, symbol, 3-line title, 4px progress strip; background tint = block tint × mastery.
- Mini cell 32px (app bar, lists), big cell 104px (chapter header, quiz score).
- Buttons: filled (ink), tonal (surface + line), text; 48px height, pill radius.
- Lists: surface panel, 56px rows, numbered square markers that fill with the block colour when read.
- Quiz options: A-D cells (34×38) that fill green or red; quiz progress as a row of small cells.
- Icons: authored line icons, 24 grid, 1.75 stroke, round caps.
- Motion: 180 ms fade on screen change; option fill transition; skeleton shimmer while chapter data loads; reduced-motion respected.

## Course table (chart screen opening)
All 100 chapters laid out like a periodic table on a 13-column grid: s-block Spectroscopy (2 columns, rows 1-9), d-block Inorganic (6 columns, rows 6-9), p-block Organic (5 columns, rows 2-9), f-block Organometallic (two rows below a gap). Each cell shows the chapter symbol; block colour fills it from the bottom as progress grows and turns solid when complete. The gap above the d-block holds the count of filled cells.

## v3 (2026-11-30)
- Type: Anek Latin + Anek Devanagari (Ek Type, OFL, bundled in www/fonts): one family across English and Hindi; headings at width 112-118%, body at 96-100%.
- Home: dark "Continue where you stopped" card, then four branch doors in the order Organic, Spectroscopy, Organometallic, Inorganic. Doors are full colour fields (deep p #2F5A17, s #9B3324, f #5E2C72, d #1E4C8A) with white line illustrations: phenanthrene skeleton, NMR trace, ferrocene, octahedral ML6.
- Branch screen: door-style header, "Find a chapter" filter, chapter rows with element cells.
- Course table moved to the Progress tab.

## v4 video polish (2026-12-11)
- Videos tab: brand-gradient "Watch and learn" panel (lessons, hours, watched) with a white "Continue watching" pill that jumps to the next unwatched lesson; branch chips in one scrolling row with a block-colour dot; chapter rows reuse the element cell, filled by share of videos watched.
- Video chapter page: branch door header (deep block colour, door art, symbol badge, lessons · minutes · watched, progress bar); each lesson has a numbered marker in block colour that turns into a filled check when watched, and a round "read topic" button.
- Chapter topic rows show the video length; Progress shows "videos watched"; the streaming note appears once per page.
