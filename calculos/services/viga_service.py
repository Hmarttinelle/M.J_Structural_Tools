# calculos/services/viga_service.py
import math
import re



# ==============================================================================
# UTILITÁRIOS
# ==============================================================================









def _passo(titulo, formula=None, substituicao=None, resultado=None, observacao=None):
    """
    Cria um item compatível com o quadro 'Cálculo Detalhado (Passo a Passo)'.

    A fórmula é mantida no campo próprio. No campo de cálculo são apresentadas
    apenas as linhas numéricas e conclusões, sem os rótulos "Substituição",
    "Resultado" ou "Observação".
    """
    dados = {"titulo": titulo}

    if formula:
        dados["formula"] = formula

    partes = []

    if substituicao:
        partes.append(substituicao)

    if resultado:
        partes.append(resultado)

    if observacao:
        partes.append(observacao)

    if partes:
        dados["calculo"] = "<br>".join(partes)

    return dados


# ==============================================================================
# VERIFICAÇÃO RESISTENTE
# ==============================================================================










def gerar_graficos_materiais_svg(f_ck, f_cd, f_yd, E_s, epsilon_c,
                                 epsilon_st, epsilon_sc=None, *, estado_teorico=False):
    """Estado resistente final, não estado de serviço sob MEd.

    Apresenta a curva bilinear de referência (εc3, εcu3), para fck <= 50 MPa.
    O equilíbrio existente continua a usar o bloco retangular equivalente.
    Não se extrapola esta referência para betões de alta resistência, pois
    o serviço atual mantém epsilon_cu = 3,5 por mil para todas as classes.
    """
    from html import escape

    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="100%" '
           'viewBox="0 0 760 390" role="img" '
           'aria-label="Estado limite resistente: gráficos dos materiais">']

    out.append('<rect width="760" height="390" fill="white"/>')

    def text(x, y, value, size=13, color='#243447'):
        out.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" '
                   f'font-size="{size}" fill="{color}">{escape(value)}</text>')

    def line(x1, y1, x2, y2, color='#64748b', dashed=False):
        dash = ' stroke-dasharray="4 4"' if dashed else ''
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                   f'stroke="{color}"{dash}/>')

    def panel(left, title, xmax, ymax, points, markers, references):
        text(left, 27, title, 16)
        ox, oy, w, ht = left + 42, 235, 265, 157
        def xy(e, s):
            return ox + w * e / xmax, oy - ht * s / ymax
        line(ox, oy, ox + w + 10, oy)
        line(ox, oy, ox, oy - ht - 15)
        text(ox - 34, oy - ht - 22, '|σ| (MPa)', 12)
        text(ox + w - 20, oy + 18, '|ε| (‰)', 12)
        text(ox - 12, oy + 16, '0', 11)
        if points:
            coords = ' '.join(f'{x:.3f},{y:.3f}' for x, y in
                              (xy(e, s) for e, s in points))
            out.append(f'<polyline points="{coords}" fill="none" '
                       'stroke="#334155" stroke-width="2.5"/>')
        for e, subscript, value in references:
            px, _ = xy(e, 0)
            line(px, oy, px, oy - ht, '#94a3b8', True)
            out.append(
                f'<text x="{px}" y="{oy + 16}" text-anchor="middle" '
                'font-family="Arial,sans-serif" font-size="12" fill="#243447">'
                f'ε<tspan baseline-shift="sub" font-size="9">{subscript}</tspan>'
                f'<tspan x="{px}" dy="16">{value} ‰</tspan></text>'
            )
        for i, (e, s, label, color) in enumerate(markers):
            px, py = xy(e, s)
            line(ox, py, px, py, color, True)
            line(px, oy, px, py, color, True)
            # O marcador da armadura comprimida mantém-se distinguível quando os pontos coincidem.
            radius = 7 if i else 4
            fill = 'none' if i else color
            out.append(f'<circle cx="{px}" cy="{py}" r="{radius}" '
                       f'fill="{fill}" stroke="{color}" stroke-width="2"/>')
            text(left, 296 + i * 23,
                 f'{label}: {_formatar_decimal_viga(e * 1000,4)} ‰; {_formatar_decimal_viga(s)} MPa', 12, color)

    if f_ck <= 50:
        eps_c3 = 0.00175
        eps_cu3 = 0.0035
        concrete = [(0.0, 0.0), (eps_c3, f_cd), (eps_cu3, f_cd)]
        sigma_c_ref = f_cd * min(1.0, max(0.0, epsilon_c / eps_c3))
        panel(18, 'Betão — modelo bilinear de referência', 0.0042, f_cd * 1.2,
              concrete, [(epsilon_c, sigma_c_ref, 'Fibra superior', '#0f766e')],
              [(eps_c3, 'c3', '1,75'), (eps_cu3, 'cu3', '3,5')])
    else:
        text(18, 27, 'Betão — referência indisponível', 16)
        text(18, 110, 'fck > 50 MPa: rever os parâmetros do modelo.')
        text(18, 135, 'Não se apresenta uma curva extrapolada.')
        text(18, 296, f'Extensão usada no cálculo: {_formatar_decimal_viga(epsilon_c*1000,4)} ‰', 12)

    eps_yd = f_yd / E_s
    end = 1.2 * max(epsilon_st, epsilon_sc or 0, eps_yd)
    markers = [(epsilon_st, min(E_s * epsilon_st, f_yd),
                'Tração (ponto cheio)', '#2563eb')]
    if epsilon_sc is not None:
        markers.append((epsilon_sc, min(E_s * epsilon_sc, f_yd),
                        'Compressão (círculo)', '#c2410c'))
    panel(398, 'Aço — modelo do cálculo', end, f_yd * 1.2,
          [(0, 0), (eps_yd, f_yd), (end, f_yd)], markers,
          [(eps_yd, 'yd', f'{eps_yd * 1000:.4f}'.replace('.', ','))])
    text(18, 352, ('Dimensionamento — áreas de armadura requeridas.' if estado_teorico else 'Estado resistente em MRd; valores em módulo. Não representa o estado sob MEd.'), 12)
    text(18, 372, 'Betão: modelo bilinear (εc3/εcu3); equilíbrio pelo bloco retangular equivalente. Aço: lei elasto-plástica.', 12)
    out.append('</svg>')
    return ''.join(out)




# ==============================================================================
# REPRESENTAÇÃO SVG
# ==============================================================================



# ==============================================================================
# DIMENSIONAMENTO
# ==============================================================================







# ==============================================================================
# MOTOR TEÓRICO DA VIGA EM FLEXÃO SIMPLES
# ==============================================================================
#
# Este núcleo utiliza centímetros, MPa, kN e kNm. Foi separado do serviço
# histórico para permitir validar primeiro o modelo resistente antes de migrar
# o formulário, a seleção discreta de varões, os gráficos e o relatório.

VIGA_GAMMA_C = 1.50
VIGA_GAMMA_S = 1.15
VIGA_E_S_MPA = 200000.0
VIGA_EPSILON_CU = 3.5e-3
VIGA_LAMBDA_BLOCO = 0.80
VIGA_ETA_BLOCO = 1.00
VIGA_XI_LIM_DIMENSIONAMENTO = 0.45
VIGA_TOL_RAIZ = 1e-10
VIGA_TOL_FORCA_KN = 1e-7
VIGA_TOL_MOMENTO_KNM = 1e-8
VIGA_MAX_ITER = 160


def _validar_materiais_viga_flexao(f_ck_MPa, f_yk_MPa, alpha_cc):
    valores = (f_ck_MPa, f_yk_MPa, alpha_cc)
    if not all(math.isfinite(float(v)) for v in valores):
        raise ValueError("Os parâmetros dos materiais devem ser valores finitos.")
    if not (0 < float(f_ck_MPa) <= 50):
        raise ValueError("O modelo implementado está limitado a classes de betão com fck ≤ 50 MPa.")
    if float(f_yk_MPa) <= 0:
        raise ValueError("A resistência característica do aço deve ser superior a zero.")
    if not (0.80 <= float(alpha_cc) <= 1.00):
        raise ValueError("O coeficiente αcc deve estar compreendido entre 0,80 e 1,00.")


def _materiais_viga_flexao(f_ck_MPa, f_yk_MPa, alpha_cc):
    """Determina as propriedades de cálculo usadas pelo motor da viga."""
    _validar_materiais_viga_flexao(f_ck_MPa, f_yk_MPa, alpha_cc)
    f_ck_MPa = float(f_ck_MPa)
    f_yk_MPa = float(f_yk_MPa)
    alpha_cc = float(alpha_cc)

    # Resistência de cálculo do betão: reduz a resistência característica pelo
    # coeficiente parcial de segurança e pelo coeficiente adotado para o betão.
    f_cd = alpha_cc * f_ck_MPa / VIGA_GAMMA_C

    # Resistência de cálculo do aço: converte a resistência característica na
    # tensão máxima considerada no diagrama elastoplástico idealizado.
    f_yd = f_yk_MPa / VIGA_GAMMA_S

    # Extensão de cedência: define a passagem do ramo elástico para o patamar
    # de tensão constante do aço.
    epsilon_yd = f_yd / VIGA_E_S_MPA

    # A resistência média à tração é obtida da tabela de classes do betão.
    # Este valor é usado na determinação da armadura longitudinal mínima.
    f_ctm_tabelado = {
        20.0: 2.2, 25.0: 2.6, 30.0: 2.9, 35.0: 3.2,
        40.0: 3.5, 45.0: 3.8, 50.0: 4.1,
    }
    f_ctm = f_ctm_tabelado.get(f_ck_MPa)
    if f_ctm is None:
        # Para uma resistência intermédia não tabelada, aplica-se a relação
        # da resistência média à tração no intervalo de classes considerado.
        f_ctm = 0.30 * f_ck_MPa ** (2.0 / 3.0)

    return {
        "f_ck_MPa": f_ck_MPa,
        "f_yk_MPa": f_yk_MPa,
        "alpha_cc": alpha_cc,
        "f_cd_MPa": f_cd,
        "f_yd_MPa": f_yd,
        "epsilon_yd": epsilon_yd,
        "epsilon_cu": VIGA_EPSILON_CU,
        "epsilon_c3": VIGA_EPSILON_CU / 2.0,
        "E_s_MPa": VIGA_E_S_MPA,
        "f_ctm_MPa": f_ctm,
    }


def _validar_geometria_viga_dimensionamento(b_cm, h_cm, d_cm, M_Ed_kNm):
    valores = (b_cm, h_cm, d_cm, M_Ed_kNm)
    if not all(math.isfinite(float(v)) for v in valores):
        raise ValueError("A geometria e o momento de cálculo devem ser valores finitos.")
    if float(b_cm) <= 0 or float(h_cm) <= 0:
        raise ValueError("As dimensões b e h da secção devem ser superiores a zero.")
    if not (0 < float(d_cm) < float(h_cm)):
        raise ValueError("A altura útil deve satisfazer 0 < d < h.")
    if float(M_Ed_kNm) < 0:
        raise ValueError("O momento fletor de cálculo deve ser não negativo.")


def _limites_armadura_viga_cm2(b_cm, h_cm, d_cm, materiais):
    f_ctm = materiais["f_ctm_MPa"]
    f_yk = materiais["f_yk_MPa"] if "f_yk_MPa" in materiais else None
    if f_yk is None:
        raise ValueError("A resistência característica do aço não está disponível para calcular a armadura mínima.")

    # Armadura mínima de tração: impede que a capacidade após fissuração seja
    # inferior à resistência associada ao betão antes da fissuração.
    As_min = 0.26 * b_cm * d_cm * max(f_ctm / f_yk, 1.0 / 200.0)

    # Armadura longitudinal máxima: limita a taxa geométrica total adotada pelo
    # modelo e constitui uma verificação de admissibilidade do dimensionamento.
    As_max = 0.04 * b_cm * h_cm
    return As_min, As_max


def _limites_dimensionamento_viga(b_cm, d_cm, f_cd_MPa):
    # Profundidade limite do eixo neutro: fixa o domínio de ductilidade usado no
    # dimensionamento automático da secção.
    X_lim = VIGA_XI_LIM_DIMENSIONAMENTO * d_cm

    # Braço interno limite: resulta da posição da resultante do bloco retangular
    # equivalente de compressão, situada a 0,4 X da face comprimida.
    z_lim = d_cm - 0.4 * X_lim

    # Momento limite da secção sem armadura resistente de compressão: é obtido
    # pelo momento da resultante do betão relativamente à armadura de tração.
    M_lim = (
        0.001
        * VIGA_ETA_BLOCO
        * VIGA_LAMBDA_BLOCO
        * f_cd_MPa
        * b_cm
        * X_lim
        * z_lim
    )
    return X_lim, z_lim, M_lim


def _avaliar_dominio_teorico_viga(*, b_cm, d_cm, a_cm, M_Ed_kNm, materiais):
    """Reúne os indicadores e as raízes preliminares do dimensionamento.

    As raízes correspondem ao equilíbrio de flexão sob hipótese de cedência.
    A seleção do ramo resistente é feita mais tarde, depois das verificações
    da posição do eixo neutro, da ductilidade e das extensões do aço.
    """
    f_cd = materiais["f_cd_MPa"]
    f_yd = materiais["f_yd_MPa"]
    eps_cu = materiais["epsilon_cu"]
    eps_yd = materiais["epsilon_yd"]
    psi = 0.5  # Coeficiente do bloco retangular equivalente de tensões.
    mu = 1000.0 * M_Ed_kNm / (b_cm * d_cm * d_cm * f_cd)
    xi_ced = eps_cu / (eps_cu + eps_yd)
    xi_duc = VIGA_XI_LIM_DIMENSIONAMENTO
    ad = a_cm / d_cm
    ad_duc = (1.0 - eps_yd / eps_cu) * xi_duc

    # As duas raízes são obtidas da equação de segundo grau do momento fletor;
    # não se força uma raiz real quando o discriminante é negativo.
    qa = psi * f_yd * f_yd / (b_cm * f_cd)
    qb = -f_yd * d_cm
    qc = 1000.0 * M_Ed_kNm
    delta = qb * qb - 4.0 * qa * qc
    raizes = None
    x_hip = None
    xi_hip = None
    eps_st_hip = None
    if delta >= -1e-9:
        raiz_delta = math.sqrt(max(0.0, delta))
        raiz_menos = (-qb - raiz_delta) / (2.0 * qa)
        raiz_mais = (-qb + raiz_delta) / (2.0 * qa)
        raizes = {"menos_cm2": raiz_menos, "mais_cm2": raiz_mais}
        x_hip = raiz_menos * f_yd / (VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * b_cm * f_cd)
        xi_hip = x_hip / d_cm
        eps_st_hip = (eps_cu * (d_cm / x_hip - 1.0)) if x_hip > 0 else None

    return {
        "mu": mu,
        "mu_limite": 0.5,
        "mu_admissivel": mu <= 0.5 + 1e-12,
        "psi": psi,
        "coeficientes_quadratica": {"A": qa, "B": qb, "C": qc, "discriminante": delta},
        "raizes": raizes,
        "X_hip_cm": x_hip,
        "xi_hip": xi_hip,
        "epsilon_st_hip": eps_st_hip,
        "xi_ced": xi_ced,
        "xi_duc": xi_duc,
        "a_sobre_d": ad,
        "a_sobre_d_limite_cedencia_superior": ad_duc,
        "hipotese_tracao_em_cedencia": (
            eps_st_hip is not None and eps_st_hip + 1e-12 >= eps_yd
        ),
        "hipotese_ductilidade_satisfeita": (
            xi_hip is not None and xi_hip <= xi_duc + 1e-10
        ),
    }


