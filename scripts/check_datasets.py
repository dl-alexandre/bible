#!/usr/bin/env python3
"""Verify the four editions, and optionally every published verse and mapping."""
import json
import sys
from pathlib import Path

from convert_usfm_to_kjv_format import book_names

COMMON = {"Luke.17.36", "Acts.8.37", "Acts.15.34", "Acts.24.7"}
ADDITIONAL = {
    "Matthew.17.21", "Matthew.18.11", "Matthew.23.14", "Mark.7.16", "Mark.9.44",
    "Mark.9.46", "Mark.11.26", "Mark.15.28", "Luke.23.17", "John.5.4",
    "Acts.28.29", "Romans.16.24",
}
OMISSIONS = {"kjv": set(), "web": COMMON, "asv": COMMON | ADDITIONAL, "bsb": COMMON | ADDITIONAL}
ROMANS = {f"Romans.16.{v}": f"Romans.14.{v-1}" for v in range(25, 28)}


def read_edition(path, site, exceptions):
    chapters = {}
    book = chapter = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        if line in book_names.values():
            book, chapter = line, None
        elif line.startswith("Chapter ") and book:
            chapter = int(line.split()[1])
            if (book, chapter) in chapters:
                raise ValueError(f"{path}: repeated chapter {book} {chapter}")
            chapters[book, chapter] = {}
        else:
            number, text = line.split(" ", 1)
            if not chapter or not number.isdigit() or not text.strip() or number in chapters[book, chapter]:
                raise ValueError(f"{path}: invalid or duplicate verse {book} {chapter}:{number}")
            chapters[book, chapter][number] = text
    if len(chapters) != 1189 or len({book for book, _ in chapters}) != 66:
        raise ValueError(f"{path}: expected 66 books and 1189 chapters")
    refs = set()
    for (book, chapter), verses in chapters.items():
        if site:
            output = site / path.stem / book / f"{chapter}.json"
            data = json.loads(output.read_text())
            for number, entry in data["extensions"].get("crossrefs", {}).items():
                exceptions[path.stem, f"{book}.{chapter}.{number}"] = entry
            if data["verses"] != verses:
                raise ValueError(f"Generated text differs from source in {output}")
        refs.update(f"{book}.{chapter}.{v}" for v in verses)
    return refs


def verify(root, site=None):
    exceptions = {}
    editions = {v: read_edition(root / f"{v}.txt", site, exceptions) for v in OMISSIONS}
    canonical = editions["kjv"]
    if len(canonical) != 31102:
        raise ValueError("Expected 31,102 KJV verses")
    for version, refs in editions.items():
        expected = canonical - OMISSIONS[version]
        if version == "web":
            expected = (expected - ROMANS.keys()) | set(ROMANS.values())
        if refs != expected:
            raise ValueError(f"{version}: unexpected verse differences {sorted(refs ^ expected)[:10]}")
    if not site:
        return
    mappings = json.loads((site / "crossrefs.json").read_text())["mappings"]
    if mappings.keys() != canonical | set(ROMANS.values()):
        raise ValueError("Incorrect cross-reference keys")
    reverse = {target: source for source, target in ROMANS.items()}
    for ref, row in mappings.items():
        if row.keys() != editions.keys():
            raise ValueError(f"Incomplete mapping for {ref}")
        for version, entry in row.items():
            expected = (ROMANS if version == "web" else reverse).get(ref, ref)
            if entry["ref"] != ref and exceptions.pop((version, ref), None) != entry:
                raise ValueError(f"Comparison differs from mapping for {version} {ref}")
            if ref in OMISSIONS[version]:
                if entry["ref"] is not None or not entry.get("reason"):
                    raise ValueError(f"Unexplained omission at {version} {ref}")
            elif entry["ref"] != expected or expected not in editions[version]:
                raise ValueError(f"Bad target for {version} {ref}")
    if exceptions:
        raise ValueError(f"Unexpected comparison entries {list(exceptions)[:5]}")


if __name__ == "__main__":
    verify(Path(sys.argv[1] if len(sys.argv) > 1 else "datasets"),
           Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print("Dataset checks passed")
