"""
Compile the server's Hebrew translations: locale/he/LC_MESSAGES/django.po -> django.mo (the file Django reads).

    python scripts/compile_translations.py           # after editing django.po
    python scripts/compile_translations.py --check   # CI: every text is translated and django.mo is up to date

Django's own `compilemessages` needs GNU gettext (msgfmt), which isn't on Windows or on Render, so this uses
polib (pure Python, in requirements-dev.txt). The compiled .mo is committed, so the server needs nothing extra.

What counts as "every text": each _("…") / ngettext("…", "…") in the app code, and the 23 genre names
(stored in English in the database, translated when shown).
"""

import argparse
import ast
import re
import sys
from pathlib import Path

import polib

BACKEND = Path(__file__).resolve().parent.parent
PO = BACKEND / "locale" / "he" / "LC_MESSAGES" / "django.po"
MO = PO.with_suffix(".mo")
STRING = r'"((?:[^"\\]|\\.)*)"'
SINGLE = re.compile(r"\b_\(\s*" + STRING)
PLURAL = re.compile(r"\bngettext\(\s*" + STRING + r"\s*,\s*" + STRING)
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def texts_in_code() -> set[str]:
    found = set()
    for path in BACKEND.rglob("*.py"):
        parts = set(path.relative_to(BACKEND).parts)
        if parts & {"tests", "migrations", "venv", ".venv", "scripts"}:
            continue
        source = path.read_text(encoding="utf-8")
        found.update(m.group(1) for m in SINGLE.finditer(source))
        for m in PLURAL.finditer(source):
            found.update((m.group(1), m.group(2)))
    return found


def genre_names() -> set[str]:
    source = (BACKEND / "books" / "migrations" / "0002_seed_genres.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "GENRES" for t in node.targets):
            return set(ast.literal_eval(node.value))
    return set()


def problems(po: polib.POFile) -> list[str]:
    translated = {}
    for entry in po:
        translated[entry.msgid] = entry.msgstr or (entry.msgstr_plural.get(1, "") if entry.msgstr_plural else "")
        if entry.msgid_plural:
            translated[entry.msgid_plural] = entry.msgstr_plural.get(1, "")
    issues = []
    for text in sorted(texts_in_code() | genre_names()):
        hebrew = translated.get(text)
        if not hebrew:
            issues.append(f"missing Hebrew: {text!r}")
            continue
        english_ph, hebrew_ph = set(PLACEHOLDER.findall(text)), set(PLACEHOLDER.findall(hebrew))
        if hebrew_ph - english_ph or (english_ph - hebrew_ph) - {"count"}:
            issues.append(f"placeholders differ: {text!r}")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if a text is untranslated or django.mo is stale")
    args = parser.parse_args()

    po = polib.pofile(str(PO))
    issues = problems(po)
    for issue in issues:
        print(issue)

    compiled = BACKEND / "locale" / ".django.mo.tmp"
    po.save_as_mofile(str(compiled))
    fresh = compiled.read_bytes()
    compiled.unlink()
    if args.check:
        if not MO.exists() or MO.read_bytes() != fresh:
            issues.append("django.mo is out of date: run python scripts/compile_translations.py")
            print(issues[-1])
    else:
        MO.write_bytes(fresh)
        print(f"Wrote {MO.relative_to(BACKEND)} ({len(po)} texts).")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
