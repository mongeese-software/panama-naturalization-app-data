#!/usr/bin/env python3
"""Check the study content, and optionally build the folder that gets published.

Usage:
  python3 scripts/validate.py                  # check content/ and report problems
  python3 scripts/validate.py --build _site    # check, then copy files + write manifest.json

The app only accepts content that passes the same kinds of checks, so run this
before pushing. The GitHub Action runs it too and refuses to publish on failure.
"""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

# Bump only when the JSON format changes in a way older app versions can't read.
SCHEMA_VERSION = 1

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"


def check_text(value, where, errors):
    """A bilingual text must have non-empty Spanish and English."""
    if not isinstance(value, dict):
        errors.append(f"{where}: expected {{\"es\": ..., \"en\": ...}}")
        return
    for lang in ("es", "en"):
        if not str(value.get(lang, "")).strip():
            errors.append(f"{where}: missing or empty \"{lang}\"")


def load(path, errors):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        errors.append(f"{path.name}: invalid JSON at line {e.lineno}, column {e.colno}: {e.msg}")
        return None


def validate():
    errors = []
    section_files = sorted(CONTENT.glob("[0-9]*.json"))
    quiz_files = sorted(CONTENT.glob("quiz-*.json"))
    places_file = CONTENT / "places.json"
    other_files = [places_file] if places_file.exists() else []
    if not section_files:
        errors.append("no section files (content/NN-*.json) found")

    # A file that isn't valid JSON makes every other check misleading, so stop there.
    loaded = {path: load(path, errors) for path in section_files + quiz_files + other_files}
    if errors:
        return errors, "", []

    questions = {}  # question id -> section id
    sections = {}  # section id -> file name
    for path in section_files:
        data = loaded[path]
        section = data.get("section", {})
        sid = section.get("id")
        if not sid:
            errors.append(f"{path.name}: section.id is missing")
            continue
        if sid in sections:
            errors.append(f"{path.name}: section id \"{sid}\" is also used in {sections[sid]}")
        sections[sid] = path.name
        check_text(section.get("title"), f"{path.name} section.title", errors)
        if not data.get("questions"):
            errors.append(f"{path.name}: has no questions")
        for q in data.get("questions", []):
            qid = q.get("id")
            where = f"{path.name} Q{qid}"
            if not isinstance(qid, int):
                errors.append(f"{path.name}: a question has a missing or non-number id")
                continue
            if qid in questions:
                errors.append(f"{where}: id is used more than once")
            questions[qid] = sid
            check_text(q.get("question"), f"{where} question", errors)
            check_text(q.get("answer"), f"{where} answer", errors)
            for i, item in enumerate(q.get("items") or [], 1):
                check_text(item, f"{where} items[{i}]", errors)
            if "sourceConflict" in q:
                check_text(q["sourceConflict"], f"{where} sourceConflict", errors)

        # Modules (optional): every question in exactly one, in this section.
        if "modules" in data:
            section_ids = {q.get("id") for q in data.get("questions", [])}
            placed = []
            for i, module in enumerate(data["modules"] or [], 1):
                where = f"{path.name} modules[{i}]"
                check_text(module.get("title"), f"{where} title", errors)
                ids = module.get("questionIds")
                if not ids or not all(isinstance(qid, int) for qid in ids):
                    errors.append(f"{where}: questionIds must be a non-empty list of question ids")
                    continue
                for qid in ids:
                    if qid not in section_ids:
                        errors.append(f"{where}: Q{qid} is not a question in this section")
                placed += ids
            for qid in sorted({qid for qid in placed if placed.count(qid) > 1}):
                errors.append(f"{path.name}: Q{qid} is in more than one module")
            missing = sorted(section_ids - set(placed))
            if missing:
                errors.append(f"{path.name}: questions {missing} aren't in any module")

    if questions:
        expected = set(range(1, max(questions) + 1))
        missing = sorted(expected - set(questions))
        if missing:
            errors.append(f"question numbers are not continuous; missing {missing}")

    quizzed = set()
    quiz_sections = set()
    item_count = 0
    for path in quiz_files:
        data = loaded[path]
        sid = data.get("sectionId")
        if sid not in sections:
            errors.append(f"{path.name}: sectionId \"{sid}\" doesn't match any section")
        quiz_sections.add(sid)
        for n, item in enumerate(data.get("items", []), 1):
            item_count += 1
            qid = item.get("questionId")
            where = f"{path.name} item {n} (Q{qid})"
            if questions.get(qid) != sid:
                errors.append(f"{where}: questionId is not a question in section \"{sid}\"")
            quizzed.add(qid)
            check_text(item.get("prompt"), f"{where} prompt", errors)
            check_text(item.get("correct"), f"{where} correct", errors)
            wrong = item.get("wrong", [])
            if len(wrong) != 3:
                errors.append(f"{where}: needs exactly 3 wrong options, has {len(wrong)}")
            for w in wrong:
                check_text(w, f"{where} wrong option", errors)
            # Optional pools: the app picks one correct answer from correct + moreCorrect
            # and 3 wrong ones from wrong + moreWrong each time the question comes up.
            more_correct = item.get("moreCorrect", [])
            more_wrong = item.get("moreWrong", [])
            for key, pool in (("moreCorrect", more_correct), ("moreWrong", more_wrong)):
                if key in item and (not isinstance(pool, list) or not pool):
                    errors.append(f"{where}: {key}, if present, must be a non-empty list")
                    continue
                for t in pool:
                    check_text(t, f"{where} {key} option", errors)
            # Optional variants: the same question about different things ("where is
            # the X airport?"). The app asks one per round; the other variants' answers
            # are wrong options for it, along with wrong + moreWrong.
            variants = item.get("variants")
            if variants is not None:
                if not isinstance(variants, list) or not variants:
                    errors.append(f"{where}: variants, if present, must be a non-empty list")
                    continue
                if "moreCorrect" in item:
                    errors.append(f"{where}: an item can't have both variants and moreCorrect")
                asked = [{"prompt": item.get("prompt"), "correct": item.get("correct")}] + variants
                for v in variants:
                    check_text(v.get("prompt"), f"{where} variant prompt", errors)
                    check_text(v.get("correct"), f"{where} variant answer", errors)
                prompts = [v.get("prompt", {}).get("es") for v in asked]
                if len(set(prompts)) != len(prompts):
                    errors.append(f"{where}: two variants have the same prompt")
                texts = [v.get("correct") for v in asked] + wrong + more_wrong
                # The same Spanish must always have the same English, and vice versa,
                # or the app could show what looks like the same option twice.
                pairs = {(t.get("es"), t.get("en")) for t in texts if isinstance(t, dict)}
                for lang in (0, 1):
                    keys = [pair[lang] for pair in pairs]
                    if len(set(keys)) != len(keys):
                        errors.append(f"{where}: one text has two different translations")
                for v in asked:
                    answer = v.get("correct")
                    others = {pair for pair in pairs if answer is None or pair != (answer.get("es"), answer.get("en"))}
                    if len(others) < 3:
                        errors.append(f"{where}: variant \"{v.get('prompt', {}).get('es')}\" has fewer than 3 wrong options")
                continue
            for lang in ("es", "en"):
                options = [item.get("correct", {}).get(lang)] + [
                    t.get(lang) for t in wrong + more_correct + more_wrong if isinstance(t, dict)
                ]
                if len(set(options)) != len(options):
                    errors.append(f"{where}: two options are identical in \"{lang}\"")

    for sid in sections:
        if sid not in quiz_sections:
            errors.append(f"section \"{sid}\" has no quiz file")
    unquizzed = sorted(set(questions) - quizzed)
    if unquizzed:
        errors.append(f"questions with no quiz item: {unquizzed}")

    summary = f"{len(sections)} sections, {len(questions)} questions, {item_count} quiz items"
    if other_files:
        summary += ", " + check_places(loaded[places_file], errors)
    return errors, summary, [p.name for p in section_files + quiz_files + other_files]


