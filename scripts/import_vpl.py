"""Rebuild the 66-book datasets from verified eBible.org verse-per-line files."""
from hashlib import sha256
from pathlib import Path
import sys

from convert_usfm_to_kjv_format import book_names

SOURCES = {
    "web": ("eng-web", "05db275e551244872b303d0dc03bb7ff2a8242f6fb3b44b3daf3ad71199bddb2"),
    "asv": ("eng-asv", "8924ef74086d572425b1e335f531c7c529a561969e5c851e456b84c2ce6ad858"),
    "kjv": ("eng-kjv", "75924cc273a68e7c890f819df17a3c2ecf70360da0acbbbb57e30b5724c6309a"),
    "bsb": ("engbsb", "5a7306db92b3152ca3bb8c1fd6d28177172845c08c67db205337ae731aaabaab"),
}
ALIASES = dict(zip("SOL EZE JOE NAH MAR JOH PHI JAM 1JO 2JO 3JO".split(),
                   "SNG EZK JOL NAM MRK JHN PHP JAS 1JN 2JN 3JN".split()))


def convert(data):
    chapters = {}
    for line in data.decode("utf-8-sig").splitlines():
        code, ref, text = line.split(" ", 2)
        book = book_names.get(ALIASES.get(code, code))
        if not book or not text.strip():
            continue
        chapter, verse = map(int, ref.split(":"))
        verses = chapters.setdefault((book, chapter), {})
        if verse in verses:
            raise ValueError(f"Duplicate {book} {ref}")
        verses[verse] = text.strip()
    if len(chapters) != 1189 or len({b for b, _ in chapters}) != 66:
        raise ValueError("Unexpected book or chapter count")
    lines = []
    for (book, chapter), verses in chapters.items():
        if chapter == 1:
            lines.append(book)
        lines.append(f"Chapter {chapter}")
        lines.extend(f"{v} {text}" for v, text in verses.items())
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    for version, (source, digest) in SOURCES.items():
        data = (Path(sys.argv[1]) / f"{source}_vpl.txt").read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Review changed source {source} before importing")
        Path(f"datasets/{version}.txt").write_text(convert(data), encoding="utf-8")
