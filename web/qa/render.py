"""QA helper: lay out the prerendered dashboard with WeasyPrint at a given viewport and save PNGs.

  python qa/render.py prerendered.html out_prefix 1366x768 [--full]

WeasyPrint is a print engine, not a browser: it ignores backdrop-filter, gradient text,
animations and some effects. It is used here because no headless browser can be installed in
this sandbox; it still shows real box layout, wrapping, overflow and what fits in the first screen.
"""
import sys

import fitz  # PyMuPDF
from weasyprint import CSS, HTML

src, prefix, size = sys.argv[1], sys.argv[2], sys.argv[3]
full = "--full" in sys.argv
w, h = (int(x) for x in size.split("x"))
page_h = 9000 if full else h
qa_css = CSS(string=f"""
@page {{ size: {w}px {page_h}px; margin: 0; background: #000; }}
html, body {{ background: #000; }}
h1, .sec-head h2 {{ background: none !important; color: #e6e6e6 !important; -webkit-text-fill-color: initial; }}
.nav {{ position: absolute !important; }}
.beam {{ transform: none !important; opacity: .85 !important; }}
""")
import re


def flatten_media(css: str) -> str:
    """WeasyPrint does not evaluate width/height media queries against the page size,
    so resolve them here for the chosen viewport (reduced motion counts as on)."""
    out, i = [], 0
    for m in re.finditer(r"@media([^{]+)\{", css):
        if m.start() < i:
            continue
        depth, j = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        cond, body = m.group(1), css[m.end():j - 1]
        ok = True
        for kind, val in re.findall(r"\((max-width|min-width|max-height|min-height):\s*(\d+)px\)", cond):
            v = int(val)
            ok &= {"max-width": w <= v, "min-width": w >= v, "max-height": h <= v, "min-height": h >= v}[kind]
        out.append(css[i:m.start()])
        out.append(body if ok else "")
        i = j
    out.append(css[i:])
    return "".join(out)


raw = open(src, encoding="utf8").read()
raw = re.sub(r"<style>(.*?)</style>", lambda m: "<style>" + flatten_media(m.group(1)) + "</style>", raw, flags=re.S)
doc = HTML(string=raw, base_url=".").render(stylesheets=[qa_css])
pdf = doc.write_pdf()
pd = fitz.open(stream=pdf, filetype="pdf")
for i, page in enumerate(pd):
    if i > 0 and not full:
        break
    pix = page.get_pixmap(dpi=96)
    out = f"{prefix}-{w}x{h}{'-full' if full else ''}{'' if i == 0 else '-p' + str(i)}.png"
    pix.save(out)
    print("wrote", out, pix.width, pix.height)
    if full:
        break
