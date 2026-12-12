# Deployment Guide

## Quick Setup

1. **Create GitHub Repository**
   ```bash
   # Create a new repository on GitHub named "Bible"
   # Then connect it:
   git remote add origin https://github.com/dl-alexandre/Bible.git
   git push -u origin master
   ```

2. **Enable GitHub Pages**
   - Go to repository Settings → Pages
   - Source: GitHub Actions
   - The workflow will automatically deploy on push

## Building Locally

### Quick Build
```bash
./scripts/build.sh
```

### Custom Base URL
```bash
BASE_URL="https://your-custom-url.com/bible/" ./scripts/build.sh
```

### Manual Build
```bash
cargo build --release
./target/release/bible-static-generator \
  --datasets datasets/kjv.txt \
  --datasets datasets/asv.txt \
  --datasets datasets/web.txt \
  --out out \
  --base-url "https://dl-alexandre.github.io/bible/" \
  --minify-json \
  --gzip-json \
  --utc-timestamp \
  --threshold-jaccard 0.70 \
  --threshold-lev 0.15
```

## CLI Reference

### Required Options
- `--datasets`: Bible dataset files (specify multiple times)
- `--out`: Output directory

### Recommended Options
- `--base-url`: Your GitHub Pages URL (e.g., `https://dl-alexandre.github.io/bible/`)
- `--minify-json`: Minify JSON output files
- `--gzip-json`: Compress JSON files
- `--utc-timestamp`: Use normalized UTC timestamps

### Advanced Options
- `--threshold-jaccard`: Similarity threshold (default: 0.70)
- `--threshold-lev`: Distance threshold (default: 0.15)
- `--schema-version`: Schema version (default: "1.0")
- `--templates`: Custom template directory
- `--log-dir`: Log directory (default: `logs`)
- `--validate-only`: Validate schemas without generating

## Local deployment

Run `./scripts/deploy-local.sh` from the repository root with Python 3, Cargo and Bash installed. The script builds for `https://dl-alexandre.ddns.net/bible/`, stages and checks the site, then replaces `/Users/developer/Public/bible`. The previous deployment stays in `/Users/developer/Public/.bible.previous`. Run `./scripts/deploy-local.sh --rollback` to swap the two releases without rebuilding.

For a different host, set `BASE_URL` to its full URL ending in `/bible/`. Set `LOCAL_ROOT` to an absolute path outside `OUT_DIR`. Use the same destination for rollback. Existing nonempty destinations must contain a valid Bible site.

## Output and verification

The complete website lives under `out/bible/`, including the homepage, manifest, search indexes, static assets, service worker, chapter HTML and JSON. Each build replaces that generated directory. Keep custom files elsewhere.

```bash
cargo test --locked
node --test tests/*.test.js
./scripts/test-build.sh
python3 scripts/test_deploy_local.py
./scripts/build.sh
python3 scripts/check_output.py out/bible
python3 scripts/check_features.py out/bible
```

## GitHub Pages

Pushes to the default branch trigger GitHub Actions to generate, validate and deploy the Pages site. The local Caddy deployment runs separately.
