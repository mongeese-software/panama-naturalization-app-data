# Panama Naturalization App — Content

Study content for the Panama naturalization exam app: the 71 questions from the
Tribunal Electoral's official study guide (*Temario de estudio para el examen de
los aspirantes a la nacionalidad panameña*), with English translations and
multiple-choice quiz questions.

The app downloads this content, so **corrections pushed here reach users without
an App Store update.** A change shows up in the app the second time it's opened
after the change is published: the first launch downloads it, the next one uses it.

## Files

| File | What it holds |
|---|---|
| `content/01-…` to `04-…` | The study guide, one file per section. Spanish follows the official guide. |
| `content/quiz-01-…` to `quiz-04-…` | Multiple-choice items. These are written for the app, not taken from the guide. |
| `content/authorities.json` | Officials for every corregimiento, for the app's "Mis autoridades" screen. Edited by hand (see below). |
| `scripts/validate.py` | Checks the content. |
| `scripts/build-authorities.py` | How `authorities.json` was first built. Don't re-run it (see below). |
| `map/panama-map.json` | The app's province map, published under the ODbL as OpenStreetMap's licence requires. See `map/README.md`. |

Every piece of text has a Spanish (`es`) and English (`en`) version:

```json
{ "es": "Ciudad de Panamá", "en": "Panama City" }
```

## Making a correction

1. Edit the JSON file, on GitHub or locally.
2. If you're working locally, run `python3 scripts/validate.py`. It lists any
   problems, such as a missing translation, a quiz item without exactly 3 wrong
   options, or broken JSON.
3. Commit and push to `main`.

The **Validate and publish** GitHub Action runs the same check. If it passes, the
content is published to
https://mongeese-software.github.io/panama-naturalization-app-data/ within a few
minutes. If it fails, nothing is published and users keep the previous content;
the Action's log shows what to fix.

The app checks the content again before using it, so content that is broken in
some way the script misses is ignored rather than shown.

## Officials (`authorities.json`)

The app's "Mis autoridades" screen shows each user the president, their
deputies, governor, mayor and corregimiento representative.

**This file is maintained by hand.** When an official changes (a suplente takes
over, a governor is replaced, a result is overturned), edit the name directly in
`authorities.json`, update `asOf` (or `governorsAsOf` for governors), run
`python3 scripts/validate.py`, and push.

It was first built on 2026-11-30 by `scripts/build-authorities.py` from the
Tribunal Electoral's 2024 results. **Don't re-run that script:** it rebuilds the
whole file and would erase every hand correction made since. It's kept as a
record of where the data came from.

Structure:

- `president`: name and term.
- `circuits`: deputies by electoral circuit, e.g. `"8.3": ["…", "…"]`.
- `areas`: provinces and comarcas, each with its `governor` and `districts`;
  each district has its `mayor` and `corregimientos`; each corregimiento has its
  `representative` and the `circuits` it votes in.
- `governor` or `mayor` can be `null` where there is none or it's unknown.

Sources: Tribunal Electoral, Elecciones Generales 2024, proclaimed
representatives, mayors and deputies (datosabiertos.gob.pa, CC0; preliminary,
excluding challenges); electoral circuits from Ley 299 de 2022; governors as
appointed on 3 July 2024 (press reports).

## Format rules

- **Question ids** run 1, 2, 3… with no gaps, and are unique across all sections.
- **Quiz items** have a `prompt`, one `correct` answer and exactly 3 `wrong`
  options. Every question needs at least one quiz item.
- **`sourceConflict`** (optional) notes where the unofficial
  NaturalizaciónPanamá.com guide disagrees with the official one.
- Changing the *structure* of the JSON (renaming or removing fields) can break
  older app versions. Make that kind of change together with an app update and a
  higher `SCHEMA_VERSION` in `scripts/validate.py`.
