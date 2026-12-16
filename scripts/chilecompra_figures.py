"""Draws the SVG figures and the cover of the ChileCompra post. Run from the repo root:

    python3 scripts/chilecompra_figures.py

The figures carry no colours or fonts, only classes styled in
src/styles/figures.css; the post inlines them (rehype-inline-figures), so they
follow the site's theme. Each is 640 units wide, about the post column, so font
sizes render close to 1:1.

The cover is a PNG (social previews cannot read the theme), so it carries the
dark theme's colours itself and needs rsvg-convert.
"""

import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path("src/assets/blog/chilecompra")
W = 640


def text(x, y, s, size=14, cls="", anchor="middle", weight=400):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" class="{cls}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>'
    )


def rect(x, y, w, h, cls="box", rx=8):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" class="{cls}"/>'


def box(x, y, w, h, lines, cls="box"):
    """A card with centred lines of (text, size, classes, weight)."""
    total = sum(size * 1.45 for _, size, _, _ in lines)
    cursor = y + (h - total) / 2
    out = [rect(x, y, w, h, cls)]
    for s, size, text_cls, weight in lines:
        cursor += size * 1.45
        out.append(text(x + w / 2, cursor - size * 0.4, s, size, text_cls, weight=weight))
    return "".join(out)


def arrow(d, kind="", dashed=False):
    """kind: '' (neutral), 'accent' or 'bad'."""
    dash = ' stroke-dasharray="5 5"' if dashed else ""
    suffix = f"-{kind}" if kind else ""
    return f'<path d="{d}" class="line{suffix}"{dash} marker-end="url(#FIG-head{suffix})"/>'


