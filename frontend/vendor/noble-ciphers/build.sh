#!/usr/bin/env bash
# Rebuilds noble-gcm.min.js from the versions pinned in package.json.
# Run from this directory with node and npm on PATH; the app has no build
# step, so this is run by hand when an upgrade is wanted, and the result is
# committed. held-files.js loads the file only where the browser gives a page
# no `crypto.subtle` (plain http from another device).
set -euo pipefail
cd "$(dirname "$0")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp package.json entry.js "$work"/
cd "$work"
npm install --no-audit --no-fund --silent
npx esbuild entry.js --bundle --format=iife --minify --target=es2020 --legal-comments=none --outfile=out.js
{
  echo "/*! @noble/ciphers 2.5.0 (Paul Miller), MIT licence, see LICENSE beside this file. Built by build.sh from package.json. */"
  cat out.js
} > "$OLDPWD/noble-gcm.min.js"
echo "wrote $(du -h "$OLDPWD/noble-gcm.min.js" | cut -f1) noble-gcm.min.js"
