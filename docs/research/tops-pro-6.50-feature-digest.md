# TOPS Pro 6.50 User Guide — Combined Digest (All Chapters/Appendices)

_Consolidated from digest-1.md through digest-5.md, covering the full guide (19,675 lines, Ch.2-19, App. A-I)._


---

# TOPS Pro 6.50 User Guide — Digest 1 (Ch.2–4: The Basics, Advanced Features, Publishing an Analysis; lines 1–3075)

## 1. Feature Inventory

- [CORE] Define a Package Design Sequence (ordered chain of stages, e.g. bulk→bag→carton→shipper→pallet→truck) via Button-Style Menus or Right-Click Menu p.2-6–2-9
- [CORE] Per-stage Parameters dialogs for each stage icon (carton, shipcase/shipper, pallet/unitload, vehicle, etc.) p.2-9
- [CORE] "Calc" — generate all possible solutions for the defined sequence/parameters p.2-10, p.2-15
- [CORE] "View" — open Analysis View / solution panels (enabled only after Calc) p.2-10
- [ADV] Incomplete-analysis guard: clicking Calc with missing data auto-opens the needed dialog and prompts for missing values p.2-10
- [CORE] Analysis View: 3-pane layout — Solution View (3D graphic), Statistics View, Solution List p.2-16
- [CORE] Solution List: sortable (click bold column headers), multi-column stats, scrollable, up to 50 best solutions shown p.2-16, p.2-22
- [ADV] Solution List tab view: per-design-sequence-stage tabs at top; per-pallet/vehicle tabs at bottom; "Optimize for all Pallets" (one combined list) vs "Optimize for each Pallet" (grouped lists) p.2-23–2-24
- [CORE] Alternate Pallet Pattern buttons: for one solution, multiple valid case-arrangement configurations, selectable via buttons beside the pallet (not separate solutions) p.2-17–2-19
- [ADV] 3D Rotation buttons (horizontal/vertical) for solution graphic p.2-19
- [LEGACY] Copy to Clipboard button for 3D graphic (Windows clipboard) p.2-19
- [ADV] Show CASY on/off toggle on diagram p.2-19
- [CORE] Layer Parameters button — opens per-layer editing (rotation, pads, caps, slipsheets, trays, secondary pattern) p.2-19, p.2-25
- [ADV] Show Dims on/off toggle; dependent on "UL Size as Pallet Size" config switch p.2-19
- [ADV] Package Instruction annotation per stage (e.g., corner post, plastic wrap text) p.2-19, p.2-32
- [CORE] Scroll bar to step through successive solutions in Solution View p.2-19
- [ADV] RFID button: Sort-by-RFID (adds RFID Blockage column, sorts list) and RFID placement-optimization screen (max readability on shipcase face) p.2-19–2-20
- [LEGACY] Print button directly from Solution View / Quick Print dialog p.2-20
- [ADV] Strength button: switch between QStrength and standard Stacking Strength analysis p.2-20
- [CORE] Modify button → Pallet Pattern Editor: add/remove/reposition shipcases on a pallet manually p.2-20
- [ADV] Solution View right-click menu: Next/Previous (step through stages), Cancel, Show submenu (dimensions, contents, bitmaps, CASY style, shrinkwrap, strapped, markers), View submenu (3D, plan, front, side, as text/statistics, single stack, pop-top, double stack, assembly, exploded) p.2-20
- [ADV] Divider 3D / Divider Plan views (when shipcase includes dividers) p.2-20–2-21
- [LEGACY] Save Image (bitmap/JPEG/PDF) from right-click menu p.2-21
- [ADV] Pop Corner view (expose one corner of unitload) and Clear Case view (transparent cases) p.2-21
- [CORE] Statistics View pane: detailed per-solution stats mirroring list columns; configurable columns via Configuration > Statistics Tab p.2-22
- [ADV] Measurement units (English/Metric) set in Configuration, applied to Solution List p.2-23
- [CORE] UnitLoad Layer Parameters: rotate selected layers, apply secondary pattern, add caps/pads/slipsheets/trays per layer, selection granularity (one/many/all/none) p.2-26–2-28
- [ADV] Layer Parameters "Basic" tab: per-layer checkboxes + global Function Buttons (Rotate All, Pad All, Clear Caps, Clear 2nd Pattern, etc.) p.2-26
- [ADV] Layer Parameters "Advanced" tab: Layer selection scope (none/alternate/custom/basic), Custom Layer Setup (explicit list e.g. "1,2,5,7,9" or every-Nth-layer; required beyond 28 layers), define New slipsheet/pad/tray/cap accessory p.2-27
- [ADV] 14 Layer Parameters function buttons: Rotate All/Top2/Clear; Pad All/Even/Clear; Slips for All/Clear; Trays for All/Clear; Caps for All/Clear; 2nd Pat for All/Clear p.2-28–2-29
- [ADV] Filler options: None, Middle Filler, End Filler (fills inter-layer gaps to prevent load shift) p.2-30
- [ADV] Spread options: Pack Tightly, Spread to Layer Edge, Spread to Pallet Edge p.2-30
- [ADV] Rotate options: Length Flip, Width Flip, Length+Width Flip, Rotate 90° p.2-30
- [CORE] Print Preview / Print Parameters: page layout (11 types), heading text, selectable content areas, bottom notes, printer color mode, double-stack print option, print analysis name, show graphics/CASY toggle, font size (3 sizes) p.2-31–2-33
- [LEGACY] Package Instruction placement option (with 3D graphic vs below layout) p.2-33
- [LEGACY] Email report as JPEG attachment / Email as TOPS text (.txt) for re-import by another TOPS user p.2-34, p.2-44
- [LEGACY] Direct Export to PDF (built-in PDF writer, no Acrobat needed) p.2-35, p.2-45
- [LEGACY] Add Text/Lines/Images to printed output (annotate Print Preview, drag-resize, paste bitmap) p.2-35–2-37
- [LEGACY] Company logo configuration via TOPSPRO.INI LogoPath / renaming tops.BMP p.2-38
- [LEGACY] Printer Pen Width config (line thickness; disabled when CASY on) p.2-38
- [LEGACY] Copy graphics / entire Print Preview to Windows clipboard (color or B+W); paste into Word/PowerPoint; Paste Special (Picture/Bitmap/DIB/Enhanced Metafile) p.2-39–2-42
- [CORE] Save Analysis to database (not filesystem); title ≤31 chars; folder tree organization; approved vs working (unapproved) status; duplicate-name handling p.2-43–2-44
- [ADV] Analysis Save As: Sort by Name/User/Date; Folders tree with New Folder; Show filter (Approved/Working/All) p.2-44
- [LEGACY] Email Stacking Strength Board Combo List as .HTM attachment p.2-45
- [ADV] Carton "New" vs "Database" vs fixed-size design modes; Shipcase "New"/"Database"/"Multiple" design modes (optimizer searches a size range or the case database) p.3-5, p.3-17
- [CORE] Carton dimension range input (min/max per L/W/H in 0.25" steps) plus fixed total internal Volume constraint, to broaden solution search p.3-10–3-11
- [ADV] Carton Select-All of generated carton arrangements to feed forward into shipcase/pallet optimization p.3-13
- [ADV] Shipcase Database "All" vs "Multiple" option (search all shipcases in DB, or user-curated subset via Select Items Add/Remove/Add All/Remove All) p.3-17, p.3-45–3-46
- [ADV] UnitLoad Options dialog: restrict calculation to selected Pattern Styles (e.g., 1-Block, 2-Block) via checkable list with g.o.d. preview thumbnail p.3-6, p.3-24
- [ADV] Knockdown (KD) Analysis: model collapsed/flat cartons, auto-calc KD dimensions from erected dimensions & caliper, bundle KD flats into a shipcase ("Bundle (Invisible)" style), KD button auto-computes dims p.3-19–3-23
- [ADV] Shipcase Options sizing caps for KD bundles: Max Cartons along Length/Width/Height (depth) p.3-22
- [ADV] "Combine Report"/Combined Report: merge KD and erected-box analyses (or any two analyses/up to five solutions of one analysis) into one printout p.2-... / p.3-44, p.3-45
- [LEGACY] Paste-On Graphics: apply bitmap decals (logo) to carton/shipcase/tray/drum/tub/bucket/bottle/bag/can faces; requires Show Graphics/CASY on; auto-shrunk to ≤64×64px; no monochrome bitmaps; background-color transparency via corner pixel; rotate decal 90° increments p.3-27–3-30
- [LEGACY] Export graphic to BMP(color/B+W)/EPS/TIFF/PCX/JPEG/HTML/PNG/PDF/WMF p.3-31–3-32
- [ADV] Export Product Report → CSV for Access/Excel/etc, covers every product on an approved package profile p.3-33
- [ADV] Export Case / Export Carton → ASCII comma-delimited text for 3rd-party tools (e.g. Design Axis Package for DOS); selectable style (RSC, Tuck, etc.) p.3-34–3-35
- [CORE] Export Analysis → ASCII or XML, for transfer between TOPS copies (same/higher release) or backup; export All or Ctrl-click multi-select; Search dialog p.3-36
- [ADV] Export to Robotic Palletizer: export one pallet-pattern layer arrangement to ASCII text consumed by robotic palletizers; configurable coordinate system, delimiter (comma/semicolon/tab), unit of measure, optional pallet/shipcase/layer metadata p.3-37–3-38
- [LEGACY] Artios CAD integration (bi-directional): import L/W/H/Box Style from Artios into a TOPS template (as Box/erected or KnockDown; choice of bundled/shipcase/custom/new-analysis templates); export box (or box+pallet 3D) dimensions from TOPS back to Artios p.3-39–3-43
- [LEGACY] Quick Print Template System: batch-print multiple pages, reusable standardized report styles p.3-44
- [ADV] Control of Displayed Statistics: toggle individual stat columns (e.g., slack, RSC Area, Bulge) on printouts, via Configuration Statistics Tab p.3-44
- [CORE] Publish Analysis to Web (FTP) or Local Network: organizes analyses into "albums," generates XML/HTML pages, viewable via browser at http://URL/FolderName/AlbumName.html or via file explorer p.4-1–4-5
- [ADV] Publish Profile management: Profile Name, New/Save/Remove Profile, Web vs Local Network type, Site details (Address/Remote Path/User/Password or local Path), Connect/Disconnect, Album create/select/remove, Analysis Add/Remove to album, File Transfer Status (FTP log) p.4-2–4-4
- [LEGACY] Set Background (wallpaper) image for Control Panel — custom graphic, Center or Stretch position p.2-8
- [LEGACY] Template Toolbar / Save-As-Template: save a Package Design Sequence (chain of stage icons) as a reusable template button p.2-6, p.2-11–2-12
- [CORE] Modify Parameters shortcut (Windows Toolbar) to re-open any stage's parameter dialog without losing analysis position; re-running Calc regenerates solutions after edits p.2-15, p.2-5

## 2. Data Model

### Carton (p.3-4, 3-10, 3-19–3-22)
- Dimensions: Length, Width, Height (inches in examples; inside or outside, selectable) — e.g. fixed 6×2×4 in.
- Mode: Fixed size, New (range), Database, KnockDown
- Range mode: per-dimension Min/Max with increment (example: ±0.25" from nominal, i.e. 5.75"–6.25" for a 6" dimension)
- Volume: fixed total internal volume constraint usable instead of/along with dimension ranges (example: 48 cubic inches)
- "Round to nearest 1/16"" checkbox (industry-standard rounding) — noted on Shipcase dialog, likely also applies elsewhere
- KnockDown fields: Carton dimension + Caliper (material thickness) of erected carton; Vert column checkbox (e.g. check Width) to specify which dimension lies flat when knocked down; KnockDown Options sub-dialog (auto-computed KD dimension populates "KnockDown" column next to carton dimension)
- Graphics: optional Paste-On Graphic assignment (Top/Front/Back/Right/Left), rotate in 90° steps

### Shipcase / Shipper (p.3-4–3-5, 3-10, 3-16–3-17, 3-21–3-22, 3-29)
- Case mode: New (design optimum), Database (search DB), Multiple (curated DB subset)
- Dimensions: Inside or Outside (selectable)
- Style: e.g., RSC (regular slotted container), Tuck, Bundle (Invisible — used for KD bundles)
- Vert: which carton dimension is vertical in the shipcase (governs load orientation onto pallet), default Height
- Sizing modes: Values (explicit list, e.g. "10, 12, 24" or "20, 25, 30"), Range (Min Count/Max Count, e.g. 1–1000 to search entire DB)
- Shipcase Options sub-dialog: Max Cartons along Length/Cartons, Max Cartons along Width/Cartons, Max Cartons along Height/Cartons (depth) — constrains carton packing inside the shipcase/bundle (example: 1×1×100 for single-file KD bundle up to 100 deep)
- Weight: gross weight field (example: 10 lbs for 17×13×11 in. case)
- Graphics: Paste-On per face (Front/Back/Left/Right/Top), transparent-background rule based on lower-right pixel color

### UnitLoad / Pallet (p.2-13–2-14, 3-5–3-6, 3-22–3-23)
- Pallet type: standard GMA Notched pallet referenced as default; presumably other pallet types configurable (see other chapter)
- Maximum Overhang: separate Length and Width fields, numeric (example: set to 0 for flush load)
- UnitLoad Options sub-dialog: Pattern Styles checklist — named styles include "1 Block" and "2 Block" (others implied, not enumerated here — see Appendix D, Pallet Patterns)
- g.o.d. (Graphic Online Display) preview window shows a thumbnail of the selected pattern style

### Vehicle / Transit Vehicle (referenced only; p.2-9) — parameters dialog exists but not detailed in this range; see other chapter.

### Layer (unitload layer) accessory fields (p.2-27)
- Layer number (sequential; custom setup needed beyond 28 layers)
- Rotate (bool per layer)
- Pad Under (bool)
- Slipsheet (bool)
- Tray (bool)
- Cap (bool)
- 2nd Pat / secondary pattern (bool) — pulls in an alternate/secondary pallet pattern for that layer
- Layer accessory "New" definition: slipsheet, pad, tray, cap can be newly defined via a Pre-defined/New picker

### Filler, Spread, Rotate (layer-level settings, p.2-29–2-30)
- Filler: None / Middle Filler / End Filler
- Spread: Pack Tightly / Spread to Layer Edge / Spread to Pallet Edge
- Rotate: Length Flip / Width Flip / Length and Width Flip / Rotate 90 Degrees

### Solution List columns (statistics; stage-dependent, p.2-22–2-23, 3-26)
- Select (checkbox for comparison)
- Sol (solution index)
- Case Wgt (gross weight of shipcase)
- Vol (ID) (inside-dimension volume)
- Slack (Len, Wid, Hgt) — unused space along each axis
- Ptrn Type (stacking pattern name; see Appendix D)
- Cubic Eff (Shipcase) (%) — cubic utilization of the shipcase fill
- Dim Vert — which dimension is vertical
- Unitload Width
- Height (of unitload incl. pallet)
- Unitload Weight (incl. pallet)
- Cases/Layer
- Layers/Unitload
- Cases/Unitload
- Area Efficiency (%) — pallet footprint area used
- Cubic Efficiency (%) — pallet cubic volume used
- RFID Blockage (added only when Sort by RFID active) p.2-20
- Cart/UL (cartons per unitload) seen in exercises p.3-7, p.3-13
- KD-analysis unitload list reported to show 15 info columns total (not all individually named) p.3-26

### Publishing entities (p.4-2–4-3)
- Publish Profile: Profile Name, Type (Web/Internet or Local Network)
- Site (Web): Address (IP/URL), Remote Path, User Name, Password
- Site (Local Network): destination Path
- Album: name, list of member analyses
- Analysis: each has a title (≤31 chars, per Save), approval status (Approved/Working), User, Date (date/user only recorded for analyses created in later TOPS versions)
- File Transfer Status: FTP transaction log

## 3. Algorithms & Rules

- Pallet pattern types named explicitly in this range: "1 Block" and "2 Block" (UnitLoad Options Pattern Styles checklist); full taxonomy deferred — "For detailed information about pallet patterns, please refer to Appendix D, Pallet Patterns" p.2-22, p.3-6
- Solution ranking/sorting: Solution List columns shown in bold italics are clickable to sort ("the solutions can be sorted based on that data") p.2-22; in the exercises the system is observed to list solutions with "the best solutions listed first" ranked by Cart/UL (cartons per unitload) descending p.3-7, p.3-13
- Efficiency metrics (two distinct ones defined):
  - Cubic Eff (Shipcase): "percentage of cubic area used ... based on how much space is being used versus the space you're trying to fill in the shipcase" p.2-23
  - Area Efficiency: "percentage of the pallet area that is used ... based on how much pallet area is covered by shipcases" p.2-23
  - Cubic Efficiency (unitload-level): "percentage of cubic area that is used in the configuration ... how much space is being used versus the space you are trying to fill" p.2-23
  - No numeric formulas given beyond this ratio description (no explicit equation text present in this range)
- Alternate Pallet Patterns are multiple valid case layouts for the *same* solution (not separate ranked solutions) — explicitly called out as a distinction builders must preserve p.2-18
- Rotation model: layer-level rotate operates about horizontal/vertical axes in 3D view; discrete rotate options are Length Flip, Width Flip, Length+Width Flip, Rotate 90° p.2-30
- Spread model determines lateral positioning of cases within a layer relative to layer/pallet edges — three discrete modes, no numeric formula given p.2-30
- Filler logic: inserted to prevent load shifting, placed at Middle or End of the layer, "None" disables p.2-29
- Secondary pattern ("2nd Pat") mechanism: a user-predefined alternate layer pattern that can be swapped in per layer or for all layers, distinct from primary pattern p.2-26, p.2-28
- Max solution count observed: engine commonly surfaces up to 50 solutions (Solution List pane described as showing "best 50 (if there are 50)") p.2-16; exercises show 50, 20, 19, 3, 2 solutions depending on constraints
- Carton-to-shipcase search: when Carton dimensions given as ranges (e.g., ±0.25") combined with a fixed Volume, the optimizer explores the combinatorial space of valid L×W×H combos meeting the volume constraint, generating multiple carton "arrangements" that can each be selected (or Select All) to feed the shipcase/pallet optimization stage p.3-10–3-13
- Shipcase Database search (Exercise 3): setting Sizing=Range with an intentionally oversized Min/Max (1–1000) forces the optimizer to evaluate every shipcase row in the database rather than a specific count p.3-16–3-17
- Knockdown geometry derivation: given erected box dimensions + material caliper, TOPS computes the knocked-down (flattened) dimensions automatically (KnockDown button); user marks which axis (e.g., Width) lies flat via a Vert checkbox so KD flats lay correctly inside the shipcase p.3-20–3-22
- UnitLoad Options Pattern Styles act as a hard filter — only solutions whose pattern style is checked are generated/returned (e.g., restricting to 1-Block only eliminates 2-Block results) p.3-23–3-24
- RFID Blockage metric: computed per solution to represent how much a given pallet/case arrangement blocks RFID tag readability on shipcase faces; "Sort by RFID" re-sorts the Solution List by this metric and adds it as the last column; toggling again removes it p.2-19–2-20
- KD analysis produces two linked solution layers: Shipcase (bundle) solutions first, then for each selected shipcase solution, a dependent set of UnitLoad solutions ("UnitLoad Solution View is driven by the selected shipcase solution") — a two-stage dependent optimization chain p.3-25–3-26
- Combined Report algorithm not itself computational — it is a presentation merge of up to two analyses or up to five solutions of one analysis onto a single printout p.3-44 (cf. Chapter 11 reference)

## 4. Outputs

- Views: 3D (default unitload graphic), Plan (top-down), Front, Side, Text/Statistics, Single Stack, Pop Top, Double Stack, Assembly, Exploded, Divider 3D, Divider Plan, Pop Corner, Clear Case p.2-20–2-21
- Statistics View pane: full tabular stats per solution (configurable columns) p.2-21–2-22
- Print Preview / printed reports: page layouts — Full Page, Horizontal Split, Vertical Split, 3-Way (Bottom/Top/Left/Right), Quad Split, 5-Way, 5-Way Down, 6-Way Fixed/Scaled/Down (11 total) p.2-30–2-31; each layout exposes N selectable content "Areas" (1–6) that can show 3D View, Plan View, Statistics, etc.; heading text, bottom Notes text (with `\`` line-wrap tip), Additional Notes (Label Format, Test Weight, Package Quantity), B+W/Color, Double Stack Unitload toggle, Print Analysis Name, Show Graphics/CASY, 3 font sizes (Regular 10pt, Small 8pt, Very Small 6pt Helvetica), Package Instruction placement (with-3D vs below-layout) p.2-31–2-33
- Export formats: graphics — BMP (Color/B+W), EPS, TIFF, PCX, JPEG, HTML, PNG, PDF, WMF p.3-31–3-32; Product Report — CSV (ASCII comma-delimited) p.3-33; Case/Carton — ASCII comma-delimited text (3rd-party case/carton style tagged, e.g. RSC/Tuck) p.3-34–3-35; Analysis — ASCII text or XML p.3-36; Robotic Palletizer — ASCII text, one pallet layer, delimiter choice (comma/semicolon/tab), coordinate system choice, unit of measure, optional pallet/shipcase/layer metadata p.3-37–3-38
- Direct PDF export (built-in writer) of Analysis / Pallet Report / Package Profile, default filename tops.pdf p.2-5, p.2-45
- Email outputs: JPEG attachment of a printed report; TXT (TOPS-proprietary, re-importable) analysis file; HTML Stacking Strength Board Combo List p.2-44–2-45
- Published Web/Network output: per-album XML + HTML pages, browsed at `http://URL/FolderName/AlbumName.html` or via local file browser p.4-4–4-5
- Robotic Palletizer sample output: per-layer text file enumerating pallet + shipcase + per-case placement info for one layer (example given: 30 shipcases in one layer) p.3-38

## 5. Workflows (step-by-step, as described)

1. **Simple shipcase→pallet analysis** (p.2-11–2-15): select Shipper+Pallet icons → (optional) Save as Template → set Shipcase Parameters (dims, weight) → OK → set Unitload Parameters (zero overhang) → OK → Calc → Analysis View appears.
2. **Revise parameters pre-Calc**: click stage icon → edit dialog. **Post-Calc**: use Modify icon on Windows Toolbar → pick parameter type → edit → OK → regenerates solutions p.2-15.
3. **Print an analysis** (p.2-30–2-34): File→Print Preview→Analysis → configure Page Layout, Heading, Areas 1–N, Notes, printer/font/toggle options → OK → Print Preview shown → optionally Zoom, Email, export PDF, Add/Edit Text → Print.
4. **Annotate printed output** (p.2-34–2-36): Add/Edit Text button → click target area → type text → right-click for Line/Arrow → drag to place/size → Edit menu→Paste Pict From File for images → drag/resize → Print → Close → prompted to save → name file → OK.
5. **Save analysis** (p.2-43–2-44): Save icon → Analysis Save As dialog → enter title (≤31 chars) → choose folder (default Main Folder) → saved as DB record (not a file).
6. **Email a report** (p.2-44–2-45): either from Open Analysis dialog (select + Email button) or from an open analysis's Print Preview (Email button) → JPEG attached to default mail client.
7. **Export to PDF directly** (p.2-45): Export menu → PDF (or from Print Preview, Export→PDF) → Get Export File Name dialog → choose folder/filename (default tops.pdf) → Save.
8. **Exercise 1 — Fixed Carton→New Shipcase→Pallet** (p.3-4–3-8): build Carton-Shipper-Pallet sequence → set fixed Carton dims (6×2×4) → OK → Shipcase: Case=New, Dimensions=Inside, Round to 1/16" on, Sizing values 10/12/24 → OK → Pallet: Options→select only 1-Block & 2-Block pattern styles → OK → UnitLoad Parameters OK (default GMA Notched pallet) → Calc → 50 solutions ranked by Cart/UL → pick a solution (e.g. #6, 10 cartons/case, 1,600 cartons/unitload) → Next through stats → Next returns to Control Panel → Print & Save.
9. **Exercise 2 — New Carton (ranged)→New Shipcase→Pallet** (p.3-9–3-14): same sequence → Carton: enter L/W/H ranges at 0.25" increments + fixed Volume 48 in³ → OK → Shipcase: Case=New, Inside, Sizing Value=10 → OK → Pallet Options: 1-Block & 2-Block only → OK → Calc → carton-arrangement list appears → Select All → OK → 20 unitload solutions generated (best carries 1,680 cartons vs. 1,600 in Exercise 1, a +80 carton / +5% gain by relaxing carton dims to 6.29×2.04×3.93 at same 48 in³ volume) → choose solution → Next (stats) → select → Next → Print & Save.
10. **Exercise 3 — Shipcase Consolidation (database search)** (p.3-15–3-18): sequence → fixed Carton 6×2×4 → Shipcase: Case=Database, DataBase=All, Dimensions=Inside, Sizing=Range Min 1/Max 1000 (forces full DB scan) → OK → Pallet Options: 1-Block & 2-Block only → OK → Calc → 50 solutions from existing DB shipcases, ranked by Cart/UL → review underhang/overhang/cubic efficiency tradeoffs → select → Next (stats) → Next → Print & Save.
11. **Exercise 4 — Knockdown Analysis** (p.3-19–3-26): sequence → Carton: select KnockDown, enter erected dims+caliper (6×2×4), check Vert box (e.g. Width) so flats lay flat → click KnockDown button → OK (dialog auto-populates KD dimension column) → OK carton → Shipper: Case=New (default), Style=Bundle (Invisible), Dimensions=Outside, Vert=Height (default), Sizing=Values 20/25/30 → Options: Max Cartons along Length=1, Width=1, Height=100 → OK → OK shipcase → Pallet: zero Max Overhang L/W → Options: select only 1-Block, deselect all others → OK → OK pallet → Calc → Shipcase stage shows 3 bundle solutions (Shipcase Solution View / UnitLoad Solution View driven by it / Shipcase Solution List) → select a shipcase solution → Next → UnitLoad stage shows 2 solutions (UnitLoad Solution View / Statistics / Solution List, 15 info columns) → select unitload solution → OK → Control Panel → Save.
12. **Paste-On Graphics** (p.3-27–3-30): View menu→Show Graphics/C.A.S.Y. (must be on first) → open Shipper icon → enter dims (10×7.5×5) → OK → Graphic button → Assign Graphics dialog (linked to g.o.d. preview) → for each face (Front/Right/etc.) click Browse → pick bitmap (e.g. tops.bmp) → OK → g.o.d. updates; optional Rotate buttons (±90°) to spin preview.
13. **Export a graphic** (p.3-31–3-32): select/activate graphic window → Export menu → choose format (e.g. BMP Color) → Save File As dialog → enter filename/path → OK.
14. **Export Product Report / Case / Carton / Analysis / Robotic Palletizer** (p.3-33–3-38): each via Export menu → respective dialog (auto-fills default path/filename) → edit filename/style/options as needed → Export → confirmation message.
15. **Artios↔TOPS integration** (p.3-39–3-43): one-time Artios Defaults setup pointing to TOPS exe/ini path, Fixed Filename plot option; then from Artios "Export to TOPS" → login TOPS → choose Box or KnockDown import type → name the analysis → Set Up Box Parameters dialog (Primary vs Shipcase import, TOPS Style, Add to Database, template choice among 4 listed templates) → TOPS runs analysis on imported data → optionally run KD analysis via "KD" button → use Combine Report for a single KD+erected printout. Reverse direction: Windows Toolbar Integration button → Send to Artios dialog → choose Box-only or Box+Pallet data → Export → launches Artios with dims (and 3D unitload image if Box+Pallet chosen).
16. **Shipcase Database Multiple-selection** (p.3-45–3-46): Shipcase Parameters → Case=Database → Multiple button → Select Items dialog (available list left, selected list right) → select + Add (repeat), or Add All; Remove/Remove All to undo → OK stores selection.
17. **Publish an analysis** (p.4-1–4-5): File menu → Publish Analysis → To Web or To Network → Publisher dialog: choose/create Profile (name, type) → enter Site info (Web: Address/Remote Path/User/Password; Local: Path) → Connect (populates Album list from site) → select or create Album (New Album button + name) → in Analysis section move analyses from "Available for Publishing" to "Existing Analysis is Selected" via Add/Remove → TOPS converts images to XML/HTML and transfers them (FTP log shown in File Transfer Status for Web) → view via browser URL pattern or local file browser.

## 6. Open Questions / Ambiguities

- Full enumeration and geometric definition of pallet pattern types beyond "1 Block"/"2 Block" (named here) is deferred to Appendix D, Pallet Patterns — not available in this range; a builder needs that appendix to know the complete pattern taxonomy (e.g., column stack, pinwheel, brick, interlocking types are industry-standard but not confirmed by name in this text yet).
- No explicit numeric formulas given for Area Efficiency / Cubic Efficiency / Cubic Eff (Shipcase) — only the plain-language ratio description ("space used vs. space you're trying to fill"); exact denominator definitions (gross pallet footprint vs. load footprint; full cube to max height vs. actual stack height) are not specified here.
- Overhang/Underhang are referenced as selection criteria (p.3-17) and as a settable Max Overhang Length/Width field (p.2-14, p.3-22), but Underhang's definition/limits and the full Max Height/Max Weight/vehicle-constraint model are not covered in this range — likely detailed in Chapter on UnitLoad/Vehicle Parameters elsewhere.
- The relationship/precedence between the 50-solution cap mentioned generally (p.2-16) and the exercise-observed varying solution counts (50, 20, 19, 3, 2) isn't formalized — unclear if 50 is a hard engine cap or a default display limit.
- "2nd Pat" (secondary pattern) mechanics — how a secondary pattern is itself authored/defined — are mentioned ("use the secondary pattern set up for selected layers") but the authoring dialog isn't shown in this range.
- Vehicle/Transit Vehicle parameters (dimensions, max weight/height, loading rules) are named as a stage icon but not detailed here — "see other chapter."
- Appendix B (Dialog Boxes) and Appendix C (Menu Options) are repeatedly cross-referenced for exact field-level detail on dialogs summarized only at a high level here (e.g., full Configuration dialog options, Analysis Search dialog, Export to ASCII dialog fields).
- Chapter 9 (Stacking Strength), Chapter 11 (Printing), Chapter 16 (RFID) contain the authoritative detail for those subsystems; only pointers appear in this range.
- Knockdown Options sub-dialog fields (beyond "leave default") are not itemized — the guide just says "leave the settings as is."
- It's unclear whether "Round to nearest 1/16"" rounding applies only to Shipcase sizing or system-wide to all dimensional calculations.
- Data types/ranges (min/max allowable values, decimal precision, unit systems per field) for virtually all numeric inputs (dimensions, weights, overhang, counts) are not stated as formal validation rules anywhere in this range — only example values are given.

---

# TOPS Pro 6.50 User Guide — Digest 2 (Chapters 5–8, lines 3077–5280)
Source: Chapter 5 "Package Pattern and Divider Editor" (p.5-1–5-26), Chapter 6 "MixPro Mixed Pallet Editor" (p.6-1–6-20), Chapter 7 "MixPro Mixed Tray Editor" (p.7-1–7-14), Chapter 8 "Create A Shape Yourself (CASY)" (p.8-1–8-15).

## 1. Feature Inventory

### Chapter 5 — Pattern/Shipcase Editors & Divider Editor
- [CORE] **Pallet Pattern Editor**: manual reconfiguration of boxes on a generated pallet solution — move, remove, add individual boxes within one-to-four-block patterns, diagonals, or previously edited patterns (p.5-1).
- [ADV] Edits apply per-column, replicated across every layer (not whole-pallet edit) — architectural constraint of the editor (p.5-1, note).
- [CORE] **Vehicle Load Editor**: same mechanics as Pallet Pattern Editor but applied to re-layout pallets/cases inside a transit vehicle (p.5-1, 5-14).
- [ADV] **Interactive Shipcase Sizing Editor**: reconfigure arrangement of items inside an intermediate pack/shipcase (add/remove/move cartons); includes Auto Size to grow the shipcase to fit (p.5-1, 5-16).
- [ADV] **Custom Divider Editor**: graphical tool to design dividers/partitions for a carton or shipper, with per-partition height/width/alignment control; savable to DB for reuse (p.5-1, 5-22).
- [CORE] Add-a-Box: drag a new box into an empty pallet space, oriented per horizontal/vertical option (p.5-4, 5-13).
- [CORE] Horizontal/Vertical orientation toggle for added boxes (p.5-4).
- [CORE] Flush Up/Down/Left/Right buttons — snap selected box(es) flush against nearest neighbor; two directions combinable (p.5-4, 5-10/11).
- [ADV] Snap to Overhang — constrains flush moves to the allowable-overhang setting from Unitload Parameters; requires Flush buttons enabled (p.5-5).
- [CORE] Color drop-down — recolor one or multiple selected boxes (p.5-4).
- [CORE] Rotate button — rotate highlighted shipcase 90°/180° (p.5-4).
- [CORE] Restore button — discard edits, reset editor to original computed pattern (p.5-5).
- [CORE] Cancel button — discard edits and close editor (p.5-5).
- [CORE] OK button — commit edits and return to Analysis View (p.5-5).
- [LEGACY] Shrink Fit / Auto Size buttons marked "Not applicable" in Pallet Pattern Editor context (used instead in Shipcase editor) (p.5-5).
- [CORE] Align Left/Right/Up/Down — select multiple boxes, first-selected = anchor; align rest to anchor in chosen direction (p.5-5, 5-8).
- [CORE] Spread Horizontal/Vertical — equalize spacing among selected boxes along an axis (p.5-5, 5-9).
- [CORE] Center Horizontal/Vertical/All — center selected (or all) boxes on the pallet along one or both axes (p.5-5/5-6).
- [CORE] Layer selector drop-list — scope edits to one specific layer or "all layers" (p.5-6).
- [CORE] Multi-select via Shift-click (p.5-7) and via rubber-band drag-select (only fully-enclosed boxes selected) (p.5-7).
- [CORE] Remove a box — drag it outside the Top View pane bounds; leaves empty slot (p.5-12).
- [CORE] Three-pane editor layout: Top View (2D plan, primary interaction surface), 3-D View (rotatable via Shift+arrow keys), Pallet View (transparent boxes showing deck-board alignment) (p.5-6).
- [ADV] Vehicle Pattern Editor reuses rubber-band/shift-click selection and Add-a-Box to rearrange pallets inside a vehicle, with per-layer scoping (p.5-14/15).
- [ADV] Shipcase Sizing Editor "Auto Size" option: automatically resizes shipcase as cartons are moved/added/removed (p.5-18); prompts "Box size was changed, continue?" on OK if size changed (p.5-20).
- [ADV] "Shrink Fit" option (shipcase context) — shrinks case so contents pack tightly (p.5-18).
- [ADV] Layer Parameters menu — can mark an individual layer to be rotated 180° within a shipcase (Edit > Layer Parameters) (p.5-20/21).
- [ADV] Shipcase Sizing Editor also available at Intermediate Package level and for other primary types (cans, cartons) (p.5-21).
- [ADV] Divider Editor Draw Mode vs Select Mode: Draw Mode click toggles existence of a partition cell; Select Mode highlights (red) existing partitions for property edits via right-click (p.5-24).
- [ADV] Add All / Remove All / Select All buttons in Divider Editor (p.5-24).
- [ADV] Divider partition properties via right-click context menu: **Size** (Width % of box width, Height % of box height) and **Alignment** (e.g., Left/Right) (p.5-25).
- [ADV] Prompt "Divider in the edge(r)?" (Yes/No) when opening divider editor — determines whether edge partitions are included (p.5-24).
- [ADV] Save custom divider to DB via Define Dividers dialog with a Description/name field (p.5-25).
- [LEGACY] Divider is validated against a specific product count/arrangement (e.g., 4x3); applying to an incompatible arrangement throws an error (p.5-26) — tight coupling to case internal layout, worth noting as a constraint rather than rebuilding verbatim.

### Chapter 6 — MixPro Mixed Pallet Editor
- [ADV] **MixPro Mixed Pallet Editor**: build a single pallet mixing multiple distinct SKU shipcases of different sizes, for retail/club-store display pallets (p.6-1).
- [ADV] **Calc Wizard / MixPro Auto Load Generator**: automatic engine that places mixed-size shipcases onto a pallet, optimized "by layer" or "by column"; has a Speed↔Space optimization slider (p.6-1/6-14/6-15).
- [CORE-ish/ADV] Pallet button — choose/define pallet (dimensions, overhang, max load height) from DB (p.6-2, 6-4).
- [ADV] Filter button on shipcase list — filter by shipcase/tray type; "All" shows everything MixPro supports (p.6-2).
- [ADV] Shipcase List vs Pick List two-list pattern: browse available shipcases, double-click to move into an active "pick list" tracking case count, L/W/H per SKU (p.6-2, 6-3, 4-38/4-39-equiv).
- [ADV] Define > Shipping Case — create a brand-new shipcase (name, dimensions, color, label) directly inside MixPro, saved to DB (p.6-3/6-4).
- [LEGACY] Paste-on graphic images / texture editing on shipcase faces (Graphic button) (p.6-4, 6-9 "Edit Texture").
- [ADV] Contents button — attach CASY trays as contents of a newly defined shipcase; only available for newly-defined shipcases before first save (p.6-4).
- [CORE] Manual placement: select item in pick list → graphic appears in "g.o.d." (graphic online display) preview → drag onto pallet image to place (p.6-5/6-6).
- [CORE] Rotation control for placed case: rotate by selecting which dimension is vertical and which face points outward; click a face to set it down, click top face to rotate 90° (p.6-5/6-6).
- [CORE] Snap feature (toggle, green check/red X) — auto-flushes newly placed case to nearest side/corner of pallet; can be disabled for freeform placement (p.6-6).
- [CORE] Manual build-up loop: repeatedly drag cases to build walls/rows until target quantity per SKU reached, across multiple SKUs sequentially (p.6-6/6-7).
- [ADV] Load-level alignment (acts on entire load, not individual cases) — Align Top/Bottom/Left/Right, Align Vertical/Horizontal (compact-center) (p.6-8).
- [ADV] Label toggle — show/hide shipcase labels (p.6-9).
- [LEGACY] Edit Texture — add graphics to shipcase faces (p.6-9).
- [ADV] Show Contents toggle — reveal CASY-tray contents visualization (p.6-9).
- [ADV] Show Front Face toggle — display the designated "display face" of shipcases (p.6-9).
- [ADV] Add Corner Posts — adds corner posts to the unit load with user-defined width/thickness (p.6-9).
- [ADV] **Layer-based mixed-pallet build**: Layers button opens "Layer Generation Screen" listing candidate layer patterns (pattern type, case count, area % utilization, L/W/H) with an illustration pane and a "Number of Layers" input, capped by remaining pallet space (p.6-10).
- [ADV] **Layer manipulation context menu** (right-click a layer/placement block): Properties (name, L/W/H, weight), Rotate 90°, Rotate 180° (used to turn display/front faces outward for club-store aisle display), Break (splits a multi-case placement block into individual shipcases so sub-pieces can be manipulated independently), Add Slipsheet (adds a slipsheet atop the uppermost layer) (p.6-12/6-13).
- [ADV] Auto Load Generator workflow: pick SKUs from DB list into a right-hand list with per-SKU **min qty (default 1) / max qty (default 99)**, editable by clicking the number; choose Calc by Layer or Calc by Column; set pallet + overhang/height constraints; Speed-Space slider; Calc → returns multiple candidate mixed-pallet solutions to scroll/pick from (p.6-14/6-15/6-16).
- [LEGACY] Direct email of reports as JPEG attachments via default email client; report types: Load, Load (front/back), By Placement, By Layer, By Edge (p.6-17).
- [CORE] Quick-build shortcuts: Shift+click an existing case/column/row/layer to duplicate another case/column/row/layer adjacent/on top; Alt+Shift+click a layer to remove it (p.6-18).
- [CORE] Remove/delete a case — drag off backside of pallet (disappears); "temporarily remove" — drag off frontside (stays visible/available for re-use) (p.6-18).
- [ADV] MixPro pallets can be inserted into a transit vehicle: UnitLoad Parameters dialog gets a "Mix Pallet" dropdown listing previously defined MixPro pallets (p.6-19).

### Chapter 7 — MixPro Mixed Tray Editor
- [ADV] **MixPro Tray Editor**: build a mixed-SKU display tray (smaller unit than a pallet, e.g., grocery aisle tray) holding assorted package types; resulting tray can then be used as a "shipcase" inside MixPro Pallet (p.7-1/7-2).
- [ADV] Shipcase (tray template) button — select an existing tray template or define a new one via Define Shipcase dialog, optionally based on a CASY Tray style (p.7-3/7-4).
- [ADV] Package List / Pick List two-list pattern mirrors MixPro Pallet (Add/Delete/New/Remove/Modify buttons) (p.7-2).
- [LEGACY] Modify button limited: only applies to packages created within MixPro Tray itself, not to TOPS Pro standard packages, and not once a package is already placed in the tray (p.7-3, note).
- [ADV] New package creation (Define Package Info): choose a CASY Primary Package **Style** from drop-list, then name + dimensions + optional label (p.7-5).
- [CORE] Manual placement loop identical to MixPro Pallet: select from Pick List → g.o.d. preview → rotate via rotation button/pop-up menu → drag into tray repeatedly to reach target count (p.7-6/7-7/7-8).
- [ADV] Save tray as a named file (File > Save As), default path `\TOPSAPPS\TOPSPRO\STYLE\` (p.7-9).
- [ADV] Completed Mixed Tray becomes selectable as a "shipcase" entry (with a distinct icon) inside MixPro Mixed Pallet Editor's list, usable exactly like any other shipcase (p.7-9/7-10).
- [ADV] Show Contents in MixPro Pallet reveals a mixed tray's internal package layout (p.7-11).
- [LEGACY] Direct email of tray/pallet reports as before (color / B&W / color outline options) (p.7-12).
- [CORE] Same Shift-click / Alt+Shift-click quick-build & remove shortcuts as Pallet editor, applied to packages in a tray (p.7-13).
- [ADV] Right-click positioning menu for a package in the tray: Hgt Vertical / Len Vertical / Wid Vertical, each combined with Face Forward/Left/Back/Right sub-options — i.e., full 3-axis orientation + facing control (p.7-13).
- [ADV] MixTray usable directly inside a normal (non-mixed) Design Sequence starting at the yellow Shipcase stage; shipcase parameter dialog exposes a "Mix Tray" dropdown (p.7-14).

### Chapter 8 — CASY (Create A Shape Yourself)
- [LEGACY/ADV] **CASY Primary Package** designer: build a custom non-standard-shaped bottle/can/cup silhouette for *display/visual realism only* — explicitly NOT used to define actual package dimensions (p.8-1).
- [LEGACY/ADV] **CASY Shipcase/Tray** designer: build custom-shaped shipcase/tray exterior (cutouts, windows, handle holes) for display realism; also explicitly not for defining real dimensions (p.8-11).
- [ADV] Work Unit: generic cylinder/box that user reshapes by dragging edge markers; base shape selectable as cylinder, oval, rectangle, or "transitioned" shape (primary package) (p.8-2).
- [ADV] Section marking: click the work unit's edge to insert markers, defining N sections (e.g., spout/neck/body/base) between consecutive markers (p.8-2/8-3).
- [ADV] Per-marker relative coordinates: XLocation (distance from center axis) and YLocation (distance from bottom edge) — both unitless/relative, scaled later to actual package L/W/H (p.8-3/8-4).
- [ADV] Display pane relative Length/Width/Height — also unitless, represent the "hypothetical build space" (p.8-3).
- [ADV] Per-section **Primary Shape** assignment: Round, Oval, Rectangular, plus transition shapes **TransTop** (top of this section conforms to bottom of section above), **TransBottom** (bottom conforms to top of next section below), **TransRect** (round bottom → rectangular top), **TransRound** (rectangular bottom → round top); Trans* options only active for off-center sections (p.8-5/8-7/8-8).
- [ADV] Off-center section offset: drag a section's center marker off the center axis to shift that section laterally (p.8-6/8-7).
- [ADV] Per-section Color assignment via right-click > Color > palette (p.8-8).
- [ADV] Per-section bitmap insertion (Insert Bitmap) — pick a bitmap file, resize/reposition it on the section (p.8-9).
- [ADV] Handle attachment (Primary Package only): shape = Round or Rectangular; placement = Left, Right, or Vertical (examples: Horizontal Right = mug, Rectangular Left = pitcher, Rectangular Vertical = canister) (p.8-10).
- [ADV] Shape Function (Primary Package only): Pinch Top (e.g., lotion bottle) or Pinch Bottom (e.g., toothpaste tube) (p.8-10).
- [ADV] CASY shapes save to DB (File > Save As) and subsequently appear in a C.A.S.Y. Style drop list usable from standard package/shipcase Parameter dialogs; actual package size still comes from the Parameters dialog, and a "Show CASY" toggle must be enabled to render the custom shape (p.8-9).
- [ADV] Shipcase/Tray CASY: Work Unit markers placed along the **top edge**, dragged **downward** to cut window/opening shapes; XLocation = distance to right edge, YLocation = distance to bottom edge (p.8-12).
- [ADV] Six face-selector icons: Front, Back, Left, Right active; Top and Bottom icons present but "not currently active" (p.8-12).
- [ADV] Mirror function (right-click) — duplicates a cutout/hole from one face onto the opposite face (e.g., front→back, left→right) at identical coordinates (p.8-14/8-15).
- [ADV] Insert Hole (right-click, side faces) — inserts a resizable/draggable rectangular hole (e.g., for carry handles) (p.8-14).
- [ADV] Insert Bitmap on any shipcase/tray face (front/back/left/right) (p.8-15).

## 2. Data Model

### Pallet / Pattern Editor entities
- **Shipcase Parameters**: dimension (L×W×H, units not specified in this range, presumably inches per earlier chapters) (p.5-2).
- **UnitLoad (Pallet) Parameters**: default settings used as-is in the walkthrough; later referenced fields include "allowable overhang" and "load height" (p.5-2, 3984).
- **Editing Screen state per box**: position (x,y within Top View plane), orientation (horizontal/vertical, 0/90/180° rotation), color, selection/highlight state, "Flush" direction flags (Up/Down/Left/Right — can combine two), "Snap to Overhang" boolean, assigned Layer index.
- **Layer scope selector**: enum = {specific layer N, "All Layers"}; used to scope which layer(s) an edit set applies to (p.5-6).

### Shipcase Sizing Editor entities
- **Carton Parameters**: dimension (p.5-16).
- **Shipcase Parameters**: "New case" type, **Sizing Value** (e.g., 12 — appears to mean target carton count per shipcase) (p.5-16).
- **Auto Size**: boolean toggle (p.5-17/5-18).
- **Shrink Fit**: boolean toggle — shrink shipcase to tightly fit contents (p.5-18).
- **Layer Parameters**: per-layer rotate-180° boolean flag (p.5-20/21).

### Custom Divider entities
- **Can Parameters**: dimension (p.5-22).
- **Divider cell/partition**: boolean existence (created via Draw Mode), **Width** (percent of box/cell width, e.g., 70%), **Height** (percent of box/cell height, e.g., 80%), **Alignment** (Left/Right/etc.), applicability tied to a specific product arrangement (e.g., 4x3) — mismatched arrangement triggers a validation error (p.5-25/26).
- **Define Dividers record**: Description (name, user-entered), saved to DB (p.5-25).

### MixPro Pallet entities
- **Pallet**: selected from DB; parameters include dimensions, **overhang** (numeric, allowable amount), **load height** (max stack height) (p.6-2, 6-4, 6-15).
- **Shipcase (MixPro-defined)**: Name (string), Dimensions (L×W×H), Color, Label (optional text/graphic), optional Graphic (pasted image/texture), optional Contents (list of CASY trays — only settable at creation time) (p.6-3/6-4).
- **Pick List entry**: SKU reference, running count of cases placed, L, W, H (p.6-2).
- **Placed-case instance**: position on pallet (x,y,z), orientation/rotation state (which dimension vertical + which face outward, tracked via a checkmark on current face), Snap boolean (on/off) (p.6-5/6-6).
- **Layer Generation record** (per candidate pattern): Pattern type (e.g., BiBlock), Count (cases per layer), Area % (utilization), Length, Width, Height; **Number of Layers** (int, user-set, capped by remaining pallet height/space) (p.6-10).
- **Layer/placement-block object**: group of cases treated as one movable/rotatable unit; Properties = {shipcase name, L, W, H, weight}; actions = Rotate90, Rotate180, Break (splits block into individual case objects), Add Slipsheet (p.6-12/6-13).
- **Corner Post**: Width, Thickness (p.6-9).
- **Auto Load Generator (Calc Wizard) inputs**: list of selected SKUs each with **Min Qty** (default 1) and **Max Qty** (default 99, user-editable), **Calc Mode** enum {By Layer, By Column}, Pallet (with overhang + height restriction), **Speed-Space slider** (continuous, controls optimize-for-speed vs optimize-for-space-efficiency) (p.6-14/6-15).
- **Report type enum** (Print Preview): {Load, Load (front/back), By Placement, By Layer, By Edge} (p.6-17).
- **UnitLoad dialog "Mix Pallet" field**: reference/dropdown to a previously saved MixPro pallet, for use inside a transit vehicle (p.6-19).

### MixPro Tray entities
- **Tray template ("Shipcase")**: Name, Dimensions (L×W×H, e.g., 16×12×15), base Style (optionally a CASY Tray style, e.g., "Simple.tsc") (p.7-3/7-4).
- **Package (MixPro-defined)**: Style (drop-list, sourced from CASY Primary Package styles), Name, Dimensions, optional Label (p.7-5/7-6).
- **Pick List entry**: package ref, count, L, W, H (p.7-2).
- **Placed-package instance**: position in tray; orientation state — combination of {Hgt Vertical | Len Vertical | Wid Vertical} × {Face Forward | Face Left | Face Back | Face Right} (p.7-13).
- **Saved tray file**: filename, default directory `\TOPSAPPS\TOPSPRO\STYLE\` (p.7-9).

### CASY Primary Package entities
- **Work Unit**: base shape enum {cylinder, oval, rectangle, transitioned}, list of edge Markers.
- **Marker**: XLocation (relative, float, e.g., 0.4818, 0.9315, 3.6296, 3.5690), YLocation (relative, float, e.g., 15.0, 10.2141, 8.2227, 0.5172) — both unitless, relative to center axis / bottom edge respectively (p.8-3/8-4/8-5).
- **Section** (between two consecutive markers): Primary Shape enum {Round, Oval, Rectangular, TransTop, TransBottom, TransRect, TransRound}, Color, optional Bitmap (file ref + size/position), Center offset (lateral displacement from center axis) (p.8-5–8-9).
- **Cell Size**: relative dimension (not actual size) of the overall new shape (p.8-3).
- **Display dims**: Length, Width, Height — all relative/unitless, scaled to actual size only when applied to a real package via the Parameters dialog (p.8-3).
- **Handle** (primary package only): Shape enum {Round, Rectangular}, Position enum {Left, Right, Vertical} (p.8-10).
- **Shape Function** (primary package only): enum {Pinch Top, Pinch Bottom} (p.8-10).

### CASY Shipcase/Tray entities
- **Work Unit (box)**: per active Face enum {Front, Back, Left, Right} (Top/Bottom inactive); Markers along top edge with XLocation (distance to right edge) and YLocation (distance to bottom edge) (p.8-12/8-13).
- **Cutout/window**: formed by dragging top-edge markers downward to a target YLocation (e.g., 1.9371) (p.8-13/8-14).
- **Hole object** (for handles): rectangular, resizable (drag edges), repositionable (p.8-14).
- **Mirror flag**: duplicates current face's cutout/hole geometry onto the opposite face (p.8-14/8-15).
- **Bitmap**: per-face optional image insert (p.8-15).

## 3. Algorithms & Rules

- **Pattern Editor edit scope rule**: "TOPS Pro allows you to edit columns of shipcases, not the whole pallet; any edits will be replicated for every layer" — i.e., edits are column-based templates stamped across all layers unless a specific Layer is selected from the Layer drop-list to scope the change (p.5-1, 5-6).
- **Align operation**: pick N boxes via Shift-click or rubber-band; the *first* box clicked becomes the anchor; Align Left/Right/Up/Down moves the remaining boxes' edge to match the anchor's corresponding edge, without changing the anchor (p.5-8).
- **Spread Horizontal/Vertical operation**: given N selected boxes, redistribute them along the axis so spacing between adjacent boxes is equal; order of selection doesn't matter (p.5-9).
- **Center Horizontal/Vertical/All operation**: translate selected (or all) boxes so their combined bounding region is centered on the pallet along the given axis/axes (p.5-9/5-10).
- **Flush operation**: move selected box in one or two cardinal directions until it touches ("snaps to") the nearest neighboring box in that direction; "Snap to Overhang" additionally constrains the result to the Unitload's allowable-overhang limit (p.5-5, 5-10/11).
- **Rubber-band selection rule**: only boxes *fully* enclosed by the dragged selection rectangle are selected; partially-enclosed boxes are excluded (p.5-7).
- **Remove rule**: dragging a box outside the Top View pane bounding area deletes it, leaving an empty grid cell (not auto-compacted) (p.5-12).
- **Auto Size (Shipcase editor) rule**: whenever a carton is moved/added/removed with Auto Size checked, the shipcase outer envelope recalculates to the minimal size that still contains all cartons (p.5-18/5-20). A confirmation prompt ("Box size was changed, continue?") gates committing a resize on OK (p.5-20).
- **Shrink Fit rule**: forces the shipcase to shrink to the tightest bounding size around current contents (p.5-18).
- **Divider sizing formula**: partition Width is set as **% of Box Width** and partition Height as **% of Box Height** (explicit example: width set to 70% of box width; center divider height set to 80% of box height) — i.e., `partition_width = pct * box_width`, `partition_height = pct * box_height` (p.5-25).
- **Divider arrangement-coupling rule**: a saved custom divider is valid only for the specific product arrangement (e.g., 4×3) it was built for; applying it to a shipcase whose computed case arrangement differs throws a hard validation error (p.5-26) — important constraint: dividers are not parametrically arrangement-independent.
- **MixPro layer-count rule**: "TOPS will limit the number of layers for each item based on the remaining space available on the pallet" — i.e., Number-of-Layers input is clamped by remaining pallet height/volume (p.6-10).
- **MixPro Rotate 180° rule/use-case**: explicitly used to turn the shipcase's front/display face outward, toward the aisle, for club-store display pallets (p.6-12/6-13) — a merchandising-driven placement heuristic distinct from pure space optimization.
- **MixPro Break operation**: converts a multi-case "placement block" (originally generated as one unit, e.g., "5 rows treated as one placement") into individually addressable single-shipcase objects, enabling sub-selection (e.g., rotate only the last column/case) (p.6-13).
- **MixPro Auto Load Generator (Calc Wizard) algorithm** (heuristics, not an exact formula given):
  - Inputs: SKU list with per-SKU min/max quantity bounds (default min=1, max=99), pallet dims + overhang + max height, optimization mode {By Layer, By Column}, Speed↔Space slider (p.6-14/6-15).
  - "Calc by layer": optimizes placement treating full horizontal layers as the primary unit (homogeneous or mixed layers stacked) (p.6-14/6-15).
  - "Calc by column": optimizes placement treating vertical columns (through multiple layers) as the primary unit — intended for aisle/club-store display arrangement (p.6-14/6-15, "optimized for aisle display in club stores").
  - Output: multiple candidate solutions the user scrolls through and manually accepts (OK) — not a single deterministic best-pick (p.6-15/6-16).
  - Speed-Space slider: trade-off knob between calculation speed and space-utilization efficiency — exact weighting/algorithm not disclosed in text (p.6-14).
- **Quick-build keyboard/mouse shortcuts** (both MixPro Pallet and MixPro Tray):
  - Shift+click an existing case/package → adds a duplicate adjacent (side) or stacked (top), depending on where you click relative to the existing item (p.6-18/7-13 — "Tips" sections).
  - Shift+click the top of an existing column/row/layer → duplicates that entire column/row/layer on top (p.6-18/7-13).
  - Alt+Shift+click a layer → removes that entire layer (p.6-18/7-13).
  - Drag off backside (left) → permanently delete case(s)/package(s); drag off frontside (right) → temporarily hide/stage case(s)/package(s) for later re-placement (p.6-18/7-13).
- **CASY Trans* transition rules** (exact semantics quoted): "The TransTop option transitions the top of the selected section to conform to the bottom of the adjoining section. Likewise, the TransBottom option transitions the bottom of a section to conform to the top of the adjoining section... The TransTop and TransBottom options are active only when you're working with an off-center section." "The TransRect option gives the selected section a round bottom that transitions to a rectangular top. Likewise, the TransRound option gives the selected section a rectangular bottom that transitions to a round top." (p.8-7/8-8, quoted). These are the only "formulas"/exact algorithmic statements given in this range — they are geometric blending rules between adjacent cross-sections of a lofted/revolved solid, not numeric formulas.
- **CASY coordinate semantics**: XLocation/YLocation and Length/Width/Height in both CASY modules are explicitly *relative/unitless* — actual real-world dimensions are applied later by the standard Parameters dialog (dimension entry), and the CASY shape is scaled onto those real dimensions (p.8-3/8-4, 8-12, quoted "They don't represent inches, millimeters, etc.").
- **CASY Mirror rule**: duplicates a face's geometry (cutout/hole position & size) onto the directly opposite face at the same relative coordinates (p.8-14/8-15).

## 4. Outputs

- **Analysis View** — three-pane results view (per earlier chapters' Shipper/Pallet workflow), each pane has a Modify button opening the relevant Editor (p.5-3).
- **Editing Screen** views: Top View (plan), 3-D View (rotatable, Shift+arrow keys), Pallet View (transparent boxes vs. deck boards) — shared pattern across Pallet/Vehicle/Shipcase editors (p.5-4/5-6).
- **Divider editor** views: 3-D "pop top" view of shipcase, Top View of shipcase+contents (p.5-24).
- **MixPro Pallet Display Window** — 2D/3D rendering of the pallet with draggable shipcase graphics; g.o.d. (graphic online display) preview window shows currently selected pick-list item with orientation state (p.6-2, 6-5).
- **MixPro report types** (Print Preview, File menu): Load, Load (front/back), By Placement (step-by-step per-shipcase placement), By Layer (step-by-step per-layer), By Edge (step-by-step from pallet side view) (p.6-17).
- **Email output**: reports exported as JPEG attachments via default email client (MixPro Pallet and MixPro Tray both) (p.6-17, 7-12).
- **Layer Generation Screen** — illustration pane (pattern preview with L/W/H) + data table of candidate layer patterns (pattern type, count, area%, L, W, H) (p.6-10).
- **MixPro Tray Display Window** — analogous to Pallet Display Window but for a tray container (p.7-2).
- **CASY Edit View Display Area** — rotatable 3-D preview of the shape being built, with relative Length/Width/Height readouts, for both Primary Package and Shipcase/Tray modules (p.8-2, 8-12).

## 5. Workflows (step-by-step, as given)

1. **Basic pallet pattern edit** (p.5-2–5-13): Define Package Design Sequence (Shipper + Pallet icons) → set Shipcase Parameters → set UnitLoad Parameters → Calc → open Analysis View → click Modify on a UnitLoad pane → Editing Screen opens → perform Move/Remove/Add operations → OK to commit or Cancel/Restore to discard.
2. **Vehicle load edit** (p.5-14/15): open Vehicle View pane's Modify button → select Layer scope → select pallets (Shift-click or rubber-band) → drag out to remove → use Add-a-Box to drag pallets back in (optionally with Flush/Snap enabled) → repeat → OK.
3. **Shipcase sizing edit** (p.5-16–5-21): Define Carton + Shipper (New case, Sizing Value) → Calc → Modify on Shipcase View pane → move/rotate/add cartons with Auto Size checked → use Center All + Flush + rubber-band to repack → OK (confirm resize prompt) → optionally rotate a layer via Edit > Layer Parameters → OK.
4. **Custom divider creation** (p.5-22–5-26): Define Can + Shipper (specify can count per case) → Calc → open Analysis View → click Divider button → answer "Divider in the edge(r)?" prompt → Add All partitions → for each partition: right-click > Size (width %) and/or Alignment; switch to Select Mode to size spanning/center partitions by Height % → OK → Define Dividers dialog → enter Description → Save → Close; divider is arrangement-specific (errors if mismatched later).
5. **Manual mixed pallet build** (p.6-3–6-9): Open MixPro Pallet Editor → set Pallet (overhang, load height) → for each needed SKU not already in DB: Define > Shipping Case (name/dims/color/label, optional graphic/contents) → double-click each SKU from Shipcase List into Pick List → select SKU in Pick List → set rotation/face via g.o.d. preview → drag onto pallet (Snap toggle controls auto-flush) → repeat drag to reach target quantity → repeat per SKU → align whole load (Align Top/Bottom/Left/Right/Vertical/Horizontal) → toggle Label/Show Front Face/Add Corner Posts as desired → Print Preview → name and save file.
6. **Layer-based mixed pallet build** (p.6-10/6-11): add SKU to Pick List → click Layers button → Layer Generation Screen → pick a candidate pattern → set Number of Layers (capped by remaining space) → OK → repeat for each SKU → right-click placed layers for Properties/Rotate90/Rotate180/Break/Add Slipsheet as needed.
7. **Auto Load Generator (Calc Wizard) run** (p.6-14–6-16): Tools > MixPro → Calc Wizard → add SKUs (double-click or Add) from DB list, adjust min/max qty → choose Calc by Layer or Calc by Column → set Pallet (overhang/height) → set Speed-Space slider → Calc → scroll candidate solutions → OK to load the chosen one into the MixPro Pallet Editor for further manual tweaking.
8. **Direct email of a MixPro report** (p.6-17, 7-12): complete analysis → File > Print Preview (Pallet) or File > Load/other reports (Tray) → choose report type/color mode → Email button → default mail client opens with JPEG(s) attached → recipient saves all attachments to one folder to view via browser/Word.
9. **Load a MixPro pallet into a vehicle** (p.6-19): open UnitLoad Parameters on the Pallet icon in a vehicle Design Sequence → select the desired saved pallet from the "Mix Pallet" dropdown.
10. **Build a mixed tray** (p.7-3–7-9): MixPro Tray Editor → Shipcase button → New → Define Shipcase (name/dims, optionally a CASY Tray style) → OK/Save → for needed packages not in DB: New > Define Package Info (CASY Primary Package Style, name, dims, label) → Save (repeat per package) → OK → add packages to Pick List (Add or double-click) → select, rotate, drag into tray repeatedly per package to reach target counts → File > Save As (default path `\TOPSAPPS\TOPSPRO\STYLE\`), name file, Save → Exit.
11. **Use a saved mixed tray inside a mixed pallet** (p.7-9–7-11): open MixPro Mixed Pallet Editor → select the saved tray (listed as a shipcase with distinct icon) → Add/double-click into Pick List → drag onto pallet like any shipcase → toggle Show Contents to visualize internal packages.
12. **Use MixTray in a normal Design Sequence** (p.7-14): start sequence at yellow Shipcase stage → open shipcase Parameters dialog → choose a Mix Tray from its dropdown → proceed with pallet/vehicle design as normal.
13. **CASY Primary Package: build a custom shape (oil-can example)** (p.8-2–8-9): open CASY Primary Style → click work-unit edge to add markers defining N sections → for each marker set XLocation/YLocation (typed or dragged) → assign each section a Primary Shape (Round/Oval/Rectangular or Trans* for off-center sections) → optionally drag a section's center marker off-axis for asymmetric shapes, then apply TransTop/TransBottom on the adjoining section to smooth the joint → assign Color per section (right-click > Color > palette) → optionally Insert Bitmap per section → File > Save As to store the new CASY style; later usable via the C.A.S.Y. Style drop-list on a real package's Parameters dialog with "Show CASY" enabled.
14. **CASY Primary Package: handles & shape functions** (p.8-10): choose Handle shape (Round/Rectangular) + position (Left/Right/Vertical); choose Shape Function (Pinch Top / Pinch Bottom) as extra silhouette modifiers.
15. **CASY Shipcase/Tray: build a custom case (bleach-bottle example)** (p.8-13–8-15): open CASY Shipcase/Tray → Front face active by default → click top edge to add markers (positions given as relative XLocations) → drag select markers downward to target YLocation to cut a display window → right-click > Mirror to copy the window onto the Back face → click Left icon to switch active face → right-click > Insert Hole, resize/position as a handle hole → repeat for Right face (or Mirror) → optionally right-click > Insert Bitmap on any face → Save As to store the new CASY shipcase/tray style.

## 6. Open Questions / Ambiguities

- **Units for case/pallet dimensions**: Chapter 5 shows dimension-entry dialogs by picture only (not OCR'd as text), so explicit units (inches vs mm) for Shipcase/UnitLoad parameters in this range are not stated; must confirm against the parameter-dialog chapters already digested elsewhere.
- **"Sizing Value" semantics** (Shipcase Parameters, p.5-16, value 12): guide does not explicitly define what this numeric field represents (appears to be cartons-per-case target used for auto-sizing) — needs confirmation.
- **Exact divider sizing/positioning math**: only percentages of box width/height are given; no explicit formula for how a Height% interacts with an Alignment setting, or how multiple overlapping partition constraints resolve (e.g., if two adjacent partitions both claim 70% width, how is centerline computed?).
- **MixPro layer-pattern generation algorithm**: "BiBlock" and other pattern types are named but not algorithmically defined in this range (e.g., what makes a pattern "BiBlock" vs. other types, how area% is computed, tie-breaking among candidates).
- **Auto Load Generator internals**: "Calc by layer" vs "Calc by column" and the Speed-Space slider are described only as user-facing controls; no description of the underlying packing heuristic (e.g., best-fit, guillotine-cut, bin-packing variant), not even high-level pseudocode.
- **Min/Max quantity enforcement**: unclear whether Auto Load Generator treats min/max as hard constraints (must place at least min, may place up to max) or soft preferences, and what happens if the optimizer cannot meet a SKU's minimum given pallet space.
- **Layer vs. column optimization interaction with manual layer edits**: not stated whether re-running Calc Wizard after manual edits preserves or discards prior manual placements.
- **"Placement block" semantics for Break**: unclear exactly how placement blocks are formed by the generator (why "top five rows" count as one block and "last column" as another) — needed to replicate any analogous grouping/ungrouping UX in a rebuild.
- **CASY relative-to-absolute scaling rule**: the guide states CASY coordinates are "relative" and get scaled to the real package's L/W/H from the Parameters dialog, but doesn't specify the exact scaling algorithm (linear interpolation per axis? preserved aspect ratio? handling of off-center sections when overall height changes?).
- **CASY "display purposes only" caveat**: explicitly says CASY shapes don't affect real packing dimensions/calculations — for a NEW optimizer app, decide whether CASY-equivalent visual-only shaping is in scope at all, since it's cosmetic, not computational (supports [LEGACY/ADV] tagging above, likely a low-priority rebuild target, possibly skip entirely for an MVP optimizer).
- **Interaction between Custom Divider arrangement-lock and shipcase auto-resizing**: if Auto Size changes a shipcase's internal arrangement, does a previously-applied custom divider automatically become invalid, and is that checked at edit time or only at some later validation step? Not stated.
- **Corner Post data model**: only Width and Thickness mentioned; no material/weight/cost implications discussed, and no indication of how corner posts affect pallet stability calculations (if at all) in this module.
- **Mixed pallet layer height clamping**: "remaining space available on the pallet" — not clear if this check accounts for mixed SKU heights already placed in prior layers, or assumes uniform layer height per SKU.

---

# TOPS Pro 6.50 User Guide — Digest 3 (Chapters 9–13, lines 5306–7757)

Covers: Ch.9 Stacking Strength, Ch.10 Package Profile, Ch.11 Reports and Printing, Ch.12 Designing Box Styles, Ch.13 Designing Divider Styles.

## 1. Feature Inventory

### Chapter 9 — Stacking Strength
- [CORE] McKee-formula-based stacking strength / box compression calculation (p.9-1–9-2).
- [CORE] ECT-based calculation method — uses ECT value typed directly per board combo (p.9-6, 9-9).
- [ADV] RCT (Ring Crush)-based calculation method — derives ECT from liner/medium ring crush values (p.9-3, 9-6, 9-9).
- [LEGACY/ADV] Kellicut method — alternate "internationally recognized" stacking-strength calc method, offered as a 3rd Calculation Method option but not detailed with a formula in text (p.9-6).
- [CORE] Stacking Strength dialog: storage time, humidity, # loads high, rotation (None/Some/All), footprint factor, printing amount/type, calculation method selection (p.9-5–9-6).
- [ADV] Dividers sub-dialog: shows/edits divider parameters pulled from ShipCase Parameters; divider support factor increases stacking strength (e.g., 12-cell divider of same board = +108%) (p.9-6).
- [ADV] Stacking Strength Options dialog — select which board-grade columns appear on results report (p.9-6).
- [CORE] Stacking Strength Results Screen — statistics pane + list pane of board-grade combinations, up to hundreds of options (example: 421 options) (p.9-8–9-10).
- [ADV] Filter function — filter results list by Compression Strength range and/or Safety Factor range; matches highlighted in blue (p.9-10).
- [ADV] Sort function — sort results by Name, Lab Compression, ECT, Cost, Reverse Order (p.9-12).
- [LEGACY] Print Stack Strength List (to printer) and Print Database > Stacking Strength (all board combos) (p.9-6).
- [LEGACY] Email Stacking Strength — emails Board Combo List as HTML attachment via desktop mail client (p.9-13).
- [LEGACY] "Select As Primary Boardgrade" Tools menu option — explicitly noted as "not currently active" (p.9-13).
- [CORE] Non-RSC box stacking-strength-factor definition — define a non-RSC box's strength as a % of an equivalent RSC box's strength (p.9-14).
- [CORE] Configuration-level defaults: Board Combinations (ECT/cost per board), Flutes (thickness/flute constant), Environmental Factors (humidity/storage/interlock/pallet-spacing lookup tables), Paper (ring crush values), Dividers (definitions) (p.9-15).
- [ADV] QStrength ("Quick Strength") report — reverse calculates required ECT / required support per shipcase from a target Safety Factor range, without needing actual board combo data; graph toggle between lbs and ECT y-axis (p.9-16–9-18).

### Chapter 10 — Package Profile
- [ADV] Package Profile ("cube specification") entity — groups multiple products that share one package/pallet spec (p.10-1).
- [ADV] Add/Edit/Remove Product within a package profile, backed by a Specification Products dialog and a Define Product dialog (new products persisted to DB) (p.10-4–10-9).
- [ADV] Package Profile Specification printable report/screen with Zoom, annotate, graphics (p.10-3).
- [LEGACY] Clamp Direction field — cosmetic only (only affects printed clampability arrows, not calculations) (p.10-2, 11-8).
- [LEGACY] "Retail Display Base" field — explicitly "a reserved key" / "Not implemented" (p.10-2, 11-8 — contradictory labeling across sections, flag as ambiguity).
- [ADV] Renameable numeric fields (Master Number, Warehouse Stack Height) via Text Modification / Tools-Language function (p.10-2–10-3, 11-8).

### Chapter 11 — Reports and Printing
- [CORE] Print Preview for Analysis with configurable Print Parameters (layout, heading, 6 content areas, notes, font size) (p.11-2–11-6).
- [CORE] 13 selectable page layouts (count stated as 13, only examples named: 5-Way Down, Horizontal Split) (p.11-3, 11-5).
- [ADV] Show Additional Notes (Label Format, Test Weight, Package Quantity) (p.11-4).
- [ADV] B+W vs Color printer mode toggle (p.11-4).
- [ADV] Double Stack Unitload print option (p.11-4).
- [ADV] Print Analysis Name toggle (top-center) (p.11-4).
- [ADV] Show Graphics vs C.A.S.Y. design toggle (mutually exclusive — if both exist, CASY wins) (p.11-4).
- [LEGACY] 3 fixed font sizes only: Regular (Helvetica 10pt), Small (8pt), Very Small (6pt) — no arbitrary font size (p.11-4).
- [ADV] Package Instruction inclusion toggle (inline w/ 3D graphics, or in separate section) (p.11-4).
- [CORE] Auto-stamped date-printed/date-modified, user name, page number on printout — NOT user-removable (p.11-5).
- [CORE] Print Preview output buttons: Close, Zoom, Print, Email (.jpg attach), PDF export, Add/Edit text (p.11-6).
- [ADV] Package Profile Print Preview — separate pre-defined, non-customizable report layout distinct from Analysis print preview (p.11-7–11-9).
- [LEGACY] Text annotation tool: draggable 4-corner text entry fields, Ctrl+drag to copy, Font dialog (face/style/size) (p.11-10–11-12).
- [LEGACY] Line/Arrow insertion via right-click menu (straight + "Turn Horizontal" bent arrows) (p.11-12).
- [LEGACY] Symbol-font arrow insertion via Alt+numpad ASCII codes (Symbol/Wingdings fonts) — explicit ASCII code table given (p.11-13–11-14).
- [LEGACY] Paste bitmap graphic from file / clipboard onto printout; resize (Ctrl+drag corners), copy (Ctrl+drag), restore original size, double-click to edit in Windows Paintbrush (p.11-15–11-17).
- [LEGACY] Convert print-area graphic to bitmap, save as file, re-edit, re-import (p.11-17).
- [ADV] Quick Print (QPrint) — predefined print templates (created via Supervisor Functions, ch.15) bypass manual Print Parameters; Send To: PDF/Printer/Both; Include: Analysis/Pallet Spec/Statistics/Problem Def; requires Adobe Acrobat for PDF (p.11-18–11-19).
- [CORE] Pallet Report — predefined, non-customizable summary/efficiency report at shipcase + pallet level; Spec ID, Customer Name, Output view selector (p.11-20).
- [CORE] Pallet Report Smart View — single-page, English+metric summary + 3D illustration (p.11-21).
- [CORE] Pallet Report Enhanced/Extended View — adds Wal-Mart efficiency factors (selling-unit and pallet-unit cube utilization) (p.11-20, 11-22).
- [ADV] Combined Report: Compare Solutions — up to 5 solutions at same analysis stage side-by-side, with comparison statistics; accessible via right-click "Preview Multiple Solution" too (p.11-23–11-25).
- [ADV] Combined Report: Compare Analyses — any two distinct saved analyses side-by-side at a selected sequence stage (intermediate pack / shipcase / unitload) (p.11-26–11-27).
- [ADV] Combined Report for Knocked-Down vs Erected box — requires matched analysis names tagged "{Box}" / "{KD}" suffix; toggle button appears on toolbar when detected; "not available to Loadstack licensees" (p.11-28).
- [LEGACY] Printer (pen) width config — line thickness for graphics/text printing, default 0 = hairline, recommended 4–7 for improved fax legibility; no effect if Show Graphics is on (p.11-29).

### Chapter 12 — Designing Box Styles
- [CORE] 15 base box drawing styles: Common Footprint Standard, Display Case, Display Tray, HSC, HSC with Top, (Octagonal), RSC, Shrinkwrap, Shroud, Solid, Strap Bundle, Tear Out, Tray, Tray/HSC, Tuck, Wrap Around (list says 15 but intro text says "nine"/"six" inconsistently — see Open Questions) (p.12-1).
- [CORE] Common parameters on every box-style dialog: Description, Drawing Style, Thicknesses (Length/Width/Height), Export Name (optional), Strength Factor (% of RSC) (p.12-4).
- [CORE] Flute caliper lookup table (shipped defaults): A=0.18750, B=0.12500, C=0.15625, E=0.06300, F=0.06300, C/B=0.26700, A/C=0.26700, A/B=0.26700, E/B=0.00000 (inches) (p.12-2).
- [CORE] ID↔OD adjustment = (# thicknesses in that dimension) × (flute caliper); configurable per-flute via Configuration > Define > Flutes (p.12-2).
- [CORE] Manual thickness-count workflow for standard (single-material) box styles — count thicknesses per direction (p.12-2).
- [ADV] Thickness-calc workflow for non-standard/mixed-material boxes (e.g., C-flute bottom + B-flute top telescoping box): measure ID/OD diff per axis, divide by chosen flute thickness, resulting decimal = thickness count (p.12-3).
- [ADV] Thickness-calc workflow for non-corrugated materials (e.g., 1" thick plastic milk crate) — expressed as equivalent count of a reference flute (B-flute) (p.12-3).
- [CORE] g.o.d. ("graphic on demand") live preview while designing a box style (p.12-3, 13-2).
- [ADV] Per-style drawing-only parameters (NOT used in physical construction calc, purely visual) for each of the 15 styles:
  - Common Footprint Standard: Side Tabs (count + top/bottom), Side Tab Width/Height (Actual or %Box Width), Front-Back Tabs (count), Front-Back Tab Width/Height (Actual or %Box Length) (p.12-5).
  - Display Case: Tray Height (Actual/%BoxHeight), Window (Front/Front&Back/Left&Right/None), Window Height, Top Width, Bottom Width (p.12-5–12-6).
  - Display Tray: Tray Height, Tray Width (both Actual or %Box Height) (p.12-6).
  - HSC: no extra drawing params listed (p.12-6).
  - HSC with Top: Cover Height (% of box) (p.12-7).
  - Octagonal: Cut-off Length (Actual size or %Box Width, <50% if %), Covered (yes/no) (p.12-7).
  - RSC: Major Flap (%Width or %Length), Minor Flap (Flap Gap or %Width), Back/Front/Minor Flap Angle (Degrees or Radians) (p.12-8).
  - Shrinkwrap: no extra drawing params listed (p.12-8).
  - Shroud: Tray Height, Shroud Opening (Along Width/Along Length), Upper Bar Width, Side Bar Width (p.12-9).
  - Solid: Show Ends (Y/N), Show Sides (Y/N) (p.12-9).
  - Strap Bundle: Length Straps (count), Width Straps (count), Strap Width (p.12-10).
  - Tear Out: Tray Width, Tray Height (p.12-10).
  - Tray: Tray Height; auto-sizes to product height + thickness; shrinks wall height if product shorter than defined tray wall (p.12-11).
  - Tray/HSC: Tray Height (p.12-11).
  - Tuck: Flap Lip Length, Minor Flap (%Width or %Length), Major/Lip/Minor Flap Angle (p.12-12).
  - Wrap Around: Major Flap Length, Flap Angle, Lip Flap Angle, Wrapwnd Sitting (Along Length/Width), Minor Flap Length, Flap Gap (p.12-12–12-13).
- [LEGACY] Print Database > Box Styles to dump all defined box drawing styles to printer (p.12-4).
- [CORE] Recommendation: give custom box styles new descriptions distinct from shipped defaults, to survive software upgrades (p.12-4).

### Chapter 13 — Designing Divider Styles
- [ADV] 9 base divider drawing styles listed: 2-Way Divider, 2-Way Air Cell, Z Partition, U Partition, U Simple, Zig Zag, Other Partitions, U Over, Custom (intro text says "seven"/"six" — inconsistent with the 9-item list) (p.13-1).
- [ADV] Common divider params: Support (factor), Cost per 1000, Turn Rate, Arrangement (rows × items, e.g. 3×10), Thicknesses Length/Width/Depth (auto-calculated if left 0) (p.13-3 ff.).
- [CORE] Auto-size arrangement (0×0) if not calculating stacking strength; MUST specify exact arrangement when calculating stacking strength since strength varies by arrangement (p.13-2).
- [ADV] Per-style extra drawing params:
  - 2-Way Divider: Closure type (No/Partial/End/Middle/Full) (p.13-3).
  - 2-Way Air Cell: Perimeter Air Cell vs Complete Air Cell; Air Cell Width/Length (p.13-4).
  - Z Partition: Divide Width (checkbox), Width Tabs (checkbox) (p.13-5).
  - U Partition: Divide Width, Inside/Outside Tabs, Allow Cartons Outside, Middle Space (in), Tab Length (in) (p.13-6).
  - U Simple: Divide Width (default is across length), Start Tabs, End Tabs (p.13-7).
  - Zig Zag: no extra params beyond common set (p.13-8).
  - Other Partitions: Side/End Panels, Width Tabs, Perimeter With Gap, Length/Width Dividers (in), Tab Length (in) (p.13-9).
  - U Over: Divide Width (default across length) (p.13-10).
  - Custom: Description, Support, Cost per 1000, Turn Rate, Arrangement, "Divider in edge" checkbox, Thicknesses L/W/D, Delete button, Modify button (opens graphical custom editor) (p.13-11).
- [LEGACY] Custom divider graphical editor: Draw Mode, Add All>> (adds all possible partitions), right-click per-cell-partition menu for Size (%Box Width) and Alignment (Left/Right), click to remove individual partitions (p.13-12–13-13).
- [LEGACY] Print Database > Dividers to dump all divider drawing styles to printer (p.13-2).
- [CORE] Constraint: TOPS Pro's divider drawing supports only simplest row/column arrangements with all items oriented identically (p.13-2).

## 2. Data Model

### Stacking Strength inputs (Stacking Strength dialog, p.9-4–9-6)
- Shipcase & pallet parameters: pre-populated from analysis, read-only/grayed out in this dialog.
- Storage Time: enum/lookup (e.g., 3 months); sourced from Environment Factors table in Configuration; drives Storage Time Factor in formula.
- Humidity: percentage; default 50%; "typical" 85%; sourced/validated against Environment Factors table; drives Humidity Factor.
- # of Loads High: integer, target pallets-high in warehouse stack.
- Rotation: enum {None, Some, All}. None = 0% degradation. Some (partial interlock, e.g. top 2 layers) = 15% degradation. All (fully interlocked) = 30% degradation. Drives Interlock Factor.
- Footprint Factor: numeric; controls how many bottom-most shipcases help support the unitload above (lower = fewer supporting cases).
- Amount of Printing: enum, e.g. "Simple" (usual default).
- Type of Printing: enum, e.g. "Flexo" (usual default).
- High Light: enum {Color, None} — display-only, "no bearing on stacking strength."
- Calculation Method: enum {Ring Crush, Edge Crush, Kellicut}.
- Dividers sub-object: pulled from ShipCase Parameters; editable via Dividers dialog; each divider has a Support factor (1 = no change).
- Options: board-grade column selection list for the results report (no calc effect).

### Environment Factors (Configuration > Environmental Factors dialog, p.9-7, 9-15)
- Humidity lookup table → Humidity Factor.
- Storage Time lookup table → Storage Time Factor.
- Interlock/rotation lookup table → Interlock Factor (None/Some/All → 0%/15%/30% degradation).
- Pallet Spacing (Board Spacing) lookup table → Pallet Spacing Factor. Thresholds: <0.1 in = tight; 0.1–3 in = normal; ≥3 in = wide.
- (Appendix B referenced for full dialog field detail — not in this range.)

### Board Combination entity (Configuration, p.9-15)
- ECT (editable per board).
- Cost per 1,000 sq ft.
- Availability flag (can mark board unavailable).
- Change/delete capability.

### Flute entity (Configuration > Define > Flutes, p.9-15, 12-2)
- Flute code: A, B, C, E, F, C/B, A/C, A/B, E/B.
- Caliper (thickness, inches) — defaults: A=0.1875, B=0.1250, C=0.15625, E=0.0630, F=0.0630, C/B=0.2670, A/C=0.2670, A/B=0.2670, E/B=0.0000.
- Flute Constant (FC) — formula default 5.87 (global, per McKee formula; text implies it's configurable alongside flute defaults, though 5.87 given as "the" FC, not per-flute).
- Horizontal Flute Factor (HFF) default = 0.9 (10% reduction) applied only when non-vertical flute selected; editable per board grade via Definitions > Board Combinations.

### Paper entity (Configuration > Paper, p.9-15)
- Ring crush value per paper (liner/medium).

### Divider entity (Definitions > Dividers; also Ch.13, p.9-6, 13-3 ff.)
- Description (name).
- Support factor (1 = no added strength; e.g., 12-cell same-material divider cited as +108%).
- Cost per 1000.
- Turn Rate.
- Arrangement (rows × items, 0×0 = autosize).
- Thicknesses Length/Width/Depth (0 = auto-calc).
- Drawing-style-specific fields (see Feature Inventory §Ch.13).
- Lab Compression of divider (derived, shown in results as "Lab Div").

### Box Style / Case Style entity (Define > Box Styles, p.9-14, 12-4)
- Description.
- Drawing Style (one of the 15 base styles).
- Thicknesses Length/Width/Height (integer counts).
- Export Name (optional).
- Strength Factor (% of RSC) — e.g., 90.00 = 90% of RSC strength; used for non-RSC boxes.
- Drawing-style-specific parameters (angles in Degrees or Radians; sizes in Actual Size or % of Box dimension) — explicitly "not used to construct the box style," i.e. visual/drawing-only, not structural inputs.

### Stacking Strength Results — output columns (p.9-9–9-10)
- (A) [header line, e.g. "At 2 Loads High, bottom case must support 84.33 lbs"]: required support weight on bottom-layer bottom-pallet case (lbs).
- (B) Board Spacing / Pallet Spacing (inches): tight <0.1, normal 0.1–3, wide ≥3.
- (C) Lab Div: Lab Compression of divider (shown only if divider specified).
- (D) Lab Box: Lab Compression of box without divider (shown only if divider specified).
- (E) Total Lab: Total Lab Compression = Lab Compression(divider) + Lab Compression(box) [when divider present]; else presumably = Lab Compression of box alone.
- (F) Box Perf: Box Performance — compression strength adjusted for environmental conditions.
- (G) Safety Factor = Total Lab ÷ (weight supported by bottom case, i.e., value A).
- (H) Safety Margin (%) = (F − A) ÷ A. Values >0 highlighted blue. (Note: text labels this computed quantity "G" in the formula despite being row H — likely a guide typo.)
- (I) Loads High: number of unit loads to reach bottom case's box-performance limit.
- (J) ECT lbs/in: ECT value — direct entry if Edge Crush method; derived from Ring Crush Factor (RCF) of papers if Ring Crush method.
- (K) Cost/1000ft²: board-grade cost per 1,000 sq ft, from board grade DB.

### QStrength outputs (p.9-17–9-18)
- # of Loads High (input, target).
- Prod Sup (Product Support, input/optional — reduces required case support when present).
- Safety Factor range (input, min/max).
- Req. Support/Case (output): min/max weight the shipcase must support, computed from safety factor range.
- ECT (output): min/max ECT values required of board combos, computed from safety factor range.
- Y-Axis toggle: graph displays lbs/shipcase or ECT/shipcase.

### Package Profile entity (File > Package Profile, p.10-2, 11-7–11-8)
- Pallet Spec (ID, auto-suggested unique default).
- Description.
- Date.
- Customer Name.
- Product Name (dropdown of profile's products; also used to edit/delete).
- Master Number (numeric, renameable field).
- Retail Display Base (reserved/not implemented — see Open Questions).
- Clamp Direction (dropdown; display-only, no calc effect).
- Warehouse Stack Height (numeric, renameable).
- Comments (free text).
- Products list: each shows name, UPC, product code, declared weight, calculated gross unitload weight.

### Product entity (Define Product dialog, referenced p.6005-6016 — fields not detailed in this range; only name, UPC, product code, declared weight surfaced via Package Profile list).

### Print Parameters entity (Analysis print, p.11-3–11-4)
- Page Layout: one of 13 layouts.
- Heading (free text).
- Areas 1–6: each assigned a graphic/statistic type from a context-dependent dropdown (count of usable areas depends on chosen layout).
- Notes (free text; backtick ` forces line wrap).
- Show Additional Notes: Label Format, Test Weight, Package Quantity.
- Printer: B+W or Color.
- Double Stack Unitload (bool).
- Print Analysis Name (bool).
- Show Graphics/C.A.S.Y. (bool/enum; CASY wins if both present).
- Font: Regular (Helvetica 10pt) / Small (8pt) / Very Small (6pt).
- Package Instruction: off / with-3D-graphics / in-separate-section.

### Pallet Report params (p.11-20)
- Spec ID (optional).
- Customer (title of report).
- Output: Smart View or Extended/Enhanced View.

### Quick Print (QPrint) params (p.11-18–11-19)
- Template selection (from Supervisor-defined list).
- Send To: PDF / Printer / Both.
- Include: multi-select {Analysis, Pallet Spec, Statistics, Problem Def}.
- Heading (text).
- Notes (text).
- PDF path (Browse; requires Adobe Acrobat).

### Combined Report (Compare Analyses) params (p.11-26)
- Analysis (second analysis, via Browse).
- Sequence: dropdown {Intermediate Pack, Shipcase, Unitload (implied)}.

### Printer Width config (Configuration > Reports tab, p.11-29)
- Printer Pen Width: numeric line thickness; default 0 (hairline); recommended 4–7 for fax; ignored if Show Graphics is on.

## 3. Algorithms & Rules (QUOTED)

### McKee Formula (p.9-2), quoted exactly:
> "(FC) × (ECT) × (BP).4924 × (Caliper).5076"
>
> "Lab Compression = [(FC) × (ECT) × (BP).4924 × (Caliper).5076] × (Shape Factor) × (Length-to-Width Ratio Factor) × (Horizontal Flute Factor) × (Printing Factor)"
>
> "Box Performance = (Lab Compression) × (Flap Gap Factor) × (Humidity Factor) × (Storage Time Factor) × (Pallet Spacing Factor) × (Interlock Factor) × (Overhang Factor) + (Product Support)"

Component definitions, quoted:
> "FC = Flute Constant (5.87)"
> "ECT = Edge Crush Test"
> "BP = Box Perimeter"
> "Overhang Factor = 1 – [minimum of (square root of overhang) x 32.25 ÷ 100, 1]"

> "Horizontal Flute Factor (HFF) = 1, unless non-vertical flute is selected. If non-vertical flute is selected, TOPS Pro looks at HFF for the specific board grade. However, there is no generally accepted industry standard for how much a non-vertical flute's compression will degrade. TOPS Pro currently ships with a HFF of 0.9 for a 10 percent reduction."

> "Shape Factor = Table lookup based on the proportions of the box – relative to box depth – and dimension vertical."

> "Printing Factor = Table lookup based on printing type and quantity."

> "Product Support = Additional support to the overall stacking strength provided by the products inside the shipcase."

Note on remaining factors (p.9-3):
> "For all other factors, TOPS Pro looks up the value in the table of environmental factors, in the Configuration program. Other factors, which the McKee formula does not account for, include rough handling, transportation conditions, workers sitting on the box, die cuts, adhesive additives, etc."

### Rotation / Interlock degradation rules (p.9-5), quoted:
> "If the unitloads are columnar (non-interlocked), select None. This rotation yields no degradation in stacking strength."
> "If the unitloads are fully interlocked, select All. This rotation yields a 30 percent degradation in stacking strength."
> "If the unitloads are partially interlocked – for example, only the top two layers – select Some. This rotation yields a 15 percent degradation in stacking strength."

### Pallet (Board) Spacing thresholds (p.9-9), quoted:
> "If this value is less than 0.1 inch, you have tight pallet spacing."
> "If this value is greater than 0.1 inch and less than 3 inches, you have normal pallet spacing."
> "If this value is greater than or equal to 3 inches, you have wide pallet spacing."

### Divider support example (p.9-6), quoted:
> "Dividers provide a significant increase in stacking strength of your shipcases. For example, a 12-cell divider – if it's made of the same cardboard as the shipcase – increases stacking strength by 108 percent."

### Calculation Method definitions (p.9-6), quoted:
> "The Ring Crush method looks up the ring crush values of the board combination's liners and mediums, then calculates the edge crush test (ECT) value from those values."
> "The Edge Crush method uses the exact ECT value typed in for each board combination."
> "The Kellicut method is an internationally recognized way to calculate stacking strength." (No formula given in this range.)

### Results-report metric definitions (p.9-9–9-10), quoted:
> "(E) Total Lab: Total Lab Compression. If you've defined a divider, this value is the sum of the divider compression and box lab compression; i.e., Total Lab Compression = Lab Compression of the divider + Lab Compression of the box without the divider."
> "(G) Safety Factor: Total Lab divided by the weight that must be supported by the bottom case."
> "(H) Safety Margin: The percentage that the box performance exceeds the weight that must be supported by the bottom case; i.e., G = (F – A) ÷ A. Boards with Safety Margins that are greater than zero are highlighted in blue."
> "(J) ECT lbs/in: The ECT of the board. If the calculation method is Edge Crush, this value is the empirical value entered for each board in the TOPS Configuration program. If the calculation is Ring Crush, TOPS will calculate the ECT from the Ring Crush Factor (RCF) of each board's papers."

### Non-RSC strength factor rule (p.9-14), quoted:
> "you can define stacking strength for the non-RSC box as 80 percent or 120 percent of the stacking strength of an RSC box ... In the Strength Factor field, enter a stacking strength factor as a percentage. For example, if stacking strength for this box is 90 percent compared to that of an RSC box, enter 90.00."

### Flute caliper / ID-OD adjustment rule (p.12-2), quoted:
> "TOPS Pro calculates the allowance between inside dimensions (ID) and outside dimensions (OD) as the number of thicknesses of board times the caliper of the board."
> "Assuming the case was constructed of C-flute material, this would result in an ID-to-OD adjustment of 5/16” (2 × 5/32”) along the length and width, and 5/8” (4 × 5/32") added to the height."

