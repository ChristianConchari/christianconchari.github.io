"""Draws the SVG figures of the ChileCompra post. Run from the repo root:

    python3 scripts/chilecompra_figures.py

Each figure is 640 units wide (about the width of the post column, so font sizes
render close to 1:1) and paints its own white card, so it reads the same in the
light and dark themes.
"""

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path("src/assets/blog/chilecompra")
W = 640
INK, MUTED, LINE = "#1f2129", "#5b5e6e", "#c9ccd6"
BLUE, BLUE_BG, BLUE_SOFT = "#2a78d6", "#e6f0fc", "#a9c9f0"
RED, RED_BG = "#c22f2f", "#fdecec"
GREEN, GREEN_BG = "#1e7a45", "#e9f5ee"


def text(x, y, s, size=16, fill=INK, anchor="middle", weight=400):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>'
    )


def rect(x, y, w, h, fill="#fff", stroke=LINE, rx=8):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
    )


def box(x, y, w, h, lines, fill="#fff", stroke=LINE):
    """A rounded box with centred lines of (text, size, colour, weight)."""
    total = sum(size * 1.35 for _, size, _, _ in lines)
    cursor = y + (h - total) / 2
    out = [rect(x, y, w, h, fill, stroke)]
    for s, size, colour, weight in lines:
        cursor += size * 1.35
        out.append(text(x + w / 2, cursor - size * 0.35, s, size, colour, weight=weight))
    return "".join(out)


def arrow(d, colour=MUTED, dashed=False):
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    head = {MUTED: "m", RED: "r", GREEN: "g"}[colour]
    return (
        f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="2"{dash} '
        f'marker-end="url(#{head})"/>'
    )


