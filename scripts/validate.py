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
    authorities_file = CONTENT / "authorities.json"
    other_files = [authorities_file] if authorities_file.exists() else []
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
            for lang in ("es", "en"):
                options = [item.get("correct", {}).get(lang)] + [w.get(lang) for w in wrong if isinstance(w, dict)]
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
        summary += ", " + check_authorities(loaded[authorities_file], errors)
    return errors, summary, [p.name for p in section_files + quiz_files + other_files]


def check_authorities(data, errors):
    """authorities.json: officials for each corregimiento (see build-authorities.py)."""
    where = "authorities.json"
    if not str(data.get("president", {}).get("name", "")).strip():
        errors.append(f"{where}: president name is missing")
    circuits = data.get("circuits", {})
    for circuit, deputies in circuits.items():
        if not deputies or not all(str(d).strip() for d in deputies):
            errors.append(f"{where}: circuit {circuit} has a missing deputy name")
    count = 0
    for area in data.get("areas", []):
        name = area.get("name") or "(unnamed area)"
        if not area.get("districts"):
            errors.append(f"{where}: {name} has no districts")
        for district in area.get("districts", []):
            for place in district.get("corregimientos", []):
                count += 1
                label = f"{where}: {name} / {district.get('name') or '-'} / {place.get('name')}"
                if not str(place.get("name", "")).strip() or not str(place.get("representative", "")).strip():
                    errors.append(f"{label}: missing corregimiento or representative name")
                if not place.get("circuits"):
                    errors.append(f"{label}: no electoral circuit")
                for circuit in place.get("circuits", []):
                    if circuit not in circuits:
                        errors.append(f"{label}: circuit {circuit} has no deputies listed")
    return f"authorities for {count} corregimientos"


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
