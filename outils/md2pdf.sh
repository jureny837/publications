#!/usr/bin/env bash
# Convertit un fichier Markdown en PDF : pandoc (Markdown -> HTML) puis Chrome sans affichage (HTML -> PDF).
# Usage : outils/md2pdf.sh <entree.md> <sortie.pdf>
set -euo pipefail
# Locale UTF-8 obligatoire : sinon pandoc abîme les accents du titre passé en argument.
export LANG=C.UTF-8 LC_ALL=C.UTF-8

if [ "$#" -ne 2 ]; then
  echo "Usage : $0 <entree.md> <sortie.pdf>" >&2
  exit 2
fi

in_md="$(realpath "$1")"
out_pdf="$(realpath -m "$2")"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Titre de la page : premier titre « # » du document.
title="$(grep -m1 '^# ' "$in_md" | sed 's/^# //')"
[ -n "$title" ] || title="$(basename "$in_md" .md)"

chrome="$(command -v google-chrome || command -v chromium || command -v chromium-browser || true)"
if [ -z "$chrome" ]; then
  echo "Chrome ou Chromium introuvable" >&2
  exit 1
fi

# --columns très large : pandoc laisse le navigateur répartir la largeur des colonnes.
pandoc "$in_md" \
  --from markdown+pipe_tables-smart \
  --to html5 \
  --standalone \
  --columns=100000 \
  --metadata pagetitle="$title" \
  --metadata lang=fr-CA \
  --css "$here/style.css" \
  --embed-resources \
  --output "$work/doc.html"

"$chrome" --headless=new --no-sandbox --disable-gpu --no-pdf-header-footer \
  --user-data-dir="$work/profile" \
  --print-to-pdf="$out_pdf" "file://$work/doc.html" >/dev/null 2>&1

[ -s "$out_pdf" ] || { echo "Le PDF n'a pas été produit" >&2; exit 1; }
echo "OK $out_pdf"
