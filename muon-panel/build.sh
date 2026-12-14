#!/usr/bin/env bash
# Rebuilds everything in this directory from source:
#   diagrams/src/*.py      -> diagrams/*.png, diagrams/*.svg
#   muon-panel-design.md   -> index.html (the page served on GitHub Pages)
#   muon-panel-mini.md     -> the page's last section, "Muon Panel Mini" (mini_section.py)
#   index.html             -> muon_panel_design.pdf; the Mini's section alone -> muon_panel_mini.pdf
# Needs: python3 with matplotlib and schemdraw, the Inter font, pandoc, and
# Google Chrome (or Chromium) for the PDF.
set -euo pipefail
cd "$(dirname "$0")"

if [[ "${1:-}" != "--no-figures" ]]; then
  for f in diagrams/src/d_*.py; do python3 "$f" >/dev/null; done
  rm -rf diagrams/src/__pycache__
fi

head=$(mktemp --suffix=.html)
trap 'rm -f "$head"' EXIT
cat > "$head" <<'EOF'
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
html{-webkit-text-size-adjust:100%}
body{font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif;color:#191919;
  max-width:880px;margin:0 auto;padding:24px 20px 72px;line-height:1.6;font-size:16px}
h1{font-size:30px;line-height:1.2;letter-spacing:-.01em}
h2{margin-top:2.2em;padding-top:.6em;border-top:1px solid #e3e3e3}
h3{margin-top:1.8em}
img{max-width:100%;height:auto;display:block;margin:20px auto 6px}
p.caption>em{display:block;color:#555;font-size:14px;text-align:center;margin-bottom:12px}
table{border-collapse:collapse;display:block;overflow-x:auto;margin:14px 0;font-size:14.5px}
th,td{border:1px solid #ddd;padding:6px 9px;vertical-align:top;text-align:left}
th{background:#f6f6f6}
code{background:#f3f3f3;padding:1px 4px;border-radius:3px;font-size:.92em}
blockquote{border-left:4px solid #f47230;margin:16px 0;padding:6px 14px;background:#fff6ef}
a{color:#1f63b5}
hr{border:0;border-top:1px solid #e3e3e3;margin:28px 0}
@media print{body{max-width:none;padding:0;font-size:11pt}h2,h3{break-after:avoid}
  p:has(>img),p:has(>strong:only-child){break-after:avoid}img,table,tr{break-inside:avoid}a{color:inherit;text-decoration:none}}
</style>
EOF

pandoc muon-panel-design.md -f gfm -t html5 --standalone \
  --metadata pagetitle="Muon Panel: a large-area, kid-assembled cosmic-muon detector" \
  -H "$head" -o index.html
# A paragraph that is one italic span and nothing else is a figure caption.
# (CSS can't tell: em:only-child ignores text, so "the peak *is* the error"
# would match too.)
perl -0pi -e 's{<p><em>((?:(?!</em>).)*)</em></p>}{<p class="caption"><em>$1</em></p>}gs' index.html
# The Muon Panel Mini's document as the page's last section, and as a page of its own for its PDF.
mini=$(mktemp --suffix=.html)
trap 'rm -f "$head" "$mini"' EXIT
python3 mini_section.py index.html --page "$mini"

chrome=$(command -v google-chrome || command -v chromium || command -v chromium-browser)
# In the PDFs, links to files beside the page (pictures, order files, the other page) go to the
# online copy, so they work wherever the PDF is read; printed as they are, they would point into
# this folder.
online=https://drandyhaas.github.io/physics/muon-panel/
for_print() { perl -0pe 's{<a(\s+)href="(?!https?:|#|mailto:)([^"]+)"}{<a$1href="'"$online"'$2"}g' "$1" > "$2"; }
trap 'rm -f "$head" "$mini" print_page.html mini_page.html' EXIT
for_print index.html print_page.html
"$chrome" --headless=new --disable-gpu --no-sandbox --no-pdf-header-footer \
  --virtual-time-budget=10000 \
  --print-to-pdf="$PWD/muon_panel_design.pdf" "file://$PWD/print_page.html" 2>/dev/null
for_print "$mini" mini_page.html
"$chrome" --headless=new --disable-gpu --no-sandbox --no-pdf-header-footer \
  --virtual-time-budget=10000 \
  --print-to-pdf="$PWD/muon_panel_mini.pdf" "file://$PWD/mini_page.html" 2>/dev/null
rm -f print_page.html mini_page.html
echo "built index.html, muon_panel_design.pdf and muon_panel_mini.pdf"