def dimensionar_viga_flexao_simples(
    *,
    b_cm,
    h_cm,
    d_cm,
    M_Ed_kNm,
    f_ck_MPa,
    f_yk_MPa,
    alpha_cc=1.0,
    a_superior_cm=None,
):
    """Determina as áreas teóricas de armadura de uma viga retangular.

    O cálculo separa automaticamente o ramo simplesmente armado do ramo com
    armadura resistente de compressão. A seleção discreta de varões é uma
    etapa posterior e não participa neste motor teórico.
    """
    b_cm = float(b_cm)
    h_cm = float(h_cm)
    d_cm = float(d_cm)
    M_Ed_kNm = float(M_Ed_kNm)
    f_ck_MPa = float(f_ck_MPa)
    f_yk_MPa = float(f_yk_MPa)
    alpha_cc = float(alpha_cc)

    _validar_geometria_viga_dimensionamento(b_cm, h_cm, d_cm, M_Ed_kNm)
    materiais = _materiais_viga_flexao(f_ck_MPa, f_yk_MPa, alpha_cc)

    f_cd = materiais["f_cd_MPa"]
    f_yd = materiais["f_yd_MPa"]
    epsilon_yd = materiais["epsilon_yd"]

    # A distância inferior resulta exclusivamente da altura útil. A posição
    # superior é independente, podendo o utilizador adotar a mesma distância
    # no caso de exercícios com armaduras simétricas.
    a_inferior_cm = h_cm - d_cm
    a_cm = a_inferior_cm if a_superior_cm in (None, "") else float(a_superior_cm)
    if not math.isfinite(a_cm) or not (0 < a_cm < d_cm):
        raise ValueError("A posição superior deve satisfazer 0 < a′ < d.")

    As_min_cm2, As_max_cm2 = _limites_armadura_viga_cm2(
        b_cm, h_cm, d_cm, materiais
    )
    X_lim_cm, z_lim_cm, M_lim_kNm = _limites_dimensionamento_viga(
        b_cm, d_cm, f_cd
    )
    procedimento = _avaliar_dominio_teorico_viga(
        b_cm=b_cm, d_cm=d_cm, a_cm=a_cm, M_Ed_kNm=M_Ed_kNm,
        materiais=materiais,
    )
    procedimento["momento_limite_kNm"] = M_lim_kNm
    procedimento["momento_superior_ao_limite"] = (
        M_Ed_kNm > M_lim_kNm + VIGA_TOL_MOMENTO_KNM
    )

    if M_Ed_kNm <= M_lim_kNm + VIGA_TOL_MOMENTO_KNM:
        # A menor raiz real corresponde à solução preliminar de tração;
        # a segunda raiz permanece disponível para rastreabilidade do cálculo.
        if procedimento["raizes"] is None:
            raise ValueError("Não existem raízes reais no ramo simplesmente armado.")
        Ast_calc_cm2 = max(0.0, procedimento["raizes"]["menos_cm2"])

        # Armadura requerida: a área final teórica nunca pode ser inferior à
        # armadura mínima estabelecida para a secção.
        Ast_req_cm2 = max(Ast_calc_cm2, As_min_cm2)

        # Profundidade do eixo neutro: resulta do equilíbrio entre a tração no
        # aço e a resultante do bloco comprimido de betão.
        X_calc_cm = (
            Ast_calc_cm2 * f_yd
            / (VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * b_cm * f_cd)
            if Ast_calc_cm2 > 0.0
            else 0.0
        )
        X_req_cm = (
            Ast_req_cm2 * f_yd
            / (VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * b_cm * f_cd)
        )
        xi_req = X_req_cm / d_cm

        # Compatibilidade de deformações na armadura tracionada: confirma que
        # a tensão de cálculo do aço é compatível com o estado resistente usado.
        epsilon_st = (
            VIGA_EPSILON_CU * (d_cm / X_req_cm - 1.0)
            if X_req_cm > 0.0
            else float("inf")
        )
        tracao_em_cedencia = epsilon_st + 1e-12 >= epsilon_yd
        if xi_req > VIGA_XI_LIM_DIMENSIONAMENTO + 1e-10:
            raise ValueError("A solução simplesmente armada ultrapassa o limite de ductilidade adotado no dimensionamento.")
        if not tracao_em_cedencia:
            raise ValueError("A hipótese de cedência da armadura tracionada não é compatível com a solução de dimensionamento.")
        # O limite construtivo não apaga o dimensionamento teórico já obtido.
        # A admissibilidade da área é verificada no dimensionamento.
        area_maxima_satisfeita = Ast_req_cm2 <= As_max_cm2 + 1e-9

        procedimento["ramo"] = "simplesmente_armada"
        procedimento["X_final_teorico_cm"] = X_req_cm
        procedimento["epsilon_st_final"] = epsilon_st
        return {
            "status": "Sucesso",
            "tipo_calculo": "dimensionamento_viga_flexao_simples",
            "tipo_secao": "simplesmente_armada",
            "area_maxima_satisfeita": area_maxima_satisfeita,
            "entrada": {
                "b_cm": b_cm,
                "h_cm": h_cm,
                "d_cm": d_cm,
                "a_cm": a_cm,  # Chave de compatibilidade: posição superior a′.
                "a_superior_cm": a_cm,
                "a_inferior_cm": a_inferior_cm,
                "M_Ed_kNm": M_Ed_kNm,
                "f_ck_MPa": f_ck_MPa,
                "f_yk_MPa": f_yk_MPa,
                "alpha_cc": alpha_cc,
            },
            "materiais": materiais,
            "procedimento_teorico": procedimento,
            "limites": {
                "As_min_cm2": As_min_cm2,
                "As_max_cm2": As_max_cm2,
                "X_lim_cm": X_lim_cm,
                "z_lim_cm": z_lim_cm,
                "M_lim_kNm": M_lim_kNm,
                "xi_ced": procedimento["xi_ced"],
                "xi_duc": procedimento["xi_duc"],
                "a_sobre_d_limite": procedimento["a_sobre_d_limite_cedencia_superior"],
            },
            "solucao_teorica": {
                "Ast_calc_cm2": Ast_calc_cm2,
                "raizes_Ast_cm2": procedimento["raizes"],
                "Ast_req_cm2": Ast_req_cm2,
                "Asc_req_cm2": 0.0,
                "As_total_req_cm2": Ast_req_cm2,
                "X_calc_cm": X_calc_cm,
                "X_cm": X_req_cm,
                "xi": xi_req,
                "epsilon_st": epsilon_st,
                "tracao_em_cedencia": tracao_em_cedencia,
                "compressao_em_cedencia": None,
            },
        }

    if a_cm >= X_lim_cm - 1e-12:
        raise ValueError(
            "A posição da armadura comprimida não é compatível com o domínio adotado para a secção duplamente armada."
        )

    # Compatibilidade de deformações da armadura comprimida: determina se essa
    # armadura atinge o patamar de cedência quando o eixo neutro está no limite
    # de ductilidade usado para o dimensionamento.
    epsilon_sc = VIGA_EPSILON_CU * (X_lim_cm - a_cm) / X_lim_cm
    sigma_sc = min(VIGA_E_S_MPA * epsilon_sc, f_yd)
    compressao_em_cedencia = epsilon_sc + 1e-12 >= epsilon_yd

    # Área de compressão: equilibra a parcela do momento atuante que excede a
    # capacidade do bloco comprimido correspondente ao eixo neutro limite.
    Asc_req_cm2 = (
        1000.0 * (M_Ed_kNm - M_lim_kNm)
        / ((d_cm - a_cm) * sigma_sc)
    )

    # Área de tração: soma a parcela equilibrada pelo bloco de betão à força de
    # tração necessária para equilibrar a armadura resistente de compressão.
    Ast_req_cm2 = (
        1000.0 * M_lim_kNm / (z_lim_cm * f_yd)
        + Asc_req_cm2 * sigma_sc / f_yd
    )
    Ast_req_cm2 = max(Ast_req_cm2, As_min_cm2)
    As_total_req_cm2 = Ast_req_cm2 + Asc_req_cm2

    if Asc_req_cm2 < -1e-9 or Ast_req_cm2 < -1e-9:
        raise ValueError("O dimensionamento produziu uma área longitudinal negativa.")
    # Conserva-se a solução teórica para documentar a insuficiência da secção.
    # A área calculada é confrontada com o limite máximo de armadura.
    area_maxima_satisfeita = As_total_req_cm2 <= As_max_cm2 + 1e-9

    # Deformação da armadura tracionada no eixo neutro limite: confirma que o
    # aço inferior se encontra no patamar de cedência usado no dimensionamento.
    epsilon_st = VIGA_EPSILON_CU * (d_cm / X_lim_cm - 1.0)
    tracao_em_cedencia = epsilon_st + 1e-12 >= epsilon_yd

    procedimento["ramo"] = "duplamente_armada"
    procedimento["X_final_teorico_cm"] = X_lim_cm
    procedimento["epsilon_st_final"] = epsilon_st
    procedimento["epsilon_sc_final"] = epsilon_sc
    procedimento["sigma_sc_final_MPa"] = sigma_sc
    procedimento["a_sobre_d_admissivel_para_cedencia"] = (
        procedimento["a_sobre_d"] <= procedimento["a_sobre_d_limite_cedencia_superior"] + 1e-12
    )
    return {
        "status": "Sucesso",
        "tipo_calculo": "dimensionamento_viga_flexao_simples",
        "tipo_secao": "duplamente_armada",
        "area_maxima_satisfeita": area_maxima_satisfeita,
        "entrada": {
            "b_cm": b_cm,
            "h_cm": h_cm,
            "d_cm": d_cm,
            "a_cm": a_cm,  # Chave de compatibilidade: posição superior a′.
            "a_superior_cm": a_cm,
            "a_inferior_cm": a_inferior_cm,
            "M_Ed_kNm": M_Ed_kNm,
            "f_ck_MPa": f_ck_MPa,
            "f_yk_MPa": f_yk_MPa,
            "alpha_cc": alpha_cc,
        },
        "materiais": materiais,
            "procedimento_teorico": procedimento,
        "limites": {
            "As_min_cm2": As_min_cm2,
            "As_max_cm2": As_max_cm2,
            "X_lim_cm": X_lim_cm,
            "z_lim_cm": z_lim_cm,
            "M_lim_kNm": M_lim_kNm,
            "xi_ced": procedimento["xi_ced"],
            "xi_duc": procedimento["xi_duc"],
            "a_sobre_d_limite": procedimento["a_sobre_d_limite_cedencia_superior"],
        },
        "solucao_teorica": {
            "Ast_calc_cm2": Ast_req_cm2,
            "raizes_Ast_cm2": procedimento["raizes"],
            "Ast_req_cm2": Ast_req_cm2,
            "Asc_req_cm2": Asc_req_cm2,
            "As_total_req_cm2": As_total_req_cm2,
            "X_calc_cm": X_lim_cm,
            "X_cm": X_lim_cm,
            "xi": VIGA_XI_LIM_DIMENSIONAMENTO,
            "epsilon_st": epsilon_st,
            "epsilon_sc": epsilon_sc,
            "sigma_sc_MPa": sigma_sc,
            "tracao_em_cedencia": tracao_em_cedencia,
            "compressao_em_cedencia": compressao_em_cedencia,
        },
    }


def _estado_resistente_viga_dupla(
    X_cm,
    *,
    b_cm,
    d_cm,
    a_cm,
    f_cd_MPa,
    f_yd_MPa,
    Ast_cm2,
    Asc_cm2,
):
    """Avalia equilíbrio e momento resistente para uma posição prescrita de X."""
    if not (a_cm < X_cm < d_cm):
        return {"valido": False, "X_cm": X_cm}

    # Compatibilidade de deformações: determina as extensões das armaduras a
    # partir da distribuição linear entre a face comprimida e o eixo neutro.
    epsilon_st = VIGA_EPSILON_CU * (d_cm / X_cm - 1.0)
    epsilon_sc = VIGA_EPSILON_CU * (1.0 - a_cm / X_cm)

    # Lei elastoplástica do aço: limita as tensões ao respetivo valor de cálculo.
    sigma_st = min(VIGA_E_S_MPA * epsilon_st, f_yd_MPa)
    sigma_sc = min(VIGA_E_S_MPA * epsilon_sc, f_yd_MPa)

    # Resultantes internas: convertem tensões e áreas nas forças de tração,
    # compressão no aço e compressão no bloco equivalente de betão.
    F_st_kN = 0.1 * sigma_st * Ast_cm2
    F_sc_kN = 0.1 * sigma_sc * Asc_cm2
    F_c_kN = (
        0.1 * VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO
        * f_cd_MPa * b_cm * X_cm
    )

    # Equilíbrio axial da viga sem esforço normal: a tração deve equilibrar as
    # duas resultantes de compressão da secção.
    residual_N_kN = F_st_kN - F_sc_kN - F_c_kN

    # Momento resistente: soma os momentos das resultantes de compressão em
    # relação à linha de ação da armadura tracionada.
    M_Rd_kNm = (
        F_c_kN * (d_cm - 0.4 * X_cm)
        + F_sc_kN * (d_cm - a_cm)
    ) / 100.0

    return {
        "valido": True,
        "X_cm": X_cm,
        "epsilon_st": epsilon_st,
        "epsilon_sc": epsilon_sc,
        "sigma_st_MPa": sigma_st,
        "sigma_sc_MPa": sigma_sc,
        "F_st_kN": F_st_kN,
        "F_sc_kN": F_sc_kN,
        "F_c_kN": F_c_kN,
        "residual_N_kN": residual_N_kN,
        "M_Rd_kNm": M_Rd_kNm,
    }


def _resolver_equilibrio_viga_dupla_cm(
    *,
    b_cm,
    d_cm,
    a_cm,
    f_cd_MPa,
    f_yd_MPa,
    Ast_cm2,
    Asc_cm2,
):
    """Resolve o equilíbrio axial no intervalo em que a face superior comprime."""
    margem = max(1e-8, 1e-9 * (d_cm - a_cm))
    lo = a_cm + margem
    hi = d_cm - margem
    n = 500
    xs = [lo + (hi - lo) * i / n for i in range(n + 1)]
    estados = [
        _estado_resistente_viga_dupla(
            x,
            b_cm=b_cm,
            d_cm=d_cm,
            a_cm=a_cm,
            f_cd_MPa=f_cd_MPa,
            f_yd_MPa=f_yd_MPa,
            Ast_cm2=Ast_cm2,
            Asc_cm2=Asc_cm2,
        )
        for x in xs
    ]

    candidatos = []
    for x, estado in zip(xs, estados):
        if estado["valido"] and abs(estado["residual_N_kN"]) <= VIGA_TOL_FORCA_KN:
            candidatos.append(estado)

    for i in range(len(xs) - 1):
        e1, e2 = estados[i], estados[i + 1]
        if not (e1["valido"] and e2["valido"]):
            continue
        r1 = e1["residual_N_kN"]
        r2 = e2["residual_N_kN"]
        if r1 * r2 >= 0.0:
            continue
        x1, x2 = xs[i], xs[i + 1]
        for _ in range(VIGA_MAX_ITER):
            xm = 0.5 * (x1 + x2)
            em = _estado_resistente_viga_dupla(
                xm,
                b_cm=b_cm,
                d_cm=d_cm,
                a_cm=a_cm,
                f_cd_MPa=f_cd_MPa,
                f_yd_MPa=f_yd_MPa,
                Ast_cm2=Ast_cm2,
                Asc_cm2=Asc_cm2,
            )
            rm = em["residual_N_kN"]
            if abs(rm) <= VIGA_TOL_FORCA_KN or abs(x2 - x1) <= VIGA_TOL_RAIZ:
                candidatos.append(em)
                break
            if r1 * rm <= 0.0:
                x2 = xm
                r2 = rm
            else:
                x1 = xm
                r1 = rm
        else:
            candidatos.append(em)

    if not candidatos:
        raise ValueError("Não foi possível estabelecer o equilíbrio interno da secção duplamente armada.")

    candidatos.sort(key=lambda e: (abs(e["residual_N_kN"]), -e["M_Rd_kNm"], e["X_cm"]))
    return candidatos[0]


def calcular_momento_resistente_viga_flexao_simples(
    *,
    b_cm,
    h_cm,
    d_cm,
    f_ck_MPa,
    f_yk_MPa,
    alpha_cc,
    Ast_cm2,
    Asc_cm2=0.0,
    a_cm=None,
    M_Ed_kNm=None,
):
    """Determina o momento resistente de uma secção retangular já armada.

    O limite de ductilidade é devolvido como informação. Não bloqueia o cálculo
    da resistência de uma secção existente.
    """
    b_cm = float(b_cm)
    h_cm = float(h_cm)
    d_cm = float(d_cm)
    f_ck_MPa = float(f_ck_MPa)
    f_yk_MPa = float(f_yk_MPa)
    alpha_cc = float(alpha_cc)
    Ast_cm2 = float(Ast_cm2)
    Asc_cm2 = float(Asc_cm2)
    M_Ed_kNm = None if M_Ed_kNm in (None, "") else float(M_Ed_kNm)

    if not all(math.isfinite(v) for v in (b_cm, h_cm, d_cm, Ast_cm2, Asc_cm2)):
        raise ValueError("A geometria e as áreas de armadura devem ser valores finitos.")
    if b_cm <= 0 or h_cm <= 0 or not (0 < d_cm < h_cm):
        raise ValueError("A geometria deve satisfazer b > 0 e 0 < d < h.")
    if Ast_cm2 <= 0 or Asc_cm2 < 0:
        raise ValueError("A área de tração deve ser positiva e a área de compressão não pode ser negativa.")
    if M_Ed_kNm is not None and (not math.isfinite(M_Ed_kNm) or M_Ed_kNm < 0):
        raise ValueError("O momento atuante opcional deve ser finito e não negativo.")

    materiais = _materiais_viga_flexao(f_ck_MPa, f_yk_MPa, alpha_cc)
    f_cd = materiais["f_cd_MPa"]
    f_yd = materiais["f_yd_MPa"]
    epsilon_yd = materiais["epsilon_yd"]

    # Limite de cedência em termos da posição relativa do eixo neutro: resulta
    # diretamente da compatibilidade entre a extensão última do betão e a
    # extensão de início de cedência da armadura tracionada.
    xi_yd = VIGA_EPSILON_CU / (VIGA_EPSILON_CU + epsilon_yd)

    As_min_cm2, As_max_cm2 = _limites_armadura_viga_cm2(
        b_cm, h_cm, d_cm, materiais
    )

    if Asc_cm2 <= 1e-12:
        # Primeira hipótese resistente: considera a armadura tracionada no
        # patamar de cedência e obtém X pelo equilíbrio das forças internas.
        X_hip_cm = (
            Ast_cm2 * f_yd
            / (VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * b_cm * f_cd)
        )
        if X_hip_cm <= 0.0:
            raise ValueError("A profundidade do eixo neutro calculada não é positiva.")
        epsilon_hip = VIGA_EPSILON_CU * (d_cm / X_hip_cm - 1.0)
        tracao_em_cedencia = epsilon_hip + 1e-12 >= epsilon_yd

        if tracao_em_cedencia:
            X_cm = X_hip_cm
            epsilon_st = epsilon_hip
            sigma_st = f_yd
            ramo = "aco_tracionado_em_cedencia"
        else:
            # Equilíbrio com aço elástico: a compatibilidade e a lei de Hooke
            # conduzem a uma equação quadrática na profundidade do eixo neutro.
            zeta = VIGA_E_S_MPA * Ast_cm2 * VIGA_EPSILON_CU
            discriminante = zeta * zeta + 3.2 * b_cm * f_cd * zeta * d_cm
            X_cm = (
                -zeta + math.sqrt(discriminante)
            ) / (1.6 * b_cm * f_cd)
            if not (0 < X_cm < d_cm):
                raise ValueError("A solução com aço elástico ficou fora do domínio físico da secção.")
            epsilon_st = VIGA_EPSILON_CU * (d_cm / X_cm - 1.0)
            sigma_st = VIGA_E_S_MPA * epsilon_st
            tracao_em_cedencia = False
            ramo = "aco_tracionado_elastico"

        # Resultantes internas: verificam o equilíbrio entre o aço de tração e
        # o bloco retangular equivalente de compressão do betão.
        F_st_kN = 0.1 * sigma_st * Ast_cm2
        F_c_kN = (
            0.1 * VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO
            * f_cd * b_cm * X_cm
        )
        residual_N_kN = F_st_kN - F_c_kN

        # Momento resistente: produto da resultante de compressão pelo braço
        # interno entre o betão comprimido e a armadura tracionada.
        z_cm = d_cm - 0.4 * X_cm
        M_Rd_kNm = F_c_kN * z_cm / 100.0
        epsilon_sc = None
        sigma_sc = 0.0
        F_sc_kN = 0.0
        compressao_em_cedencia = None
        tipo_secao = "simplesmente_armada"
    else:
        if a_cm is None:
            raise ValueError("Indique a posição a′ da armadura superior quando Asc é superior a zero.")
        a_cm = float(a_cm)
        if not math.isfinite(a_cm) or not (0 < a_cm < d_cm):
            raise ValueError("A posição da armadura comprimida deve satisfazer 0 < a′ < d.")

        # Hipótese inicial de dupla cedência: fornece X diretamente a partir do
        # equilíbrio quando as duas armaduras atingem a tensão de cálculo.
        X_hip_cm = (
            (Ast_cm2 - Asc_cm2) * f_yd
            / (VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * b_cm * f_cd)
        )
        usar_hipotese = a_cm < X_hip_cm < d_cm
        estado_hip = None
        if usar_hipotese:
            estado_hip = _estado_resistente_viga_dupla(
                X_hip_cm,
                b_cm=b_cm,
                d_cm=d_cm,
                a_cm=a_cm,
                f_cd_MPa=f_cd,
                f_yd_MPa=f_yd,
                Ast_cm2=Ast_cm2,
                Asc_cm2=Asc_cm2,
            )
            usar_hipotese = (
                estado_hip["epsilon_st"] + 1e-12 >= epsilon_yd
                and estado_hip["epsilon_sc"] + 1e-12 >= epsilon_yd
            )

        if usar_hipotese:
            estado = estado_hip
            ramo = "ambas_armaduras_em_cedencia"
        else:
            # Equilíbrio geral: resolve numericamente a posição do eixo neutro
            # usando as tensões efetivas de cada armadura em cada iteração.
            estado = _resolver_equilibrio_viga_dupla_cm(
                b_cm=b_cm,
                d_cm=d_cm,
                a_cm=a_cm,
                f_cd_MPa=f_cd,
                f_yd_MPa=f_yd,
                Ast_cm2=Ast_cm2,
                Asc_cm2=Asc_cm2,
            )
            ramo = "equilibrio_geral"

        X_cm = estado["X_cm"]
        epsilon_st = estado["epsilon_st"]
        epsilon_sc = estado["epsilon_sc"]
        sigma_st = estado["sigma_st_MPa"]
        sigma_sc = estado["sigma_sc_MPa"]
        F_st_kN = estado["F_st_kN"]
        F_sc_kN = estado["F_sc_kN"]
        F_c_kN = estado["F_c_kN"]
        residual_N_kN = estado["residual_N_kN"]
        M_Rd_kNm = estado["M_Rd_kNm"]
        z_cm = d_cm - 0.4 * X_cm
        tracao_em_cedencia = epsilon_st + 1e-12 >= epsilon_yd
        compressao_em_cedencia = epsilon_sc + 1e-12 >= epsilon_yd
        tipo_secao = "duplamente_armada"

    # Posição relativa do eixo neutro: é utilizada apenas para informar se a
    # secção existente respeita o limite de ductilidade usado no dimensionamento.
    xi = X_cm / d_cm
    verificacao_ductilidade = xi <= VIGA_XI_LIM_DIMENSIONAMENTO + 1e-12
    verificacao_resistente = None
    utilizacao_pct = None
    if M_Ed_kNm is not None:
        # Verificação resistente opcional: compara o momento atuante fornecido
        # com a capacidade resistente determinada para a secção existente.
        verificacao_resistente = M_Ed_kNm <= M_Rd_kNm + VIGA_TOL_MOMENTO_KNM

        # Taxa de utilização: expressa a parcela da capacidade resistente
        # mobilizada pelo momento atuante em percentagem.
        utilizacao_pct = None if M_Rd_kNm <= 0 else 100.0 * M_Ed_kNm / M_Rd_kNm

    return {
        "status": "Sucesso",
        "tipo_calculo": "momento_resistente_viga_flexao_simples",
        "tipo_secao": tipo_secao,
        "ramo_resistente": ramo,
        "entrada": {
            "b_cm": b_cm,
            "h_cm": h_cm,
            "d_cm": d_cm,
            "a_cm": a_cm,  # Chave de compatibilidade: posição superior a′.
            "a_superior_cm": a_cm,
            "a_inferior_cm": h_cm - d_cm,
            "Ast_cm2": Ast_cm2,
            "Asc_cm2": Asc_cm2,
            "M_Ed_kNm": M_Ed_kNm,
            "f_ck_MPa": f_ck_MPa,
            "f_yk_MPa": f_yk_MPa,
            "alpha_cc": alpha_cc,
        },
        "materiais": materiais,
        "estado_resistente": {
            "X_cm": X_cm,
            "xi": xi,
            "z_cm": z_cm,
            "epsilon_st": epsilon_st,
            "epsilon_sc": epsilon_sc,
            "sigma_st_MPa": sigma_st,
            "sigma_sc_MPa": sigma_sc,
            "tracao_em_cedencia": tracao_em_cedencia,
            "compressao_em_cedencia": compressao_em_cedencia,
            "F_st_kN": F_st_kN,
            "F_sc_kN": F_sc_kN,
            "F_c_kN": F_c_kN,
            "residual_N_kN": residual_N_kN,
            "M_Rd_kNm": M_Rd_kNm,
        },
        "verificacoes": {
            "xi_yd": xi_yd,
            "verificacao_ductilidade": verificacao_ductilidade,
            "As_min_cm2": As_min_cm2,
            "As_max_cm2": As_max_cm2,
            "armadura_minima_satisfeita": Ast_cm2 + 1e-12 >= As_min_cm2,
            "armadura_maxima_satisfeita": Ast_cm2 + Asc_cm2 <= As_max_cm2 + 1e-12,
            "M_Ed_fornecido": M_Ed_kNm is not None,
            "verificacao_resistente": verificacao_resistente,
            "utilizacao_pct": utilizacao_pct,
        },
    }