def save(name, height, parts):
    markers = "".join(
        f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" '
        f'markerHeight="9" markerUnits="userSpaceOnUse" orient="auto">'
        f'<path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
        for i, c in (("m", MUTED), ("r", RED), ("g", GREEN))
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" font-family="Inter, system-ui, sans-serif">\n'
        f"<defs>{markers}</defs>\n"
        f'<rect width="{W}" height="{height}" rx="10" fill="#fff"/>\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )
    (OUT / name).write_text(svg)


def architecture():
    def step(x, y, w, title, sub=None, code=False):
        lines = [(title, 16, INK, 600)]
        if sub:
            lines.append((sub, 14, MUTED, 400))
        return box(
            x, y, w, 52, lines,
            BLUE_BG if code else "#fff", BLUE if code else MUTED,
        )

    sql, law, fixed = 12, 242, 470  # column left edges
    csql, claw, cfix = 112, 342, 549
    p = [
        step(232, 14, 176, "Pregunta"),
        arrow("M320 66V88"),
        step(232, 90, 176, "Enrutador", "elige una de 4 rutas"),
        arrow(f"M232 116H{csql}V170"),
        arrow("M320 142V170"),
        arrow(f"M408 116H{cfix}V164"),
        text(csql, 196, "Datos (SQL)", 16, INK, weight=700),
        text(claw, 196, "Ley", 16, INK, weight=700),
        text(cfix, 186, "Fuera de alcance", 15, INK, weight=700),
        text(cfix, 205, "o rechazo", 15, INK, weight=700),
    ]
    routes = [
        # SQL route
        step(sql, 196, 200, "Búsqueda de valores", "nombres exactos", True),
        arrow(f"M{csql} 248V268"),
        step(sql, 270, 200, "Generador SQL", "escribe la consulta"),
        arrow("M52 322V376"),
        arrow("M82 376V324", RED, True),
        text(96, 346, "si objeta,", 14, RED, "start"),
        text(96, 364, "máx. 3 reintentos", 14, RED, "start"),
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
        arrow("M312 376V324", RED, True),
        text(326, 346, "cita inválida,", 14, RED, "start"),
        text(326, 364, "máx. 3 reintentos", 14, RED, "start"),
        step(law, 378, 200, "Verificador de citas", "¿artículo recuperado?", True),
        # fixed answers
        step(fixed, 196, 158, "Mensaje fijo", "no ejecuta nada", True),
    ]
    p += [f'<g transform="translate(0 22)">', *routes, "</g>"]
    p += [
        # legend
        rect(140, 624, 18, 18, BLUE_BG, BLUE, 4),
        text(166, 638, "Código determinista", 14, MUTED, "start"),
        rect(354, 624, 18, 18, "#fff", MUTED, 4),
        text(380, 638, "Modelo o recuperación", 14, MUTED, "start"),
    ]
    save("blog4-fig1-arquitectura.svg", 658, p)


def grain():
    p = [
        text(24, 34, "Una orden con tres líneas (ejemplo ilustrativo)", 16, MUTED, "start"),
        text(80, 68, "Orden", 15, MUTED, weight=600),
        text(220, 68, "Línea", 15, MUTED, weight=600),
        text(470, 68, "Monto total de la orden", 15, MUTED, weight=600),
        f'<path d="M24 80H616" stroke="{LINE}" stroke-width="1.5"/>',
    ]
    for i, y in enumerate((108, 142, 176), start=1):
        p += [text(80, y, "OC-1", 17), text(220, y, str(i), 17),
              text(470, y, "$ 1 000", 17, weight=600)]
    p += [
        box(24, 204, 286, 78, [("Sumar las líneas", 16, INK, 400),
                               ("$ 3 000", 24, RED, 700)], RED_BG, RED),
        box(330, 204, 286, 78, [("Una fila por orden", 16, INK, 400),
                                ("$ 1 000", 24, GREEN, 700)], GREEN_BG, GREEN),
        text(24, 324, "En el archivo real de enero de 2026 (pesos chilenos)", 16, MUTED, "start"),
    ]
    full = 420
    short = round(full * 565_766 / 1_235_000)
    p += [
        text(24, 358, "Sumar las líneas", 15, INK, "start"),
        rect(24, 368, full, 26, RED, RED, 4),
        text(24 + full + 12, 387, "≈ 1,235 billones", 16, INK, "start", 700),
        text(24, 424, "Una fila por orden", 15, INK, "start"),
        rect(24, 434, short, 26, GREEN, GREEN, 4),
        text(24 + short + 12, 453, "≈ 565 766 millones", 16, INK, "start", 700),
        text(24, 496, "Sumar las líneas da 2,2 veces el total real.", 16, INK, "start"),
    ]
    save("blog2-fig1-grano.svg", 516, p)


def verifier():
    def node(y, h, lines, fill="#fff", stroke=MUTED):
        return box(90, y, 460, h, lines, fill, stroke)

    p = [
        node(16, 60, [("Pregunta", 14, MUTED, 400),
                      ("¿Cuál fue el monto total comprado?", 17, INK, 600)]),
        arrow("M320 76V100"),
        node(102, 60, [("Intento 1", 14, MUTED, 400),
                       ("Suma el monto sobre las líneas", 17, INK, 600)]),
        arrow("M320 162V186", RED),
        node(188, 82, [("✕ Rechazado por el verificador", 16, RED, 700),
                       ("Agrega un valor de la orden en cada línea:", 15, INK, 400),
                       ("hay que dejar una fila por orden", 15, INK, 400)], RED_BG, RED),
        arrow("M320 270V294", RED),
        node(296, 60, [("Intento 2", 14, MUTED, 400),
                       ("Deja una fila por orden y luego suma", 17, INK, 600)]),
        arrow("M320 356V380", GREEN),
        node(382, 44, [("✓ Aprobado y ejecutado", 16, GREEN, 700)], GREEN_BG, GREEN),
        arrow("M320 426V450", GREEN),
        node(452, 60, [("Resultado", 14, MUTED, 400),
                       ("≈ 565 766 millones de pesos", 19, INK, 700)]),
    ]
    save("blog4-fig3-verificador.svg", 528, p)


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
            text(left, y + 14, label, 16, INK, "start"),
            rect(left, y + 24, full, 28, "#eef0f4", "none", 4),
            rect(left, y + 24, total * unit, 28, BLUE, "none", 4),
        ]
        if before:
            p.append(rect(left, y + 24, before * unit, 28, BLUE_SOFT, "none", 4))
        gain = f" (+{total - before})" if before else ""
        p.append(text(left + full + 12, y + 44, f"{total}{gain}", 18, INK, "start", 700))
    p += [
        rect(24, 328, 18, 18, BLUE, "none", 4),
        text(50, 342, "Lo que suma cada pieza", 14, MUTED, "start"),
        rect(250, 328, 18, 18, BLUE_SOFT, "none", 4),
        text(276, 342, "Ya estaba", 14, MUTED, "start"),
        text(left + full, 342, "de 40 preguntas", 14, MUTED, "end"),
    ]
    save("blog4-fig4-escalera.svg", 364, p)


architecture()
grain()
verifier()
ladder()
