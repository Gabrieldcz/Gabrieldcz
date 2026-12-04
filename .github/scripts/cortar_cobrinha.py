"""Corta a faixa acima da grade no SVG do Platane/snk.

A cobrinha usa a linha de cima (fora da grade) como caminho entre um quadrado e outro,
então ela aparecia "flutuando" acima dos quadradinhos. Recortando o viewBox a partir
do topo da grade, essa parte do caminho fica invisível.

Uso: python cortar_cobrinha.py arquivo.svg [arquivo2.svg ...]
"""
import re
import sys

for caminho in sys.argv[1:]:
    with open(caminho, encoding="utf-8") as f:
        svg = f.read()

    m = re.search(r'viewBox="(-?[\d.]+) (-?[\d.]+) ([\d.]+) ([\d.]+)"', svg)
    x, y, w, h = (float(v) for v in m.groups())
    novo_y = 0.0
    novo_h = h - (novo_y - y)
    svg = svg.replace(m.group(0), f'viewBox="{x:g} {novo_y:g} {w:g} {novo_h:g}"', 1)
    svg = re.sub(r'(<svg[^>]*?) height="[\d.]+"', rf'\1 height="{novo_h:g}"', svg, count=1)

    with open(caminho, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{caminho}: viewBox {x:g} {novo_y:g} {w:g} {novo_h:g}")