# ==============================================================================
# APRESENTAÇÃO DO MOMENTO RESISTENTE DA VIGA
# ============================================================================== 

def gerar_secao_viga_momento_resistente_svg(resultado):
    """Representa a secção existente usada na determinação de M_Rd.

    As áreas de aço são fornecidas diretamente pelo utilizador. Por esse motivo,
    a representação utiliza camadas concentradas e não inventa uma quantidade ou
    um diâmetro de varões que não tenham sido especificados no cálculo.
    """
    if resultado.get("status") != "Sucesso":
        return ""

    from html import escape

    entrada = resultado["entrada"]
    estado = resultado["estado_resistente"]
    b_cm = float(entrada["b_cm"])
    h_cm = float(entrada["h_cm"])
    d_cm = float(entrada["d_cm"])
    a_cm = entrada.get("a_cm")
    Ast_cm2 = float(entrada["Ast_cm2"])
    Asc_cm2 = float(entrada["Asc_cm2"])
    X_cm = float(estado["X_cm"])

    width, height = 920.0, 570.0
    sec_left, sec_top = 280.0, 70.0
    max_w, max_h = 360.0, 390.0
    scale = min(max_w / b_cm, max_h / h_cm)
    sec_w, sec_h = b_cm * scale, h_cm * scale
    sec_left += (max_w - sec_w) / 2.0

    def y_cm(valor):
        return sec_top + float(valor) * scale

    def txt(x, y, value, size=13, weight="400", anchor="start", color="#243447"):
        return (
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" '
            f'font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}">{escape(str(value))}</text>'
        )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.0f} {height:.0f}" '
        'role="img" aria-label="Secção da viga usada no cálculo do momento resistente">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="white"/>',
        txt(26, 34, "Secção existente e áreas de armadura fornecidas", 17, "700"),
        f'<rect x="{sec_left:.2f}" y="{sec_top:.2f}" width="{sec_w:.2f}" height="{sec_h:.2f}" '
        'fill="#f8fafc" stroke="#334155" stroke-width="2"/>',
    ]

    # Quando o eixo neutro se aproxima da camada superior, o respetivo
    # rótulo é deslocado para impedir sobreposição entre X e A_sc.
    y_x = y_cm(X_cm)
    y_rotulo_x = y_x + 5.0
    if a_cm is not None and abs(X_cm - float(a_cm)) * scale < 35.0:
        y_rotulo_x += 32.0
    if abs(X_cm - d_cm) * scale < 28.0:
        y_rotulo_x -= 40.0
    out.extend([
        f'<line x1="{sec_left - 18:.2f}" y1="{y_x:.2f}" x2="{sec_left + sec_w + 18:.2f}" '
        'y2="{0:.2f}" stroke="#dc2626" stroke-width="2" stroke-dasharray="7 5"/>'.format(y_x),
        txt(sec_left + sec_w + 28, y_rotulo_x, f"X = {_formatar_decimal_viga(X_cm)} cm", 13, "700", color="#b91c1c"),
    ])

    # A armadura fornecida é modelada como uma área concentrada na cota d. A
    # linha espessa é deliberadamente esquemática, pois o número de varões não
    # é conhecido neste modo de cálculo.
    y_st = y_cm(d_cm)
    out.extend([
        f'<line x1="{sec_left + 28:.2f}" y1="{y_st:.2f}" x2="{sec_left + sec_w - 28:.2f}" y2="{y_st:.2f}" '
        'stroke="#2563eb" stroke-width="7" stroke-linecap="round"/>',
        txt(sec_left + sec_w + 28, y_st + 5, f"Ast = {_formatar_decimal_viga(Ast_cm2)} cm²", 13, "700", color="#1d4ed8"),
    ])

    if Asc_cm2 > 1e-12 and a_cm is not None:
        # Quando existe armadura comprimida, a respetiva área é concentrada na
        # distância a medida a partir da face comprimida.
        y_sc = y_cm(a_cm)
        out.extend([
            f'<line x1="{sec_left + 28:.2f}" y1="{y_sc:.2f}" x2="{sec_left + sec_w - 28:.2f}" y2="{y_sc:.2f}" '
            'stroke="#f97316" stroke-width="7" stroke-linecap="round"/>',
            txt(sec_left + sec_w + 28, y_sc + 5, f"Asc = {_formatar_decimal_viga(Asc_cm2)} cm²", 13, "700", color="#9a3412"),
        ])

    # Cotas da geometria resistente. A altura útil e a posição da armadura
    # comprimida são apresentadas porque são as coordenadas usadas no equilíbrio.
    out.extend([
        f'<line x1="{sec_left:.2f}" y1="{sec_top + sec_h + 34:.2f}" x2="{sec_left + sec_w:.2f}" y2="{sec_top + sec_h + 34:.2f}" stroke="#64748b"/>',
        f'<line x1="{sec_left:.2f}" y1="{sec_top + sec_h + 27:.2f}" x2="{sec_left:.2f}" y2="{sec_top + sec_h + 41:.2f}" stroke="#64748b"/>',
        f'<line x1="{sec_left + sec_w:.2f}" y1="{sec_top + sec_h + 27:.2f}" x2="{sec_left + sec_w:.2f}" y2="{sec_top + sec_h + 41:.2f}" stroke="#64748b"/>',
        txt(sec_left + sec_w / 2.0, sec_top + sec_h + 55, f"b = {_formatar_decimal_viga(b_cm)} cm", 13, "600", "middle"),
        f'<line x1="{sec_left - 42:.2f}" y1="{sec_top:.2f}" x2="{sec_left - 42:.2f}" y2="{sec_top + sec_h:.2f}" stroke="#64748b"/>',
        txt(sec_left - 52, sec_top + sec_h / 2.0, f"h = {_formatar_decimal_viga(h_cm)} cm", 13, "600", "end"),
        txt(30, 105, f"d = {_formatar_decimal_viga(d_cm)} cm", 13, "600"),
    ])
    if Asc_cm2 > 1e-12 and a_cm is not None:
        out.append(txt(30, 130, f"a′ = {_formatar_decimal_viga(a_cm)} cm", 13, "600"))

    out.extend([
        txt(660, 310, f"MRd = {_formatar_decimal_viga(estado['M_Rd_kNm'])} kNm", 14, "700"),
        txt(660, 338, "Representação esquemática", 12, "400", color="#64748b"),
        txt(660, 360, "das áreas concentradas fornecidas.", 12, "400", color="#64748b"),
        '</svg>',
    ])
    return ''.join(out)


def gerar_diagrama_deformacoes_viga_momento_resistente_svg(resultado):
    """Representa a compatibilidade linear de deformações da secção existente."""
    if resultado.get("status") != "Sucesso":
        return ""

    from html import escape

    entrada = resultado["entrada"]
    estado = resultado["estado_resistente"]
    materiais = resultado["materiais"]
    h_cm = float(entrada["h_cm"])
    d_cm = float(entrada["d_cm"])
    a_cm = entrada.get("a_cm")
    X_cm = float(estado["X_cm"])
    eps_cu = float(materiais["epsilon_cu"])
    eps_yd = float(materiais["epsilon_yd"])
    eps_st = float(estado["epsilon_st"])
    eps_sc = estado.get("epsilon_sc")

    width, height = 920.0, 445.0
    top, bottom = 64.0, 360.0
    axis_x = 450.0
    geom_h = bottom - top

    def y_geom(valor_cm):
        return top + geom_h * float(valor_cm) / h_cm

    y_x = y_geom(X_cm)
    y_d = y_geom(d_cm)
    y_a = y_geom(a_cm) if a_cm is not None else None
    eps_max = max(abs(eps_cu), abs(eps_st), abs(eps_sc or 0.0), eps_yd, 1e-9)
    scale = 200.0 / eps_max
    x_top = axis_x - eps_cu * scale
    x_d = axis_x + eps_st * scale

    def txt(x, y, value, size=13, weight="400", color="#243447", anchor="start"):
        return (
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-family="Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>'
        )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="Diagrama de deformações da viga">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="white"/>',
        txt(26, 31, "Compatibilidade de deformações no estado resistente", 17, "700"),
        f'<line x1="{axis_x:.2f}" y1="{top - 20:.2f}" x2="{axis_x:.2f}" y2="{bottom + 20:.2f}" stroke="#64748b" stroke-width="1.5"/>',
        f'<line x1="{x_top:.2f}" y1="{top:.2f}" x2="{x_d:.2f}" y2="{y_d:.2f}" stroke="#0f172a" stroke-width="3"/>',
        f'<line x1="{axis_x - 235:.2f}" y1="{y_x:.2f}" x2="{axis_x + 235:.2f}" y2="{y_x:.2f}" stroke="#dc2626" stroke-dasharray="6 5"/>',
        txt(axis_x + 245, y_x + 5, f"X = {_formatar_decimal_viga(X_cm)} cm", 12, "600", "#b91c1c"),
        txt(32, 88, f"εcu = {_formatar_decimal_viga(eps_cu * 1000.0, 4)} ‰", 13, "600"),
        txt(32, 115, f"εyd = {_formatar_decimal_viga(eps_yd * 1000.0, 4)} ‰", 13, "600"),
        txt(675, y_d + 5, f"εst = {_formatar_decimal_viga(eps_st * 1000.0, 4)} ‰", 13, "600", "#1d4ed8"),
        f'<circle cx="{x_top:.2f}" cy="{top:.2f}" r="5" fill="#0f766e"/>',
        f'<circle cx="{axis_x:.2f}" cy="{y_x:.2f}" r="5" fill="#dc2626"/>',
        f'<circle cx="{x_d:.2f}" cy="{y_d:.2f}" r="5" fill="#2563eb"/>',
    ]
    if eps_sc is not None and y_a is not None:
        # A deformação da armadura comprimida é lida na mesma reta de
        # compatibilidade, na coordenada geométrica a.
        x_sc = axis_x - float(eps_sc) * scale
        out.extend([
            f'<circle cx="{x_sc:.2f}" cy="{y_a:.2f}" r="5" fill="#f97316"/>',
            txt(675, y_a + 5, f"εsc = {_formatar_decimal_viga(float(eps_sc) * 1000.0, 4)} ‰", 13, "600", "#9a3412"),
        ])
    out.extend([
        txt(32, 408, "A distribuição é linear e resulta da hipótese de conservação das secções planas.", 12, "400", "#475569"),
        '</svg>',
    ])
    return ''.join(out)


def gerar_diagrama_tensoes_viga_momento_resistente_svg(resultado):
    """Representa tensões do estado resistente ou da hipótese teórica identificada."""
    if resultado.get("status") not in ("Sucesso", "Parcial"):
        return ""

    from html import escape

    entrada = resultado["entrada"]
    estado = resultado["estado_resistente"]
    materiais = resultado["materiais"]
    h_cm = float(entrada["h_cm"])
    d_cm = float(entrada["d_cm"])
    a_cm = entrada.get("a_cm")
    X_cm = float(estado["X_cm"])
    f_cd = float(materiais["f_cd_MPa"])
    sigma_st = float(estado["sigma_st_MPa"])
    sigma_sc = estado.get("sigma_sc_MPa")

    width, height = 920.0, 445.0
    top, bottom = 64.0, 360.0
    geom_h = bottom - top
    axis_x = 350.0

    def y_geom(valor_cm):
        return top + geom_h * float(valor_cm) / h_cm

    y_d = y_geom(d_cm)
    y_a = y_geom(a_cm) if a_cm is not None else None
    y_block = y_geom(min(0.8 * X_cm, h_cm))
    # O bloco de compressão representa a distribuição retangular, não uma
    # barra de comprimento proporcional à tensão do aço. As duas grandezas
    # possuem legendas numéricas próprias; assim, o betão permanece legível.
    max_sigma_aco = max(abs(sigma_st), abs(float(sigma_sc or 0.0)), 1.0)
    scale = 255.0 / max_sigma_aco
    largura_bloco_betao = 145.0

    def txt(x, y, value, size=13, weight="400", color="#243447", anchor="start"):
        return (
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-family="Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>'
        )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="Diagrama de tensões da viga">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="white"/>',
        txt(26, 31, "Tensões do dimensionamento" if resultado.get("visualizacao_teorica") else "Tensões no estado resistente", 17, "700"),
        f'<line x1="{axis_x:.2f}" y1="{top - 15:.2f}" x2="{axis_x:.2f}" y2="{bottom + 18:.2f}" stroke="#64748b"/>',
        # O betão comprimido é substituído pelo bloco retangular equivalente,
        # de profundidade 0,8X e tensão uniforme f_cd.
        f'<rect x="{axis_x - largura_bloco_betao:.2f}" y="{top:.2f}" width="{largura_bloco_betao:.2f}" height="{max(y_block - top, 1.0):.2f}" fill="#14b8a6" fill-opacity="0.28" stroke="#0f766e"/>',
        txt(30, 60, f"fcd = {_formatar_decimal_viga(f_cd)} MPa", 13, "600", "#0f766e"),
        f'<line x1="{axis_x:.2f}" y1="{y_d:.2f}" x2="{axis_x + abs(sigma_st) * scale:.2f}" y2="{y_d:.2f}" stroke="#2563eb" stroke-width="5"/>',
        txt(640, y_d + 5, f"σst = {_formatar_decimal_viga(sigma_st)} MPa", 13, "600", "#1d4ed8"),
    ]
    if sigma_sc is not None and y_a is not None:
        out.extend([
            f'<line x1="{axis_x:.2f}" y1="{y_a:.2f}" x2="{axis_x - abs(float(sigma_sc)) * scale:.2f}" y2="{y_a:.2f}" stroke="#f97316" stroke-width="5"/>',
            txt(640, y_a + 5, f"σsc = {_formatar_decimal_viga(float(sigma_sc))} MPa", 13, "600", "#9a3412"),
        ])
    out.extend([
        txt(30, 390, "Bloco do betão com largura ilustrativa; não utiliza a escala gráfica das tensões do aço.", 11, "400", "#475569"),
        txt(30, 416, "Áreas requeridas; sem varões selecionados nem resistência da secção fornecida verificada." if resultado.get("visualizacao_teorica") else "Tensões do estado resistente da secção com armaduras fornecidas.", 11, "400", "#475569"),
        '</svg>',
    ])
    return ''.join(out)


def gerar_diagrama_forcas_viga_momento_resistente_svg(resultado):
    """Representa as resultantes internas usadas no equilíbrio da secção."""
    if resultado.get("status") not in ("Sucesso", "Parcial"):
        return ""

    from html import escape

    entrada = resultado["entrada"]
    estado = resultado["estado_resistente"]
    h_cm = float(entrada["h_cm"])
    d_cm = float(entrada["d_cm"])
    a_cm = entrada.get("a_cm")
    X_cm = float(estado["X_cm"])
    Fc = float(estado["F_c_kN"])
    Fst = float(estado["F_st_kN"])
    Fsc = float(estado["F_sc_kN"])
    residual = float(estado["residual_N_kN"])

    width, height = 920.0, 445.0
    sec_x = 355.0
    top, bottom = 65.0, 350.0
    geom_h = bottom - top

    def y_geom(valor_cm):
        return top + geom_h * float(valor_cm) / h_cm

    y_fc = y_geom(0.4 * X_cm)
    y_st = y_geom(d_cm)
    y_sc = y_geom(a_cm) if a_cm is not None else None
    max_f = max(abs(Fc), abs(Fst), abs(Fsc), 1.0)
    arrow_scale = 220.0 / max_f

    def txt(x, y, value, size=13, weight="400", color="#243447", anchor="start"):
        return (
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-family="Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>'
        )

    def arrow(y, force, direction, color, label, texto_y=None):
        length = max(55.0, abs(force) * arrow_scale)
        if direction == "left":
            x1, x2 = sec_x, sec_x - length
            head = f'{x2:.2f},{y:.2f} {x2 + 12:.2f},{y - 7:.2f} {x2 + 12:.2f},{y + 7:.2f}'
            tx = x2 - 12
            anchor = "end"
        else:
            x1, x2 = sec_x, sec_x + length
            head = f'{x2:.2f},{y:.2f} {x2 - 12:.2f},{y - 7:.2f} {x2 - 12:.2f},{y + 7:.2f}'
            tx = x2 + 12
            anchor = "start"
        # Desloca apenas o rótulo; a seta conserva a cota física da força.
        base_y = y + 5.0
        ly = base_y if texto_y is None else texto_y
        elementos = [
            f'<line x1="{x1:.2f}" y1="{y:.2f}" x2="{x2:.2f}" y2="{y:.2f}" stroke="{color}" stroke-width="4"/>',
            f'<polygon points="{head}" fill="{color}"/>',
        ]
        if abs(ly - base_y) > 8.0:
            # Pequena guia associa o rótulo deslocado à sua resultante.
            elementos.append(
                f'<line x1="{x2:.2f}" y1="{y:.2f}" x2="{tx:.2f}" y2="{ly - 4:.2f}" '
                f'stroke="{color}" stroke-width="1.2" stroke-dasharray="3 2"/>'
            )
        elementos.append(txt(tx, ly, f"{label} = {_formatar_decimal_viga(force)} kN", 13, "600", color, anchor))
        return elementos

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="Equilíbrio das forças internas da viga">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="white"/>',
        txt(26, 31, "Equilíbrio das forças internas" if resultado.get("visualizacao_teorica") else "Equilíbrio das forças internas", 17, "700"),
        f'<line x1="{sec_x:.2f}" y1="{top:.2f}" x2="{sec_x:.2f}" y2="{bottom:.2f}" stroke="#94a3b8" stroke-width="2"/>',
    ]
    # Compressões e tração são representadas em sentidos opostos. O equilíbrio
    # axial exige que a resultante da tração iguale a soma das compressões.
    # Legendas independentes mesmo quando y_Fc e a′ coincidem ou são próximas.
    # Mantém os pontos de aplicação reais e os sentidos das forças.
    proximas = Fsc > 1e-10 and y_sc is not None and abs(y_fc - y_sc) < 42.0
    texto_fc = min(y_fc, y_sc) - 15.0 if proximas else None
    texto_fsc = max(y_fc, y_sc) + 27.0 if proximas else None
    out.extend(arrow(y_fc, Fc, "left", "#0f766e", "Fc", texto_fc))
    if Fsc > 1e-10 and y_sc is not None:
        out.extend(arrow(y_sc, Fsc, "left", "#c2410c", "Fsc", texto_fsc))
    out.extend(arrow(y_st, Fst, "right", "#2563eb", "Fst"))
    out.extend([
        txt(26, 394, f"Residual axial = {_formatar_decimal_viga(residual)} kN", 12, "600", "#475569"),
        txt(26, 418, (
            "Armaduras requeridas; MRd da secção fornecida não determinado"
            if resultado.get("visualizacao_teorica")
            else f"MRd = {_formatar_decimal_viga(estado['M_Rd_kNm'])} kNm"
        ), 12, "600", "#475569"),
        '</svg>',
    ])
    return ''.join(out)


