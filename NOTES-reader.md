# reader-wip state (build attempt, not merged)

## What is in index.html on this branch (uncommitted, ~161+/73-)
- PAGES[]: every OCR'd page canvas+data; inqFromGeomPages() runs geometry per page, picks the page with most items, merges clauses.
- RTL: inqIsAr/inqFlipW mirror Arabic pages; Arabic headers المواصفات/الكمية/الوحدة/رقم البند; inqDig normalizes Arabic-Indic digits; Arabic terms-start stop for the item region.
- Columns from NO/QTY headers (header row only) or from the numeric cluster right of 55% W.
- inqCropOCR: adaptive binarization (min/max stretch, 0.55) instead of fixed <150; psm arg; resets whitelist + PSM '6' (app baseline) after each crop.
- Item boundaries from the QTY column: strip OCR (PSM 6) then per-cell refine (PSM 7); chooses top-aligned vs centered row model by evenness of description-line counts.
- Rexroth PN (R + 9 digits) pulled from the description into pn.

## Verified
- i245.jpg via inqFromGeom() directly: 2 items, qty 10/10, descriptions split correctly (was 1 merged item, qty 1).
- i294.pdf: NOT correct yet (2 items instead of 4).
- spares.pdf (Arabic, 5 pages): not verified end to end.

## Open bug (next step)
Same file, same page: `fileText(f); await inqFromGeomPages()` -> 2 correct items.
But `await readRfqFile(f)` -> items numbered "02"/"009", qty 10/1, i.e. the geometry returned nothing inside readRfqFile and the code fell back to parseText(t).
parseRfqText has no OCR side effects (checked: no LASTC/LASTD/ocrCanvas/await).
Next: move the window.__lastGeom instrumentation in inqFromGeomPages BEFORE the `if(!pgs) return await inqFromGeom()` early return (single-page files skip it today), then dump LASTD.words.length and the geom inside readRfqFile vs a direct call in the same session.

## Harnesses (workspace box)
/tmp/t_reader.py  - end to end: serve /tmp/reader on :8766, create admin, call readRfqFile(File) per sample, print items.
/tmp/t_dbg3.py    - calls fileText + inqFromGeom directly, dumps words/geom/dbg.
/tmp/t_col2.py    - probes inqCropOCR on arbitrary boxes/PSM.
/tmp/t_rfq2.py    - calls readRfqFile alone, dumps items + __inqErr + __lastGeom.
Samples live in /tmp/reader/_samples (i245.jpg, i294.pdf, spares.pdf, ...).

## Update (last check of the run)
Instrumented inqFromGeomPages to always record window.__lastGeom (including the single-page early return).
Calling readRfqFile(i245.jpg) alone: __lastGeom is still null -> inqFromGeomPages is never entered from readRfqFile.
So the `readRfqFile` the app actually calls is probably NOT the definition at the line that calls inqFromGeomPages
(the file is layered; a later function declaration inside a block/IIFE would be block-scoped and the global one wins).

NEXT STEP (2 minutes): in the page evaluate `String(readRfqFile)` and check whether it contains 'inqFromGeomPages'.
If not, find the definition that is actually bound (grep for `readRfqFile` assignments and block scopes) and patch THAT one.
Harness note: dbg JS must assign window.__out, not return a value (t_col.py waits for window.__out).