Flute caliper table (p.12-2), quoted values: A 0.18750, B 0.12500, C 0.15625, E 0.06300, F 0.06300, C/B 0.26700, A/C 0.26700, A/B 0.26700, E/B 0.00000.

### Non-standard/mixed-material thickness-calc procedure (p.12-3), quoted steps:
> "1. Measure the inside/outside dimensions of the box. 2. Calculate the difference between the inside/outside dimensions for all three directions – length, width and height. 3. Divide each direction by the thickness of the flute you plan to use for this box. (TOPS recommends the B-flute in that it is a nice round 1/8th of an inch thick.) 4. The resulting value, including decimals, is the number of thicknesses along the length, width and height for the box drawing style."

### Divider arrangement rule (p.13-2), quoted:
> "If you're calculating stacking strength, be sure to always enter a specific value for the arrangement; this is because stacking strength usually varies on arrangement. If you're not calculating stacking strength, it's OK to leave the arrangement zero × zero."

No formula is given anywhere in this range for: Shape Factor table values, Printing Factor table values, Length-to-Width Ratio Factor, Flap Gap Factor, Humidity Factor values, Storage Time Factor values, Pallet Spacing Factor values, Kellicut method formula, or Ring Crush Factor (RCF)-to-ECT conversion — all are described as "table lookups" in Configuration (Appendix B / Chapter 14), not reproduced here.