def check_places(data, errors):
    """places.json: provinces and comarcas > districts > corregimientos > electoral circuits."""
    where = "places.json"
    count = 0
    area_names = set()
    for area in data.get("areas", []):
        name = str(area.get("name", "")).strip()
        if not name or name in area_names:
            errors.append(f"{where}: area name missing or repeated: {name!r}")
        area_names.add(name)
        if area.get("kind") not in ("province", "comarca"):
            errors.append(f"{where}: {name}: kind must be \"province\" or \"comarca\"")
        if "note" in area:
            check_text(area["note"], f"{where}: {name} note", errors)
        districts = area.get("districts", [])
        if not districts:
            errors.append(f"{where}: {name} has no districts")
        unnamed = [d for d in districts if not str(d.get("name", "")).strip()]
        if unnamed and len(districts) > 1:
            errors.append(f"{where}: {name}: only an area with a single district may leave it unnamed")
        district_names = set()
        for district in districts:
            dname = district.get("name") or "-"
            if dname in district_names:
                errors.append(f"{where}: {name}: district {dname} is listed twice")
            district_names.add(dname)
            places = district.get("corregimientos", [])
            if not places:
                errors.append(f"{where}: {name} / {dname} has no corregimientos")
            place_names = set()
            for place in places:
                count += 1
                pname = str(place.get("name", "")).strip()
                label = f"{where}: {name} / {dname} / {pname or '(unnamed)'}"
                if not pname or pname in place_names:
                    errors.append(f"{label}: corregimiento name missing or repeated")
                place_names.add(pname)
                circuits = place.get("circuits", [])
                if not circuits or not all(
                    isinstance(c, str) and re.fullmatch(r"\d+\.\d+", c) for c in circuits
                ):
                    errors.append(f"{label}: circuits must be a non-empty list like [\"8.3\"]")
                if "note" in place:
                    check_text(place["note"], f"{label} note", errors)
    if not area_names:
        errors.append(f"{where}: no areas")
    return f"{count} corregimientos"


def content_version():
    """Time of the latest commit, so every published change gets a higher version."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct"], cwd=ROOT, capture_output=True, text=True, check=True
        )
        return int(out.stdout.strip())
    except (subprocess.CalledProcessError, ValueError, FileNotFoundError):
        return int(time.time())


def build(out_dir, files):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name in files:
        shutil.copyfile(CONTENT / name, out / name)
    manifest = {"schemaVersion": SCHEMA_VERSION, "contentVersion": content_version(), "files": files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--build", metavar="DIR", help="after checking, write publishable files to DIR")
    args = parser.parse_args()

    errors, summary, files = validate()
    if errors:
        print(f"Found {len(errors)} problem(s):")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print(f"OK: {summary}")

    if args.build:
        manifest = build(args.build, files)
        print(f"Built {args.build}/ (contentVersion {manifest['contentVersion']})")


if __name__ == "__main__":
    main()
