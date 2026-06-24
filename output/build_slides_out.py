"""Prepara slides_melhorias_v2.html para PDF (Chrome headless) e extrai TXT.

Gera:
  - slides_melhorias_v2_print.html  (todos os slides empilhados, 1 por pagina)
  - slides_melhorias_v2.txt         (conteudo textual por slide)
PDF e gerado em seguida pelo Chrome headless (ver comando no shell).
"""
import re
import html
from pathlib import Path

OUT = Path(__file__).parent
SRC = OUT / "slides_melhorias_v2.html"
PRINT_HTML = OUT / "slides_melhorias_v2_print.html"
TXT = OUT / "slides_melhorias_v2.txt"

PRINT_CSS = """
<style id="print-override">
@page { size: 1280px 720px; margin: 0; }
@media print {
  html, body { height: auto !important; overflow: visible !important;
    -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  #deck { height: auto !important; width: auto !important; }
  #bar, footer, .hint { display: none !important; }
  .slide { position: relative !important; inset: auto !important;
    display: flex !important; width: 1280px; height: 720px;
    page-break-after: always; break-after: page; animation: none !important; }
  .slide:last-child { page-break-after: auto; break-after: auto; }
}
</style>
"""

def build_print_html(src_text: str) -> str:
    # injeta antes de </head>; print CSS sobrescreve o layout de tela
    return src_text.replace("</head>", PRINT_CSS + "\n</head>", 1)

def extract_txt(src_text: str) -> str:
    slides = re.findall(r'<section class="slide[^"]*">(.*?)</section>',
                        src_text, re.S)
    out_lines = []
    for n, body in enumerate(slides, 1):
        # quebra de linha em <br>, </tr>, </li>, fim de bloco
        t = re.sub(r'<br\s*/?>', '\n', body)
        t = re.sub(r'</(tr|li|h1|h2|h3|p|div|ul|table)>', '\n', t)
        t = re.sub(r'</?th[^>]*>|</?td[^>]*>', '  ', t)  # celulas separadas por espaco
        t = re.sub(r'<[^>]+>', '', t)                    # remove tags restantes
        t = html.unescape(t)
        # normaliza espacos/linhas
        lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in t.splitlines()]
        lines = [ln for ln in lines if ln]
        out_lines.append(f"=== Slide {n} ===")
        out_lines.extend(lines)
        out_lines.append("")
    return "\n".join(out_lines).strip() + "\n"

def main():
    src = SRC.read_text(encoding="utf-8")
    PRINT_HTML.write_text(build_print_html(src), encoding="utf-8")
    TXT.write_text(extract_txt(src), encoding="utf-8")
    print(f"[OK] print html: {PRINT_HTML}")
    print(f"[OK] txt: {TXT}")

if __name__ == "__main__":
    main()