## 4. Outputs (Reports / Screens)

- **Stacking Strength Results Screen** — two panes: Stats pane (header stat "At N Loads High, bottom case must support X lbs") + List pane with columns A–K (Board Spacing, Lab Div, Lab Box, Total Lab, Box Perf, Safety Factor, Safety Margin, Loads High, ECT lbs/in, Cost/1000ft²); sortable (Name/Lab Compression/ECT/Cost/Reverse), filterable (Compression Strength range, Safety Factor range), printable (Stack Strength List; Print Database > Stacking Strength); email as HTML (p.9-8–9-13).
- **QStrength Report** — two graph views: required support (lbs) per shipcase, and required ECT per shipcase, both vs. safety-factor range input (p.9-16–9-18).
- **Package Profile Specification Screen** — header fields (spec#, description, date, master#), pallet statistics, Products table, graphic views, Comments; Zoom/annotate; printable (p.10-3, 11-7–11-9).
- **Analysis Print Preview** — customizable multi-area layout (up to 13 layouts, up to 6 content areas), heading, notes, date/user/page stamp, Print/Email(.jpg)/PDF/Add-Edit-text (p.11-2–11-6).
- **Pallet Report — Smart View**: single page, English + metric units, shipcase+pallet summary stats, 3D pallet-load illustration (p.11-21).
- **Pallet Report — Enhanced/Extended View**: fuller summary + efficiency data incl. Wal-Mart cube-utilization factors for selling unit and pallet unit (p.11-20, 11-22).
- **Combined Report (Compare Solutions)**: up to 5 solutions of one analysis stage side-by-side w/ comparison stats (p.11-23–11-25).
- **Combined Report (Compare Analyses)**: two distinct analyses side-by-side at a chosen sequence stage (p.11-26–11-27).
- **Combined Report (Knocked-Down vs Erected)**: paired {Box}/{KD}-tagged analyses, switchable via toolbar button (p.11-28).
- **Quick Print output**: template-driven PDF/print/both, with Analysis/Pallet Spec/Statistics/Problem Def sections (p.11-18–11-19).
- **Box Styles database printout** (File > Print Database > Box Styles) — all box drawing styles (p.12-4).
- **Dividers database printout** (File > Print Databases > Dividers) — all divider drawing styles (p.13-2).

## 5. Workflows

1. **Calculate Stacking Strength** (p.9-4–9-6): Shipcase-to-pallet analysis & calc solutions → Analysis View → Strength button (or Tools > Stacking Strength) → fill Stacking Strength dialog (storage time, humidity, loads high, rotation, footprint factor, printing amount/type, calc method, dividers, options) → OK → Results Screen → optionally print Stack Strength List or Print Database > Stacking Strength.
2. **Narrow results list** (p.9-10–9-11): analyze list → Filter button → enter Compression Strength / Safety Factor ranges → OK → matches shown in blue → Sort menu to reorder → print chosen solution.
3. **Email Stacking Strength Combo List** (p.9-13): from Results Screen → Tools menu > Email Stacking Strength → auto-launches email client with HTML attachment → send.
4. **Define non-RSC box strength factor** (p.9-14): Define menu > Box Styles → Case Styles dialog → set Strength Factor % → complete other fields → OK → saved to DB.
5. **QStrength workflow** (p.9-16): create design sequence → enter shipcase dims + gross weight in Shipcase Parameters → select pallet + height/overhang in Unitload Parameters → Calc → in UnitLoad view, Strength button > QStrength.
6. **Create Package Profile** (p.10-1–10-7): complete & save an analysis → File > Package Profile → name profile → fill profile fields → Add Product (new or existing) → repeat for each product variant → OK (saves to DB) → File > Print Preview > Package Profile to review/annotate/print.
7. **Add/Edit/Remove Product in Package Profile** (p.10-4, 10-8–10-9): Add via Specification Products dialog (existing or New Product); Edit via select-then-Edit-button; Remove via select-then-Remove-button with confirmation prompt.
8. **Print Preview an Analysis with custom layout** (p.11-2–11-6): File > Open analysis → File > Print Preview > Analysis → Print Parameters dialog (layout, heading, 6 areas, notes, etc.) → OK → review/Zoom/annotate → Print/Email/PDF.
9. **Annotate printout with text** (p.11-10–11-12): Add/Edit text button → click target area → type text → optionally change font via Text menu > Font → drag into position → Print.
10. **Insert arrows/lines** (p.11-12–11-14): right-click in zoom/edit mode > Line > Arrow-Turn Horizontal (or straight) and drag; OR use Alt+numpad ASCII codes with Symbol/Wingdings font for transparent-background arrow glyphs.
11. **Annotate with graphics** (p.11-15–11-17): Edit menu > Paste Pict From File (or Paste from clipboard) → drag/resize (Ctrl+drag) → double-click to edit in Paintbrush → save → Edit > Refresh → Print.
12. **Edit graphic image within a print area** (p.11-17): Zoom → right-click graphic > Convert to Bitmap → confirm → Save File As → edit externally → re-open Print Preview → Print.
13. **Quick Print** (p.11-18–11-19): UnitLoad View active → Print button > QPrint → select template → set Send To / Include / Heading / Notes / PDF path → OK.
14. **Generate Pallet Report** (p.11-20): analysis open → File > Print Preview > Pallet Report → set Spec ID/Customer/Output view → generates Smart or Enhanced View.
15. **Combined Report — Compare Solutions** (p.11-23–11-25): open analysis → Calc → select solution at one stage → advance to next stage → double-click up to 5 solutions in Solution List Pane to check them → File > Print Preview > Compare Solutions (or right-click > Preview Multiple Solution) → review/print/email → Close.
16. **Combined Report — Compare Analyses** (p.11-26–11-27): open first analysis → File > Print Preview > Combined Report → Combined Report Parameters dialog → Browse to pick 2nd analysis → choose Sequence (e.g., Shipcase) → OK → review/edit/print.
17. **Combined Report — KD vs Erected** (p.11-28): name both analyses identically except for trailing {Box}/{KD} tag → File > Print (or Print Preview) > Combined Report → annotate → Print.
18. **Change printer width** (p.11-29): Tools > Configuration > Reports tab → set Printer Pen Width → OK.
19. **Design a new box style** (p.12-2–12-4): pick closest existing drawing style as base → determine thickness counts (standard single-material / mixed-material / non-corrugated per relevant method) → adjust flute caliper defaults in Configuration if needed → set per-style drawing parameters → give new description distinct from shipped names → save.
20. **Design a new divider style** (p.13-2–13-13): Define menu > Dividers → choose drawing style → set Support/Cost/Turn Rate/Arrangement/Thicknesses and style-specific fields → (for Custom) Modify button opens graphical editor → Draw Mode > Add All>> → remove/resize/align individual partitions via right-click (Size %, Alignment Left/Right) → OK to save; view saved divider by reopening Define > Dividers.

## 6. Open Questions / Ambiguities

1. **Box drawing style count mismatch**: Intro text says "nine basic box drawing types" / "nine box drawing styles" (p.12-1) but the bulleted list enumerates 15 distinct styles (including Octagonal, which is detailed later but omitted from the intro list, p.12-1 vs 12-7). Builder must clarify true canonical set — the detailed sections (p.12-5–12-13) describe 15 styles total, including Octagonal.
2. **Divider drawing style count mismatch**: Intro says "seven basic divider drawing styles" then "six divider drawing types" (p.13-1) but lists 9 items and details all 9 (2-Way Divider, 2-Way Air Cell, Z Partition, U Partition, U Simple, Zig Zag, Other Partitions, U Over, Custom). Confirm actual canonical count.
3. **Retail Display Base field**: labeled "This is a reserved key" in one place (p.10-2) and "Not implemented" in another (p.11-8) for the same field on the same dialog — unclear if it's a stub for future use or dead. Needs product decision on whether to carry it forward at all.
4. **Flute Constant (FC) scope**: formula gives FC = 5.87 as if a single global constant, but the surrounding Configuration section implies FC may be adjustable per flute along with "default thickness" — unclear if FC is global-fixed or per-flute-configurable (p.9-2 vs 9-15).
5. **Kellicut method**: named as a selectable Calculation Method option but no formula, inputs, or outputs described anywhere in this chapter — must source Kellicut formula from elsewhere or external reference if it's to be rebuilt.
6. **Shape Factor / Printing Factor / Length-to-Width Ratio Factor / Flap Gap Factor / Humidity Factor / Storage Time Factor / Pallet Spacing Factor / Interlock Factor (numeric values) / RCF→ECT conversion**: all referenced as "table lookups" configured elsewhere (Configuration program / Chapter 14 / Appendix B), but no actual table values appear in this chunk — the real numeric lookup tables are a hard dependency for reimplementing McKee calc and must be sourced from Chapter 14/Appendix B or from the live product.
7. **Safety Margin formula labeling bug**: text says "(H) Safety Margin ... i.e., G = (F – A) ÷ A" — uses "G" to label what is item (H); likely a documentation typo carried from source, but could also indicate the guide's lettering of result columns doesn't match the described formula variable names 1:1. Verify against live software, not just text.
8. **Footprint Factor mechanics**: described only qualitatively ("Lowering this number reduces the number of bottom-most cases that help support the above unitload") — no formula for how it enters the Box Performance equation (p.9-5).
9. **Product Support units/input**: appears as an additive term in Box Performance formula and as a QStrength field ("Prod Sup") but no units or entry mechanism (manual number? derived from product definition?) are specified in this range.
10. **Page Layout catalog**: "13 possible page layouts" referenced but only 2 are named (5-Way Down, Horizontal Split) — full layout catalog not in this chunk; needed to replicate Analysis report design UI.
11. **Printer-width default units**: "Printer Pen Width" field numeric range/units not stated beyond "4-7 is usually a good width" — unclear if pixels, points, or device units.
12. **QStrength "Prod Sup" interaction**: unclear whether Product Support reduces required support additively or multiplicatively relative to Req. Support/Case output.
13. **Combined Report KD/Erected Loadstack restriction**: feature "not available to Loadstack licensees" — implies license-tiering of features relevant to scoping which capabilities are core vs. premium in a rebuild.

---

# TOPS Pro 6.50 Digest 4 — Config/Supervisor/RFID/ESR/MS-Office/Enterprise (Ch.14-19); FAQ (App. A); Menus/Patterns/Styles/Import/Glossary (App. C-I)

Source: TOPS Pro (Version 6.50) User Guide. Page footers cited as Ch/App-page (e.g. "14-5", "D-2").

## 1. Feature Inventory

### Config Program / Admin (Ch. 14, pp.14-1..14-10)
- [LEGACY] Separate `TOPS Pro Config` desktop app (distinct .exe) with its own Control Panel, File/Define/Supervisor menus (14-1).
- [LEGACY] File menu: User Login, User List, Import, Export, Exit (14-2..14-4). Import/Export = ASCII comma-delimited text file round-trip for shipcases/other containers (14-3).
- [CORE] User management: Add/Delete/Rename user; delete prompts whether to cascade-delete that user's analyses (14-2, 15-5..15-7).
- [LEGACY] User List / seat-limited network licensing — logging off "ghost" sessions after a crash (14-3, 15-4).
- [ADV] Define menu: Configuration (tabbed: General/Results/Reports/Dimensions/Numeric/Statistics[Supervisor-only]/Global[Supervisor-only]) (14-5); Language + in-app string editor (14-6); Defaults dialog (long list, see below) (14-6); Environment Factors (humidity/storage time/pallet spacing/interlock flag — numeric safety factors) (14-6); Box Design Factors (L:W ratio, shape factor, printing factor, flap-gap factor) (14-7); Board Combinations (ECT, cost/1000 sqft, mark unavailable) (14-7); Paper definitions (RCF, weight, cost, type) (14-7); Flute definitions (scoring allowance, flute constant, paper thickness, weight) (14-7).
- [ADV] Defaults dialog covers: Button Menu Styles, Product, Primary Package, Intermediate Pack View, Shipcase, Pallet, Vehicle, Carton/Bag Sizing, Intermediate Sizing, Shipcase sizing, Unitload sizing, Vehicle load sizing, Stack Strength, Print, Shipcase Patterns, UL Patterns, TV Patterns, Pallet Spec (14-6/7).
- [CORE] Supervisor menu: Login/Logout, Global Configuration, Maintenance Control, Check and Fix Database (14-8..14-10).
- [LEGACY] Maintenance Control — supervisor schedules a shutdown window in minutes; clients get a 5-minute warning banner; "Done Maintenance" reopens access (14-9).
- [LEGACY] Check and Fix Database — rebuild ctree DB after corruption; requires all users logged out (14-10).

### Supervisor Functions (Ch. 15, pp.15-1..15-18)
- [CORE] Supervisor login/logout; default password literally `"tops software"` (with a space) (15-2).
- [CORE] Change Password flow: old password -> new password -> Confirm Password dialog (15-3).
- [CORE] Logoff a User — from Tools menu (TOPS Pro) or File menu (Config); frees a network seat (15-4).
- [CORE] Add/Delete/Rename User — any user can add a user (no permission gate noted: "there is no way to prevent any user from adding a user to the system") (15-5/15-6); Delete/Rename require choosing whether to cascade to that user's analyses (Yes/No/Cancel) (15-6/15-7).
- [CORE] Approval workflow: user submits "Request Approval" (File menu) → queued → Supervisor opens via Supervisor > Open Request → Approve or Deny Approval (15-7/15-8). Global setting "User Approval" can allow self-approval (15-7).
- [ADV] Transfer analysis ownership: login as supervisor, then as target user, open the analysis, File > Save As — reassigns owner (15-9).
- [ADV] Analysis Templates: Supervisor menu > Template Setup enters red "edit template" mode; build a design-sequence (icon stages only, no parameter entry); File > Save As Template; template then shows in Template Toolbar (15-9..15-11). Delete via File > New via Template > highlight > Delete (needs Supervisor login) (15-11).
- [ADV] Quick Print (QPrint) Templates — same red edit mode flow, but builds a canned print layout (print parameters + Print Preview annotations) saved via File > Save As (15-11..15-14). Delete via Supervisor > QPrint Template > File > Open > Delete (15-14).
- [ADV] Global Configuration — Supervisor-only tabs identical set as Config Tabs; changes require ALL users (TOPS Pro + Config) to exit before they "stick" (15-15/15-16).
- [ADV] Statistics setup — Supervisor defines which stat rows/cols appear in Statistics View panes & reports; same "all must exit to stick" caveat (15-16/15-17).
- [LEGACY] Set License — re-enter Company Name (exact match or checksum error), Serial Number (first 7 digits = short form), Key, Verification Code; confirms stand-alone vs. network + seat count (15-17/15-18).

### RFID Analysis (Ch. 16, pp.16-1..16-6) — [ADV]
- Purpose: optimize existing pallet patterns for RFID tag readability on shipcases.
- Prereq: build a normal Shipcase→Pallet analysis first (16-1).
- Two entry points from RFID button: **Sort by RFID** and **RFID** (dialog) (16-1/16-2).
- **Sort by RFID**: adds an extra statistics column "RFID Blockage" to UnitLoad List; sorts solutions least→greatest blockage; format is `factor [Letter]%` where letter = face with max readability: (F) Front, (B) Back, (L) Left, (R) Right, (T) Top, (BT) Bottom (16-2/16-3). "Sort by Eff" reverts to normal efficiency order (16-3).
- **RFID dialog** fields (16-4/16-5):
  - Box Face for tag (radio: which shipcase face)
  - Tag Position for selected Face
  - RF Blockage Consideration: product, box, or both
  - RF Signal with Box Wall (%): pass-through vs blockage from shipcase walls; entering one auto-fills the complement to 100%
  - RF Signal with Product (%): blockage along Length/Width/Height from contents; same auto-complement-to-100% behavior per line
  - Optimize Solutions for RFID (checkbox): allows 180° shipcase rotation to maximize tag visibility — example cuts avg RF blockage from 18.46% to 9.23%
  - Recommend Best Solution / Recalc Recommendations (button): (re)runs the RFID optimizer, label toggles to "Recalc" after first run
  - RFID Solution List: shows max/avg blockage per candidate face placement (left/right/front/top), clickable to view 3D/plan

### Eco Savings Report — ESR (Ch. 17, pp.17-1..17-6) — [ADV]
- Compares up to **5 solutions** across stages (Intermediate Pack, Shipcase, Unitload, Transit Vehicle) for environmental/cost impact (17-1).
- Workflow: open/calc analysis → Tools > ESR > ESR Configuration to define a named **Route** (e.g., "Route1") with cost inputs (17-1/17-2) → select 2-5 solutions per stage by double-clicking (checkmark appears under Select column) (17-3/17-4) → Tools > ESR > ESR for Analysis → pick Route + enter parameters → OK generates report (17-4/17-5) → Statistics button shows ESR stats (17-6).
- **Reported comparison data** (verbatim table, p.17-6):
  | Costing | Wastages |
  |---|---|
  | Transportation Cost | CO2 Emissions |
  | Corrugated Cost | Corrugated Material Used |
  | Miscellaneous Cost | Corrugated Material Wasted |
  | Total Cost | Additional Material Used |
  | | Additional Material Wasted |
- No exact formulas given in this range; only categories.

### Send to MS Office (Ch. 18, pp.18-1..18-20) — [ADV]/[LEGACY]
- Export menu > "Send to MS Office" → opens pre-formatted Word (.dot) or Excel (.xls) templates stored in `\TOPSAPPS\TOPSPro\msword\` (18-1).
- Word templates use **bookmarks**; Excel templates use **Defined/Range Names** mapped to cells — full list in Appendix G (18-1, §5 below).
- Export to Word: File>Open sample analysis → Export menu > Send to MS Office (or toolbar icon > Send to Word) → pick template (e.g. `XMLWord.dot`) → OK → Word opens, prompts Enable Macros (security warning) → auto-populates a multi-page doc → user does File>Save As (18-2/18-3).
- Export to Excel: same pattern with `TOPSSampleTemplate.xls`; Excel places data via Range Names (18-4).
- Custom Word template creation: copy `Blank.dot` → rename → open in Word (must open the .dot directly, not double-click, else creates a plain .docx) → Enable Macros → new "Tops" menu/Add-In appears exposing "Tops Bookmarks" → format document → insert bookmarks per-field via Tops Bookmarks dialog (Add/Delete/Goto buttons; Add greyed out = already bookmarked) → save .dot into the msword folder (18-5..18-13).
- Custom Excel template creation: duplicate TOPSSampleTemplate.xls → insert new worksheet → design layout → reassign cell references for existing Defined Names via Insert>Name>Define (or drag-and-drop with Alt-key trick across sheet tabs; keeps formatting) → save in same msword folder; do not delete defined names (18-14..18-20).
- [LEGACY] Word 2003 vs 2007 instructions differ (Tops menu vs Add-Ins ribbon tab) — strong signal of 2007-era software.

### TOPS Enterprise Version (Ch. 19, pp.19-1..19-4) — "Pre-Release" — [ADV]/[LEGACY]
- Standard TOPS Pro = ctree database in a "DATA" folder; each client needs network WRITE permission and its own DB connection (19-1).
- Enterprise = MS SQL Server (or Oracle) backend; clients never touch files directly; SQL Server manages connections centrally (19-1).
- Install: over existing standard install or fresh; ships new EXE + DB creation scripts (SQL Server/Oracle) + import-from-existing-TOPS-DB instructions (19-1).
- **Benefits** (verbatim headers, p.19-2): Optimized Database (avoids fragmentation at scale), Better Performance (connection pooling via SQL Server), Data Security (no direct file access — SQL Server auth instead of file-share permissions), Ease of Maintenance (scripted cleanup of old manifest data, native backup/duplicate), Expandability and Flexibility (minor changes enable Oracle/DB2 support).
- Target customer: "at least five users working collaboratively"; also recommended for orgs with "thousands of existing analyses" via an interface table to SQL for export to other subsystems (19-2).
- **Additional Enterprise-only functionality** (19-3):
  - [ADV] Secured Single Sign-on (Windows login reuse) — global setting, supervisor-only toggle.
  - [ADV] **Secured User Roles** — 4 tiers: **Viewer** (TOPS Viewer only, read-only), **Standard User** (create analyses only; no config/import-export/product-definition rights), **Power User** (all functions except global config), **Supervisor** (full access).
  - [ADV] License Manager — detach one seat to a separate machine; auto-reverts to pool after 30 days if not returned.
  - [ADV] Enhanced Analysis Management — Check In/Check Out workflow control + revision history timeline per analysis.
  - [ADV] Shipcase Search — fuzzy-dimension search across existing/archived analyses with a user-specified deviation tolerance (19-4).
- System requirements (19-4): MS SQL Server 2000+ or Oracle 9i+; client HW: Pentium III 450MHz+, 512MB RAM, 50MB disk, 640x480/256-color min; client SW: Windows NT/2000/XP/Vista/7, DirectX 6.0+, MDAC 2.8+ (built into XP/Vista/7), Oracle OLEDB provider needs full Oracle client if using Oracle. **Does not require .NET** but is compatible with it.

## 2. Appendix D — Pallet Patterns (VERBATIM-ISH, pp.D-1..D-4) — CRITICAL FOR SOLVER

Each pattern has a single-letter abbreviation used in solution lists/statistics (and matches STATS_UL_PATTERN / Pattern Type in Glossary, p.I-9). Pattern letters and names (also cross-listed in Appendix I "Pattern Type"):

1. **1-Block Pattern (C)** — "the 1-block, column stack pattern is a simple pattern with one block of shipcases." (D-2)
2. **2-Block Pattern (B)** — "the 2-block pattern or bi-block configuration... also known as interlock pattern if used in conjunction with layer rotation." (D-2)
3. **3-Block Pattern (T)** — "the 3-block, or tri-block, pattern." (D-2)
4. **4-Block Pattern (W)** — "the 4-block, pinwheel pattern... made up of four blocks of shipcases that form a pinwheel-like figure." (D-2)
5. **5-Block Pattern (P)** — "the 5-block, or penta-block, pattern... made up of five blocks of shipcases. Four blocks of shipcases form a pinwheel configuration; the fifth block of shipcase is positioned in the middle." (D-2)
6. **5-Block Plus Pattern (Q)** — "this 5-block pattern has another 5-block pattern in the middle of the configuration... Four blocks of shipcases form a pinwheel configuration; a separate 5-block configuration of shipcases is positioned in the middle." (D-2)
7. **Diagonal Pattern (D)** — "the pattern has alternating blocks of shipcases that form a diagonal configuration." (D-2)
8. **Multi-Layer Pattern (Z)** — "the top layer is lifted to show that different layers have different patterns. With a multi-layer pattern, TOPS Pro configures the unitload with the vertical dimension you specified, with the exception of the top layer. (The top layer is not affected by stacking strength.)" (D-3)
9. **Multi-Dimension Pattern (Z)** — "each layer has a different vertical dimension." (Note: shares letter Z with Multi-Layer.) (D-3)
10. **Multi-Surface Pattern (O)** — "TOPS Pro turns the pallet on its side, loads the pallet, configures the pattern, then turns the pallet upright again... To use a multi-surface pattern, it's necessary to select at least two dimensions as vertical dimensions. When you use a multi-surface pattern, TOPS Pro automatically calculates other multi-patterns." (D-3)
11. **Repeat (Pinwheel) Pattern (R)** — "you'll fill the vehicle with the pinwheel pattern... then fill the rest of the vehicle space with other patterns, if possible. This pattern is available only if you're loading pallets onto a vehicle." (D-3)
12. **Soldiered Pattern (S)** — "the cases are spaced apart so that other cases can be turned on their sides and fit into the space." (D-3)
13. **Staggered Pattern (N)** — "used to load round containers onto a pallet... the round containers mean the configuration will have a staggered, rather than a linear, pattern." (D-4)

Builder notes:
- Patterns 1-7 (1-block through Diagonal) all let you pick a single vertical dimension for shipcases used throughout; figures use "depth" as the example vertical dimension, two unitloads shown per figure for clarity (D-1).
- Checkboxes for pattern styles live in Shipcase/Unitload/Transit-Vehicle Parameters dialogs' Options button (FAQ Q3, A-2; Appendix D intro, D-1) — solver should expose per-pattern-type enable/disable, matching real UI behavior (user may disable complex patterns because "stacking machine can handle only simple 1-block patterns").
- "Soldiered" pattern only applies when shipcase length == width (square footprint) — see Glossary "Soldiering Analysis" (I-11): not all square-footprint cases can be soldiered.
- FAQ Q33 (A-12, out of this range but relevant) notes Soldiered + Multi-* patterns can block an otherwise-achievable case count/layer combo — solver must let users exclude pattern types to reach a specific target arrangement.
- FAQ Q22 (A-9/10): turning off "Layer Rotation" makes a column-stacked pattern easier to post-process/modify.
- Glossary "Length Flip" / "Width Flip" / "Length and Width Flip" describe layer-rotation mirroring along pallet axes — a symmetric pinwheel double-flipped reverts to columnar stack (I-7).

## 3. Glossary (Appendix I highlights + cross-refs, pp.I-1..I-13)

- **Allowable Slack in the Case** — extra inside-dimension space for load ease; typical min 0.125" slack in length/width; usually zero slack in depth so flaps close directly on cartons (I-1).
- **Area Efficiency Percentage** (pallet/unitload) — "TOPS Pro calculates the area efficiency of a pallet pattern by multiplying the number of cases per layer times the area of the shipcase face bearing against the pallet surface... divides this value by the area of the pallet." (I-2). Cross-ref FAQ Q35 (A-12): `area efficiency = L(OD)*W(OD)*(no. of shippers per layer) / (L*W of pallet)`.
- **Cubic Efficiency Percentage** — "multiplying the individual case cube by the number of shipcases per unit load, then divides this value by the available cube of the unit load. The available cube of the unit load is the pallet length times the pallet width times the usable unit load height (unit load height minus the pallet height itself)." (I-6). Cross-ref FAQ Q35: `Cubic efficiency = L(OD)*W(OD)*H(OD)*Qty on unitload / (L*W*loadable height of unitload)`, loadable height = max allowable height − pallet height.
- **Area/Cubic Efficiency for shipcase** (FAQ Q36, A-12): `Area efficiency = area using OD*qty / inside dimension of shipcase`; `Cubic efficiency = volume using OD*qty / vol of shipcase using ID`.
- **Carton Arrangement** notation — e.g. "2D 3L 3W" = 2 depths of carton across shipcase length, 3 lengths across shipcase width, 3 widths across shipcase depth (I-1).
- **Case Cube** — shipcase cube (ft³/m³) based on OUTSIDE dimensions, used in warehouse/transit reporting (I-2).
- **Case Depth** — opening-to-opening dimension of the shipcase (I-2).
- **Case Length** — longer of the two non-depth dims; **Case Width** — shorter of the two non-depth dims (I-2, I-3).
- **Case Dimensions** (vertical-dimension selection) — which shipcase dimension loads vertically on pallet; depth is usual choice for max stacking strength; selecting >1 vertical dim enables multi-dimensional pallet loading analysis (I-2).
- **Case Largest/Smallest Allowable** — filters to exclude unreasonable shipcase shapes (e.g., length = 4x width) (I-2).
- **Case Stacking Strength** — lab compression value further adjusted for humidity, palletizing, storage, misc. construction factors; predicted failure point (I-3).
- **Case Style** — dictates inside→outside conversion (adds N wall thicknesses per style) (I-3).
- **Cases per Layer** ("tiers") — count of cases on one pallet layer (I-3).
- **Clampable** — pallet load squeezable from sides for handling; auto-computed; void in pattern must not exceed 0.5"; reported per unit-load length/width axis; "all loads subject to in-the-field verification" (I-3).
- **Conditions** (Average/Severe) — correlates with safety factor type (calculated vs predetermined); if calculated, manual Conditions entries are ignored (I-4).
- **Double Stack** — diagram of two pallets stacked, shows where upper pallet's bottom boards bear on lower pallet's top surface; shows correct top-load placement (I-4).
- **End-to-End / Side-to-Side / Top-to-Bottom** — predicted stacking strength with case length/width/depth respectively vertical to pallet surface (lbs/kg) (I-4, I-11, I-12).
- **Flap Gaps** — differential between minor and major flaps when closed; affects "squareness" and stacking strength (I-4).
- **Flute Construction** thicknesses: A=0.188in, B=0.125in, C=0.157in, BC=0.267in, CA=0.267in, E=0.072in (I-4).
- **I.D. / O.D.** — inside / outside dimensions of shipcase or carton (I-5, I-9).
- **Interior Partition Code** — 31 partition styles affecting overall system strength via a code (I-5).
- **Interlocking Layers** — alternating 180° layer rotation for a tighter/more transportable load, at the cost of reduced stacking strength (I-5).
- **Lab Compression** — baseline failure point at ideal conditions, derived from ECT/RCF, perimeter, caliper; adjusted for flute direction/print/shape/L:W factors (I-5).
- **Layers per Pallet** — max layers (tiers) dimensionally/weight-supportable given usable load height (I-6).
- **Length Flip / Width Flip / Length-and-Width Flip** — mirrored rotation of successive layers across length or width axis (or both); symmetric pinwheel double-flipped reverts to columnar stack (I-6/I-7).
- **Maximum/Minimum Dimension** — bounds for varying primary carton size during solve; auto-incremented by 1/32" (1mm) steps, step size configurable via support (I-6/I-7).
- **Maximum Loads High** — break-even stack height in warehouse for safety; bottom pallet counts as first (I-6).
- **Mullen Burst** — measure of tearing resistance (I-7).
- **Normal Loading Analysis** — same shipcase dimension vertical across all layers (no mixing) — the common case (I-7).
- **Number of Safe Loads** — break-even fractional pallet-loads-high vs max load the bottom case can bear (I-7).
- **Pallet Overhang** — differential between finished unit load dims and pallet dims; example: unit load 49.5" vs pallet 48" → 1.5" total overhang, 0.75" per side (centered load) (I-7). ("Underhang" appears as a stat field — STATS_UL_UNDERHANGLEN/WID — but is not separately defined in this glossary excerpt; likely the inverse case where load is smaller than pallet.)
- **Pallets per Warehouse** — user-specified stack height basis for strength calc; rarely exceeds 4 pallet loads high (I-7).
- **Pallet Size** (Height/Length/Weight/Width) — GMA pallet example: 5-6in height, 48in length, 65lb weight, 40in width (I-8).
- **Pallet Type** — "full surface" (slipsheet/plywood-like), GMA (medium board spacing), non-standard GMA (wide board spacing) (I-8).
- **Pattern Number** — rank order assigned to found solutions by efficiency; also used to select a pattern to view (I-8).
- **Pattern Type** — letter-to-name map (duplicated with Appendix D, see §2) (I-9).
- **Percentage of Required Strength / Required Strength** — stacking strength vs actual load on bottom case/layer/pallet; >100% = adequate margin (I-9, I-10).
- **Primary Package** — item touching the product (carton/bottle/tray/packer) (I-9).
- **Printing Type** — Flexo vs Quickset/Oil; minor correction factor to stacking strength (I-9).
- **Product Code** — free-text field, up to 35 characters, appears on selected printouts (I-9).
- **Product Support per Case** — extra strength credited to the packaged product itself; added to total stacking strength without the usual derating factors (I-10).
- **Range of Case Counts** — min/max case-count sweep for solver, e.g. 12-24 inclusive (I-10).
- **Reversed Plan View** — top-down view with layer rotated to show the next layer's stability arrangement (I-10).
- **Safety Factor (Calculated)** — lab compression ÷ actual weight on bottom case/layer/pallet; dimensionless industry heuristic (I-10).
- **Safety Factor (Data Input)** — user-entered predetermined safety factor alternative to calculated (I-10).
- **Secondary Package** — generally the shipcase (overwraps the primary package) (I-11).
- **Soldiering Analysis** — specialized loading only possible when shipcase L==W (square footprint); finds most cube-efficient load by slipping cases on edge between pallet seams; not all square-footprint cases qualify (I-11).
- **Specific Case Counts** — up to 3 explicit case counts to evaluate; 0 voids a slot (I-12).
- **Storage Time** — total distribution-network storage estimate; 60 days cited as a "good value" (I-12).
- **Tiers per Flat Stack** vs **Tiers per Soldiers** — upright-layer count vs soldiered-layer count, only meaningful in soldiering calcs (I-12).
- **Truck Width (in/m)** — inside clearance width of transit vehicle (I-12).
- **Unit Load Cube** — pallet footprint (L×W) × finished load height; uses pallet dims instead of load dims if load doesn't exceed pallet footprint (I-12).
- **Unit Load Height** — overall reachable height; example: ~108-110in trailer clearance → good unit load height ≤54in for double-stack trailer loading (I-13).
- **Unit Load Length/Width** — pallet dimension + allowable overhang per side (I-13).
- **Unit Load Loading** — trailer-loading algorithm finds best patterns for fitting pallet/unit loads into a rectangular space (vehicle, sea container, etc.) (I-13).
- **Unit Load Weight** — max allowed loaded-pallet weight; over-limit solutions filtered out (I-13).

## 4. Appendix H — Import Formats (pp.H-1..H-7)

### General rules
- Shipcase/Carton/Pallet DB records: one record per line, comma-delimited ASCII. Blank fields get the same default as manual keyboard entry. Quoting strings is optional unless the string itself contains the delimiter (comma). Numeric values in DB import files are **always English units** even if Metric display is selected; TOPS converts internally (H-1).
- Import entry points: TOPS Pro > Import menu > Import TOPS Data (ASCII or XML); or TOPS Pro Config > Import Data quick link. Export via Config's Export Data quick link (H-1).
- Import is **additive only** — no deletion via import. To fully reset the shipcase DB: delete `SHIPCASE.DAT`/`SHIPCASE.IDX` from `\TOPSAPPS\TOPSPro\DATA\`, relaunch Config, and answer "Create" when prompted to recreate (H-1).

### Shipcase Import Format (H-2)
Section header `[Ship Case]`. Example row:
```
"Shipcase one",E,I,"RSC","C",C,0,,,12,10,8,,,,6,0,0,0,
```
Columns A–AA: A Name(str21) · B Units(E/M) · C Dimensions(I/O) · D Box Style(str31, from Box Styles DB) · E Flute(str1: A/B/C/etc.) · F Material(C=corrugated/fluted, O=Other/caliper-based) · G Caliper(distance, non-corrugated only) · H,I blank/placeholder · J Length(normally > width) · K Width · L Height(through the flaps) · M,N,O blank/placeholder · P Weight(gross; 0 = no limit on contents) · Q Cost(unused) · R Turn Rate(unused) · S Cases per pallet(unused) · T/U/V Graphics (Top/Left/Back, filename+path) · W Supervisor Lock (Y/N) · X Custom Shape (CASY) · Y Tare Weight · Z/AA Graphics (Front/Right).

### Carton Import Format (H-3)
Section header `[Carton]`. Note: "there should not normally be any reason to use it" — cartons are usually entered via the shipcase DB as a non-corrugated case. Example:
```
"Carton one",E,O,"Tuck",5,4,3,0.018,
```
Columns A-H: Name(str21) · Units · Dimensions(I/O) · Box Style(str31) · Length · Width · Height · Caliper(distance).

### Easy Import (Analysis) Format (H-4) — up to 32 fields
Accessed via Import menu > Easy Import. Fields: AnalName · AnalType(PP/SC/UL = starting stage) · UOM(Dist): DIST_IN/DIST_FT/DIST_MM/DIST_MTR/DIST_CM (default DIST_IN) · UOM(Wgt): DIST_LB/DIST_OZ/DIST_KG/DIST_GR (default DIST_LB) · hasPP(Y/N) · PPType(C=Carton, N=Can/Cylinder) · PPLen/Wid/Hgt · PPNet/Gross weight · hasIP(Y/N) · IPStyle(str31) · IPFlute(str3) · IPMaxCount/MinCount · hasSC(Y/N) · SCType · SCStyle(str31) · SCLen/Wid/Hgt · SCFlute(str3) · SCMaxCount/MinCount · hasUL(Y/N) · ULPal(pallet name, str21) · ULMaxHgt(incl. pallet) · ULMaxWgt(incl. pallet) · hasTV(Y/N) · TVName(str21) · TVMaxWgt.

### Units for Import (tag-based, H-5)
Section tags switch unit interpretation for subsequent lines: `[English]` (default: lbs/inches) · `[Metric]` (kg/meters) · `[DIST_MTR]`/`[DIST_CM]`/`[DIST_MM]`/`[DIST_FT]`/`[DIST_IN]` (distance-only overrides) · `[WGT_KG]`/`[WGT_GR]`/`[WGT_LB]`/`[WGT_OZ]` (weight-only overrides).

### Pallet Database Format (H-6/H-7) — columns A–AG
A Pallet Name(str31) · B Units(E/M) · C Pallet Style: S=Stringer, N=Notched Stringer, B=Block, P=Slipsheet, E=Euro Pallet, C=Chep Pallet, L=Ledge, W=Litco Presswood, X=No Style · D Construction Type: S=Single, D=Double, R=Reverse · E Alignment Type: F=Flush, S=Single Wing, D=Double Wing · F/G/H Length/Width/Both Tab (slipsheets, Y/N) · I Length · J Width · K Height · L Weight · M OutDeckWidth (or Litco foot length) · N InDeckWidth (or Litco foot width) · O deckHgt (or Litco foot width) · P Stringer Width · Q Offset · R Tab Width (slipsheet) · S No. Boards (or Litco feet-along-length count) · T AutoSize(Y/N) · U midDeckWidth (Euro pallets; or Litco feet-along-width count) · V supvLock(Y/N) · W defMaxHgt · X DispColor(long) · Y Align Distance (offset alignment from pallet's left side) · Z/AA/AB Graphics (top/right/left) · AC Graphic Orientation(number) · AD Design File(path) · AE Version(not imported) · AF Pallet Id(long, P&G-specific) · AG DbType: 80=Pallet, 83=Slip Sheet, 68=Pad, 67=Cap, 84=Tray (accessory sub-types).

## 5. Appendix G — MS Office Bookmarks/Names (pp.G-1..G-8) — supporting Eco/MS-Office feature only
- Word **bookmarks** are organized by entity: Product/Primary Pack, Intermediate Pack, Shipcase, Unitload — each with ~20 `IMAGE_<ENTITY>_<VIEW>_<ANGLE>` names (POPTOP/SINGLE_STACK/DOUBLE_STACK/ASSEMBLY/EXPLODED × 3D/PLAN/FRONT/SIDE) (G-1/G-2).
- Statistics bookmarks per entity use `STATS_<ENTITY>_<FIELD>` with English/metric/cm and inside/outside variants (e.g. `STATS_SHIPPER_LEN`, `STATS_UL_CUBICEFF`, `STATS_UL_AREAEFF`, `STATS_UL_OVERHANGLEN/WID`, `STATS_UL_UNDERHANGLEN/WID`) (G-2..G-5). General: `ANAL_NAME`, `ANAL_AUTHOR`, `COMPANY_NAME`, `CUST_Address/Name/Order`, `HDR_Desc/Spec`, `INFO_Stats` (G-5).
- Excel **Defined Names** mirror the same stat fields with shorter prefixes: `PP_*`/`PPIN_*`/`PPOUT_*` (Primary Pack), `IP_*`/`IPIN_*`/`IPOUT_*` (Intermediate Pack), `PR_*`/`PRIN_*`/`PROUT_*` (Product), `SC_*`/`SCIN_*`/`SCOUT_*` (Shipcase), `TV_*`/`TVIN_*`/`TVOUT_*` (Vehicle), `UL_*`/`ULIN_*`/`ULOUT_*` (Unitload) — all covering AREAEFF, CASESPERLAYER, COUNT, CUBICEFF, DIMVERT, GROSS/NET weight, LAYERSPERLOAD, NAME, PATTERN, RSCAREA, CUBE/HGT/LEN/WID (in/out) (G-6..G-8). A handful of fields are explicitly "Not Applicable" (e.g. `IP_TOPULLAYERS`, `STPR_NET`, `STSCIN_LEN`) — likely dead/legacy fields (G-6, G-7).
- Image names available for Excel: `IMAGE_IP_POPTOP_3D`, `IMAGE_PROD_SINGLE_STACK_3D`, `IMAGE_SC_POPTOP_3D`, `IMAGE_TV_SINGLE_STACK_3D`, `IMAGE_UL_DOUBLE_STACK_3D`, `IMAGE_UL_SINGLE_STACK_3D` — "More images are available, please contact TOPS Technical Support" implying the full image-name set isn't documented (G-8).
- Not directly needed for a new optimizer app, but the field list is a useful canonical schema of every stat TOPS tracks per packaging stage — [LEGACY]/reference only, tag [ADV] if cloning report-template export.

## 6. Multi-user / Admin / Enterprise Features (consolidated)
- **Users**: add/delete/rename, no built-in restriction on who can add a user (potential gap flagged in FAQ Q2/Q4, 15-5). Per-user analysis visibility — only owner + Supervisor can see an unapproved analysis (FAQ Q4, A-2).
- **Roles** (Standard, non-Enterprise): just "regular user" vs "Supervisor" (binary). **Enterprise adds 4-tier RBAC**: Viewer / Standard User / Power User / Supervisor (19-3) — a real app should model at least this role hierarchy if multi-tenant.
- **Approval workflow**: Request Approval → Supervisor queue → Approve/Deny; approved analyses become globally visible (15-7/15-8, C-6 "Request Approval" menu entry).
- **Database**: Standard = ctree flat-file DB in a shared "DATA" folder (network WRITE perms needed per client) (19-1); Enterprise = central SQL Server/Oracle with no direct client file access (19-1).
- **Templates**: Analysis Templates (design-sequence shortcuts, Template Toolbar) and QPrint Templates (canned print layouts) — both Supervisor-managed via a special "edit template" (red UI) mode (15-9..15-14).
- **License management**: Set License (reset/reconfigure license on the Config side, 15-17/18); Enterprise License Manager allows detaching one seat to an offline machine for ≤30 days (19-4).
- **Check In/Check Out + revision history** — Enterprise-only workflow control, not present in Standard (19-3).
- **Maintenance Control** — Supervisor broadcasts a scheduled shutdown window to all network clients (14-9).

## 7. FAQ Items Revealing Solver Behavior / Edge Cases (Appendix A, pp.A-1..A-12)

- **Q3** (pattern checkboxes, A-2): pattern-style checkboxes in Shipcase/Unitload/Transit Vehicle Parameters > Options control which arrangements the solver will attempt; check more for tighter loads, uncheck for machine-feasible simpler loads.
- **Q6/Q7** (fractions/decimals, A-3): display-only formatting; TOPS always stores/computes exact decimal values internally, never "nearest fractional" — critical for a reimplementation: never round internally, only at display.
- **Q8** (print layout codes, A-4/A-5): single-letter, case-sensitive area codes per stage (Primary Pack/Bundle Pack/Intermediate Pack/Case/Unitload/Vehicle) for 3D/Plan/Dual Plan/Pop Top/Side/Front/Statistics/No View — a legacy print-layout DSL, not solver-relevant but shows how deeply configurable legacy reporting was.
- **Q13** (pitch, A-6): "Pitch is the distance by which a cup sticks out from the cup underneath it... A pitch of zero assumes the tubs/buckets are not nested at all." — relevant only for nested/bulk-stacked primary packages, not shipcase/pallet.
- **Q15** (Secondary Pallet Pattern, A-6/7): lets you build **mixed-layer pallet patterns** by "borrowing" layers from another pattern solution: mark a non-multi-dimensional pattern as Secondary (Edit > Select as Secondary Pattern), then on another solution use Edit > Layer Parameters to assign that secondary pattern to specific layer(s). Caveat: "statistics will not be accurate for alternating layer unitloads, but will reflect the original unitload before mixing the layers" — i.e., the legacy tool silently mis-reports stats for mixed-layer loads; any faithful rebuild should compute real mixed-layer stats instead.
- **Q17** (RSC board area, A-8): `RSC board area = (2L + 2W)(W + H)`.
- **Q18** (box weight estimate, A-8): Cartons: `{((L*W*2)+(L*H*2)+(W*H*2))/144} * {(Caliper/.024*100)/1000}`; Shippers/Intermediate Packs: same geometry term `* {(Caliper/.018*100)/1000}`; Corrugated cases: same geometry term `* {(LBSper1000ft2)/1000}`.
- **Q19** (command-line params, A-8): `-DBPath="..."`, `-ini="..."`, `-u "User Name"`, `-a "Analysis Name"`, `-print`, `-printcs`, `-viewcs` — legacy desktop automation hooks, not relevant to a modern app except as a reminder that batch/headless automation was a real use case worth supporting.
- **Q20** (Stacking Strength, A-8): uses the **McKee Formula**; requires shipcase weight to be entered; accessed via Tools > Stacking Strength.
- **Q22** (Modify feature, A-9): recommend disabling Layer Rotation before manually modifying a pallet pattern — "once your pallet pattern is column-stacked it will be much easier to deal with" — implies the pattern editor works best/most predictably on simple column-stacked (1-block) patterns; a from-scratch pattern editor should special-case this.
- **Q24** (PDF export, A-9/10): direct PDF export available from v5.60+, reports only (not individual solution-view images); access via Export menu > PDF or right-click > Save Image > PDF.
- **Q33** (A-12, cited from the FAQ range read, outside strict boundary but directly adjacent and solver-critical): target case-count/layer/per-layer combos can be unreachable because of which pattern styles are enabled — user must open Unitload Options and uncheck "Soldiered" and all "Multi-*" styles to get certain simple combinations. **Key solver lesson: pattern-type selection materially changes which case-count/layer solutions are reachable, not just "efficiency."**
- **Q35/Q36** (A-12): exact area/cubic efficiency formulas for unitload and shipcase (quoted in Glossary section above) — these are the authoritative efficiency formulas to replicate.
- Q1/Q2/Q4/Q5/Q9-Q14/Q16/Q21/Q23/Q25-Q32 are largely [LEGACY] (floppy license keys, INI files, Paintbrush-edited bitmaps, fax-line-width printer pen settings, Vista color-depth bug, logo path hacks) — not relevant to new app design, included here only for completeness/non-omission: license transfer (Q1), seat-limit ghost sessions (Q2), per-user analysis visibility (Q4), version info location (Q5), g.o.d. bitmap editing (Q9), multi-language support incl. editable strings (Q10, langs: English/Japanese/Spanish/Finnish/French/Portuguese/Chinese/German), printer pen width (Q11), per-user color settings not per-analysis (Q12), box-style/divider custom design entry points (Q14), uninstall residue = TOPSPRO.INI + shortcuts (Q16), dimension-display config (Q23), print database lists (Q25), supervisor login steps (Q26), where defaults live (Q27), custom logo via INI edit (Q28), enabling user passwords (Q29), face-direction arrow toggle (Q30), Vista color-depth rendering bug (Q31), invalid-character import errors e.g. "ft'" sign (Q32), low-res exported bitmap workaround via WMF line-drawing export (Q34).

## 8. Open Questions / Ambiguities for a Builder

1. **ESR formulas are undocumented in this range.** The guide lists categories (Transportation Cost, Corrugated Cost, Misc Cost, Total Cost, CO2 Emissions, Corrugated Material Used/Wasted, Additional Material Used/Wasted) but gives no formulas — a rebuild needs separate sourcing (e.g., EPA/industry carbon-per-corrugated-weight factors) since TOPS doesn't document its own math here.
2. **RFID blockage math is not formalized** — the guide describes inputs (RF Signal with Box Wall %, RF Signal with Product % per L/W/H, face/position selection) and that rotation-based optimization can materially cut blockage (18.46%→9.23% in the example), but never states the underlying blockage-accumulation formula. Needs reverse-engineering or a fresh derivation.
3. **Multi-Layer vs Multi-Dimension patterns share letter "Z"** in the source (D-3) — ambiguous whether these are truly distinct solver modes or the guide conflated them; a faithful or improved design should disambiguate (e.g., assign Multi-Dimension its own code) since letter collision would break any report/stat parser keyed on single-letter pattern codes.
4. **Secondary Pattern's broken statistics** (FAQ Q15) is a known-bad legacy behavior (stats don't reflect actual mixed-layer load) — must decide explicitly whether the new app replicates this limitation (compat) or fixes it (recomputes true mixed-layer stats), since "faithful port" vs "same but correct" are different product decisions here.
5. **Pallet Overhang vs Underhang**: Overhang is defined in the glossary (I-7) with a worked example; Underhang is never defined textually in this range despite having its own stat fields (`STATS_UL_UNDERHANGLEN/WID`, G-5) — presumably the case where the unit load footprint is *smaller* than the pallet, but the exact sign convention/measurement point isn't stated and needs confirming (possibly defined elsewhere in the manual, e.g. the parameters-dialog chapters not in this range).
6. **Role model granularity**: Enterprise defines 4 roles (Viewer/Standard/Power/Supervisor) but exact permission matrices per role (e.g., can Standard User run ESR? Can Power User manage templates?) are only loosely described ("all functionalities except for global configurations" for Power User) — needs a full capability×role matrix before implementing RBAC.
7. **Pattern-selection and achievable-combination interaction** (FAQ Q33) is described only by example (224 cases, 7 layers, 32/layer blocked by Soldiered+Multi-* patterns) — the actual constraint logic (why/how a pattern type excludes specific count/layer combos) is not explained, meaning the new solver's pattern-exclusion semantics must be designed from the pattern geometry itself rather than copied from a documented rule.
8. **Import field units for Pallet/Shipcase DB**: stated as "always English... even if Metric is selected" for Shipcase (H-1) but the separate `[Metric]`/`[DIST_*]`/`[WGT_*]` tag system in the Units-for-Import table (H-5) seems to contradict/override this for some import paths (Easy Import, Analysis import) — unclear whether the tag system applies to the Shipcase/Carton/Pallet DB imports too, or only to Easy Import/Analysis-level imports. Needs clarification before building an import layer.
9. No explicit confirmation whether DbType codes (80/83/68/67/84 in Pallet import, H-7) are a closed, stable enumeration or extensible — relevant if a new app wants to add new pallet-accessory sub-types.

---

# TOPS Pro 6.50 — Appendix B Digest (lines 10171–16927)
Source: Appendix B: Dialog Boxes (alphabetical). Scope of this digest = full Appendix B text body (About TOPS Pro … Vehicle Parameters, pp. B-1 to B-225). Appendix C (Menu Options, p.C-1+) and Appendix D (Pallet Patterns, p.D-1+) begin after this range and are only referenced where they clarify a B-dialog field; they are **not** digested here.

---

## 1. Dialogs Relevant to the Optimization Domain

### 1.1 Primary Package / Product

**Product Parameters** (p.B-173, access: Control Panel Granular/Bulk/Powder icons) — defines a *bulk product* loaded into a new carton/bag, used for density-driven sizing.

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Product | — | Select existing product from DB | dropdown | [CORE] |
| UPC Code | — | Display only; package-profile uniqueness key | — | [ADV] |
| Density | oz/100in³ or g/l | Product density; drives bulk-fill solution volume vs. air-volume calc | user-entered | [CORE] |
| Cost | $ | Product cost (bag analyses only) | — | [ADV] |
| Sort By | Name/UPC | List sort | — | [LEGACY] |
| New Product Button | — | Opens Define Product | — | [ADV] |

**Define Product** (p.B-107) — same fields plus Manufacturing, Description, EAN.UCC Width/Depth/Height (dimension of shipping unit for GS1 labeling), Locked. [ADV]

### 1.2 Bottle

**Bottle Parameters** (p.B-24, first-stage-only element; cannot be last stage)

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Description | — | Predefined bottle | dropdown | [CORE] |
| C.A.S.Y. Style | — | Custom-shape display style | — | [ADV] |
| Body Diameter | in/mm | Round-bottle diameter | — | [CORE] |
| Body Length / Body Width | in/mm | Oval/rectangular body dims | — | [CORE] |
| Neck Diameter | in/mm | Top rim diameter; must be < body dim, >0 (e.g. .001 min) | — | [CORE] |
| Height | in/mm | Total height incl. body+shoulder+neck | — | [CORE] |
| Neck Hgt / Shoulder Hgt | in/mm | Sub-dimensions of height; each must be >0 | — | [CORE] |
| Vert | flag | Which dimension is vertical (ground-relative); no "pointing" direction support | one of 4 | [CORE] |
| Net Weight / Gross Weight | lb/kg | — | — | [CORE] |
| Body Shape | Round/Oval/Rectangular | Oval packs as rectangular (not staggered) | — | [CORE] |
| Options Button | — | → Bottle Options (bulge) | — | [ADV] |
| Bundle Button | — | → Bundle Parameters | — | [ADV] |

**Bottle Options** (p.B-23) — bulge Diameter/Width/Length/Height (positive=expansion, negative=compression in container). [ADV]

### 1.3 Can

**Can Parameters** (p.B-38, first-stage-only; cannot be last stage; no stagger-on-side support)

| Field | Units | Meaning | Tag |
|---|---|---|---|
| Description | — | Predefined can | [CORE] |
| Diameter | in/mm | Uniform top-to-bottom diameter (use Tub/Bucket if tapered) | [CORE] |
| Height | in/mm | — | [CORE] |
| Vert | flag | Diameter or Height vertical | [CORE] |
| Net/Gross Weight | lb/kg | — | [CORE] |
| Options Button | — | → Can Options (bulge Diameter/Height) | [ADV] |
| Bundle Button | — | → Bundle Parameters | [ADV] |

### 1.4 Bag

**Bag Parameters** (p.B-14) — bulk product only; must be inserted into another container (cannot be final stage). Two sizing bases: Former×Repeat×Air Fill (FxRxA, e.g. chip bag) or Length×Width×Height (LxWxH, e.g. candy bar).

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Bag | Fixed/New | Fixed = known dims; New = designs within min/max/incremental ranges | — | [CORE] |
| Seal Style | Lap/Fin | — | — | [ADV] |
| Based On | FxRxA / LxWxH | Sizing basis | — | [CORE] |
| Former/Repeat/Air Fill or Length/Width/Height | in/mm | Each gets Min/Max/Increment if New | — | [CORE] |
| Volume | in³/l | Adjustable to eliminate undesired dims (Min/Max if New) | — | [CORE] |
| Net Weight | lb/kg | — | — | [CORE] |
| Overlap | in/mm | Seal overlap | — | [ADV] |
| Vert | flag | Which of Former/Repeat/Air Fill (or L/W/H) is vertical | — | [CORE] |
| Stand-Up Bag | flag | Flat bottom | — | [ADV] |
| Inverted Nest / Pack Tightly when Nested | flag | Nesting behavior | — | [ADV] |
| Options Button | — | → Bag Options | — | [ADV] |

**Bag Options** (p.B-12): Min/Max Headspace (% of volume, new bags only), Max Repeat to Former Ratio (prevents overly elongated designs), Bulge (Former/Repeat/Air Fill or Length/Width/Height), Seal Dims (top/bottom/back). [ADV]

**Note (p.B-15):** Primary-Pack bag element supports bulk product + new-bag design; Shipcase/Bag element is fixed-bag only, no new design, no bulk product — both can still be palletized.

### 1.5 Carton

**Carton Parameters** (p.B-41)

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Carton | Fixed/New/KnockDown | New = min/max/incremental L,W,H & volume; KnockDown computes flats from erected dims | — | [CORE] |
| Length/Width/Height | in/mm | — | Min/Max/Incr if New | [CORE] |
| Volume | in³ | Inside volume; auto-calc if Fixed | Min/Max if New | [CORE] |
| Vert | flag | — | — | [CORE] |
| Net/Gross Weight | lb/kg | Gross ≥ Net | — | [CORE] |
| Caliper | in/mm | Board thickness; drives inside/outside conversion | — | [CORE] |
| Options Button | — | → Carton Options (headspace % min/max, bulge L/W/H) | — | [ADV] |
| Knockdown Button | — | Auto-computes KD L/W from erected L,W,H,Caliper | — | [ADV] |
| Bundle Button | — | → Bundle Parameters | — | [ADV] |

**Carton Options** (p.B-40): Min/Max Headspace % (new carton only), Bulge Length/Width/Height. [ADV]

### 1.6 Intermediate Pack (Packer/Tray/Carton/Shrinkwrap)

**Intermediate Pack Parameters** (p.B-139) — shared dialog for Packer/Tray/Carton/Shrinkwrap icons (differs only in Style list).

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Case | Fixed/New/Database | Database = pull from existing shipcase DB | — | [CORE] |
| Material | Corrugated/Other | Drives stacking-strength/board-thickness calc | — | [CORE] |
| Dimensions | Inside/Outside | Rounds to nearest 1/16" | — | [CORE] |
| Style / Flute / Caliper | — / — / in-mm | Board type & thickness (caliper only if Other material) | — | [CORE] |
| Slack Length/Width/Height | in/mm | Extra wasted space | — | [ADV] |
| Vert | flag | — | — | [CORE] |
| Round to nearest 1/16" | flag | Force rounding | — | [ADV] |
| **Sizing** | Range/Values | Range → Min/Max Count; Values → up to 5 explicit set counts (e.g. 10,15) | — | **[CORE — solution-count generator]** |
| Options Button | — | → Intermediate Pack Options | — | [ADV] |
| Dividers Button | — | → Dividers dialog | — | [ADV] |

**Intermediate Pack Options** (p.B-137) — **key solution-space constraint dialog**

| Field | Units | Meaning | Tag |
|---|---|---|---|
| Pattern Style | — | Checkbox selection of allowed pattern styles (fixed-size packer only) | **[CORE]** |
| Bulge Length/Width/Height | in/mm | — | [ADV] |
| Max Cartons along L/W/D (count) | integer | Caps items per axis (e.g. 4×4×4 = max 64 cartons) | **[CORE]** |
| Max Cartons along L/W/D (in/mm) | in/mm | Caps physical dimension per axis | **[CORE]** |
| Length to Width Ratio | ratio | Upper bound on L:W proportion of generated packer | **[CORE]** |
| Depth to Width Ratio | ratio | Upper bound on D:W proportion | **[CORE]** |

**Knockdown Options** (p.B-143): Fluff Factor (%, accounts for air between corrugated layers), Type (RSC/Folded Carton w/ or w/o glue flap, or custom formula), Rotate Nested (flag), Frequency of Nesting (every N cartons), Formula (custom KD dimension expr). [ADV]

### 1.7 Shipcase / Shipper (and Tray)

**Shipcase Parameters** (p.B-191/B-192, shared with Tray icon)

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Case | New/Fixed/Database | Database: All or Multiple (→ Select Items dialog) | — | [CORE] |
| Material | Corrugated/Other | — | — | [CORE] |
| Dimensions | Inside/Outside | Rounding basis | — | [CORE] |
| Style/Flute/Caliper | — | Board definitions; default caliper table by flute (A=.1875, B=.125, C=.15625, E/F=.063 in, etc.) | — | [CORE] |
| Length/Width/Height | in/mm | Active only for Fixed case | — | [CORE] |
| Slack L/W/H | in/mm | Wasted space | — | [ADV] |
| Vert | flag | — | — | [CORE] |
| **Fixed Pack** | flag | If known item count/arrangement for fixed shipcase → opens Fixed Pack Parameters | — | [CORE] |
| Max Weight | lb/kg | Shipcase max weight | — | **[CORE — limit]** |
| Use Tare Weight | flag | Else estimated from style/dims/flute | — | [ADV] |
| Round to nearest 1/16" | flag | — | — | [ADV] |
| **Sizing** | Range/Values | Range→Min/Max Count; Values→explicit set counts | — | **[CORE]** |
| Options Button | — | → Shipcase Options | — | [ADV] |
| Dividers Button | — | → Dividers | — | [ADV] |

**Shipcase Options** (p.B-189) — solution-space constraints, same structure as Intermediate Pack Options:
Pattern Styles (checkbox list; fixed/database case only), Bulge L/W/H, Max Cartons along L/W/H (count) and (in/mm) [New case only], Length-to-Width Ratio, Depth-to-Width Ratio, plus cost fields (Turn $/1000, Cost, Cases per Pallet) and Box Cost (checked + $/box or $/unit). [CORE/ADV mixed]

**Fixed Pack Parameters** (p.B-133): Arrangement (products along L,W,H of fixed shipcase), Along Length / Along Width toggle — TOPS will force-fit even above 100% cubic efficiency. [ADV]

**Define Shipping Case** (p.B-110): master DB entry — Description, Style, Flute/Caliper, L/W/H, Tare Weight, Max Weight, optional Turn $/1000 / Cost / Cases per Pallet, Material, Dimensions (In/Out), Locked. [CORE, DB-maintenance]

### 1.8 Unitload / Pallet Parameters

**UnitLoad Parameters** (p.B-214) — the core pallet-optimization dialog.

| Field | Units | Meaning | Default/Range | Tag |
|---|---|---|---|---|
| Pallet | Single/Slave/Multi Pallets | Multi → Select Pallets (Select Items dialog); grouping option "Optimized for all Pallets" (single combined list w/ Pallet Name field) vs. "Optimize for each Pallet" (separate tabs, not cross-comparable) | — | **[CORE]** |
| Single Pallet Style | dropdown | From Define Pallet DB | — | [CORE] |
| Slave Pallet | style+qty | Shipcases stack on slave pallets before placement on main pallet; slave must not overhang main pallet at bottom | — | [ADV] |
| **Maximum Height (incl. Pallet)** | in/mm | Hard ceiling incl. pallet height | 0 = none | **[CORE — limit]** |
| **Maximum Weight (incl. Pallet)** | lb/kg | Hard ceiling incl. pallet weight | — | **[CORE — limit]** |
| **Maximum Overhang along Length/Width** | in/mm | Allowed shipcase protrusion past pallet edge | — | **[CORE — limit]** |
| **Maximum Underhang along Length/Width** | in/mm | Solutions farther than this distance from pallet edge are hidden; 0 = exact-fit only (rare); recommended default 15 in. Too-tight underhang can suppress valid answers for large items | 15 (recommended) | **[CORE — solution filter]** |
| Packaging weight | lb/kg | Added weight for slipsheets/pads/caps/straps/filler for accurate UL weight | — | [ADV] |
| **Limit to Max** | integer | Max layers / max items-per-layer / max items-on-unitload; 0 = no preference | 0 | **[CORE — limit]** |
| Max UL High | integer | Max stacked unitloads (storage/vehicle) | — | **[CORE — limit]** |
| Clamp Direction | dropdown | N/A, non-clampable, Length, Width, Both — printout arrows only (doesn't affect calc, c.f. UnitLoad Options Clampable which does) | — | [ADV] |
| Options Button | — | → UnitLoad Options | — | [CORE] |
| New Pallet Button | — | → Define Pallet | — | [ADV] |

**UnitLoad (Pallet-Vehicle Analysis) variant** (p.B-211, when design sequence starts at pallet stage): Pallet Style, Mix Pallet (use a MixPro-created mixed load; grays out dims/offset if selected), Length/Width/Height, Weight (incl. Pallet), Load Offset (overhang; underhang left as-is).

**UnitLoad Options** (p.B-212) — pattern & accessory constraints

| Field | Meaning | Tag |
|---|---|---|
| Pattern Styles | Checkbox selection of allowed layer patterns (available only for a pre-existing pallet style; grayed for new pallet) | **[CORE — solution filter]** |
| Clampable | Length or Width — actually affects calculation (unlike Clamp Direction) | [CORE] |
| Corner Posts | flag + Length/Thickness — reduces usable pallet space (unlike layer-level accessories) | [ADV] |
| False Bottom | flag + height — raised platform | [ADV] |
| Label | flag + graphic/size/placement | [LEGACY-ish, cosmetic] |
| Compression % | % — accounts for clamp/wrap compression; negative value = bulge | [ADV] |
| Straps | flag, vertical/horizontal/both, width, count, Strap Guards | [ADV] |
| Edge Protectors | flag + width | [ADV] |

**Pallet Parameters (MixPro)** (p.B-166): Pallet (dropdown), Length Overhang, Width Overhang, Max Height (incl. Pallet), Weight — same semantic family as UnitLoad Parameters but scoped to mixed-pallet calc.

**Select Items** (p.B-181): dual-list Add/Remove/Add All/Remove All for multi-pallet selection; per-pallet Max Height / Max Weight overrides in Multi Pallet mode.

**Select Pallet Accessories** (p.B-182): assign Slipsheet/Pad/Tray/Cap to All/Alternate/Custom layers (Custom via comma list or "repeat every N"); Pallet on Top (flag, Same as Load or new Description, Flip Top Pallet); Truck Loads (apply "pallet on top" to all unitloads in vehicle or bottom layers only).

**Define Pallet** (p.B-101) — master pallet DB entry: Style (Stringer/Notched Stringer/Block/EuroPallet/Slipsheet/No Style/OptiLedge/Litco/Chep), Construction (Single Face/Double Face/Reversible), Autosize (slipsheet only), Length/Width/Height/Weight, Max Height (0 = no limit), Alignment (Flush/Single Wing/Double Wing) + Alignment Offset + Align distance, deck-board geometry fields (Outside/Inside deck board width, count, Middle Board Width, Deck board height, Stringer width), Slipsheet tab/width options, Display (Color/Graphic/Design Def. File). [CORE for DB setup, mostly ADV detail]

### 1.9 Layer Parameters (Rotation / Pads / Slipsheets / Caps / Trays)

**Layer Parameters — Basic Tab (Unitload)** (p.B-145, supports up to 28 layers): per-layer checkboxes — Rotate, Pad Under, Slipsheet, Tray, Cap, 2nd Pat (secondary pattern). Bulk operations: Rotate All / Rotate Top 2 / Clear Rotate; Pad All / Pad Even / Clear Pads; Slips for All / Clear Slips; Trays for All / Clear Trays; Caps for All / Clear Caps; 2nd Pat for All / Clear 2nd Pat. Non-unitload stages: rotation only (no accessories).

**Layer Parameters — Advanced Tab (Unitload)** (p.B-147): per function (Rotation, Secondary Pattern, Slipsheet, Tray, Pad, Cap) choose None / Alternate / Basic Setup / Pre-Defined (dropdown item + New button) / Custom; Custom supports comma-separated layer list or "repeat every N"; Layer scope radio (All/Alternate/Basic Setup/Custom).

**Layer Parameters (Options)** (p.B-144) — applies to Basic & Advanced tabs:

| Field | Options | Meaning | Tag |
|---|---|---|---|
| Rotate | Length Flip / Width Flip / Length and Width Flip / Rotate 90 degrees | How "rotate" is executed; symmetric (pinwheel) patterns should use only one flip axis | **[CORE — orientation]** |
| Filler | None / Middle Filler / End Filler | For column-stacked layers | [ADV] |
| Spread | Pack Tightly / Spread to Layer Edge / Spread to Pallet Edge | Layer positioning on pallet | **[CORE]** |

**Shipcase Layer Parameters** (p.B-187): Basic tab — per-layer Rotate + Rotate All/Top 2/Clear Rotate (for interlock/pinwheel of primary packs inside shipcase); Advanced tab — None/Alternate/Basic Setup/Custom with same comma/repeat syntax.

**Vehicle Layer Parameters** (p.B-220): same Rotate structure at vehicle level; Advanced tab Rotation Layer (Custom/Alternate/Basic Setup); separate "Options" sub-dialog: Rotation (Length/Width/Length&Width flip), Spread (Pack Tightly/Spread to Layer Edge/Spread to Pallet Edge).

### 1.10 Pads / Slipsheets / Caps / Trays (definitions)

**Define Pallet Accessories** (p.B-105): Description, Type (slipsheet/pad/tray/cap), Length/Width/Thickness/Weight, Side Height (tray/cap only — covers part of unitload).

**UL Label Parameters** (p.B-210): Graphic (browse image, else plain white), Face (side selection), Position, Label Width/Height (% of UL W/H), Cover Pallet (include pallet dims in label-size calc). [Cosmetic/ADV]

### 1.11 Transit Vehicle / Container

**Vehicle Parameters** (p.B-224, Truck/Sea Van/Rail Car icons): Single (predefined) or Multiple (→ Select Items; per-vehicle-type solution tabs), Inside Length/Width/Height (loadable space), Slack L/W/H, Maximum Net Weight, Loose Load Items (On Top/Side/End checkboxes — fills void space; reported as e.g. "460 (T=88,S=0,E=20)"; requires C.A.S.Y. display off to view), New Vehicle Button, Options Button.

**Vehicle Options** (p.B-222):

| Field | Meaning | Tag |
|---|---|---|
| Pattern Styles | Checkbox allowed patterns | **[CORE — solution filter]** |
| Optimize to vehicle | Sort by best vehicle packing instead of default best-pallet-first-then-best-vehicle; useful when overhang trade-offs exist | **[CORE — ranking]** |
| Optimize pallet hgt for vehicle | Reduce layers/pallet to fit more unitloads when UL > half truck height | **[CORE — optimization toggle]** |
| Allow different size pallet heights | Mix partial + full pallets in same truck | [ADV] |
| Allow Partial Layers | Load container up to its weight limit (partial top layer allowed) | **[CORE]** |
| Justify in Vehicle Along Length/Width/Height | Front/Back/Center, Left/Right/Center, Top/Bottom/Center | [ADV] |

**Define Vehicle** (p.B-114): Description, Inside Length/Width/Height, Maximum Net Weight, Locked.

**Container Diagram Spec / Container Pattern** (p.B-60–B-62) — these concern *printed corrugated container diagrams* (glue flap widths, bar code area, stacking pattern of the container diagram), not pallet/vehicle load optimization; largely a documentation/print feature, tagged **[ADV, peripheral]** — borderline LEGACY for a new optimization app since it's about physical box construction drawings, not pallet math.

### 1.12 Stacking Strength

**Stacking Strength** (p.B-198) — core compressive-strength engine inputs

| Field | Units | Meaning | Tag |
|---|---|---|---|
| Calculation Method | Ring Crush / Edge Crush / Kellicut (Japan) | Formula selection | **[CORE]** |
| Length/Width/Height | in/mm | Case dims (auto-populated from open analysis) | [CORE] |
| Weight | lb/kg | Case weight | [CORE] |
| Flap Gap | in/mm | — | [ADV] |
| Prod Sup (Product Support) | lb/kg | — | [ADV] |
| Flute Direction | — | — | [CORE] |
| Amount of Printing | Sample/None/Simple/Average/Heavy/Complete | Heavy printing reduces strength | [ADV] |
| Type of Printing | Quick Set / Flexo Ink | — | [ADV] |
| High Light | Color/None | — | [LEGACY-ish] |
| Storage Time | index (0 day…1 yr) | — | [CORE] |
| Humidity | % | — | [CORE] |
| # of Loads High | integer | — | [CORE] |
| Pallet | dropdown | — | [ADV] |
| Cases/Layer, Layers/Load | integer | — | [CORE] |
| Overhang | in/mm | — | [CORE] |
| Rotation | — | How UL rotated | [ADV] |
| Footprint Factor | — | Fraction of bottom-most cases that structurally support the load above | **[CORE]** |
| Filter Button | — | → Stacking Strength Filter | [CORE] |
| Options Button | — | → Stacking Strength Options (board-grade columns to report) | [ADV] |

**Stacking Strength Filter** (p.B-201) — **explicit solution filter**: Flutes (checkbox selection), Min/Max Compression Str, Min/Max Box Performance, Min/Max Safety Factor, Min/Max Safety Margin, Min/Max Unit Loads High. **[CORE — solution filter]**

**Box Design Factors** (p.B-27): Length-to-Width Ratio safety-factor table (1.0–2.5+), Shape Factors (4 geometric scenarios), Printing Factors (6 print-coverage scenarios), Flap Gap factors (Tight / up to 2in / 2in+). Multiplicative factors; 1.0 = neutral. [CORE for strength calc, ADV for optimization UX]

**Board Combinations** (p.B-21): board Description, Double Wall flag, Inside/Outside Liners, Inside Mediums, Flute Type(s), Thickness, Edge Crush (w/ Recalculate), HFF (horizontal flute factor %), Cost/1000ft², Available flag, Locked. [ADV — DB setup]

**Environment Factors** (p.B-125): Humidity Factors, Storage Time factors, Pallet Spacing factors, UL Interlock (None/Some/All) factors — all numeric safety-factor tables feeding stacking-strength calc. [ADV]

### 1.13 Analysis / Solution Filters (cross-cutting)

See §2 below for consolidated list — the main filter mechanisms are: Stacking Strength Filter (compression/safety/ULhigh), Intermediate Pack/Shipcase Options sizing caps (max count/dimension/ratio), UnitLoad Parameters hard limits (height/weight/overhang/underhang/layers/items), Pattern-Style checkbox selections (narrow which layouts the solver considers), and Vehicle Options optimization toggles.

### 1.14 Pallet Pattern Selection (style catalogs — definitions live in Appendix D, selection controls live in B)

Checkbox pattern-style selectors appear in: Intermediate Pack Options, Shipcase Options, UnitLoad Options, Vehicle Options — each lets the user restrict/include pattern families (1-4-5 Block, Diagonal, Multi Dimension/Surface/Layer, Staggered/Row-Column for cans/drums) so the solver only searches permitted layouts. Default sets per container type are configured once via the **Defaults (Shipcase Patterns / UnitLoad Patterns / Transit Vehicle Patterns)** dialogs (pp. B-77, B-81, B-82) in TOPS Configuration — these are admin-level defaults, not per-run.

### 1.15 Mixed Pallet (MixPro)

**Calculate MixPal** (p.B-35): Add/Remove shipcases to/from a load list (qty 1–99 editable), Calc by Layer vs. Calc by Column (optimization basis), Pallet Button (→ Pallet Parameters MixPro), **Speed-Space Optimization** slider (speed-biased vs. space-optimized solve), Calc button to execute. **[CORE]**

**Pallet Parameters (MixPro)** — see §1.8.

**Define Package Info (MixPro)** (p.B-100): Style (CASY shape), Name, Length/Width/Height/Weight, Label — defines a mixed-tray product representation (presentation/display tray use-case, lighter-weight than full primary-pack modeling). [ADV]

**Define Shipcase (MixPro)** (p.B-109): Name/select shipcase, L/W/H/Weight, Label, Color, Graphics, Contents Button (→ Add Contents: arrangement + CASY tray style). [ADV]

**Select Items** reused for multi-pallet selection in MixPro context too.

---

## 2. Solution-Filtering and Solution-Ranking Controls (consolidated)

**Hard limits (prune infeasible solutions):**
- UnitLoad Parameters: Maximum Height (incl. pallet), Maximum Weight (incl. pallet), Maximum Overhang (L/W), Maximum Underhang (L/W, filters near-pallet-size-only results), Limit to Max (layers / items-per-layer / items-on-UL), Max UL High (p.B-216).
- Shipcase/Intermediate Pack Options: Max Cartons along L/W/H by count and by physical dimension, Length-to-Width Ratio, Depth-to-Width Ratio (pp. B-137, B-189).
- Shipcase Parameters: Max Weight, Sizing Range (Min/Max Count) or explicit Values (set counts) (p.B-193–196).
- Stacking Strength Filter: Min/Max Compression Strength, Min/Max Box Performance, Min/Max Safety Factor, Min/Max Safety Margin, Min/Max Unit Loads High, plus Flute checkbox inclusion (p.B-201).
- Vehicle Parameters: Maximum Net Weight; Vehicle Options "Allow Partial Layers" caps by container weight limit (pp. B-222–224).
- Bag/Carton Options: Min/Max Headspace %, Max Repeat-to-Former Ratio (bag elongation cap) (pp. B-12, B-40).

**Inclusion/selection filters (narrow search space, not prune results):**
- Pattern Style checkboxes on Intermediate Pack Options, Shipcase Options, UnitLoad Options, Vehicle Options — restrict which layout families the solver tries.
- Database/Multiple pallet or vehicle selection (Select Items dialog) — restricts candidate pallet/vehicle set from the full catalog.
- Analysis Search / Advanced Search — filters the *analysis records* (not solutions) by name, profile #, user, date range, comments, customer, product/UPC code, description, approval status (p.B-8).

**Ranking / optimization-mode toggles (affect which solution rises to top, not whether it's generated):**
- Vehicle Options "Optimize to vehicle" — re-ranks by best vehicle packing instead of default best-pallet-first ordering (p.B-222).
- Vehicle Options "Optimize pallet hgt for vehicle" — trades pallet layer count for more unitloads per truck (p.B-222).
- Calculate MixPal "Calc by Layer" vs. "Calc by Column" and "Speed-Space Optimization" slider — selects optimization strategy/tradeoff for mixed-pallet generation (p.B-36).
- UnitLoad Parameters Multi-Pallet grouping: "Optimized for all Pallets" (single ranked list across pallet types) vs. "Optimize for each Pallet" (separate non-comparable tabs) (p.B-215).
- Clampable (UnitLoad Options) actually changes calculation (vs. cosmetic Clamp Direction on Package Profile/Pallet Spec defaults).

**Notably absent / implicit:** No explicit "sort solutions by cost / cube efficiency / Wal-Mart score" control surfaced in Appendix B text within this range — sorting appears to be a fixed default (best pallet, then best vehicle) overridable only by the "Optimize to vehicle" toggle. Statistics for ranking (cube efficiency, Wal-Mart efficiency scores) are computed and reported (Configuration > Statistics tab, Pallet Report) but the text gives no UI to choose a ranking statistic.

---

## 3. Dialogs Judged Irrelevant / LEGACY (one line each)

- **About TOPS Pro** (p.B-4) — license/version/support info, no modeling data.
- **Additional Costing Data / Costing Data** (pp. B-6, B-63) — bag labor/transport cost accounting, not geometry/optimization.
- **Analysis Save As (Template) / Save As / Open Analysis / Open Analysis (New via Template) / Open Archived Analysis / Open Request for Approval** (pp. B-7, B-155–161, B-178) — file/record management, approval workflow.
- **Assign Graphics** (p.B-10) — cosmetic paste-on graphics for display only.
- **Auto Recover** (p.B-11) — crash recovery utility.
- **Board/Box admin dialogs duplicated across Define* and Defaults*** — many `Defaults (...)` dialogs (pp. B-65–B-86) merely seed default values into the live parameter dialogs already captured above; redundant for the data model (same fields).
- **Color Selection** (p.B-48) — display color only, per-user not per-analysis.
- **Combined Report Parameters / Preview Pallet report / Print Parameters / Print Setup / Quick Print / Save File As / Product Export** (pp. B-49, B-167–180) — reporting/printing/export layout, not optimization inputs.
- **Configuration — General/Results/Reports/Dimensions/Numeric tabs** (pp. B-50–59) — UI/display preferences and app behavior, not analysis parameters (Statistics & Global tabs are admin toggles, also non-modeling).
- **Container Diagram Spec / Container Pattern** (pp. B-60–62) — printed box-blueprint metadata (glue flaps, bar code area), not pallet optimization.
- **Define Dividers / Divider parameters in Dividers dialog** — secondary feature for in-box partitions; tangential to pallet-level optimization (kept lightly noted in §1.9 only due to layer interaction).
- **Define Film / Define Paper / Define Flute** (pp. B-96–99, B-106) — material cost/strength catalogs, support stacking-strength calc but not core pallet geometry optimization.
- **EcoSavings Report (Analysis & Configuration)** (pp. B-121–124) — carbon/cost sustainability reporting, post-hoc analysis not solution generation.
- **Easy Import / Import From ASCII / Export Analysis / Export Analysis (2) / Export Robotic Palletizer / Export to ASCII / Get Export File Name (+Open XML)** (pp. B-119–136) — data interchange/integration, not parameter modeling.
- **New User / Set TOPS License / Supervisor Login / Text Modification / User List / User Login** (pp. B-154, B-185, B-203, B-205, B-218, B-219) — auth, licensing, i18n string editing.
- **Publisher** (p.B-175) — web/network publishing of results.
- **Send to Artios** (p.B-184) — CAD export integration.

---

## 4. Open Questions / Ambiguities

1. **Ranking criterion is implicit.** Appendix B never exposes a dialog to choose a sort key (e.g., minimize cube waste, minimize cost, maximize Wal-Mart score) for the generated solution list; it states only a fixed priority (best pallet pattern → best vehicle fit) with one override (Vehicle Options "Optimize to vehicle"). Need to confirm with later appendices/chapters (e.g., Chapter 9 Stacking Strength, referenced repeatedly but out of this range) whether a ranking-weight dialog exists elsewhere.
2. **"Limit to Max" semantics** (UnitLoad Parameters, p.B-216) bundles three different caps (layers / items-per-layer / items-on-unitload) under one ambiguous label without clarifying whether these are AND-ed constraints or alternative single-value fields — likely three separate numeric inputs, but the text doesn't show the actual field layout.
3. **Length-to-Width / Depth-to-Width Ratio fields** (Intermediate Pack Options, Shipcase Options) are documented as upper bounds but it's unclear whether they're hard filters or just soft desirability weights in the solver; text says "limits the answer to proportions no worse than this value," implying hard cutoff but not confirmed against engine behavior.
4. **Pattern Style checkbox lists** reference pattern names resolved only in Appendix D (outside this range) — exact enumeration (1/2/3/4/5-Block, 5-Block Plus, Diagonal, Multi-Layer, Multi-Dimension, Multi-Surface, Soldier/Solder, Staggered, Row-Column) is split across Appendix D definitions and Appendix B defaults dialogs; a full canonical list should be cross-checked against Appendix D before building the data model's enum.
5. **Underhang default of 15"** is called "recommended" but the text doesn't say whether the optimization app should hard-code this as a system default or expose it as a user-editable field with that suggested value — treat as a configurable default with documented rationale (avoids false negatives on large-item loads).
6. **Multi-Pallet grouping modes** ("Optimized for all Pallets" vs. "Optimize for each Pallet," p.B-215) imply the solver can either compare across pallet types in one ranked list or silo them — worth clarifying whether the new app should default to cross-comparable ranking (simpler UX) or preserve the silo option (closer parity to legacy behavior).
7. **Footprint Factor** (Stacking Strength dialog, p.B-199) reduces the count of bottom shipcases presumed to support the load above when unitloads don't align — this interacts with double-stacking/overhang scenarios but its exact formula isn't given in this appendix; likely detailed in Chapter 9 (Stacking Strength), out of range here.
8. **Compression %** (UnitLoad Options, p.B-213) can take negative values to simulate bulge instead of compression — worth deciding whether the new model treats this as a single signed field or two separate concepts (compression allowance vs. bulge allowance) for clarity.
9. Whether **Slave Pallet** and **Pallet-on-Top** configurations (two-tier/mixed-pallet stacking features) are in scope for a "new pallet configuration optimization app," given they add structural complexity beyond single-tier unitload optimization — flagged for product-scoping discussion, not a documentation gap per se.
