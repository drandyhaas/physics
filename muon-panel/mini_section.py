#!/usr/bin/env python3
"""Put the Muon Panel Mini's document (muon-panel-mini.md) into the web page, and make its own page for its PDF.

    python3 mini_section.py index.html               adds (or replaces) the Mini's section at the end of the page
    python3 mini_section.py index.html --page OUT    also writes OUT: the Mini's document alone, with the page's head

build.sh runs it after pandoc has made index.html. The Mini's headings get ids prefixed "mini-", so they can't
clash with the full document's. Its links into muon-panel-design.md become links within the page (or, on its
own page, to index.html), and the full document's links to muon-panel-mini.md lead to the section.
"""
import re
import subprocess
import sys

START, END = '<section id="mini" class="mini">', '</section><!-- mini -->'


def body(prefix_links_to):
    html = subprocess.run(["pandoc", "muon-panel-mini.md", "-f", "gfm", "-t", "html5", "--id-prefix=mini-"],
                          capture_output=True, text=True, check=True).stdout
    html = html.replace("<thead>\n<tr>", '<thead>\n<tr class="header">')

    def rows(m):
        k = [0]

        def tr(_):
            k[0] += 1
            return '<tr class="%s">' % ("odd" if k[0] % 2 else "even")
        return re.sub(r"<tr>", tr, m.group(0))
    html = re.sub(r"<tbody>.*?</tbody>", rows, html, flags=re.S)
    html = re.sub(r"<p><em>((?:(?!</em>).)*)</em></p>", r'<p class="caption"><em>\1</em></p>', html, flags=re.S)
    html = html.replace('href="muon-panel-design.md#', 'href="%s#' % prefix_links_to)
    html = html.replace('href="muon-panel-design.md"', 'href="%s"' % (prefix_links_to or "#"))
    return html


def main(page, own=None):
    s = open(page).read()
    if START in s:
        s = s[:s.index(START)] + s[s.index(END) + len(END) + 1:]
    s = s.replace('href="muon-panel-mini.md"', 'href="#mini"')
    i = s.rindex("</body>")
    # printed, the page is the full design only: the Mini has its own PDF (muon_panel_mini.pdf)
    s = s[:i] + START + "\n<style>@media print{section.mini{display:none}}</style>\n<hr />\n" + body("") + END + "\n" + s[i:]
    open(page, "w").write(s)
    if own:
        head = s[:s.index("<body>\n") + len("<body>\n")]
        head = re.sub(r"<title>.*?</title>", "<title>Muon Panel Mini: the same detector, smaller</title>", head, flags=re.S)
        open(own, "w").write(head + body("index.html") + "</body>\n</html>\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    own = args[args.index("--page") + 1] if "--page" in args else None
    main(args[0], own)