def gerar_graficos_materiais_viga_momento_resistente_svg(resultado):
    """Gera os modelos constitutivos usados na avaliação da secção existente."""
    if resultado.get("status") != "Sucesso":
        return ""
    estado = resultado["estado_resistente"]
    materiais = resultado["materiais"]
    return gerar_graficos_materiais_svg(
        materiais["f_ck_MPa"],
        materiais["f_cd_MPa"],
        materiais["f_yd_MPa"],
        materiais["E_s_MPa"],
        materiais["epsilon_cu"],
        estado["epsilon_st"],
        estado.get("epsilon_sc"),
    )


def gerar_memoria_calculo_viga_momento_resistente(resultado):
    """Constrói a memória passo a passo do cálculo do momento resistente."""
    if resultado.get("status") != "Sucesso":
        return []

    e = resultado["entrada"]
    m = resultado["materiais"]
    s = resultado["estado_resistente"]
    v = resultado["verificacoes"]
    passos = []

    passos.append(_passo(
        "Resistências de cálculo dos materiais",
        formula=r"f_{cd}=\alpha_{cc}\frac{f_{ck}}{\gamma_c};\quad f_{yd}=\frac{f_{yk}}{\gamma_s};\quad \varepsilon_{yd}=\frac{f_{yd}}{E_s}",
        substituicao=(
            f"f<sub>cd</sub> = {_formatar_decimal_viga(e['alpha_cc'])} × {_formatar_decimal_viga(e['f_ck_MPa'])} / 1,50 = {_formatar_decimal_viga(m['f_cd_MPa'])} MPa<br>"
            f"f<sub>yd</sub> = {_formatar_decimal_viga(e['f_yk_MPa'])} / 1,15 = {_formatar_decimal_viga(m['f_yd_MPa'])} MPa<br>"
            f"ε<sub>yd</sub> = {_formatar_decimal_viga(m['epsilon_yd'] * 1000.0, 4)} ‰; "
            f"ε<sub>cu</sub> = {_formatar_decimal_viga(m['epsilon_cu'] * 1000.0, 4)} ‰"
        ),
    ))

    passos.append(_passo(
        "Caracterização da secção armada",
        formula=r"A_{st}>0;\quad A_{sc}\geq0",
        substituicao=(
            f"b = {_formatar_decimal_viga(e['b_cm'])} cm; h = {_formatar_decimal_viga(e['h_cm'])} cm; "
            f"d = {_formatar_decimal_viga(e['d_cm'])} cm<br>"
            f"A<sub>st</sub> = {_formatar_decimal_viga(e['Ast_cm2'])} cm²; "
            f"A<sub>sc</sub> = {_formatar_decimal_viga(e['Asc_cm2'])} cm²"
            + (f"; a′ = {_formatar_decimal_viga(e['a_cm'])} cm" if e['Asc_cm2'] > 1e-12 else "")
        ),
        resultado=(
            "A secção é tratada como simplesmente armada."
            if resultado["tipo_secao"] == "simplesmente_armada"
            else "A secção é tratada como duplamente armada."
        ),
    ))

    # A hipótese inicial é sempre examinada antes da determinação do eixo neutro.
    # A expressão particular depende apenas das armaduras existentes na secção.
    simples = resultado["tipo_secao"] == "simplesmente_armada"
    eta_lam_b_fcd = VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * e["b_cm"] * m["f_cd_MPa"]
    X_hip = (
        e["Ast_cm2"] * m["f_yd_MPa"] / eta_lam_b_fcd
        if simples else
        (e["Ast_cm2"] - e["Asc_cm2"]) * m["f_yd_MPa"] / eta_lam_b_fcd
    )
    hipotese_geometrica = (0.0 < X_hip < e["d_cm"]) if simples else (
        e["a_cm"] < X_hip < e["d_cm"]
    )
    eps_st_hip = (
        m["epsilon_cu"] * (e["d_cm"] / X_hip - 1.0)
        if hipotese_geometrica else None
    )
    eps_sc_hip = (
        m["epsilon_cu"] * (1.0 - e["a_cm"] / X_hip)
        if hipotese_geometrica and not simples else None
    )
    hipotese_aceite = resultado["ramo_resistente"] in (
        "aco_tracionado_em_cedencia", "ambas_armaduras_em_cedencia"
    )
    formula_hipotese = (
        r"X_{hip}=\frac{A_{st}f_{yd}}{\eta\lambda b f_{cd}}"
        if simples else
        r"X_{hip}=\frac{(A_{st}-A_{sc})f_{yd}}{\eta\lambda b f_{cd}}"
    )
    passos.append(_passo(
        "Hipótese inicial de cedência e sua verificação",
        formula=formula_hipotese,
        substituicao=f"X<sub>hip</sub> = {_formatar_decimal_viga(X_hip)} cm",
        resultado=(
            "Hipótese confirmada pelas condições geométricas e de deformação."
            if hipotese_aceite else
            "Hipótese rejeitada; a solução é determinada pelo equilíbrio com as tensões efetivas."
        ),
    ))

    # A equação fundamental de equilíbrio é a mesma em todos os exercícios.
    # Os regimes elástico e de cedência determinam apenas a forma das tensões.
    passos.append(_passo(
        "Determinação do eixo neutro pelo equilíbrio",
        formula=r"F_{st}(X)-F_{sc}(X)-F_c(X)=0",
        substituicao=(
            f"X = {_formatar_decimal_viga(s['X_cm'])} cm; "
            f"residual = {_formatar_decimal_viga(s['residual_N_kN'])} kN"
        ),
        resultado=(
            "A hipótese inicial é válida; a posição do eixo neutro resulta diretamente do equilíbrio."
            if hipotese_aceite else
            "A hipótese inicial foi rejeitada; o equilíbrio é resolvido com as tensões efetivas do aço."
        ),
    ))

    passos.append(_passo(
        "Compatibilidade de deformações no estado resistente",
        formula=r"\varepsilon_{st}=\varepsilon_{cu}\left(\frac{d}{X}-1\right);\quad \varepsilon_{sc}=\varepsilon_{cu}\left(1-\frac{a\prime}{X}\right)",
        substituicao=(
            f"X = {_formatar_decimal_viga(s['X_cm'])} cm; "
            f"ε<sub>st</sub> = {_formatar_decimal_viga(s['epsilon_st'] * 1000.0, 4)} ‰"
            + (
                f"; ε<sub>sc</sub> = {_formatar_decimal_viga(s['epsilon_sc'] * 1000.0, 4)} ‰"
                if s.get("epsilon_sc") is not None else ""
            )
        ),
    ))

    passos.append(_passo(
        "Tensões efetivas nas armaduras",
        formula=r"\sigma_s=\min(E_s\varepsilon_s,f_{yd})",
        substituicao=(
            f"σ<sub>st</sub> = {_formatar_decimal_viga(s['sigma_st_MPa'])} MPa"
            + (
                f"; σ<sub>sc</sub> = {_formatar_decimal_viga(s['sigma_sc_MPa'])} MPa"
                if s.get("epsilon_sc") is not None else ""
            )
        ),
        resultado=(
            "Armadura tracionada em cedência."
            if s["tracao_em_cedencia"] else "Armadura tracionada no regime elástico."
        ) + (
            " Armadura comprimida em cedência." if s.get("compressao_em_cedencia") is True
            else " Armadura comprimida no regime elástico." if s.get("compressao_em_cedencia") is False
            else ""
        ),
    ))

    passos.append(_passo(
        "Equilíbrio das forças internas",
        formula=r"F_{st}=\sigma_{st}A_{st};\quad F_{sc}=\sigma_{sc}A_{sc};\quad F_c=\eta\lambda f_{cd}bX;\quad F_{st}-F_{sc}-F_c=0",
        substituicao=(
            f"F<sub>st</sub> = {_formatar_decimal_viga(s['F_st_kN'])} kN; "
            f"F<sub>c</sub> = {_formatar_decimal_viga(s['F_c_kN'])} kN"
            + (f"; F<sub>sc</sub> = {_formatar_decimal_viga(s['F_sc_kN'])} kN" if s['F_sc_kN'] > 1e-12 else "")
            + f"; residual = {_formatar_decimal_viga(s['residual_N_kN'])} kN"
        ),
    ))

    formula_m = (
        r"M_{Rd}=\frac{F_c(d-0.4X)}{100}"
        if resultado["tipo_secao"] == "simplesmente_armada"
        else r"M_{Rd}=\frac{F_c(d-0.4X)+F_{sc}(d-a\prime)}{100}"
    )
    passos.append(_passo(
        "Momento resistente da secção",
        formula=formula_m,
        substituicao=f"M<sub>Rd</sub> = {_formatar_decimal_viga(s['M_Rd_kNm'])} kNm",
        resultado="Capacidade resistente determinada a partir das resultantes internas em equilíbrio.",
    ))

    passos.append(_passo(
        "Verificação informativa da ductilidade",
        formula=r"\xi=\frac{X}{d}",
        substituicao=(
            f"X/d = {_formatar_decimal_viga(s['xi'])}; limite de referência = 0,45"
        ),
        resultado=(
            "O limite de ductilidade adotado no dimensionamento é satisfeito."
            if v["verificacao_ductilidade"]
            else "O limite de ductilidade adotado no dimensionamento não é satisfeito; o valor de M_Rd mantém-se determinado para a secção existente."
        ),
    ))

    passos.append(_passo(
        "Verificação dos limites de armadura",
        formula=r"A_{s,min}\leq A_{st};\quad A_{st}+A_{sc}\leq A_{s,max}",
        substituicao=(
            f"A<sub>s,min</sub> = {_formatar_decimal_viga(v['As_min_cm2'])} cm²; "
            f"A<sub>s,max</sub> = {_formatar_decimal_viga(v['As_max_cm2'])} cm²"
        ),
        resultado=(
            f"Mínimo: {'satisfeito' if v['armadura_minima_satisfeita'] else 'não satisfeito'}. "
            f"Máximo: {'satisfeito' if v['armadura_maxima_satisfeita'] else 'não satisfeito'}."
        ),
    ))

    passos.append(_passo(
        "Comparação com o momento atuante",
        formula=r"M_{Ed}\leq M_{Rd}",
        substituicao=(
            f"M<sub>Ed</sub> = {_formatar_decimal_viga(e['M_Ed_kNm'])} kNm; "
            f"M<sub>Rd</sub> = {_formatar_decimal_viga(s['M_Rd_kNm'])} kNm; "
            f"utilização = {_formatar_decimal_viga(v['utilizacao_pct'])} %"
            if v["M_Ed_fornecido"] else
            "M<sub>Ed</sub> = não fornecido; apenas se determinou a capacidade resistente."
        ),
        resultado=(
            ("Verificação resistente satisfeita." if v["verificacao_resistente"]
             else "Verificação resistente não satisfeita.")
            if v["M_Ed_fornecido"] else "Não aplicável: momento atuante não fornecido."
        ),
    ))

    passos.append(_passo(
        "Síntese final",
        formula=r"F_{st}\approx F_c+F_{sc}",
        substituicao=(
            f"X = {_formatar_decimal_viga(s['X_cm'])} cm; "
            f"M<sub>Rd</sub> = {_formatar_decimal_viga(s['M_Rd_kNm'])} kNm"
        ),
        resultado="O momento resistente foi determinado com as áreas de armadura efetivamente fornecidas e com o equilíbrio interno da secção.",
    ))
    return _enriquecer_memoria_momento_resistente(resultado, passos)


def preparar_verificacoes_finais_viga(resultado):
    """Expõe critérios e estados do aço sem alterar resultados do motor.

    A ausência de cedência não significa automaticamente que a resistência
    seja insuficiente: o motor resistente pode utilizar legitimamente as
    tensões obtidas no ramo elástico dos modelos constitutivos.
    """
    if resultado.get("status") not in ("Sucesso", "Parcial"):
        return resultado

    mat = resultado["materiais"]
    epsyd = mat["epsilon_yd"]
    limite_duc = VIGA_XI_LIM_DIMENSIONAMENTO
    itens = []
    n = _formatar_decimal_viga

    # Estas expressões documentam as condições que o motor já verificou.
    # A apresentação não repete nem modifica o cálculo resistente.
    formulas = {
        "Momento reduzido": "μ ≤ 1/(4ψ)",
        "Raízes da área": "Aₛ,− ; Aₛ,+ (raízes da hipótese inicial)",
        "Cedência da armadura tracionada": "X/d ≤ (X/d)ced",
        "Ductilidade": "X/d ≤ (X/d)duc",
        "Cedência da armadura superior": "a′/X ≤ 1 − εyd/εcu3",
        "Cedência da armadura superior (a′/d)": "a′/d ≤ [1 − εyd/εcu3] × (X/d)",
        "Deformação da armadura superior": "εsc ≥ εyd",
        "Deformação da armadura comprimida": "εsc ≥ εyd",
        "Deformação da armadura tracionada": "εst ≥ εyd",
    }

    def formula_para_verificacao(titulo):
        # O título mais específico deve prevalecer: a′/d não pode receber
        # a expressão correspondente à razão a′/X.
        correspondencias = (rotulo for rotulo in formulas if titulo.startswith(rotulo))
        rotulo = max(correspondencias, key=len, default=None)
        return formulas[rotulo] if rotulo is not None else ""

    def adicionar(titulo, comparacao, satisfaz=None, observacao="", estado=None):
        itens.append({
            "titulo": titulo,
            "formula": formula_para_verificacao(titulo),
            "comparacao": comparacao,
            "estado": estado if estado is not None else (
                "Não aplicável" if satisfaz is None else
                "Satisfeita" if satisfaz else "Não satisfeita"
            ),
            "satisfaz": satisfaz,
            "observacao": observacao,
        })

    def estado_de_cedencia(cede):
        # A classificação elástica é descritiva, nunca uma reprovação da
        # verificação resistente da secção fornecida.
        return "Em cedência" if cede else "Regime elástico"

    if (resultado.get("modo_calculo") == "momento_resistente"
            or resultado.get("tipo_calculo") == "momento_resistente_viga_flexao_simples"):
        est = resultado["estado_resistente"]
        checks = resultado["verificacoes"]
        ent = resultado["entrada"]
        xi = est["xi"]
        xi_ced = checks["xi_yd"]
        cede_tracao = bool(est["tracao_em_cedencia"])
        adicionar(
            "Cedência da armadura tracionada (X/d)",
            f"{n(xi)} {'≤' if cede_tracao else '>'} {n(xi_ced)}",
            None,
            "A cedência caracteriza a lei constitutiva aplicável, não a aprovação global da secção.",
            estado_de_cedencia(cede_tracao),
        )
        adicionar(
            "Ductilidade (X/d)",
            f"{n(xi)} {'≤' if checks['verificacao_ductilidade'] else '>'} {n(limite_duc)}",
            checks["verificacao_ductilidade"],
            "Condição informativa para secção existente; não invalida M_Rd.",
        )
        if ent["Asc_cm2"] > 0 and est["epsilon_sc"] is not None:
            x = est["X_cm"]
            a = ent["a_cm"]
            fronteira = 1.0 - epsyd / mat["epsilon_cu"]
            cede_sup = bool(est["compressao_em_cedencia"])
            adicionar(
                "Cedência da armadura superior (a′/X)",
                f"{n(a/x,4)} {'≤' if cede_sup else '>'} {n(fronteira,4)}",
                None,
                "O motor considera a tensão efetiva do aço superior.",
                estado_de_cedencia(cede_sup),
            )
            # O limite relativo à altura útil utiliza X/d efetivo; não se
            # substitui X/d por um valor fixo no cálculo resistente.
            # A desigualdade estrita identifica a hipótese de não cedência.
            limite_ad = fronteira * xi
            acima_limite = a / ent["d_cm"] > limite_ad + 1e-12
            adicionar(
                "Cedência da armadura superior (a′/d)",
                f"{n(a / ent['d_cm'],4)} {'>' if acima_limite else '≤'} {n(limite_ad,4)}",
                None,
                ("A condição geométrica e a deformação efetiva indicam cedência."
                 if cede_sup else "A tensão efetiva é obtida no ramo não cedente."),
                estado_de_cedencia(cede_sup),
            )
            adicionar(
                "Deformação da armadura superior (εsc)",
                f"{n(est['epsilon_sc']*1000,4)} ‰ {'≥' if cede_sup else '<'} {n(epsyd*1000,4)} ‰",
                None,
                "Comparação utilizada para distinguir cedência de regime elástico.",
                estado_de_cedencia(cede_sup),
            )
        else:
            adicionar(
                "Cedência da armadura superior", "Sem armadura superior resistente",
                None, "A condição não se aplica à secção simplesmente armada.",
            )
            adicionar(
                "Cedência da armadura superior (a′/d)",
                "Sem armadura comprimida resistente",
                None,
                "Esta comparação não se aplica a secções simplesmente armadas.",
            )
        adicionar(
            "Deformação da armadura tracionada (εst)",
            f"{n(est['epsilon_st']*1000,4)} ‰ {'≥' if cede_tracao else '<'} {n(epsyd*1000,4)} ‰",
            None,
            "Comparação utilizada para definir a tensão de cálculo do aço.",
            estado_de_cedencia(cede_tracao),
        )
    else:
        teor = resultado["solucao_teorica"]
        proc = resultado["procedimento_teorico"]
        xi = teor["xi"]
        xi_ced = proc["xi_ced"]
        psi = proc["psi"]
        mu = proc["mu"]
        adicionar(
            "Momento reduzido (μ ≤ limite)",
            f"{n(mu,4)} {'≤' if proc['mu_admissivel'] else '>'} {n(1/(4*psi),4)}",
            proc["mu_admissivel"],
            "A existência de raízes na hipótese inicial não dispensa a verificação do estado final. As áreas finais podem pertencer a outro ramo de cálculo.",
        )
        raizes = proc.get("raizes")
        adicionar(
            "Raízes da área de armadura",
            (f"As,− = {n(raizes['menos_cm2'])} cm²; As,+ = {n(raizes['mais_cm2'])} cm²"
             if raizes else "Sem raízes reais na hipótese inicial"),
            None,
            "São raízes da hipótese inicial, não as áreas finais de armadura requeridas; "
            "o ramo resistente determina os valores finais.",
            "Calculadas" if raizes else "Não existem",
        )
        adicionar(
            "Cedência da armadura tracionada (X/d)",
            f"{n(xi)} {'≤' if teor['tracao_em_cedencia'] else '>'} {n(xi_ced)}",
            None,
            estado=estado_de_cedencia(teor["tracao_em_cedencia"]),
        )
        adicionar(
            "Ductilidade (X/d)",
            f"{n(xi)} {'≤' if xi <= limite_duc + 1e-12 else '>'} {n(limite_duc)}",
            xi <= limite_duc + 1e-12,
        )
        adicionar(
            "Deformação da armadura tracionada (εst)",
            f"{n(teor['epsilon_st']*1000,4)} ‰ {'≥' if teor['tracao_em_cedencia'] else '<'} {n(epsyd*1000,4)} ‰",
            None,
            estado=estado_de_cedencia(teor["tracao_em_cedencia"]),
        )
        if resultado["tipo_secao"] == "duplamente_armada":
            cede_sup = bool(teor["compressao_em_cedencia"])
            # No ramo duplamente armado, X/d está fixado no limite de
            # dimensionamento. Assim a verificação geométrica utiliza a
            # própria fronteira calculada no procedimento teórico.
            ad_atual = proc["a_sobre_d"]
            ad_limite = proc["a_sobre_d_limite_cedencia_superior"]
            acima_limite = ad_atual > ad_limite + 1e-12
            adicionar(
                "Cedência da armadura superior (a′/d)",
                f"{n(ad_atual,4)} {'>' if acima_limite else '≤'} {n(ad_limite,4)}",
                None,
                ("A condição geométrica de cedência é satisfeita." if cede_sup else
                 "A armadura superior permanece no ramo elástico ou fora da zona comprimida."),
                estado_de_cedencia(cede_sup),
            )
            adicionar(
                "Deformação da armadura comprimida (εsc)",
                f"{n(teor['epsilon_sc']*1000,4)} ‰ {'≥' if cede_sup else '<'} {n(epsyd*1000,4)} ‰",
                None,
                ("A tensão de cálculo corresponde à cedência." if cede_sup else
                 "A tensão de cálculo corresponde ao ramo elástico."),
                estado_de_cedencia(cede_sup),
            )
        else:
            adicionar(
                "Cedência da armadura superior (a′/d)",
                "Sem armadura comprimida resistente",
                None,
                "Esta comparação não se aplica a secções simplesmente armadas.",
            )
    resultado["quadro_verificacoes"] = itens

    # As verificações da secção fornecida são apresentadas em quadro próprio.
    # Os critérios e estados provêm do cálculo resistente já efetuado.
    if (resultado.get("modo_calculo") != "momento_resistente"
            and resultado.get("status") == "Sucesso"
            and resultado.get("estado_resistente_final")
            and resultado.get("verificacao_final")):
        estado_final = resultado["estado_resistente_final"]
        verificacao_final = resultado["verificacao_final"]
        entrada_final = resultado["entrada"]
        fornecida = resultado["armaduras_fornecidas"]
        epsilon_st = estado_final["epsilon_st"]
        condicao_tracao = estado_final["tracao_em_cedencia"]
        fornecidas = [
            {
                "titulo": "Cedência da armadura tracionada fornecida",
                "formula": "εst ≥ εyd",
                "comparacao": f"{n(epsilon_st*1000,4)} ‰ {'≥' if condicao_tracao else '<'} {n(epsyd*1000,4)} ‰",
                "estado": estado_de_cedencia(condicao_tracao),
                "observacao": "A tensão do aço corresponde ao regime calculado.",
            },
            {
                "titulo": "Ductilidade da secção fornecida",
                "formula": "X/d ≤ (X/d)duc",
                "comparacao": f"{n(estado_final['xi'],4)} {'≤' if verificacao_final['verificacao_ductilidade'] else '>'} {n(limite_duc,4)}",
                "estado": "Satisfeita" if verificacao_final["verificacao_ductilidade"] else "Não satisfeita",
                "observacao": "A ductilidade é verificada para a secção com áreas efetivamente fornecidas.",
            },
            {
                "titulo": "Resistência da secção fornecida",
                "formula": "MEd ≤ MRd",
                "comparacao": f"{n(entrada_final['M_Ed_kNm'])} kNm {'≤' if verificacao_final['verificacao_resistente'] else '>'} {n(verificacao_final['M_Rd_kNm'])} kNm",
                "estado": "Satisfeita" if verificacao_final["verificacao_resistente"] else "Não satisfeita",
                "observacao": "O momento resistente é obtido com as armaduras selecionadas.",
            },
        ]
        if fornecida["compressao_resistente"] and estado_final.get("epsilon_sc") is not None:
            cede = bool(estado_final["compressao_em_cedencia"])
            fornecidas.insert(1, {
                "titulo": "Cedência da armadura comprimida fornecida",
                "formula": "εsc ≥ εyd",
                "comparacao": f"{n(estado_final['epsilon_sc']*1000,4)} ‰ {'≥' if cede else '<'} {n(epsyd*1000,4)} ‰",
                "estado": estado_de_cedencia(cede),
                "observacao": "A armadura comprimida é considerada com a tensão efetiva calculada.",
            })
        resultado["quadro_verificacoes_fornecida"] = fornecidas
    return resultado


