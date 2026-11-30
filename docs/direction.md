# Chemsta app: surface brief (development only, never shipped in assets)

Scope: Android app (WebView shell) for the bilingual chemistry course. Mode: Operate (shell, quiz, search, progress) with Read surfaces (topic reader). Audience: B.Sc./M.Sc./CSIR-NET/GATE/JAM students on phones, often offline. Features: lessons with EN/हिंदी switch, quizzes with solutions, progress and bookmarks, search.

## Direction contract
THESIS: The course is a wall chart; each chapter is an element cell you fill in by studying. Refuses the category default of a list of icon cards under a gradient banner.
OWN-WORLD: Cool chart-board grey ground, white cells, hairline cell borders. Branch colours from the lab wall chart: Organic = p-block olive green, Inorganic = d-block blue, Organometallic = f-block plum, Spectroscopy = s-block coral. One sans family (Roboto/Noto + Noto Devanagari), tabular numerals, bold cell symbols. Authored line icons at 1.75 stroke.
STORY: The student sees the whole course at once, finds where they stopped, reads a topic in their language, checks themselves with exam-style questions, and watches cells fill.
FIRST VIEWPORT: Top bar (app name, EN|हि toggle); a Continue strip with the last topic; then the Organic block: legend swatch + heading, 3-column grid of element cells (number top-left, symbol centre, short title, progress strip on the bottom edge). Bottom navigation: Chart, Search, Saved, Progress.
FORM: Element-cell system across screens: chapter header is a large cell, quiz answer options are A-D cells, quiz progress is a row of mini cells. seed: none (unavailable)
Signature interaction: a chapter cell's progress strip and tint fill as topics are read and questions answered correct.
Motion: 180 ms fade-through between screens; option cell fills on answer; nothing on load.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
