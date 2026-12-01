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
| `scripts/validate.py` | Checks the content. |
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

## Format rules

- **Question ids** run 1, 2, 3… with no gaps, and are unique across all sections.
- **Quiz items** have a `prompt`, one `correct` answer and exactly 3 `wrong`
  options. Every question needs at least one quiz item.
- **`sourceConflict`** (optional) notes where the unofficial
  NaturalizaciónPanamá.com guide disagrees with the official one.
- Changing the *structure* of the JSON (renaming or removing fields) can break
  older app versions. Make that kind of change together with an app update and a
  higher `SCHEMA_VERSION` in `scripts/validate.py`.