def preparar_apresentacao_momento_resistente_viga(resultado):
    """Reconstrói gráficos e memória a partir do estado resistente calculado."""
    if resultado.get("status") != "Sucesso":
        return resultado

    # As extensões em permilagem são grandezas de apresentação derivadas do
    # estado resistente já calculado, não uma nova análise da secção.
    estado = resultado["estado_resistente"]
    materiais = resultado["materiais"]
    resultado["apresentacao"] = {
        "epsilon_st_permille": 1000.0 * estado["epsilon_st"],
        "epsilon_sc_permille": (
            None if estado["epsilon_sc"] is None
            else 1000.0 * estado["epsilon_sc"]
        ),
        "epsilon_yd_permille": 1000.0 * materiais["epsilon_yd"],
    }
    resultado["secao_deformacoes_svg"] = gerar_secao_deformacoes_viga_svg(resultado)
    resultado["desenho_svg"] = gerar_secao_viga_momento_resistente_svg(resultado)
    resultado["diagrama_deformacoes_svg"] = gerar_diagrama_deformacoes_viga_momento_resistente_svg(resultado)
    resultado["diagrama_tensoes_svg"] = gerar_diagrama_tensoes_viga_momento_resistente_svg(resultado)
    resultado["diagrama_forcas_svg"] = gerar_diagrama_forcas_viga_momento_resistente_svg(resultado)
    resultado["graficos_materiais_svg"] = gerar_graficos_materiais_viga_momento_resistente_svg(resultado)
    resultado["passos"] = gerar_memoria_calculo_viga_momento_resistente(resultado)
    return preparar_verificacoes_finais_viga(resultado)


# ==============================================================================
# APRESENTAÇÃO DO DIMENSIONAMENTO DA VIGA
# ==============================================================================

def _formatar_decimal_viga(valor, casas=2):
    """Formata valores numéricos para apresentação em português de Portugal."""
    if valor is None:
        return "—"
    numero = float(valor)
    # Evita a apresentação de valores residuais como “-0,00”, sem alterar a
    # precisão interna utilizada nas verificações de equilíbrio.
    if abs(numero) < 0.5 * (10.0 ** (-casas)):
        numero = 0.0
    return f"{numero:.{casas}f}".replace(".", ",")


def gerar_secao_viga_dimensionada_svg(resultado):
    """Gera a secção final da viga com as armaduras efetivamente selecionadas.

    A representação utiliza exclusivamente a geometria e as posições de varões
    já validadas pela camada construtiva. O eixo neutro representado corresponde
    à verificação resistente final da secção fornecida.
    """
    if resultado.get("status") != "Sucesso":
        return ""
    if "armaduras_fornecidas" not in resultado or "verificacao_final" not in resultado:
        return ""

    from html import escape

    entrada = resultado["entrada"]
    armaduras = resultado["armaduras_fornecidas"]
    b_cm = float(entrada["b_cm"])
    h_cm = float(entrada["h_cm"])
    d_cm = float(entrada["d_cm"])
    a_cm = float(entrada["a_cm"])
    X_cm = float(resultado["verificacao_final"]["X_cm"])

    width, height = 860.0, 560.0
    sec_left, sec_top = 255.0, 65.0
    max_w, max_h = 350.0, 390.0
    scale = min(max_w / b_cm, max_h / h_cm)
    sec_w, sec_h = b_cm * scale, h_cm * scale
    sec_left += (max_w - sec_w) / 2.0

    def px_x(x_mm):
        return sec_left + (float(x_mm) / 10.0) * scale

    def px_y(y_mm):
        return sec_top + (float(y_mm) / 10.0) * scale

    def txt(x, y, value, size=13, weight="400", anchor="start", color="#243447"):
        return (
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" '
            f'font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}">{escape(str(value))}</text>'
        )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.0f} {height:.0f}" '
        'role="img" aria-label="Secção final da viga e armaduras">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="white"/>',
        txt(24, 32, "Secção resistente final", 17, "700"),
        f'<rect x="{sec_left:.2f}" y="{sec_top:.2f}" width="{sec_w:.2f}" height="{sec_h:.2f}" '
        'fill="#f8fafc" stroke="#334155" stroke-width="2"/>',
    ]

    # Eixo neutro: separa, no estado resistente final, a zona comprimida da zona
    # situada abaixo da fibra de deformação nula.
    y_x = sec_top + X_cm * scale
    out.append(
        f'<line x1="{sec_left - 18:.2f}" y1="{y_x:.2f}" x2="{sec_left + sec_w + 18:.2f}" '
        f'y2="{y_x:.2f}" stroke="#dc2626" stroke-width="2" stroke-dasharray="7 5"/>'
    )
    out.append(txt(sec_left - 28, y_x + 5, f"X = {_formatar_decimal_viga(X_cm)} cm", 13, "700", anchor="end", color="#b91c1c"))

    # As armaduras são desenhadas nas posições geométricas já validadas. O raio
    # visual é limitado para preservar legibilidade sem alterar a dimensão usada
    # no cálculo das áreas ou no controlo dos espaçamentos.
    def desenhar_camada(camada, fill, stroke):
        if not camada:
            return
        for barra in camada.get("posicoes", []):
            cx = px_x(barra["x_mm"])
            cy = px_y(barra["y_mm"])
            r = max(5.0, min(10.0, float(barra["phi_mm"]) * 0.28))
            out.append(
                f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="2"/>'
            )

    desenhar_camada(armaduras.get("superior"), "#fb923c", "#9a3412")
    desenhar_camada(armaduras.get("tracao"), "#3b82f6", "#1d4ed8")

    # Cotas principais: documentam a geometria que efetivamente entrou no motor
    # resistente, distinguindo a altura útil d da altura total h.
    out.extend([
        f'<line x1="{sec_left:.2f}" y1="{sec_top + sec_h + 32:.2f}" x2="{sec_left + sec_w:.2f}" y2="{sec_top + sec_h + 32:.2f}" stroke="#64748b"/>',
        f'<line x1="{sec_left:.2f}" y1="{sec_top + sec_h + 25:.2f}" x2="{sec_left:.2f}" y2="{sec_top + sec_h + 39:.2f}" stroke="#64748b"/>',
        f'<line x1="{sec_left + sec_w:.2f}" y1="{sec_top + sec_h + 25:.2f}" x2="{sec_left + sec_w:.2f}" y2="{sec_top + sec_h + 39:.2f}" stroke="#64748b"/>',
        txt(sec_left + sec_w / 2.0, sec_top + sec_h + 52, f"b = {_formatar_decimal_viga(b_cm)} cm", 13, "600", "middle"),
        f'<line x1="{sec_left - 38:.2f}" y1="{sec_top:.2f}" x2="{sec_left - 38:.2f}" y2="{sec_top + sec_h:.2f}" stroke="#64748b"/>',
        txt(sec_left - 48, sec_top + sec_h / 2.0, f"h = {_formatar_decimal_viga(h_cm)} cm", 13, "600", "end"),
        txt(28, 96, f"d = {_formatar_decimal_viga(d_cm)} cm", 13, "600"),
        txt(28, 120, f"a′ = {_formatar_decimal_viga(a_cm)} cm", 13, "600"),
    ])

    tracao = armaduras["tracao"]
    superior = armaduras["superior"]
    natureza_superior = (
        "compressão resistente" if armaduras.get("compressao_resistente")
        else "montagem construtiva"
    )
    out.extend([
        txt(635, 95, "Armadura inferior", 14, "700"),
        txt(635, 120, tracao["combinacao_str"], 14, "700", color="#1d4ed8"),
        txt(635, 142, f"A = {_formatar_decimal_viga(tracao['area_total_cm2'])} cm²", 12),
        txt(635, 184, "Armadura superior", 14, "700"),
        txt(635, 205, natureza_superior.capitalize(), 12, "400", color="#64748b"),
        txt(635, 228, superior["combinacao_str"], 14, "700", color="#9a3412"),
        txt(635, 250, f"A = {_formatar_decimal_viga(superior['area_total_cm2'])} cm²", 12),
        txt(635, 292, f"MEd = {_formatar_decimal_viga(entrada['M_Ed_kNm'])} kNm", 13, "600"),
        txt(635, 316, f"MRd = {_formatar_decimal_viga(resultado['verificacao_final']['M_Rd_kNm'])} kNm", 13, "600"),
    ])
    out.append('</svg>')
    return ''.join(out)


def gerar_diagrama_deformacoes_viga_dimensionada_svg(resultado):
    """Representa a compatibilidade linear de deformações no estado final."""
    if resultado.get("status") != "Sucesso" or "estado_resistente_final" not in resultado:
        return ""
    from html import escape

    entrada = resultado["entrada"]
    estado = resultado["estado_resistente_final"]
    materiais = resultado["materiais"]
    d_cm = float(entrada["d_cm"])
    a_cm = float(entrada["a_cm"])
    X_cm = float(estado["X_cm"])
    eps_cu = float(materiais["epsilon_cu"])
    eps_yd = float(materiais["epsilon_yd"])
    eps_st = float(estado["epsilon_st"])
    eps_sc = estado.get("epsilon_sc")

    width, height = 860.0, 430.0
    top, bottom = 62.0, 350.0
    axis_x = 410.0
    geom_h = bottom - top
    y_x = top + geom_h * X_cm / d_cm
    y_d = bottom
    y_a = top + geom_h * a_cm / d_cm
    eps_max = max(abs(eps_cu), abs(eps_st), abs(eps_sc or 0.0), eps_yd, 1e-9)
    scale = 185.0 / eps_max
    x_top = axis_x - eps_cu * scale
    x_bottom = axis_x + eps_st * scale

    def txt(x, y, value, size=13, weight="400", color="#243447", anchor="start"):
        return (
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-family="Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>'
        )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="Diagrama de deformações da viga">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="white"/>',
        txt(24, 30, "Compatibilidade de deformações", 17, "700"),
        f'<line x1="{axis_x:.2f}" y1="{top - 18:.2f}" x2="{axis_x:.2f}" y2="{bottom + 22:.2f}" stroke="#64748b" stroke-width="1.5"/>',
        f'<polyline points="{x_top:.2f},{top:.2f} {axis_x:.2f},{y_x:.2f} {x_bottom:.2f},{y_d:.2f}" fill="none" stroke="#0f172a" stroke-width="3"/>',
        f'<line x1="{axis_x - 225:.2f}" y1="{y_x:.2f}" x2="{axis_x + 225:.2f}" y2="{y_x:.2f}" stroke="#dc2626" stroke-dasharray="6 5"/>',
        txt(axis_x + 235, y_x + 5, f"X = {_formatar_decimal_viga(X_cm)} cm", 12, "600", "#b91c1c"),
        txt(28, 86, f"εcu = {_formatar_decimal_viga(eps_cu * 1000.0, 4)} ‰", 13, "600"),
        txt(28, 112, f"εyd = {_formatar_decimal_viga(eps_yd * 1000.0, 4)} ‰", 13, "600"),
        txt(625, 305, f"εst = {_formatar_decimal_viga(eps_st * 1000.0, 4)} ‰", 13, "600", "#1d4ed8"),
    ]
    if eps_sc is not None:
        x_sc = axis_x - float(eps_sc) * scale
        out.extend([
            f'<circle cx="{x_sc:.2f}" cy="{y_a:.2f}" r="5" fill="#f97316"/>',
            txt(625, 170, f"εsc = {_formatar_decimal_viga(float(eps_sc) * 1000.0, 4)} ‰", 13, "600", "#9a3412"),
        ])
    out.extend([
        f'<circle cx="{x_top:.2f}" cy="{top:.2f}" r="5" fill="#0f766e"/>',
        f'<circle cx="{axis_x:.2f}" cy="{y_x:.2f}" r="5" fill="#dc2626"/>',
        f'<circle cx="{x_bottom:.2f}" cy="{y_d:.2f}" r="5" fill="#2563eb"/>',
        txt(axis_x + 10, top - 7, "ε = 0", 12),
        txt(28, 390, "Distribuição linear compatível com a hipótese de secções planas.", 12, "400", "#475569"),
        '</svg>',
    ])
    return ''.join(out)


def _estado_para_diagramas_da_secao_fornecida(resultado):
    """Adapta os resultados para SVG sem atribuir tensão a aço de montagem.

    A área superior de montagem não integra o equilíbrio de flexão simples.
    O estado numérico original é preservado integralmente para a verificação.
    """
    estado = dict(resultado["estado_resistente_final"])
    armaduras = resultado.get("armaduras_fornecidas") or {}
    if not armaduras.get("compressao_resistente", False):
        estado["sigma_sc_MPa"] = None
    return {
        "status": "Sucesso",
        "entrada": resultado["entrada"],
        "materiais": resultado["materiais"],
        "estado_resistente": estado,
    }


def gerar_diagrama_tensoes_viga_dimensionada_svg(resultado):
    """Adapta o estado resistente final ao gerador comum de tensões.

    A compatibilidade é representada sobre a altura h e as armaduras nas
    posições a′ e d, quer a secção seja simplesmente ou duplamente armada.
    """
    if resultado.get("status") != "Sucesso" or "estado_resistente_final" not in resultado:
        return ""
    return gerar_diagrama_tensoes_viga_momento_resistente_svg(
        _estado_para_diagramas_da_secao_fornecida(resultado)
    )


def gerar_graficos_materiais_viga_dimensionada_svg(resultado):
    """Gera os modelos constitutivos usados na leitura do estado resistente."""
    if resultado.get("status") != "Sucesso" or "estado_resistente_final" not in resultado:
        return ""
    estado = resultado["estado_resistente_final"]
    materiais = resultado["materiais"]
    return gerar_graficos_materiais_svg(
        materiais["f_ck_MPa"],
        materiais["f_cd_MPa"],
        materiais["f_yd_MPa"],
        materiais["E_s_MPa"],
        materiais["epsilon_cu"],
        estado["epsilon_st"],
        estado.get("epsilon_sc"),
    )


