#!/usr/bin/env bash
# Rebuilds codemirror.min.js from the versions pinned in package.json.
# Run from this directory with node and npm on PATH; the app has no build
# step, so this is run by hand when a CodeMirror upgrade is wanted, and the
# result is committed. Nothing in the app or the tests depends on it.
#
# One patch, and the reason for it. CodeMirror injects its stylesheets through
# style-mod, which uses a constructed stylesheet (`document.adoptedStyleSheets`)
# only for a ShadowRoot and a `<style>` tag for a Document. The app's CSP is
# `style-src 'self'` with no nonce and no 'unsafe-inline', so that tag is
# refused and the editor would render with no styling at all, silently
# (CLAUDE.md, section 6, shape 4). A constructed stylesheet is not subject to
# style-src, and it is exactly how Settings > Appearance applies custom CSS
# (tests/test_security_boundaries.py). The one-line patch below makes
# style-mod take the adopted-sheet branch for a Document too. It fails the
# build if the line it expects has moved, so an upgrade cannot lose it.
set -euo pipefail
cd "$(dirname "$0")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp package.json entry.js entry-vim.js entry-php.js vim-build.mjs "$work"/
cd "$work"
# `--before` pins the unpinned transitive packages (@lezer/common, lr) to the day this bundle was last
# verified byte-identical on a rebuild, so the committed file can be reproduced.
npm install --no-audit --no-fund --silent --before=2026-10-14
src=node_modules/style-mod/src/style-mod.js
grep -q 'if (!root.head && root.adoptedStyleSheets && win.CSSStyleSheet) {' "$src" \
  || { echo "style-mod changed: the adopted-stylesheet patch no longer applies" >&2; exit 1; }
sed -i 's/if (!root.head && root.adoptedStyleSheets && win.CSSStyleSheet) {/if (root.adoptedStyleSheets \&\& win.CSSStyleSheet) {/' "$src"
npx esbuild entry.js --bundle --format=iife --global-name=CM6 --minify \
  --target=es2020 --legal-comments=none --outfile=codemirror.min.js
# The Vim keymap is its own file so the editor bundle does not grow for a
# preference that is off by default (vim-build.mjs maps its @codemirror/*
# imports onto the bundle's CM6 global). PHP is the same: its own file, fetched
# when a .php document first opens, with lang-html mapped onto CM6.html.
node vim-build.mjs
{
  echo "/*! @replit/codemirror-vim 6.4.0, MIT licence, see LICENSE beside this file. Needs codemirror.min.js first. Built by build.sh. */"
  cat vim.min.js
  echo ";Object.assign(window.CM6,{vim:CM6Vim.vim,Vim:CM6Vim.Vim,getCM:CM6Vim.getCM});"
} > "$OLDPWD/vim.min.js"
{
  echo "/*! @codemirror/lang-php 6.0.2 and @lezer/php 1.0.6, MIT licence, see LICENSE beside this file. Needs codemirror.min.js first. Built by build.sh. */"
  cat php.min.js
  echo ";Object.assign(window.CM6,{php:CM6Php});"
} > "$OLDPWD/php.min.js"
# Second patch: the minimap measures a token's font through a hidden line it
# builds with a `style` attribute (setAttribute), which the app's CSP
# (`style-src 'self'`) refuses with a console error per measured class. The
# same hiding through the CSSOM (`el.style.display`) is allowed. Fails the build
# if the expected text has moved (L-documents-154).
grep -q 'style:"display: none"},n);' codemirror.min.js \
  || { echo "minimap changed: the hidden-line CSP patch no longer applies" >&2; exit 1; }
# The minifier's one-letter names move with every entry.js change (r and F became ie and ie), so they are captured, not spelt.
sed -i -E 's/([A-Za-z_$]+)=([A-Za-z_$]+)\("div",\{class:"cm-line",style:"display: none"\},n\);/\1=\2("div",{class:"cm-line"},n);\1.style.display="none";/' codemirror.min.js
{
  echo "/*! CodeMirror 6, MIT licence, see LICENSE beside this file. Built by build.sh from package.json. */"
  cat codemirror.min.js
} > "$OLDPWD/codemirror.min.js"
echo "wrote $(du -h "$OLDPWD/codemirror.min.js" | cut -f1) codemirror.min.js"