def save(name, height, parts):
    markers = "".join(
        f'<marker id="FIG-head{s}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" '
        f'markerHeight="9" markerUnits="userSpaceOnUse" orient="auto">'
        f'<path d="M0 0L10 5L0 10z" class="head{s}"/></marker>'
        for s in ("", "-accent", "-bad")
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="fig" viewBox="0 0 {W} {height}">\n'
        f"<defs>{markers}</defs>\n"
        f'{rect(0.5, 0.5, W - 1, height - 1, "card")}\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )
    # Marker ids must be unique once several figures share one page.
    (OUT / f"{name}.svg").write_text(svg.replace("FIG-", f"{name}-"))


def architecture():
    def step(x, y, w, title, sub=None, code=False):
        lines = [(title, 14, "mono", 600)]
        if sub:
            lines.append((sub, 13, "muted", 400))
        return box(x, y, w, 52, lines, "box-accent" if code else "box")

    sql, law, fixed = 12, 242, 470  # column left edges
    csql, claw, cfix = 112, 342, 549
    p = [
        step(232, 14, 176, "Pregunta"),
        arrow("M320 66V88"),
        step(232, 90, 176, "Enrutador", "elige una de 4 rutas"),
        arrow(f"M232 116H{csql}V170"),
        arrow("M320 142V170"),
        arrow(f"M408 116H{cfix}V164"),
        text(csql, 196, "Datos (SQL)", 15, "mono accent", weight=700),
        text(claw, 196, "Ley", 15, "mono accent", weight=700),
        text(cfix, 186, "Fuera de alcance", 14, "mono accent", weight=700),
        text(cfix, 205, "o rechazo", 14, "mono accent", weight=700),
    ]
    routes = [
        # SQL route
        step(sql, 196, 200, "Búsqueda de valores", "nombres exactos", True),
        arrow(f"M{csql} 248V268"),
        step(sql, 270, 200, "Generador SQL", "escribe la consulta"),
        arrow("M52 322V376"),
        arrow("M82 376V324", "bad", True),
        text(96, 346, "si objeta,", 13, "bad", "start"),
        text(96, 364, "máx. 3 reintentos", 13, "bad", "start"),
        step(sql, 378, 200, "Verificador SQL", "revisa antes de ejecutar", True),
        arrow(f"M{csql} 430V450"),
        step(sql, 452, 200, "DuckDB", "solo lectura", True),
        arrow(f"M{csql} 504V524"),
        step(sql, 526, 200, "Redactor", "responde con las filas"),
        # law route
        step(law, 196, 200, "Recuperador", "artículos relevantes"),
        arrow(f"M{claw} 248V268"),
        step(law, 270, 200, "Redactor", "responde y cita"),
        arrow("M282 322V376"),
        arrow("M312 376V324", "bad", True),
        text(326, 346, "cita inválida,", 13, "bad", "start"),
        text(326, 364, "máx. 3 reintentos", 13, "bad", "start"),
        step(law, 378, 200, "Verificador de citas", "¿artículo recuperado?", True),
        # fixed answers
        step(fixed, 196, 158, "Mensaje fijo", "no ejecuta nada", True),
    ]
    p += [f'<g transform="translate(0 22)">', *routes, "</g>"]
    p += [
        # legend
        rect(140, 624, 18, 18, "box-accent", 4),
        text(166, 638, "Código determinista", 13, "muted", "start"),
        rect(354, 624, 18, 18, "box", 4),
        text(380, 638, "Modelo o recuperación", 13, "muted", "start"),
    ]
    save("blog4-fig1-arquitectura", 658, p)


def grain():
    p = [
        text(24, 34, "Una orden con tres líneas (ejemplo ilustrativo)", 14, "muted", "start"),
        text(80, 68, "Orden", 13, "mono muted", weight=600),
        text(220, 68, "Línea", 13, "mono muted", weight=600),
        text(470, 68, "Monto total de la orden", 13, "mono muted", weight=600),
        '<path d="M24 80H616" class="rule"/>',
    ]
    for i, y in enumerate((108, 142, 176), start=1):
        p += [text(80, y, "OC-1", 15, "mono"), text(220, y, str(i), 15, "mono"),
              text(470, y, "$ 1 000", 15, "mono", weight=600)]
    p += [
        box(24, 204, 286, 78, [("Sumar las líneas", 14, "", 400),
                               ("$ 3 000", 22, "mono bad", 700)], "box-bad"),
        box(330, 204, 286, 78, [("Una fila por orden", 14, "", 400),
                                ("$ 1 000", 22, "mono accent", 700)], "box-accent"),
        text(24, 324, "En el archivo real de enero de 2026 (pesos chilenos)", 14, "muted", "start"),
    ]
    full = 400
    short = round(full * 565_766 / 1_235_000)
    p += [
        text(24, 358, "Sumar las líneas", 13, "", "start"),
        rect(24, 368, full, 24, "bar-bad", 4),
        text(24 + full + 12, 385, "≈ 1,235 billones", 14, "mono", "start", 700),
        text(24, 424, "Total por orden, entre las que informan monto en pesos", 13, "", "start"),
        rect(24, 434, short, 24, "bar", 4),
        text(24 + short + 12, 451, "≈ 565 766 millones", 14, "mono", "start", 700),
        text(24, 492, "Sumar las líneas da 2,2 veces el total por orden,", 14, "", "start"),
        text(24, 514, "entre las que informan monto en pesos.", 14, "", "start"),
    ]
    save("blog2-fig1-grano", 538, p)


def verifier():
    def node(y, h, lines, cls="box"):
        return box(90, y, 460, h, lines, cls)

    p = [
        node(16, 60, [("Pregunta", 12, "mono muted", 400),
                      ("¿Cuál fue el monto total comprado?", 15, "", 600)]),
        arrow("M320 76V100"),
        node(102, 60, [("Intento 1", 12, "mono muted", 400),
                       ("Suma el monto sobre las líneas", 15, "", 600)]),
        arrow("M320 162V186", "bad"),
        node(188, 82, [("✕ Rechazado por el verificador", 14, "mono bad", 700),
                       ("Agrega un valor de la orden en cada línea:", 14, "", 400),
                       ("hay que dejar una fila por orden", 14, "", 400)], "box-bad"),
        arrow("M320 270V294", "bad"),
        node(296, 60, [("Intento 2", 12, "mono muted", 400),
                       ("Deja una fila por orden y luego suma", 15, "", 600)]),
        arrow("M320 356V380", "accent"),
        node(382, 44, [("✓ Aprobado y ejecutado", 14, "mono accent", 700)], "box-accent"),
        arrow("M320 426V450", "accent"),
        node(452, 60, [("Resultado", 12, "mono muted", 400),
                       ("≈ 565 766 millones de pesos", 17, "mono", 700)]),
    ]
    save("blog4-fig3-verificador", 528, p)


def ladder():
    steps = [
        ("Solo el esquema", 2, 0),
        ("+ glosario de columnas", 12, 2),
        ("+ búsqueda de nombres exactos", 15, 12),
        ("+ verificador con reintentos", 21, 15),
    ]
    left, full = 24, 500  # full width = 40 questions
    unit = full / 40
    p = []
    for i, (label, total, before) in enumerate(steps):
        y = 20 + i * 76
        p += [
            text(left, y + 14, label, 14, "", "start"),
            rect(left, y + 24, full, 24, "track", 4),
            rect(left, y + 24, total * unit, 24, "bar", 4),
        ]
        if before:
            p.append(rect(left, y + 24, before * unit, 24, "bar-base", 4))
        gain = f" (+{total - before})" if before else ""
        p.append(text(left + full + 12, y + 42, f"{total}{gain}", 15, "mono", "start", 700))
    p += [
        rect(24, 328, 18, 18, "bar", 4),
        text(50, 342, "Lo que suma cada pieza", 13, "muted", "start"),
        rect(250, 328, 18, 18, "bar-base", 4),
        text(276, 342, "Ya estaba", 13, "muted", "start"),
        text(left + full, 342, "de 40 preguntas", 13, "muted", "end"),
    ]
    save("blog4-fig4-escalera", 364, p)


def cover():
    """1200x630. The post page and the blog cards crop it with object-cover, so
    everything stays inside x 110-1090 and y 165-465."""
    # Dark theme tokens from src/styles/global.css (red is Tailwind's red-500).
    bg, border, ink = "#101116", "#2b2e39", "#f1f2f6"
    muted, bad = "#a8aabc", "#fb2c36"
    sans, mono = "Inter, sans-serif", "'Fira Code', monospace"

    def label(x, y, s, size, fill=ink, family=sans, anchor="start", weight=400):
        return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
                f'font-family="{family}" text-anchor="{anchor}" '
                f'font-weight="{weight}">{escape(s)}</text>')

    p = [f'<rect width="1200" height="630" fill="{bg}"/>',
         label(144, 189, "Una orden de compra", 26, muted)]
    for i, item in enumerate(("Papel", "Tóner", "Guantes", "Sillas")):
        y = 207 + i * 66
        p += [
            f'<rect x="120" y="{y}" width="480" height="56" rx="10" fill="{border}"/>',
            label(144, y + 39, item, 30),
            f'<rect x="382" y="{y + 6}" width="206" height="44" rx="8" fill="{bad}" '
            f'fill-opacity="0.16" stroke="{bad}" stroke-width="2"/>',
            label(485, y + 39, "$ 1 000", 31, family=mono, anchor="middle", weight=600),
        ]
    p += [
        label(870, 326, "2,2×", 190, bad, sans, "middle", 700),
        label(870, 402, "lo que infla una suma", 38, anchor="middle", weight=600),
        label(870, 450, "sin revisar", 38, anchor="middle", weight=600),
    ]
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">'
           + "".join(p) + "</svg>")
    subprocess.run(["rsvg-convert", "-o", str(OUT / "portada.png")],
                   input=svg.encode(), check=True)


architecture()
grain()
verifier()
ladder()
cover()
