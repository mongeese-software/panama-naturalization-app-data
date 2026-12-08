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
| `content/places.json` | Provinces and comarcas, their districts, corregimientos and electoral circuits, for the app's "Mis autoridades" pickers (see below). |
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

## Places (`places.json`)

The app's "Mis autoridades" screen lets users pick where they live: province or
comarca, then district, then corregimiento. The electoral circuit follows from
the corregimiento. Users look up and type in their officials themselves, so this
file holds **places only, no names of officials**.

Places rarely change (a new corregimiento or comarca, or a redrawn circuit). When
one does, edit the file by hand, update `asOf`, run `python3 scripts/validate.py`,
and push.

- `areas`: provinces and comarcas (`kind`), each with `districts`. An area
  without districts (Kuna Yala, Naso Tjër Di, Madugandí, Wargandí) has a single
  district with no `name`, and the app skips the district picker.
- Each corregimiento lists the `circuits` it votes in, usually one. Where it's
  split between two (Ailigandí), both are listed and a `note` explains.
- `note` (optional, on an area or a corregimiento) is shown under the pickers.

Sources: corregimientos from the Tribunal Electoral's 2024 election results
(datosabiertos.gob.pa, CC0); electoral circuits from Ley 299 de 2022.

## Format rules

- **Question ids** run 1, 2, 3… with no gaps, and are unique across all sections.
- **Quiz items** have a `prompt`, one `correct` answer and exactly 3 `wrong`
  options. Every question needs at least one quiz item.
- **Answer pools** (optional) are for questions with many right answers, like
  "which of these is a Panamanian wood?". Add `moreCorrect` (other answers that are
  also right) and/or `moreWrong` (other answers that are clearly wrong). Each time
  the question comes up, the app shows one right answer from `correct` +
  `moreCorrect` and 3 wrong ones from `wrong` + `moreWrong`. Every option in an item
  must be different, and every `moreCorrect` answer must be right for the prompt as
  worded. Older app versions ignore the pools and use `correct` and `wrong`.
- **Variants** (optional) are for the same question about different things, like
  "where is the X airport?". Add `variants`, a list of `{ "prompt", "correct" }`;
  the item's own `prompt` and `correct` count as one of them. Each time the item
  comes up, the app asks one variant at random, and its wrong options come from the
  other variants' answers plus `wrong` and `moreWrong`. Answers may repeat across
  variants (two airports in the same city). An item can't have both `variants` and
  `moreCorrect`. Older app versions ignore variants and ask the item's own prompt.
- **Modules** (optional, in a section file) split the section into short study
  units by topic: `modules` is a list of `{ "title", "questionIds" }`, and every
  question in the section must be in exactly one module. Aim for 3–5 questions.
  The app teaches and quizzes one module at a time; without `modules` it splits
  the section into even chunks. Older app versions ignore modules.
- **`sourceConflict`** (optional) notes where the unofficial
  NaturalizaciónPanamá.com guide disagrees with the official one.
- Changing the *structure* of the JSON (renaming or removing fields) can break
  older app versions. Make that kind of change together with an app update and a
  higher `SCHEMA_VERSION` in `scripts/validate.py`.
