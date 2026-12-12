#!/bin/bash

set -eu

OUT_DIR="${OUT_DIR:-out}"
BASE_URL="${BASE_URL:-https://dl-alexandre.github.io/bible/}"
SITE="$OUT_DIR/bible"

echo "Building Bible Static Site..."
echo "Output directory: $OUT_DIR"
echo "Base URL: $BASE_URL"

# Only replace an existing generated site. OUT_DIR may contain unrelated files.
if [[ -L "$SITE" || ( -e "$SITE" && ! -d "$SITE" ) ]] ||
   { [[ -d "$SITE" ]] && [[ -n "$(ls -A "$SITE")" ]] &&
     [[ ! -f "$SITE/manifest.json" || ! -f "$SITE/index.html" ]]; }; then
    echo "Refusing to replace unrecognized site directory: $SITE" >&2
    exit 1
fi

cargo build --release

# Generate into an empty tree each time so deleted chapters and assets disappear.
mkdir -p "$OUT_DIR"
stage=$(mktemp -d "$OUT_DIR/.build.XXXXXXXX")
cleanup() {
    if [[ -d "$stage/previous" && ! -e "$SITE" ]]; then
        mv "$stage/previous" "$SITE" || return 1
    fi
    # Finder can recreate .DS_Store during a long recursive removal.
    rm -rf "$stage" 2>/dev/null || rm -rf "$stage"
}
trap cleanup EXIT

./target/release/bible-static-generator \
  --datasets datasets/kjv.txt \
  --datasets datasets/asv.txt \
  --datasets datasets/web.txt \
  --datasets datasets/bsb.txt \
  --out "$stage" \
  --base-url "$BASE_URL" \
  --minify-json \
  --gzip-json \
  --utc-timestamp \
  --threshold-jaccard 0.70 \
  --threshold-lev 0.15

echo "Assembling site..."
for version in kjv asv web bsb; do
    cp -R "$stage/$version/." "$stage/bible/$version/"
    mv "$stage/search-index-$version.json" "$stage/bible/"
done
mv "$stage"/{index.html,manifest.json,sitemap.xml,robots.txt,provenance.html} "$stage/bible/"
mkdir -p "$stage/bible/static"
cp static/{og-image.png,favicon.ico,styles.css,app.webmanifest,verses.js,search.js,study.html,study.js,search-worker.js} "$stage/bible/static/"
cp static/sw.js "$stage/bible/"

cp "$stage"/{books,versions,crossrefs}.json* "$stage/bible/"
cp -R "$stage/schema" "$stage/bible/"

python3 scripts/check_datasets.py datasets "$stage/bible"

# Keep the generator's API metadata and schemas available alongside the site.
cp -R "$stage/schema" "$OUT_DIR/"
mv "$stage"/{books,versions,crossrefs}.json* "$OUT_DIR/"

if [[ -d "$SITE" ]]; then
    mv "$SITE" "$stage/previous"
fi
mv "$stage/bible" "$SITE"

echo "Build complete! Site ready in $SITE/"
echo "HTML files: $(find "$SITE" -name '*.html' | wc -l | tr -d ' ')"