def gerar_memoria_teorica_viga_sequencial(resultado):
    """Apresenta as verificações teóricas na ordem do procedimento resistente.

    As grandezas já determinadas pelo motor são reutilizadas sem recalcular
    qualquer escolha construtiva. As relações são apresentadas com os valores
    efetivamente utilizados e com unidades explícitas.
    """
    if resultado.get("status") not in ("Sucesso", "Parcial"):
        return []
    e = resultado["entrada"]
    m = resultado["materiais"]
    l = resultado["limites"]
    st = resultado["solucao_teorica"]
    pt = resultado["procedimento_teorico"]
    n = _formatar_decimal_viga
    b, h, d, a = e["b_cm"], e["h_cm"], e["d_cm"], e["a_cm"]
    fcd, fyd, fyk = m["f_cd_MPa"], m["f_yd_MPa"], m["f_yk_MPa"]
    m_ed = e["M_Ed_kNm"]
    passos = [
        _passo(
            "Resistências e extensões de cálculo dos materiais",
            formula=(r"f_{cd}=\alpha_{cc}\frac{f_{ck}}{\gamma_c};\quad f_{yd}=\frac{f_{yk}}{\gamma_s};"
                     r"\quad \varepsilon_{yd}=\frac{f_{yd}}{E_s}"),
            substituicao=(
                f"f<sub>cd</sub> = {n(e['alpha_cc'])} × {n(e['f_ck_MPa'])} / 1,50 = {n(fcd)} MPa<br>"
                f"f<sub>yd</sub> = {n(fyk)} / 1,15 = {n(fyd)} MPa<br>"
                f"f<sub>ctm</sub> = {n(m['f_ctm_MPa'])} MPa (valor correspondente à classe do betão)<br>"
                f"ε<sub>yd</sub> = ({n(fyd)} / {n(m['E_s_MPa'])}) × 1000 = {n(m['epsilon_yd']*1000,4)} ‰<br>"
                f"ε<sub>cu3</sub> = {n(m['epsilon_cu']*1000,4)} ‰; ε<sub>c3</sub> = {n(m['epsilon_c3']*1000,4)} ‰"
            ),
        ),
        _passo(
            "Geometria e momento reduzido",
            formula=r"a=h-d;\quad \mu=\frac{M_{Ed}}{bd^2f_{cd}};\quad\psi=0.5",
            substituicao=(
                f"a = {n(h)} − {n(d)} = {n(h-d)} cm<br>"
                f"a′ = {n(a)} cm (posição superior)<br>"
                f"μ = 1000 × {n(m_ed)} / ({n(b)} × {n(d)}² × {n(fcd)}) = {n(pt['mu'],4)}<br>"
                f"μ = {n(pt['mu'],4)} {'≤' if pt['mu_admissivel'] else '>'} 0,50; ψ = {n(pt['psi'])}"
            ),
        ),
    ]
    q = pt["coeficientes_quadratica"]
    if pt["raizes"] is not None:
        passos.append(_passo(
            "Duas raízes da área de armadura",
            # A, B e C são os coeficientes da expressão quadrática já
            # estabelecida pelo procedimento de dimensionamento. Explicitar
            # cada um evita introduzir um resultado sem a respetiva origem.
            formula=(r"A=\psi\frac{f_{yd}^{2}}{bf_{cd}};\\ "
                     r"B=-f_{yd}d;\quad C=1000M_{Ed};\\ "
                     r"\Delta=B^{2}-4AC;\\ "
                     r"A_{s,\pm}=\frac{-B\pm\sqrt{\Delta}}{2A}"),
            substituicao=(
                "Coeficientes da equação auxiliar A·A<sub>s</sub>² + B·A<sub>s</sub> + C = 0:<br>"
                f"A = {n(pt['psi'])} × {n(fyd)}² / ({n(b)} × {n(fcd)}) ≈ {n(q['A'])}<br>"
                f"B = −{n(fyd)} × {n(d)} ≈ {n(q['B'])}<br>"
                f"C = 1000 × {n(m_ed)} = {n(q['C'])}<br>"
                f"Δ = B² − 4AC ≈ {n(q['discriminante'])}<br>"
                "Expressão das raízes: A<sub>s,±</sub> = (−B ± √Δ)/(2A)<br>"
                f"A<sub>s,−</sub> = (−B − √Δ)/(2A) = {n(pt['raizes']['menos_cm2'])} cm²<br>"
                f"A<sub>s,+</sub> = (−B + √Δ)/(2A) = {n(pt['raizes']['mais_cm2'])} cm²"
            ),
        ))
    else:
        passos.append(_passo(
            "Verificação da existência de raízes reais",
            formula=r"\mu\leq\frac{1}{4\psi}",
            substituicao=(
                f"μ = {n(pt['mu'],4)} > 0,50; Δ = {n(q['discriminante'])}<br>"
                "Não existem raízes reais sob a hipótese inicial; avalia-se a armadura de compressão pelo momento limite."
            ),
        ))
    passos.append(_passo(
        "Limites de armadura longitudinal",
        formula=(r"A_{s,min}=0.26bd\max\left(\frac{f_{ctm}}{f_{yk}},\frac{1}{200}\right);"
                 r"\quad A_{s,max}=0.04bh"),
        substituicao=(
            f"A<sub>s,min</sub> = 0,26 × {n(b)} × {n(d)} × máx({n(m['f_ctm_MPa'])}/{n(fyk)}; 1/200) = {n(l['As_min_cm2'])} cm²<br>"
            f"A<sub>s,max</sub> = 0,04 × {n(b)} × {n(h)} = {n(l['As_max_cm2'])} cm²"
        ),
    ))
    if pt["X_hip_cm"] is not None:
        passos.append(_passo(
            "Hipótese preliminar — eixo neutro e fronteiras de cedência e ductilidade",
            formula=(r"X=\frac{A_sf_{yd}}{0.8bf_{cd}};\quad\frac{X}{d};\quad"
                     r"\left(\frac{X}{d}\right)_{ced}=\frac{\varepsilon_{cu3}}{\varepsilon_{cu3}+\varepsilon_{yd}}"),
            substituicao=(
                f"X<sub>hip</sub> = {n(pt['raizes']['menos_cm2'])} × {n(fyd)} / (0,8 × {n(b)} × {n(fcd)}) = {n(pt['X_hip_cm'])} cm<br>"
                f"X<sub>hip</sub>/d = {n(pt['X_hip_cm'])} / {n(d)} = {n(pt['xi_hip'],4)}<br>"
                f"(X/d)<sub>ced</sub> = {n(m['epsilon_cu']*1000,4)} / ({n(m['epsilon_cu']*1000,4)} + {n(m['epsilon_yd']*1000,4)}) = {n(pt['xi_ced'],4)}<br>"
                f"(X/d)<sub>duc</sub> = {n(pt['xi_duc'],2)}<br>"
                f"ε<sub>st,hip</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(d)} − {n(pt['X_hip_cm'])}) / {n(pt['X_hip_cm'])} = {n(pt['epsilon_st_hip']*1000,4)} ‰<br>"
                f"Na hipótese preliminar, cedência: {'satisfeita' if pt['hipotese_tracao_em_cedencia'] else 'não satisfeita'}; "
                f"ductilidade: {'satisfeita' if pt['hipotese_ductilidade_satisfeita'] else 'não satisfeita'}. "
                "A conclusão final deve ser lida no estado de dimensionamento adotado e não nesta hipótese preliminar."
            ),
        ))
    else:
        passos.append(_passo(
            "Fronteiras de cedência e ductilidade",
            formula=r"\left(\frac{X}{d}\right)_{ced}=\frac{\varepsilon_{cu3}}{\varepsilon_{cu3}+\varepsilon_{yd}}",
            substituicao=f"(X/d)<sub>ced</sub> = {n(pt['xi_ced'],4)}; (X/d)<sub>duc</sub> = {n(pt['xi_duc'])}",
        ))

    passos.append(_passo(
        "Limite do domínio de dimensionamento",
        formula=r"X_{lim}=0.45d;\quad z_{lim}=d-0.4X_{lim};\quad M_{lim}=0.8X_{lim}bf_{cd}z_{lim}",
        substituicao=(
            f"X<sub>lim</sub> = 0,45 × {n(d)} = {n(l['X_lim_cm'])} cm<br>"
            f"z<sub>lim</sub> = {n(d)} − 0,4 × {n(l['X_lim_cm'])} = {n(l['z_lim_cm'])} cm<br>"
            f"M<sub>lim</sub> = 0,8 × {n(l['X_lim_cm'])} × {n(b)} × {n(fcd)} × {n(l['z_lim_cm'])} / 1000 = {n(l['M_lim_kNm'])} kNm"
        ),
    ))
    if resultado["tipo_secao"] == "simplesmente_armada":
        passos.append(_passo(
            "Área requerida da armadura tracionada",
            formula=r"A_{st,req}=\max(A_{s,-},A_{s,min})",
            substituicao=(
                f"A<sub>st,req</sub> = máx({n(st['Ast_calc_cm2'])}; {n(l['As_min_cm2'])}) = {n(st['Ast_req_cm2'])} cm²<br>"
                f"X = {n(st['Ast_req_cm2'])} × {n(fyd)} / (0,8 × {n(b)} × {n(fcd)}) = {n(st['X_cm'])} cm<br>"
                f"X/d = {n(st['X_cm'])}/{n(d)} = {n(st['xi'],4)} ≤ {n(pt['xi_duc'])}"
            ),
        ))
    else:
        passos.append(_passo(
            "Classificação da secção e armadura de compressão",
            formula=r"M_{Ed}>M_{lim};\quad X=X_{lim}=0.45d",
            substituicao=(
                f"M<sub>Ed</sub> = {n(m_ed)} kNm > M<sub>lim</sub> = {n(l['M_lim_kNm'])} kNm<br>"
                f"X = {n(l['X_lim_cm'])} cm; a′/d = {n(a)}/{n(d)} = {n(pt['a_sobre_d'],4)}"
            ),
        ))
        passos.append(_passo(
            "Compatibilidade da armadura comprimida",
            formula=(r"\left(\frac{a\prime}{d}\right)_{lim}=\left(1-\frac{\varepsilon_{yd}}{\varepsilon_{cu3}}\right)"
                     r"\left(\frac{X}{d}\right)_{duc};\quad"
                     r"\varepsilon_{sc}=\varepsilon_{cu3}\frac{X-a\prime}{X};\quad"
                     r"\sigma_{sc}=\min(E_s\varepsilon_{sc},f_{yd})"),
            substituicao=(
                f"(a′/d)<sub>lim</sub> = (1 − {n(m['epsilon_yd']*1000,4)}/{n(m['epsilon_cu']*1000,4)}) × {n(pt['xi_duc'])} = {n(pt['a_sobre_d_limite_cedencia_superior'],4)}<br>"
                f"a′/d = {n(pt['a_sobre_d'],4)} {'≤' if st['compressao_em_cedencia'] else '>'} {n(pt['a_sobre_d_limite_cedencia_superior'],4)}<br>"
                f"ε<sub>sc</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(l['X_lim_cm'])} − {n(a)})/{n(l['X_lim_cm'])} = {n(st['epsilon_sc']*1000,4)} ‰<br>"
                f"σ<sub>sc</sub> = mín({n(m['E_s_MPa'])} × {n(st['epsilon_sc']*1000,4)}/1000; {n(fyd)}) = {n(st['sigma_sc_MPa'])} MPa"
            ),
        ))
        passos.append(_passo(
            "Áreas de armadura requeridas",
            formula=(r"A_{sc}=\frac{M_{Ed}-M_{lim}}{(d-a\prime)\sigma_{sc}};\quad"
                     r"A_{st}=\frac{M_{lim}}{z_{lim}f_{yd}}+A_{sc}\frac{\sigma_{sc}}{f_{yd}}"),
            substituicao=(
                f"A<sub>sc,req</sub> = 1000 × ({n(m_ed)} − {n(l['M_lim_kNm'])}) / [({n(d)} − {n(a)}) × {n(st['sigma_sc_MPa'])}] = {n(st['Asc_req_cm2'])} cm²<br>"
                f"A<sub>st,req</sub> = 1000 × {n(l['M_lim_kNm'])}/({n(l['z_lim_cm'])} × {n(fyd)}) + {n(st['Asc_req_cm2'])} × {n(st['sigma_sc_MPa'])}/{n(fyd)} = {n(st['Ast_req_cm2'])} cm²<br>"
                f"A<sub>sc</sub>/A<sub>st</sub> = {n(st['Asc_req_cm2'])}/{n(st['Ast_req_cm2'])} = {n(st['Asc_req_cm2']/st['Ast_req_cm2'],4)}"
            ),
        ))

    x = st["X_cm"]
    passos.append(_passo(
        "Deformações e verificação final do dimensionamento",
        formula=r"\varepsilon_{st}=\varepsilon_{cu3}\frac{d-X}{X};\quad\varepsilon_{sc}=\varepsilon_{cu3}\frac{X-a\prime}{X}",
        substituicao=(
            f"ε<sub>st</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(d)} − {n(x)})/{n(x)} = {n(st['epsilon_st']*1000,4)} ‰<br>"
            f"ε<sub>st</sub> {'≥' if st['tracao_em_cedencia'] else '<'} ε<sub>yd</sub> = {n(m['epsilon_yd']*1000,4)} ‰"
            + (f"<br>ε<sub>sc</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(x)} − {n(a)})/{n(x)} = {n(st['epsilon_sc']*1000,4)} ‰<br>"
               f"ε<sub>sc</sub> {'≥' if st['compressao_em_cedencia'] else '<'} ε<sub>yd</sub> = {n(m['epsilon_yd']*1000,4)} ‰"
               if resultado['tipo_secao'] == 'duplamente_armada' else '')
        ),
    ))
    # Resultantes teóricas da secção calculada: aplicam a mesma relação
    # tensão-área e o mesmo bloco comprimido da verificação resistente. A
    # verificação construtiva das áreas fornecidas é uma etapa independente.
    sigma_st_teor_MPa = min(m["E_s_MPa"] * abs(st["epsilon_st"]), fyd)
    F_st_teor_kN = 0.1 * sigma_st_teor_MPa * st["Ast_req_cm2"]
    F_sc_teor_kN = 0.1 * st.get("sigma_sc_MPa", 0.0) * st["Asc_req_cm2"]
    F_c_teor_kN = 0.1 * VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * fcd * b * x
    passos.append(_passo(
        "Forças internas do dimensionamento",
        formula=(r"F_{st}=\sigma_{st}A_{st};\quad F_{sc}=\sigma_{sc}A_{sc};"
                 r"\quad F_c=\eta\lambda f_{cd}bX"),
        substituicao=(
            f"Tensões convertidas para kN/cm² (1 MPa = 0,1 kN/cm²); áreas em cm².<br>"
            f"F<sub>st</sub> ≈ {n(0.1*sigma_st_teor_MPa,4)} × {n(st['Ast_req_cm2'])} ≈ {n(F_st_teor_kN)} kN<br>"
            f"F<sub>sc</sub> ≈ {n(0.1*st.get('sigma_sc_MPa', 0.0),4)} × {n(st['Asc_req_cm2'])} ≈ {n(F_sc_teor_kN)} kN<br>"
            f"F<sub>c</sub> ≈ {n(VIGA_ETA_BLOCO)} × {n(VIGA_LAMBDA_BLOCO)} × {n(0.1*fcd,4)} × {n(b)} × {n(x)} ≈ {n(F_c_teor_kN)} kN<br>"
            f"F<sub>st</sub> − F<sub>sc</sub> − F<sub>c</sub> = {n(F_st_teor_kN-F_sc_teor_kN-F_c_teor_kN)} kN"
        ),
        observacao="Valores relativos às áreas requeridas; a resistência com varões fornecidos é verificada separadamente.",
    ))
    passos.append(_passo(
        "Verificação das áreas requeridas",
        formula=r"A_{s,total}=A_{st,req}+A_{sc,req};\quad A_{s,total}\leq A_{s,max}",
        substituicao=(
            f"A<sub>s,total</sub> = {n(st['Ast_req_cm2'])} + {n(st['Asc_req_cm2'])} = {n(st['As_total_req_cm2'])} cm²<br>"
            f"A<sub>s,max</sub> = {n(l['As_max_cm2'])} cm²; "
            + ('verificação satisfeita.' if resultado.get('area_maxima_satisfeita') else 'verificação não satisfeita.')
        ),
    ))
    return passos


