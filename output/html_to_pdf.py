"""Render slides_melhorias_v2.html (deck navegavel) para PDF, 1 slide por pagina."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML = Path(__file__).parent / "slides_melhorias_v2.html"
PDF = Path(__file__).parent / "slides_melhorias_v2.pdf"

# CSS print: cada .slide vira pagina cheia (paisagem), fundo escuro preservado,
# desliga o overflow:hidden / position:absolute que esconde os slides.
PRINT_CSS = """
@page { size: 1280px 720px; margin: 0; }
html, body { height: auto !important; overflow: visible !important;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }
#deck { height: auto !important; width: auto !important; }
#bar, footer, .hint { display: none !important; }
.slide { position: relative !important; inset: auto !important;
  display: flex !important; width: 1280px; height: 720px;
  page-break-after: always; break-after: page;
  animation: none !important; }
.slide:last-child { page-break-after: auto; break-after: auto; }
"""

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(HTML.resolve().as_uri(), wait_until="networkidle")
        page.add_style_tag(content=PRINT_CSS)
        page.emulate_media(media="print")
        page.pdf(path=str(PDF), width="1280px", height="720px",
                 print_background=True, prefer_css_page_size=True)
        browser.close()
    print(f"[OK] PDF gerado: {PDF}")

if __name__ == "__main__":
    sys.exit(main())
