"""Representação conjunta da secção estrutural e da compatibilidade de deformações.

Este módulo é estritamente gráfico: utiliza os valores já obtidos pelos motores
resistentes, sem criar hipóteses de cedência, equilibrar forças ou alterar áreas.
"""
from html import escape
import math


def _f(valor, n=2):
    numero = float(valor)
    if abs(numero) < 0.5 * 10 ** -n:
        numero = 0.0
    return f"{numero:.{n}f}".replace(".", ",")


def gerar_secao_deformacoes_svg(*, b_cm, h_cm, d_cm, a_cm, X_cm,
                               eps_cu, eps_st, eps_sc=None,
                               area_inferior_cm2=None, area_superior_cm2=None,
                               designacao_inferior="Face oposta",
                               designacao_superior="Face comprimida",
                               legenda="Estado resistente final",
                               estado_inferior="tracao", camadas=None):
    """Desenha em conjunto a secção e o diagrama linear de deformações.

    A origem é a face comprimida superior. A distância superior a′, a altura
    útil d e a profundidade x começam na face superior. A distância inferior
    a = h − d é medida entre a face inferior e a armadura inferior.
    As armaduras são esquemáticas quando não há coordenadas de varões.
    """
    numeros = (b_cm, h_cm, d_cm, X_cm, eps_cu, eps_st)
    mostrar_a = a_cm is not None
    if any(not math.isfinite(float(v)) for v in numeros):
        raise ValueError("Os valores geométricos e as deformações devem ser finitos.")
    b, h, d, x = map(float, (b_cm, h_cm, d_cm, X_cm))
    a = float(a_cm) if mostrar_a else 0.0
    if not (b > 0 and h > 0 and (not mostrar_a or 0 <= a < d) and d < h and x > 0):
        raise ValueError("A geometria deve satisfazer b,h,X > 0 e 0 ≤ a < d < h.")
    if x > h:
        # O eixo neutro exterior é prolongado graficamente na direção da base;
        # o valor numérico mantém-se e não é limitado artificialmente à secção.
        eixo_exterior = True
    else:
        eixo_exterior = False

    W, H = 1210, 650
    top = 108.0
    height = min(360.0, 225.0 * h / b)
    section_x = 275.0
    section_w = height * b / h
    section_y_bottom = top + height
    section_x2 = section_x + section_w
    y = lambda cm: top + height * cm / h
    y_a, y_d, y_x = y(a), y(d), y(x)
    axis_x = 895.0
    eps_top = -abs(float(eps_cu))
    # No diagrama, compressão é negativa e tração positiva; o motor do pilar
    # fornece separadamente o estado da face oposta, que pode ser comprimida.
    eps_lower = float(eps_st)
    eps_upper = None if eps_sc is None else float(eps_sc)
    if eps_upper is not None and not math.isfinite(eps_upper):
        raise ValueError("A deformação da face superior deve ser finita.")
    eps_bottom = eps_top * (1.0 - h / x)
    amplitude = max(abs(eps_top), abs(eps_bottom), abs(eps_lower),
                    abs(eps_upper or 0), 1e-9)
    strain_scale = min(170 / amplitude, 170 / abs(eps_top) if eps_top else 170)
    xp = lambda eps: axis_x + eps * strain_scale

    t = lambda xx, yy, value, size=13, fill="#26394c", anchor="start", weight="400": (
        f'<text x="{xx:.2f}" y="{yy:.2f}" font-family="Arial,sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">'
        f'{escape(str(value))}</text>'
    )
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {W} {H}" '
        'role="img" aria-label="Secção transversal e diagrama de deformações">',
        '<rect width="1210" height="650" fill="#ffffff"/>',
        t(145, 42, "Secção transversal", 20, weight="700"),
        t(820, 42, "Diagrama de deformações", 20, weight="700"),
        t(22, 70, legenda, 13, "#52687c"),
        f'<rect x="{section_x:.2f}" y="{top:.2f}" width="{section_w:.2f}" '
        f'height="{height:.2f}" fill="#f8fafc" stroke="#334155" stroke-width="2"/>',
        '<defs>'
        '<marker id="seta-cota-sd" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto-start-reverse">'
        '<path d="M0,0 L8,4 L0,8 z" fill="none" stroke="#64748b" stroke-width="1.2"/></marker>'
        '</defs>',
    ]

    # A armadura é representada como área concentrada, a menos que existam
    # coordenadas de varões da secção representada.
    def barras(face, yy, cor):
        data = (camadas or {}).get(face)
        pontos = data.get("posicoes") if isinstance(data, dict) else None
        if pontos:
            for barra in pontos:
                cx = section_x + float(barra["x_mm"]) / (b * 10) * section_w
                cy = y(float(barra["y_mm"]) / 10)
                raio = max(4.5, min(11, float(barra["phi_mm"]) * height / (h * 10) / 2))
                out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{raio:.2f}" '
                           f'fill="{cor}" stroke="#334155" stroke-width="1"/>')
        else:
            out.append(f'<line x1="{section_x+18:.2f}" y1="{yy:.2f}" '
                       f'x2="{section_x2-18:.2f}" y2="{yy:.2f}" '
                       f'stroke="{cor}" stroke-width="6" stroke-linecap="round"/>')

    if mostrar_a and area_superior_cm2 is not None and float(area_superior_cm2) > 0:
        barras("superior", y_a, "#d97706")
    barras("inferior", y_d, "#2563eb")
    if not eixo_exterior:
        out.append(f'<line x1="{section_x-12:.2f}" y1="{y_x:.2f}" '
                   f'x2="{section_x2+18:.2f}" y2="{y_x:.2f}" stroke="#dc2626" '
                   'stroke-width="1.8" stroke-dasharray="6 5"/>')
    else:
        out.append(t(section_x + section_w/2, 495, "X exterior à secção", 12,
                     "#b91c1c", "middle"))

    # Cotas dimensionais com extremos independentes: as medidas superiores
    # começam na face comprimida; a distância inferior começa na base.
    def cota_vertical(xx, inicio, fim, simbolo, cor="#64748b", direita=False):
        y1, y2 = sorted((float(inicio), float(fim)))
        y2 = min(y2, section_y_bottom + 92)
        out.append(f'<line x1="{xx:.2f}" y1="{y1:.2f}" x2="{xx:.2f}" y2="{y2:.2f}" '
                   f'stroke="{cor}" stroke-width="1.5" marker-start="url(#seta-cota-sd)" '
                   'marker-end="url(#seta-cota-sd)"/>')
        anchor_x = section_x2 + 5 if direita else section_x - 5
        out.append(f'<line x1="{xx:.2f}" y1="{y1:.2f}" x2="{anchor_x:.2f}" y2="{y1:.2f}" '
                   'stroke="#cbd5e1" stroke-width="1"/>')
        out.append(f'<line x1="{xx:.2f}" y1="{y2:.2f}" x2="{anchor_x:.2f}" y2="{y2:.2f}" '
                   'stroke="#cbd5e1" stroke-width="1"/>')
        if y2-y1 < 55:
            out.append(t(xx+9 if direita else xx-9, y1-12, simbolo, 14, cor,
                         "start" if direita else "end", "700"))
        else:
            out.append(t(xx+9 if direita else xx-9, (y1+y2)/2, simbolo, 14, cor,
                         "start" if direita else "end", "700"))

    cota_vertical(90, top, section_y_bottom, "h")
    cota_vertical(133, top, y_d, "d", "#2563eb")
    cota_vertical(221, top, y_x, "x", "#b91c1c")
    if mostrar_a:
        cota_vertical(177, top, y_a, "a′", "#c2410c")
    cota_vertical(section_x2 + 58, y_d, section_y_bottom, "a", "#2563eb", direita=True)

    # A cota da largura é horizontal e coincide com o contorno real da secção.
    y_b = section_y_bottom + 34
    out.extend([
        f'<line x1="{section_x:.2f}" y1="{y_b:.2f}" x2="{section_x2:.2f}" '
        f'y2="{y_b:.2f}" stroke="#64748b" marker-start="url(#seta-cota-sd)" '
        'marker-end="url(#seta-cota-sd)"/>',
        t((section_x+section_x2)/2, y_b+22, "b", 15, "#334155", "middle", "700"),
    ])

    # Correspondência de cotas entre a secção e o diagrama das deformações.
    out.append(f'<line x1="{axis_x:.2f}" y1="{top-14:.2f}" '
               f'x2="{axis_x:.2f}" y2="{section_y_bottom+15:.2f}" '
               'stroke="#64748b" stroke-width="1.3"/>')
    guias = [(top, "#94a3b8"), (y_d, "#2563eb")]
    if mostrar_a:
        guias.append((y_a, "#d97706"))
    for yy, color in guias:
        out.append(f'<line x1="{section_x2+12:.2f}" y1="{yy:.2f}" '
                   f'x2="{axis_x+205:.2f}" y2="{yy:.2f}" '
                   f'stroke="{color}" stroke-opacity="0.35" stroke-width="1" '
                   'stroke-dasharray="4 5"/>')
    if not eixo_exterior:
        out.append(f'<line x1="{section_x2+12:.2f}" y1="{y_x:.2f}" '
                   f'x2="{axis_x+205:.2f}" y2="{y_x:.2f}" '
                   'stroke="#dc2626" stroke-width="1.2" stroke-dasharray="6 5"/>')
    out.append(f'<line x1="{xp(eps_top):.2f}" y1="{top:.2f}" '
               f'x2="{xp(eps_bottom):.2f}" y2="{section_y_bottom:.2f}" '
               'stroke="#0f172a" stroke-width="3"/>')

    marcadores = [(top, eps_top, "#0f766e"), (y_d, eps_lower, "#2563eb")]
    if eps_upper is not None and mostrar_a:
        marcadores.append((y_a, eps_upper, "#d97706"))
    for yy, eps, cor in marcadores:
        out.append(f'<circle cx="{xp(eps):.2f}" cy="{yy:.2f}" r="5" fill="{cor}"/>')
    if not eixo_exterior:
        out.append(f'<circle cx="{axis_x:.2f}" cy="{y_x:.2f}" r="4" fill="#dc2626"/>')

    out += [
        t(78, 575, f"b = {_f(b)} cm    h = {_f(h)} cm", 14, "#334155"),
        t(78, 602, f"d = {_f(d)} cm    a = {_f(h-d)} cm    a′ = {_f(a)+' cm' if mostrar_a else 'não aplicável'}    x = {_f(x)} cm",
          14, "#334155"),
        t(640, 515, f"εcu3 = {_f(abs(eps_top)*1000,4)} ‰", 14, "#0f766e"),
        t(640, 539, f"εsc = {_f(eps_upper*1000,4)} ‰" if eps_upper is not None
          else "εsc — sem armadura resistente", 14, "#c2410c"),
        t(640, 563, f"εst = {_f(eps_lower*1000,4)} ‰", 14, "#2563eb"),
        t(640, 592, "Compressão ←  ε = 0  → Tração", 13, "#64748b"),
        t(80, 632, f"{designacao_superior}: " +
          (_f(area_superior_cm2)+" cm²" if area_superior_cm2 is not None
           else ("não requerida" if "req" in designacao_superior.lower() else "não fornecida")),
          12, "#d97706"),
        t(430, 632, f"{designacao_inferior}: " +
          (_f(area_inferior_cm2)+" cm²" if area_inferior_cm2 is not None else "não fornecida"),
          12, "#2563eb"),
        '</svg>',
    ]
    return "".join(out)