def gerar_memoria_calculo_viga_dimensionada(resultado):
    """Constrói a memória de cálculo do dimensionamento e da verificação final."""
    if resultado.get("status") != "Sucesso":
        return []
    if "armaduras_fornecidas" not in resultado or "estado_resistente_final" not in resultado:
        return []

    e = resultado["entrada"]
    m = resultado["materiais"]
    l = resultado["limites"]
    s = resultado["solucao_teorica"]
    a = resultado["armaduras_fornecidas"]
    ef = resultado["estado_resistente_final"]
    vf = resultado["verificacao_final"]
    pc = resultado["parametros_construtivos"]

    passos = []

    passos.append(_passo(
        "Resistências de cálculo dos materiais",
        formula=r"f_{cd}=\alpha_{cc}\frac{f_{ck}}{\gamma_c};\quad f_{yd}=\frac{f_{yk}}{\gamma_s};\quad \varepsilon_{yd}=\frac{f_{yd}}{E_s}",
        substituicao=(
            f"f<sub>cd</sub> = {_formatar_decimal_viga(e['alpha_cc'])} × {_formatar_decimal_viga(e['f_ck_MPa'])} / 1,50 = {_formatar_decimal_viga(m['f_cd_MPa'])} MPa<br>"
            f"f<sub>yd</sub> = {_formatar_decimal_viga(e['f_yk_MPa'])} / 1,15 = {_formatar_decimal_viga(m['f_yd_MPa'])} MPa<br>"
            f"ε<sub>yd</sub> = {_formatar_decimal_viga(m['epsilon_yd'] * 1000.0, 4)} ‰"
        ),
    ))

    passos.append(_passo(
        "Limites de armadura longitudinal",
        formula=r"A_{s,min}=0.26bd\max\left(\frac{f_{ctm}}{f_{yk}},\frac{1}{200}\right);\quad A_{s,max}=0.04bh",
        substituicao=(
            f"A<sub>s,min</sub> = {_formatar_decimal_viga(l['As_min_cm2'])} cm²; "
            f"A<sub>s,max</sub> = {_formatar_decimal_viga(l['As_max_cm2'])} cm²"
        ),
    ))

    passos.append(_passo(
        "Limite do domínio de dimensionamento",
        formula=r"X_{lim}=0.45d;\quad z_{lim}=d-0.4X_{lim}",
        substituicao=(
            f"X<sub>lim</sub> = 0,45 × {_formatar_decimal_viga(e['d_cm'])} = {_formatar_decimal_viga(l['X_lim_cm'])} cm<br>"
            f"z<sub>lim</sub> = {_formatar_decimal_viga(l['z_lim_cm'])} cm; "
            f"M<sub>lim</sub> = {_formatar_decimal_viga(l['M_lim_kNm'])} kNm"
        ),
    ))

    if resultado["tipo_secao"] == "simplesmente_armada":
        passos.append(_passo(
            "Classificação da secção",
            formula=r"M_{Ed}\leq M_{lim}",
            substituicao=(
                f"M<sub>Ed</sub> = {_formatar_decimal_viga(e['M_Ed_kNm'])} kNm ≤ "
                f"M<sub>lim</sub> = {_formatar_decimal_viga(l['M_lim_kNm'])} kNm"
            ),
            resultado="A secção é dimensionada sem armadura resistente de compressão.",
        ))
        passos.append(_passo(
            "Área requerida da armadura tracionada",
            formula=r"\frac{1}{2}\frac{f_{yd}^{2}}{bf_{cd}}A_{st}^{2}-f_{yd}dA_{st}+1000M_{Ed}=0",
            substituicao=(
                f"A<sub>st,calc</sub> = {_formatar_decimal_viga(s['Ast_calc_cm2'])} cm²; "
                f"A<sub>st,req</sub> = max(A<sub>st,calc</sub>, A<sub>s,min</sub>) = {_formatar_decimal_viga(s['Ast_req_cm2'])} cm²"
            ),
        ))
    else:
        passos.append(_passo(
            "Classificação da secção",
            formula=r"M_{Ed}>M_{lim}",
            substituicao=(
                f"M<sub>Ed</sub> = {_formatar_decimal_viga(e['M_Ed_kNm'])} kNm > "
                f"M<sub>lim</sub> = {_formatar_decimal_viga(l['M_lim_kNm'])} kNm"
            ),
            resultado="É necessária armadura resistente de compressão.",
        ))
        passos.append(_passo(
            "Compatibilidade da armadura comprimida",
            formula=r"\varepsilon_{sc}=\varepsilon_{cu}\frac{X_{lim}-a\prime}{X_{lim}};\quad \sigma_{sc}=\min(E_s\varepsilon_{sc},f_{yd})",
            substituicao=(
                f"ε<sub>sc</sub> = {_formatar_decimal_viga(s['epsilon_sc'] * 1000.0, 4)} ‰; "
                f"σ<sub>sc</sub> = {_formatar_decimal_viga(s['sigma_sc_MPa'])} MPa"
            ),
            resultado=("A armadura comprimida encontra-se em cedência." if s["compressao_em_cedencia"] else "A armadura comprimida permanece no regime elástico."),
        ))
        passos.append(_passo(
            "Áreas de armadura requeridas",
            formula=r"A_{sc}=\frac{1000(M_{Ed}-M_{lim})}{(d-a\prime)\sigma_{sc}};\quad A_{st}=\frac{1000M_{lim}}{z_{lim}f_{yd}}+A_{sc}\frac{\sigma_{sc}}{f_{yd}}",
            substituicao=(
                f"A<sub>sc,req</sub> = {_formatar_decimal_viga(s['Asc_req_cm2'])} cm²; "
                f"A<sub>st,req</sub> = {_formatar_decimal_viga(s['Ast_req_cm2'])} cm²; "
                f"A<sub>s,req</sub> = {_formatar_decimal_viga(s['As_total_req_cm2'])} cm²"
            ),
        ))

    passos.append(_passo(
        "Compatibilidade da armadura tracionada",
        formula=r"\varepsilon_{st}=\varepsilon_{cu}\left(\frac{d}{X}-1\right)",
        substituicao=(
            f"X = {_formatar_decimal_viga(s['X_cm'])} cm; "
            f"ε<sub>st</sub> = {_formatar_decimal_viga(s['epsilon_st'] * 1000.0, 4)} ‰; "
            f"ε<sub>yd</sub> = {_formatar_decimal_viga(m['epsilon_yd'] * 1000.0, 4)} ‰"
        ),
        resultado="A hipótese de cedência da armadura tracionada é compatível com o dimensionamento.",
    ))

    passos.append(_passo(
        "Armaduras da secção",
        formula=r"A_{prov}=\sum_i\frac{\pi\phi_i^2}{4}\geq A_{req}",
        substituicao=(
            f"Face tracionada: {a['tracao']['combinacao_str']} → A<sub>st,prov</sub> = {_formatar_decimal_viga(a['Ast_prov_cm2'])} cm²<br>"
            + (
                f"Face comprimida: {a['superior']['combinacao_str']} → A<sub>sc,prov</sub> = {_formatar_decimal_viga(a['Asc_prov_cm2'])} cm²"
                if a["compressao_resistente"]
                else f"Face superior: {a['superior']['combinacao_str']} de montagem; não participa na resistência principal à flexão"
            )
        ),
        observacao=(
            f"Parâmetros construtivos: c<sub>nom</sub> = {_formatar_decimal_viga(pc['c_nom_cm'])} cm; "
            f"φ<sub>est</sub> = {_formatar_decimal_viga(pc['phi_estribo_mm'])} mm; d<sub>g</sub> = {_formatar_decimal_viga(pc['dg_mm'])} mm."
        ),
    ))

    passos.append(_passo(
        "Reequilíbrio da secção com as armaduras fornecidas",
        formula=r"F_{st}=\sigma_{st}A_{st};\quad F_{sc}=\sigma_{sc}A_{sc};\quad F_c=\eta\lambda f_{cd}bX;\quad F_{st}-F_{sc}-F_c=0",
        substituicao=(
            f"X = {_formatar_decimal_viga(ef['X_cm'])} cm; "
            f"F<sub>st</sub> = {_formatar_decimal_viga(ef['F_st_kN'])} kN; "
            f"F<sub>c</sub> = {_formatar_decimal_viga(ef['F_c_kN'])} kN"
            + (f"; F<sub>sc</sub> = {_formatar_decimal_viga(ef['F_sc_kN'])} kN" if a["compressao_resistente"] else "")
            + f"; residual = {_formatar_decimal_viga(ef['residual_N_kN'])} kN"
        ),
    ))

    passos.append(_passo(
        "Estado das armaduras na secção fornecida",
        formula=r"\sigma_s=\min(E_s\varepsilon_s,f_{yd})",
        substituicao=(
            f"ε<sub>st</sub> = {_formatar_decimal_viga(ef['epsilon_st'] * 1000.0, 4)} ‰; "
            f"σ<sub>st</sub> = {_formatar_decimal_viga(ef['sigma_st_MPa'])} MPa"
            + (
                f"<br>ε<sub>sc</sub> = {_formatar_decimal_viga(ef['epsilon_sc'] * 1000.0, 4)} ‰; "
                f"σ<sub>sc</sub> = {_formatar_decimal_viga(ef['sigma_sc_MPa'])} MPa"
                if ef.get("epsilon_sc") is not None and a["compressao_resistente"] else ""
            )
        ),
    ))

    passos.append(_passo(
        "Momento resistente da secção fornecida",
        formula=r"M_{Rd}=\frac{F_c(d-0.4X)+F_{sc}(d-a\prime)}{100}",
        substituicao=(
            f"M<sub>Rd</sub> = {_formatar_decimal_viga(vf['M_Rd_kNm'])} kNm; "
            f"M<sub>Ed</sub> = {_formatar_decimal_viga(vf['M_Ed_kNm'])} kNm"
        ),
        resultado=("Verificação resistente satisfeita." if vf["verificacao_resistente"] else "Verificação resistente não satisfeita."),
    ))

    passos.append(_passo(
        "Síntese final",
        formula=r"M_{Ed}\leq M_{Rd}",
        substituicao=(
            f"utilização = {_formatar_decimal_viga(vf['utilizacao_pct'])} %; "
            f"X/d = {_formatar_decimal_viga(vf['xi'])}"
        ),
        resultado=(
            "A solução selecionada satisfaz o momento atuante e mantém coerência entre o dimensionamento, o detalhamento construtivo e a verificação resistente."
            if vf["verificacao_resistente"]
            else "A solução selecionada não satisfaz o momento atuante e deve ser revista."
        ),
    ))
    passos_verificados = _enriquecer_memoria_dimensionamento(resultado, passos)
    titulos_construtivos = {
        "Armaduras da secção",
        "Reequilíbrio da secção com as armaduras fornecidas",
        "Estado das armaduras na secção fornecida",
        "Momento resistente da secção fornecida",
        "Síntese final",
    }
    return (gerar_memoria_teorica_viga_sequencial(resultado)
            + [passo for passo in passos_verificados
               if passo["titulo"] in titulos_construtivos])


def gerar_diagrama_forcas_viga_dimensionada_svg(resultado):
    """Representa o equilíbrio com as forças da secção efetivamente fornecida.

    Adapta os resultados finais ao gerador comum, sem executar qualquer
    cálculo resistente e sem utilizar as áreas requeridas nesta representação.
    """
    if resultado.get("status") != "Sucesso" or "estado_resistente_final" not in resultado:
        return ""
    return gerar_diagrama_forcas_viga_momento_resistente_svg(
        _estado_para_diagramas_da_secao_fornecida(resultado)
    )


def preparar_apresentacao_dimensionamento_viga(resultado):
    """Acrescenta SVG e memória à solução já dimensionada e verificada."""
    if resultado.get("status") != "Sucesso":
        return resultado
    resultado["secao_deformacoes_svg"] = gerar_secao_deformacoes_viga_svg(resultado)
    resultado["desenho_svg"] = gerar_secao_viga_dimensionada_svg(resultado)
    resultado["diagrama_deformacoes_svg"] = gerar_diagrama_deformacoes_viga_dimensionada_svg(resultado)
    # Ambos os diagramas provêm do estado resistente fornecido e partilham
    # a mesma geometria e convenções da apresentação do momento resistente.
    resultado["diagrama_tensoes_svg"] = gerar_diagrama_tensoes_viga_dimensionada_svg(resultado)
    resultado["diagrama_forcas_svg"] = gerar_diagrama_forcas_viga_dimensionada_svg(resultado)
    resultado["graficos_materiais_svg"] = gerar_graficos_materiais_viga_dimensionada_svg(resultado)
    resultado["passos"] = gerar_memoria_calculo_viga_dimensionada(resultado)
    return preparar_verificacoes_finais_viga(resultado)


def preparar_apresentacao_teorica_viga(resultado):
    """Reconstitui gráficos da hipótese teórica, sem simular armaduras selecionadas.

    As forças resultam diretamente das áreas teóricas, das tensões e do eixo
    neutro previamente determinados. Não se resolve novamente o equilíbrio,
    não se escolhem varões e não se atribui um momento resistente fornecido.
    """
    if resultado.get("status") != "Parcial":
        return resultado
    e = resultado["entrada"]
    m = resultado["materiais"]
    st = resultado["solucao_teorica"]
    x = float(st["X_cm"])
    ast = float(st["Ast_req_cm2"])
    asc = float(st["Asc_req_cm2"])
    sigma_st = float(m["f_yd_MPa"])
    sigma_sc = float(st["sigma_sc_MPa"]) if asc > 1e-12 else None

    # Forças internas do modelo teórico, com as mesmas convenções de unidades
    # e os mesmos coeficientes do motor resistente da viga.
    fst = 0.1 * sigma_st * ast
    fsc = 0.1 * sigma_sc * asc if sigma_sc is not None else 0.0
    fc = 0.1 * VIGA_ETA_BLOCO * VIGA_LAMBDA_BLOCO * m["f_cd_MPa"] * e["b_cm"] * x
    estado = {
        "X_cm": x,
        "sigma_st_MPa": sigma_st,
        "sigma_sc_MPa": sigma_sc,
        "F_st_kN": fst,
        "F_sc_kN": fsc,
        "F_c_kN": fc,
        "residual_N_kN": fst - fsc - fc,
    }
    representacao = {
        "status": "Parcial",
        "visualizacao_teorica": True,
        "entrada": {
            **e,
            "Ast_cm2": ast,
            "Asc_cm2": asc,
        },
        "materiais": m,
        "estado_resistente": estado,
    }
    resultado["diagrama_tensoes_svg"] = gerar_diagrama_tensoes_viga_momento_resistente_svg(representacao)
    resultado["diagrama_forcas_svg"] = gerar_diagrama_forcas_viga_momento_resistente_svg(representacao)
    resultado["graficos_materiais_svg"] = gerar_graficos_materiais_svg(
        m["f_ck_MPa"], m["f_cd_MPa"], m["f_yd_MPa"],
        m["E_s_MPa"], m["epsilon_cu"], st["epsilon_st"],
        st.get("epsilon_sc") if asc > 1e-12 else None,
        estado_teorico=True,
    )
    resultado["secao_deformacoes_svg"] = gerar_secao_deformacoes_viga_svg(resultado)
    resultado["passos"] = gerar_memoria_teorica_viga_sequencial(resultado)
    return resultado


def preparar_dimensionamento_teorico(resultado):
    """Conclui a apresentação do dimensionamento da secção."""
    resultado["secao_deformacoes_svg"] = gerar_secao_deformacoes_viga_svg(resultado)
    resultado["passos"] = gerar_memoria_teorica_viga_sequencial(resultado)
    resultado["status"] = "Parcial"
    resultado["mensagem"] = (
        "Dimensionamento da viga concluído. "
        "Áreas de armadura requeridas determinadas."
    )
    return preparar_verificacoes_finais_viga(resultado)





# ==============================================================================
# DESENVOLVIMENTO NUMÉRICO DAS MEMÓRIAS DE CÁLCULO DA VIGA
# ==============================================================================


def _linhas_numericas_viga(*linhas):
    """Organiza a substituição numérica, mantendo os valores sem arredondar no motor."""
    return "<br>".join(linha for linha in linhas if linha)


def _acrescentar_detalhe_numerico_viga(passos, detalhes):
    """Apresenta cada etapa por título, fórmula e uma única resolução numérica.

    A resolução desenvolvida substitui a síntese provisória do passo, em vez
    de repetir os mesmos resultados e valores numa segunda secção. Os valores
    utilizados são os que já constam do estado calculado pelo motor resistente.
    """
    for passo in passos:
        detalhe = detalhes.get(passo["titulo"])
        if detalhe:
            passo["calculo"] = detalhe
    return passos


def _expressao_barras_viga(solucao):
    """Explicita a conversão de diâmetros em milímetros para área em cm²."""
    from collections import Counter
    barras = solucao.get("barras", []) if solucao else []
    parcelas = [
        f"{quantidade} × π × {diametro:g}² / 400"
        for diametro, quantidade in sorted(Counter(barras).items())
    ]
    return " + ".join(parcelas) if parcelas else "0"


def _enriquecer_memoria_dimensionamento(resultado, passos):
    """Detalha a origem de cada resultado do dimensionamento, sem novo dimensionamento."""
    e = resultado["entrada"]
    m = resultado["materiais"]
    l = resultado["limites"]
    st = resultado["solucao_teorica"]
    arm = resultado["armaduras_fornecidas"]
    est = resultado["estado_resistente_final"]
    ver = resultado["verificacao_final"]
    pc = resultado["parametros_construtivos"]
    n = _formatar_decimal_viga
    b, h, d, a = e["b_cm"], e["h_cm"], e["d_cm"], e["a_cm"]
    fcd, fyd, fyk = m["f_cd_MPa"], m["f_yd_MPa"], e["f_yk_MPa"]
    xlim, zlim, mlim = l["X_lim_cm"], l["z_lim_cm"], l["M_lim_kNm"]
    med = e["M_Ed_kNm"]
    fctm = m["f_ctm_MPa"]
    eta, lam = VIGA_ETA_BLOCO, VIGA_LAMBDA_BLOCO
    gamma_c, gamma_s = VIGA_GAMMA_C, VIGA_GAMMA_S
    detalhes = {
        "Resistências de cálculo dos materiais": _linhas_numericas_viga(
            f"f<sub>cd</sub> = {n(e['alpha_cc'])} × {n(e['f_ck_MPa'])} / {n(gamma_c)} = {n(fcd)} MPa",
            f"f<sub>yd</sub> = {n(fyk)} / {n(gamma_s)} = {n(fyd)} MPa",
            f"ε<sub>yd</sub> = ({n(fyd)} / {n(m['E_s_MPa'])}) × 1000 = {n(m['epsilon_yd']*1000,4)} ‰",
        ),
        "Limites de armadura longitudinal": _linhas_numericas_viga(
            f"f<sub>ctm</sub> = 0,30 × {n(e['f_ck_MPa'])}^(2/3) = {n(fctm)} MPa",
            f"A<sub>s,min</sub> = 0,26 × {n(b)} × {n(d)} × máx({n(fctm)}/{n(fyk)}; 1/200) = {n(l['As_min_cm2'])} cm²",
            f"A<sub>s,max</sub> = 0,04 × {n(b)} × {n(h)} = {n(l['As_max_cm2'])} cm²",
        ),
        "Limite do domínio de dimensionamento": _linhas_numericas_viga(
            f"X<sub>lim</sub> = 0,45 × {n(d)} = {n(xlim)} cm",
            f"z<sub>lim</sub> = {n(d)} − 0,4 × {n(xlim)} = {n(zlim)} cm",
            f"M<sub>lim</sub> = 0,001 × {n(eta)} × {n(lam)} × {n(fcd)} × {n(b)} × {n(xlim)} × {n(zlim)} = {n(mlim)} kNm",
        ),
        "Classificação da secção": _linhas_numericas_viga(
            f"M<sub>Ed</sub> = {n(med)} kNm; M<sub>lim</sub> = {n(mlim)} kNm",
            "O momento atuante não ultrapassa a capacidade limite do betão comprimido."
            if resultado["tipo_secao"] == "simplesmente_armada"
            else f"Excesso de momento = {n(med)} − {n(mlim)} = {n(med-mlim)} kNm",
        ),
        "Compatibilidade da armadura tracionada": _linhas_numericas_viga(
            f"ε<sub>st</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(d)}/{n(st['X_cm'])} − 1) = {n(st['epsilon_st']*1000,4)} ‰",
            f"ε<sub>st</sub> = {n(st['epsilon_st']*1000,4)} ‰ ≥ ε<sub>yd</sub> = {n(m['epsilon_yd']*1000,4)} ‰",
        ),
        "Armaduras da secção": _linhas_numericas_viga(
            f"A<sub>st,prov</sub> = {_expressao_barras_viga(arm['tracao'])} = {n(arm['Ast_prov_cm2'])} cm²",
            f"A<sub>st,prov</sub> = {n(arm['Ast_prov_cm2'])} ≥ A<sub>st,req</sub> = {n(st['Ast_req_cm2'])} cm²",
            f"A<sub>superior</sub> = {_expressao_barras_viga(arm['superior'])} = {n(arm['superior']['area_total_cm2'])} cm²",
            (f"A<sub>sc,prov</sub> = {n(arm['Asc_prov_cm2'])} ≥ A<sub>sc,req</sub> = {n(st['Asc_req_cm2'])} cm²"
             if arm['compressao_resistente'] else "A armadura superior tem função de montagem e não participa no equilíbrio resistente."),
            f"Recobrimento = {n(pc['c_nom_cm'])} cm; estribo = {n(pc['phi_estribo_mm'])} mm; agregado = {n(pc['dg_mm'])} mm",
        ),
        "Reequilíbrio da secção com as armaduras fornecidas": _linhas_numericas_viga(
            "Tensões em kN/cm² (convertidas de MPa); áreas em cm².",
            f"F<sub>st</sub> ≈ {n(.1*est['sigma_st_MPa'],4)} × {n(arm['Ast_prov_cm2'])} ≈ {n(est['F_st_kN'])} kN",
            f"F<sub>c</sub> ≈ {n(eta)} × {n(lam)} × {n(.1*fcd,4)} × {n(b)} × {n(est['X_cm'])} ≈ {n(est['F_c_kN'])} kN",
            (f"F<sub>sc</sub> ≈ {n(.1*est['sigma_sc_MPa'],4)} × {n(arm['Asc_prov_cm2'])} ≈ {n(est['F_sc_kN'])} kN"
             if arm['compressao_resistente'] else "F<sub>sc</sub> = 0,00 kN, pois a armadura superior é apenas construtiva."),
            f"Residual ≈ {n(est['F_st_kN'])} − {n(est['F_sc_kN'])} − {n(est['F_c_kN'])} ≈ {n(est['residual_N_kN'])} kN",
        ),
        "Estado das armaduras na secção fornecida": _linhas_numericas_viga(
            f"ε<sub>st</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(d)}/{n(est['X_cm'])} − 1) = {n(est['epsilon_st']*1000,4)} ‰",
            f"σ<sub>st</sub> = mín({n(m['E_s_MPa'])} × {n(est['epsilon_st']*1000,4)} / 1000; {n(fyd)}) = {n(est['sigma_st_MPa'])} MPa",
            (f"ε<sub>sc</sub> = {n(m['epsilon_cu']*1000,4)} × (1 − {n(a)}/{n(est['X_cm'])}) = {n(est['epsilon_sc']*1000,4)} ‰"
             if arm['compressao_resistente'] else ""),
            (f"σ<sub>sc</sub> = mín({n(m['E_s_MPa'])} × {n(est['epsilon_sc']*1000,4)} / 1000; {n(fyd)}) = {n(est['sigma_sc_MPa'])} MPa"
             if arm['compressao_resistente'] else ""),
        ),
        "Momento resistente da secção fornecida": _linhas_numericas_viga(
            f"z = {n(d)} − 0,4 × {n(est['X_cm'])} = {n(d - 0.4*est['X_cm'])} cm",
            (f"M<sub>Rd</sub> = [{n(est['F_c_kN'])} × ({n(d)} − 0,4 × {n(est['X_cm'])})"
             + (f" + {n(est['F_sc_kN'])} × ({n(d)} − {n(a)})" if arm['compressao_resistente'] else "")
             + f"] / 100 = {n(ver['M_Rd_kNm'])} kNm"),
        ),
        "Síntese final": _linhas_numericas_viga(
            f"η = 100 × {n(med)} / {n(ver['M_Rd_kNm'])} = {n(ver['utilizacao_pct'])} %",
            f"X/d = {n(est['X_cm'])}/{n(d)} = {n(ver['xi'])}",
            f"M<sub>Ed</sub> = {n(med)} kNm {'≤' if ver['verificacao_resistente'] else '>'} M<sub>Rd</sub> = {n(ver['M_Rd_kNm'])} kNm",
        ),
    }
    if resultado["tipo_secao"] == "simplesmente_armada":
        qa = 0.5 * fyd * fyd / (b * fcd)
        qb = -fyd * d
        qc = 1000.0 * med
        disc = max(0.0, qb*qb - 4.0*qa*qc)
        detalhes["Área requerida da armadura tracionada"] = _linhas_numericas_viga(
            f"A = 0,5 × {n(fyd)}² / ({n(b)} × {n(fcd)}) = {n(qa)}",
            f"B = −{n(fyd)} × {n(d)} = {n(qb)}; C = 1000 × {n(med)} = {n(qc)}",
            f"Δ = B² − 4AC = {n(disc)}",
            f"A<sub>st,calc</sub> = [−B − √Δ] / (2A) = {n(st['Ast_calc_cm2'])} cm² (raiz fisicamente admissível)",
            f"A<sub>st,req</sub> = máx({n(st['Ast_calc_cm2'])}; {n(l['As_min_cm2'])}) = {n(st['Ast_req_cm2'])} cm²",
            f"X = {n(st['Ast_req_cm2'])} × {n(fyd)} / (0,8 × {n(b)} × {n(fcd)}) = {n(st['X_cm'])} cm",
        )
    else:
        detalhes["Compatibilidade da armadura comprimida"] = _linhas_numericas_viga(
            f"a = h − d = {n(h)} − {n(d)} = {n(h-d)} cm; a′ = {n(a)} cm",
            f"ε<sub>sc</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(xlim)} − {n(a)}) / {n(xlim)} = {n(st['epsilon_sc']*1000,4)} ‰",
            f"σ<sub>sc</sub> = mín({n(m['E_s_MPa'])} × {n(st['epsilon_sc']*1000,4)} / 1000; {n(fyd)}) = {n(st['sigma_sc_MPa'])} MPa",
        )
        detalhes["Áreas de armadura requeridas"] = _linhas_numericas_viga(
            f"A<sub>sc,req</sub> = 1000 × ({n(med)} − {n(mlim)}) / [({n(d)} − {n(a)}) × {n(st['sigma_sc_MPa'])}] = {n(st['Asc_req_cm2'])} cm²",
            f"A<sub>st,req</sub> = 1000 × {n(mlim)} / ({n(zlim)} × {n(fyd)}) + {n(st['Asc_req_cm2'])} × {n(st['sigma_sc_MPa'])} / {n(fyd)} = {n(st['Ast_req_cm2'])} cm²",
            f"A<sub>s,req</sub> = {n(st['Ast_req_cm2'])} + {n(st['Asc_req_cm2'])} = {n(st['As_total_req_cm2'])} cm²",
        )
    return _acrescentar_detalhe_numerico_viga(passos, detalhes)


