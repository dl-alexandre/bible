#!/bin/bash
# Exercise the packaging script in isolation, without compiling Rust or reading datasets.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
export OUT_DIR="$work/test output"
export PATH="$work/bin:$PATH"
mkdir -p bin target/release static scripts
# Packaging fixtures have no scripture text. Exercise the validation failure path.
echo 'import os, sys; sys.exit(os.environ["BUILD"] == "invalid")' > scripts/check_datasets.py
cp "$root"/static/* static/
printf '#!/bin/sh\nexit 0\n' > bin/cargo
# Simulate Finder writing a file as the previous output is being removed.
cat > bin/rm <<'REMOVE'
#!/bin/bash
if [[ "${BUILD:-}" == second && "$2" == "$OUT_DIR"/.build.* && ! -e retried ]]; then
    touch retried "$2/previous/.DS_Store"
    exit 1
fi
exec /bin/rm "$@"
REMOVE
chmod +x bin/rm
cat > target/release/bible-static-generator <<'GENERATOR'
#!/bin/bash
set -eu
while [[ "$1" != --out ]]; do shift; done
out=$2
mkdir -p "$out/schema"
touch "$out/schema/chapter.json" "$out"/{books,versions,crossrefs}.json{,.gz}
touch "$out"/{index.html,manifest.json,sitemap.xml,robots.txt,provenance.html}
for version in kjv asv web bsb; do
    mkdir -p "$out/$version/John" "$out/bible/$version/John"
    echo "$BUILD" > "$out/$version/John/3.json"
    echo "$BUILD" > "$out/bible/$version/John/3.html"
    echo "$BUILD" > "$out/search-index-$version.json"
done
if [[ "$BUILD" == broken ]]; then exit 1; fi
GENERATOR
chmod +x bin/cargo target/release/bible-static-generator

site="$OUT_DIR/bible"
for build in first second third; do
    echo "$build" > static/search.js
    BUILD=$build "$root/scripts/build.sh" > /dev/null
    [[ ! -e "$site/static/static" && ! -e "$site/static/stale.js" && ! -e "$site/kjv/John/old.html" ]]
    [[ -f "$site/crossrefs.json" && -f "$site/schema/chapter.json" ]]
    [[ -f "$OUT_DIR/schema/chapter.json" && -f "$OUT_DIR/books.json.gz" ]]
    for file in static/search.js kjv/John/3.html kjv/John/3.json search-index-kjv.json; do
        [[ "$(cat "$site/$file")" == "$build" ]]
    done
    touch "$site/static/stale.js" "$site/kjv/John/old.html"
done
[[ -f retried ]]
if BUILD=invalid "$root/scripts/build.sh" > /dev/null; then exit 1; fi
if BUILD=broken "$root/scripts/build.sh" > /dev/null; then exit 1; fi
[[ "$(cat "$site/kjv/John/3.json")" == third ]]
[[ -z "$(find "$OUT_DIR" -name '.build.*')" ]]
mkdir -p "$work/other/bible"
touch "$work/other/bible/unrelated"
if OUT_DIR="$work/other" BUILD=fourth "$root/scripts/build.sh" > /dev/null 2>&1; then exit 1; fi
[[ -f "$work/other/bible/unrelated" ]]
echo "Repeat build and failure recovery tests passed"