def _enriquecer_memoria_momento_resistente(resultado, passos):
    """Explicita os cálculos em todas as etapas da resistência de uma secção dada."""
    e, m = resultado["entrada"], resultado["materiais"]
    st, ver = resultado["estado_resistente"], resultado["verificacoes"]
    n = _formatar_decimal_viga
    b, h, d, a = e["b_cm"], e["h_cm"], e["d_cm"], e["a_cm"]
    ast, asc = e["Ast_cm2"], e["Asc_cm2"]
    fcd, fyd, fyk = m["f_cd_MPa"], m["f_yd_MPa"], e["f_yk_MPa"]
    eta, lam = VIGA_ETA_BLOCO, VIGA_LAMBDA_BLOCO
    detalhes = {
        "Resistências de cálculo dos materiais": _linhas_numericas_viga(
            f"f<sub>cd</sub> = {n(e['alpha_cc'])} × {n(e['f_ck_MPa'])} / {n(VIGA_GAMMA_C)} = {n(fcd)} MPa",
            f"f<sub>yd</sub> = {n(fyk)} / {n(VIGA_GAMMA_S)} = {n(fyd)} MPa",
            f"ε<sub>yd</sub> = ({n(fyd)} / {n(m['E_s_MPa'])}) × 1000 = {n(m['epsilon_yd']*1000,4)} ‰",
        ),
        "Caracterização da secção armada": _linhas_numericas_viga(
            f"b = {n(b)} cm; h = {n(h)} cm; d = {n(d)} cm",
            f"A<sub>st</sub> = {n(ast)} cm² {'> 0' if ast > 0 else '≤ 0'}; A<sub>sc</sub> = {n(asc)} cm² {'≥ 0' if asc >= 0 else '< 0'}",
            f"a′ = {n(a)} cm; a = {n(h-d)} cm" if asc>0 else "Apenas armadura tracionada contabilizada no modelo resistente.",
        ),
        "Compatibilidade de deformações no estado resistente": _linhas_numericas_viga(
            f"ε<sub>st</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(d)} / {n(st['X_cm'])} − 1) = {n(st['epsilon_st']*1000,4)} ‰",
            (f"ε<sub>sc</sub> = {n(m['epsilon_cu']*1000,4)} × (1 − {n(a)} / {n(st['X_cm'])}) = {n(st['epsilon_sc']*1000,4)} ‰" if asc>0 else ""),
        ),
        "Tensões efetivas nas armaduras": _linhas_numericas_viga(
            f"σ<sub>st</sub> = mín({n(m['E_s_MPa'])} × {n(st['epsilon_st']*1000,4)} / 1000; {n(fyd)}) = {n(st['sigma_st_MPa'])} MPa",
            (f"σ<sub>sc</sub> = mín({n(m['E_s_MPa'])} × {n(st['epsilon_sc']*1000,4)} / 1000; {n(fyd)}) = {n(st['sigma_sc_MPa'])} MPa" if asc>0 else ""),
        ),
        "Equilíbrio das forças internas": _linhas_numericas_viga(
            "Tensões em kN/cm² (convertidas de MPa); áreas em cm².",
            f"F<sub>st</sub> ≈ {n(.1*st['sigma_st_MPa'],4)} × {n(ast)} ≈ {n(st['F_st_kN'])} kN",
            f"F<sub>c</sub> ≈ {n(eta)} × {n(lam)} × {n(.1*fcd,4)} × {n(b)} × {n(st['X_cm'])} ≈ {n(st['F_c_kN'])} kN",
            (f"F<sub>sc</sub> ≈ {n(.1*st['sigma_sc_MPa'],4)} × {n(asc)} ≈ {n(st['F_sc_kN'])} kN" if asc>0 else "F<sub>sc</sub> = 0,00 kN"),
            f"Residual ≈ {n(st['F_st_kN'])} − {n(st['F_sc_kN'])} − {n(st['F_c_kN'])} ≈ {n(st['residual_N_kN'])} kN",
        ),
        "Momento resistente da secção": _linhas_numericas_viga(
            f"z = {n(d)} − 0,4 × {n(st['X_cm'])} = {n(st['z_cm'])} cm",
            (f"M<sub>Rd</sub> = [{n(st['F_c_kN'])} × ({n(d)} − 0,4 × {n(st['X_cm'])})"
             + (f" + {n(st['F_sc_kN'])} × ({n(d)} − {n(a)})" if asc>0 else "")
             + f"] / 100 = {n(st['M_Rd_kNm'])} kNm"),
        ),
        "Verificação informativa da ductilidade": _linhas_numericas_viga(
            f"X/d = {n(st['X_cm'])} / {n(d)} = {n(st['xi'])}",
            f"{n(st['xi'])} {'≤' if ver['verificacao_ductilidade'] else '>'} 0,45; condição informativa para uma secção existente.",
        ),
        "Verificação dos limites de armadura": _linhas_numericas_viga(
            f"f<sub>ctm</sub> = 0,30 × {n(e['f_ck_MPa'])}^(2/3) = {n(m['f_ctm_MPa'])} MPa",
            f"A<sub>s,min</sub> = 0,26 × {n(b)} × {n(d)} × máx({n(m['f_ctm_MPa'])} / {n(fyk)}; 1/200) = {n(ver['As_min_cm2'])} cm²",
            f"A<sub>s,max</sub> = 0,04 × {n(b)} × {n(h)} = {n(ver['As_max_cm2'])} cm²",
            f"Mínimo: {n(ast)} {'≥' if ver['armadura_minima_satisfeita'] else '<'} {n(ver['As_min_cm2'])} cm²; máximo: {n(ast+asc)} {'≤' if ver['armadura_maxima_satisfeita'] else '>'} {n(ver['As_max_cm2'])} cm²",
        ),
        "Síntese final": _linhas_numericas_viga(
            f"F<sub>st</sub> = {n(st['F_st_kN'])}; F<sub>c</sub> + F<sub>sc</sub> = {n(st['F_c_kN'])} + {n(st['F_sc_kN'])} = {n(st['F_c_kN']+st['F_sc_kN'])} kN",
            f"M<sub>Rd</sub> = {n(st['M_Rd_kNm'])} kNm",
        ),
    }
    # A hipótese inicial é descrita da mesma forma em todos os ramos.
    simples = asc <= 1e-12
    x_hip = (ast if simples else ast - asc) * fyd / (eta * lam * b * fcd)
    geometria_valida = 0.0 < x_hip < d if simples else a < x_hip < d
    linhas_hip = [
        (f"X<sub>hip</sub> = {n(ast)} × {n(fyd)} / ({n(eta)} × {n(lam)} × {n(b)} × {n(fcd)}) = {n(x_hip)} cm"
         if simples else
         f"X<sub>hip</sub> = ({n(ast)} − {n(asc)}) × {n(fyd)} / ({n(eta)} × {n(lam)} × {n(b)} × {n(fcd)}) = {n(x_hip)} cm"),
    ]
    if geometria_valida:
        eps_st_hip = m["epsilon_cu"] * (d/x_hip - 1.0)
        linhas_hip.append(
            f"ε<sub>st,hip</sub> = {n(m['epsilon_cu']*1000,4)} × ({n(d)} / {n(x_hip)} − 1) = {n(eps_st_hip*1000,4)} ‰"
        )
        linhas_hip.append(
            f"ε<sub>st,hip</sub> {'≥' if eps_st_hip + 1e-12 >= m['epsilon_yd'] else '<'} ε<sub>yd</sub> = {n(m['epsilon_yd']*1000,4)} ‰"
        )
        if not simples:
            eps_sc_hip = m["epsilon_cu"] * (1.0-a/x_hip)
            linhas_hip.append(
                f"ε<sub>sc,hip</sub> = {n(m['epsilon_cu']*1000,4)} × (1 − {n(a)} / {n(x_hip)}) = {n(eps_sc_hip*1000,4)} ‰"
            )
            linhas_hip.append(
                f"ε<sub>sc,hip</sub> {'≥' if eps_sc_hip + 1e-12 >= m['epsilon_yd'] else '<'} ε<sub>yd</sub> = {n(m['epsilon_yd']*1000,4)} ‰"
            )
    else:
        dominio = "0 < X < d" if simples else "a′ < X < d"
        linhas_hip.append(
            f"X<sub>hip</sub> não satisfaz a condição geométrica {dominio}; a hipótese de cedência é rejeitada."
        )
    aceite = resultado["ramo_resistente"] in (
        "aco_tracionado_em_cedencia", "ambas_armaduras_em_cedencia"
    )
    linhas_hip.append(
        "Conclusão: hipótese de cedência confirmada."
        if aceite else "Conclusão: hipótese de cedência rejeitada; é necessário considerar as tensões efetivas."
    )
    detalhes["Hipótese inicial de cedência e sua verificação"] = _linhas_numericas_viga(*linhas_hip)

    # Após verificar a hipótese, resolve-se sempre a mesma condição de equilíbrio.
    linhas_equilibrio = []
    if aceite:
        linhas_equilibrio.append(
            f"Hipótese confirmada: X = X<sub>hip</sub> = {n(st['X_cm'])} cm."
        )
    elif simples:
        zeta = m["E_s_MPa"] * ast * m["epsilon_cu"]
        disc = zeta*zeta + 3.2*b*fcd*zeta*d
        linhas_equilibrio += [
            "A armadura tracionada está em regime elástico; substitui-se a tensão efetiva na condição de equilíbrio.",
            f"ζ = {n(m['E_s_MPa'])} × {n(ast)} × {n(m['epsilon_cu']*1000,4)} / 1000 = {n(zeta)}",
            f"0,8 × {n(b)} × {n(fcd)} × X² + {n(zeta)} × X − {n(zeta)} × {n(d)} = 0",
            f"Δ = ζ² + 3,2 × {n(b)} × {n(fcd)} × ζ × {n(d)} = {n(disc)}",
            f"X = [−ζ + √Δ] / (1,6 × {n(b)} × {n(fcd)}) = {n(st['X_cm'])} cm",
        ]
    else:
        linhas_equilibrio += [
            "A hipótese foi rejeitada; as tensões das armaduras são obtidas da compatibilidade em cada posição X.",
            "Tensões do aço em kN/cm²: σ = mín(Eₛ|ε|; fyd), após conversão de MPa.",
            f"F<sub>st</sub>(X) = {n(ast)} × mín[{n(.1*m['E_s_MPa'])} × {n(m['epsilon_cu']*1000,4)} / 1000 × ({n(d)} / X − 1); {n(.1*fyd,4)}]",
            f"F<sub>sc</sub>(X) = {n(asc)} × mín[{n(.1*m['E_s_MPa'])} × {n(m['epsilon_cu']*1000,4)} / 1000 × (1 − {n(a)} / X); {n(.1*fyd,4)}]",
            f"F<sub>c</sub>(X) = {n(eta)} × {n(lam)} × {n(.1*fcd,4)} × {n(b)} × X",
            f"F<sub>st</sub>(X) − F<sub>sc</sub>(X) − F<sub>c</sub>(X) = 0 → X = {n(st['X_cm'],4)} cm",
        ]
    linhas_equilibrio += [
        f"F<sub>st</sub> = {n(st['F_st_kN'])} kN; F<sub>sc</sub> = {n(st['F_sc_kN'])} kN; F<sub>c</sub> = {n(st['F_c_kN'])} kN",
        f"Residual ≈ {n(st['F_st_kN'])} − {n(st['F_sc_kN'])} − {n(st['F_c_kN'])} ≈ {n(st['residual_N_kN'])} kN",
    ]
    detalhes["Determinação do eixo neutro pelo equilíbrio"] = _linhas_numericas_viga(*linhas_equilibrio)
    if ver["M_Ed_fornecido"]:
        med = e["M_Ed_kNm"]
        detalhes["Comparação com o momento atuante"] = _linhas_numericas_viga(
            f"M<sub>Ed</sub> = {n(med)} kNm; M<sub>Rd</sub> = {n(st['M_Rd_kNm'])} kNm",
            f"η = 100 × {n(med)} / {n(st['M_Rd_kNm'])} = {n(ver['utilizacao_pct'])} %",
            f"{n(med)} {'≤' if ver['verificacao_resistente'] else '>'} {n(st['M_Rd_kNm'])} kNm",
        )
    else:
        detalhes["Comparação com o momento atuante"] = (
            "M<sub>Ed</sub> = não fornecido; o resultado representa somente a capacidade resistente da secção existente."
        )
    return _acrescentar_detalhe_numerico_viga(passos, detalhes)


def gerar_secao_deformacoes_viga_svg(resultado):
    """Representa a geometria e as deformações já determinadas pelo motor.

    O desenho distingue a solução teórica da verificação da secção fornecida.
    A ausência de varões selecionados nunca é representada como aprovação.
    """
    from .secao_deformacoes_service import gerar_secao_deformacoes_svg

    entrada = resultado["entrada"]
    modo_resistente = resultado.get("modo_calculo") == "momento_resistente" or (
        resultado.get("tipo_calculo") == "momento_resistente_viga_flexao_simples"
    )
    if modo_resistente:
        estado = resultado["estado_resistente"]
        inferior = entrada.get("Ast_cm2")
        superior = entrada.get("Asc_cm2") or None
        legenda = "Secção existente — áreas de armadura fornecidas"
        camadas = None
    elif "estado_resistente_final" in resultado and "armaduras_fornecidas" in resultado:
        estado = resultado["estado_resistente_final"]
        fornecidas = resultado["armaduras_fornecidas"]
        inferior = fornecidas["Ast_prov_cm2"]
        superior = (fornecidas["Asc_prov_cm2"]
                    if fornecidas.get("compressao_resistente")
                    else fornecidas["superior"]["area_total_cm2"])
        camadas = {
            "inferior": fornecidas["tracao"],
            "superior": fornecidas["superior"],
        }
        legenda = "Secção fornecida — resistência verificada"
    else:
        estado = resultado["solucao_teorica"]
        inferior = estado["Ast_req_cm2"]
        superior = estado["Asc_req_cm2"] or None
        camadas = None
        legenda = "Dimensionamento — áreas de armadura requeridas"

    return gerar_secao_deformacoes_svg(
        b_cm=entrada["b_cm"],
        h_cm=entrada["h_cm"],
        d_cm=entrada["d_cm"],
        a_cm=(entrada["a_cm"] if superior is not None and superior > 0 else None),
        X_cm=estado["X_cm"],
        eps_cu=resultado["materiais"]["epsilon_cu"],
        eps_st=estado["epsilon_st"],
        eps_sc=(-abs(estado["epsilon_sc"])
                if estado.get("epsilon_sc") is not None and superior is not None
                else None),
        area_inferior_cm2=inferior,
        area_superior_cm2=superior,
        designacao_inferior="A_st,req" if not modo_resistente and camadas is None else "A_st",
        designacao_superior=(
            "Montagem (não resistente)"
            if camadas is not None and not resultado["armaduras_fornecidas"].get("compressao_resistente")
            else "A_sc,req" if not modo_resistente and camadas is None else "A_sc"
        ),
        legenda=legenda,
        camadas=camadas,
    )
