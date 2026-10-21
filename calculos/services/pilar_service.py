# calculos/services/pilar_service.py
# Motor de cálculo do pilar em flexão composta com compressão.
import math

# ==============================================================================
# UTILITÁRIOS
# ==============================================================================

def _passo(titulo, formula=None, calculo=None):
    """Cria uma etapa estruturada da memória de cálculo."""
    passo = {"titulo": titulo}
    if formula:
        passo["formula"] = formula
    if calculo:
        passo["calculo"] = calculo
    return passo


def _html_substituicao(*linhas):
    """Agrupa linhas de substituição numérica para a memória de cálculo."""
    return "<br>".join(str(linha) for linha in linhas)


# ==============================================================================
# MOTOR DE FLEXÃO COMPOSTA COM COMPRESSÃO
# ==============================================================================
#
# Este módulo resolve o dimensionamento de uma secção retangular submetida a
# esforço normal de compressão e momento fletor, considerando duas armaduras
# longitudinais concentradas nas cotas a e d. O cálculo é desenvolvido por
# compatibilidade de deformações e equilíbrio das forças e dos momentos
# para determinar as áreas longitudinais requeridas.
#
# Unidades internas deste motor:
#   geometria: cm
#   esforços:  kN e kNm
#   tensões:   MPa
#   áreas:     cm²
#
# Conversão usada: 1 MPa = 0,1 kN/cm².

PILAR_EPSILON_CU3 = 3.5e-3
PILAR_EPSILON_C3 = 1.75e-3  # Extensão do modelo bilinear exibido nos gráficos
PILAR_GAMMA_C = 1.50
PILAR_GAMMA_S = 1.15
PILAR_E_S_MPA = 200000.0
PILAR_LAMBDA_BLOCO = 0.80
PILAR_ETA_BLOCO = 1.00

PILAR_TOL_X_CM = 1e-8
PILAR_TOL_AREA_CM2 = 1e-8
PILAR_TOL_DENOM = 1e-12
PILAR_TOL_FORCA_KN = 1e-7
PILAR_TOL_MOMENTO_KNM = 1e-7
PILAR_MAX_ITER = 160
PILAR_SCAN_POR_INTERVALO = 180


def _fmt_pt2(valor):
    """Formata grandezas correntes com duas casas decimais.

    O arredondamento é exclusivamente tipográfico. Os cálculos estruturais
    mantêm sempre a precisão integral dos valores em ponto flutuante.
    """
    numero = float(valor)
    if abs(numero) < 0.005:
        numero = 0.0
    return f"{numero:.2f}".replace(".", ",")


def _fmt_eps4(valor):
    """Formata extensões com quatro casas decimais para preservar legibilidade.

    As extensões ε_yd, ε_cu3, ε_sc e ε_st conservam quatro casas decimais na
    apresentação, por serem grandezas de pequena ordem de magnitude.
    """
    numero = float(valor)
    if abs(numero) < 0.00005:
        numero = 0.0
    return f"{numero:.4f}".replace(".", ",")


def _rotulo_origem_solucao(origem):
    """Converte o identificador numérico interno numa descrição legível."""
    rotulos = {
        "cedencia_armadura_oposta": "Transição de cedência da armadura da face oposta",
        "cedencia_armadura_superior": "Transição de cedência da armadura da face comprimida",
        "fronteira_Asc_zero": "Fronteira com área resistente nula na face comprimida",
        "fronteira_Ast_zero": "Fronteira com área resistente nula na face oposta",
        "minimo_interior": "Mínimo interior da área longitudinal total",
        "varredura": "Candidato localizado na pesquisa numérica",
        "ponto_especial": "Ponto de mudança de ramo constitutivo",
        "bissecao_equilibrio_axial": "Raiz refinada do equilíbrio axial",
    }
    return rotulos.get(origem, "Solução obtida pela pesquisa numérica")


def _validar_entradas_flexao_composta(
    b_cm,
    h_cm,
    d_cm,
    a_cm,
    N_Ed_kN,
    M_Ed_kNm,
    f_ck_MPa,
    f_yk_MPa,
    alpha_cc,
):
    """Valida o domínio geométrico, resistente e numérico do modelo de cálculo."""
    valores = (
        b_cm, h_cm, d_cm, a_cm, N_Ed_kN, M_Ed_kNm,
        f_ck_MPa, f_yk_MPa, alpha_cc,
    )
    if not all(math.isfinite(float(v)) for v in valores):
        raise ValueError("Todos os dados de entrada do pilar devem ser valores finitos.")

    if b_cm <= 0 or h_cm <= 0:
        raise ValueError("As dimensões b e h da secção devem ser superiores a zero.")
    if not (0 < a_cm < d_cm < h_cm):
        raise ValueError("A geometria deve satisfazer 0 < a < d < h.")
    if N_Ed_kN <= 0:
        raise ValueError(
            "O esforço normal N_Ed deve ser superior a zero no módulo de flexão composta com compressão."
        )
    if M_Ed_kNm < 0:
        raise ValueError("M_Ed deve ser introduzido como magnitude não negativa.")
    if not (0 < f_ck_MPa <= 50):
        raise ValueError("O modelo implementado está limitado a classes de betão com fck ≤ 50 MPa.")
    if f_yk_MPa <= 0:
        raise ValueError("A resistência característica do aço fyk deve ser superior a zero.")
    if not (0.80 <= alpha_cc <= 1.00):
        raise ValueError("O coeficiente αcc deve estar compreendido entre 0,80 e 1,00.")


def _calcular_materiais_flexao_composta(f_ck_MPa, f_yk_MPa, alpha_cc):
    # Resistência de cálculo do betão: reduz a resistência característica pelo
    # coeficiente parcial de segurança e pelo coeficiente de efeitos de longa duração.
    f_cd = alpha_cc * f_ck_MPa / PILAR_GAMMA_C

    # Resistência de cálculo do aço: converte a resistência característica no
    # valor de cálculo utilizado nas verificações em estado limite último.
    f_yd = f_yk_MPa / PILAR_GAMMA_S

    # Extensão de cedência do aço: estabelece a transição entre o ramo elástico
    # e o patamar plástico da lei constitutiva idealizada.
    epsilon_yd = f_yd / PILAR_E_S_MPA
    return {
        "f_cd_MPa": f_cd,
        "f_yd_MPa": f_yd,
        "epsilon_yd": epsilon_yd,
        "epsilon_cu3": PILAR_EPSILON_CU3,
        "E_s_MPa": PILAR_E_S_MPA,
    }


def _tensao_aco_flexao_composta(epsilon_s, f_yd_MPa):
    """Avalia a tensão do aço segundo uma lei elastoplástica idealizada."""
    # Relação elástica tensão-extensão do aço: determina a tensão enquanto a
    # extensão permanecer abaixo do valor correspondente ao início da cedência.
    sigma_elastica = PILAR_E_S_MPA * abs(epsilon_s)

    # Limitação pela tensão de cálculo: representa o patamar plástico e impede
    # que a tensão de projeto ultrapasse a resistência de cálculo do aço.
    sigma_abs = min(sigma_elastica, f_yd_MPa)
    return {
        "sigma_abs_MPa": sigma_abs,
        "em_cedencia": sigma_elastica >= f_yd_MPa - 1e-10,
    }


def _avaliar_candidato_x_flexao_composta(
    X_cm,
    *,
    b_cm,
    h_cm,
    d_cm,
    a_cm,
    N_Ed_kN,
    M_Ed_kNm,
    f_ck_MPa,
    f_yk_MPa,
    alpha_cc=1.0,
    validar_entradas=True,
):
    """Avalia um valor concreto da profundidade do eixo neutro.

    A função devolve também candidatos com Asc ou Ast negativos, marcando-os
    como não admissíveis. Esta opção permite localizar numericamente a fronteira
    Asc = 0 e distinguir uma solução sem necessidade resistente de armadura na
    face comprimida de uma solução matematicamente inválida.
    """
    if validar_entradas:
        _validar_entradas_flexao_composta(
            b_cm, h_cm, d_cm, a_cm, N_Ed_kN, M_Ed_kNm,
            f_ck_MPa, f_yk_MPa, alpha_cc,
        )

    X_cm = float(X_cm)
    if not math.isfinite(X_cm):
        return {"valido_matematico": False, "admissivel": False, "X_cm": X_cm, "motivo": "X_nao_finito"}
    if X_cm <= a_cm + PILAR_TOL_X_CM or X_cm >= h_cm - PILAR_TOL_X_CM:
        return {"valido_matematico": False, "admissivel": False, "X_cm": X_cm, "motivo": "X_fora_do_dominio"}
    if abs(X_cm - d_cm) <= PILAR_TOL_X_CM:
        return {"valido_matematico": False, "admissivel": False, "X_cm": X_cm, "motivo": "X_igual_d"}

    materiais = _calcular_materiais_flexao_composta(f_ck_MPa, f_yk_MPa, alpha_cc)
    f_cd = materiais["f_cd_MPa"]
    f_yd = materiais["f_yd_MPa"]

    # Excentricidade da resultante axial: transforma a relação entre momento
    # fletor e esforço normal numa distância geométrica medida em centímetros,
    # utilizada posteriormente no equilíbrio de momentos da secção.
    e_cm = 100.0 * M_Ed_kNm / N_Ed_kN

    # Compatibilidade de deformações: a hipótese de secções planas permite obter
    # as extensões das duas armaduras a partir da posição do eixo neutro.
    epsilon_sc = PILAR_EPSILON_CU3 * (1.0 - a_cm / X_cm)
    epsilon_st = PILAR_EPSILON_CU3 * (d_cm / X_cm - 1.0)

    aco_sc = _tensao_aco_flexao_composta(epsilon_sc, f_yd)
    aco_st = _tensao_aco_flexao_composta(epsilon_st, f_yd)
    sigma_sc = aco_sc["sigma_abs_MPa"]
    sigma_st = aco_st["sigma_abs_MPa"]

    # Correção da tensão da armadura comprimida: desconta a parcela de betão
    # substituída pela área de aço para evitar a sua contabilização em duplicado.
    sigma_sc_corr = sigma_sc - f_cd

    # Bloco retangular equivalente de compressão: determina a altura efetiva,
    # a posição da resultante e a força resistente desenvolvida pelo betão.
    altura_bloco_cm = PILAR_LAMBDA_BLOCO * X_cm
    y_Fc_cm = 0.5 * altura_bloco_cm
    F_c_kN = 0.1 * PILAR_ETA_BLOCO * f_cd * b_cm * altura_bloco_cm

    # Equilíbrio de momentos em torno da armadura da face oposta: isola a área
    # necessária na face comprimida para equilibrar o momento das resultantes.
    numerador_Asc_kNcm = (
        N_Ed_kN * (e_cm + d_cm - h_cm / 2.0)
        - F_c_kN * (d_cm - y_Fc_cm)
    )
    denominador_Asc_kNcm_por_cm2 = 0.1 * sigma_sc_corr * (d_cm - a_cm)
    if abs(denominador_Asc_kNcm_por_cm2) <= PILAR_TOL_DENOM:
        return {
            "valido_matematico": False,
            "admissivel": False,
            "X_cm": X_cm,
            "motivo": "denominador_Asc_nulo",
            "sigma_sc_corr_MPa": sigma_sc_corr,
        }

    Asc_raw_cm2 = numerador_Asc_kNcm / denominador_Asc_kNcm_por_cm2
    F_sc_kN = 0.1 * sigma_sc_corr * Asc_raw_cm2

    # Convenção de sinais da armadura da face oposta: a contribuição é de
    # tração para X < d e de compressão para X > d.
    sinal_armadura_oposta = 1.0 if X_cm < d_cm else -1.0
    denominador_Ast_kN_por_cm2 = 0.1 * sinal_armadura_oposta * sigma_st
    if abs(denominador_Ast_kN_por_cm2) <= PILAR_TOL_DENOM:
        return {
            "valido_matematico": False,
            "admissivel": False,
            "X_cm": X_cm,
            "motivo": "denominador_Ast_nulo",
            "Asc_raw_cm2": Asc_raw_cm2,
        }

    # Equilíbrio axial resolvido em relação à área da face oposta: determina a
    # quantidade de aço necessária para completar o equilíbrio das forças normais.
    numerador_Ast_kN = F_c_kN + F_sc_kN - N_Ed_kN
    Ast_raw_cm2 = numerador_Ast_kN / denominador_Ast_kN_por_cm2

    if not all(math.isfinite(v) for v in (Asc_raw_cm2, Ast_raw_cm2)):
        return {
            "valido_matematico": False,
            "admissivel": False,
            "X_cm": X_cm,
            "motivo": "area_nao_finita",
        }

    # Normalização apenas de ruído numérico. Valores negativos reais permanecem
    # negativos e tornam o candidato não admissível.
    Asc_cm2 = 0.0 if abs(Asc_raw_cm2) <= PILAR_TOL_AREA_CM2 else Asc_raw_cm2
    Ast_cm2 = 0.0 if abs(Ast_raw_cm2) <= PILAR_TOL_AREA_CM2 else Ast_raw_cm2
    admissivel = Asc_cm2 >= 0.0 and Ast_cm2 >= 0.0

    # Área longitudinal total: soma as áreas requeridas nas duas faces e serve
    # como função objetivo para selecionar a solução teoricamente mais económica.
    As_total_cm2 = Asc_cm2 + Ast_cm2 if admissivel else None

    F_st_kN = 0.1 * sigma_st * Ast_raw_cm2

    # Equilíbrio das forças axiais: combina as resultantes do betão e das duas
    # armaduras de acordo com a natureza resistente da armadura da face oposta.
    N_calc_kN = F_c_kN + F_sc_kN - sinal_armadura_oposta * F_st_kN
    residual_N_kN = N_calc_kN - N_Ed_kN

    # Controlo do equilíbrio de momentos: compara o momento externo equivalente
    # com o momento das resultantes internas em torno da face oposta.
    momento_esq_kNcm = N_Ed_kN * (e_cm + d_cm - h_cm / 2.0)
    momento_dir_kNcm = F_c_kN * (d_cm - y_Fc_cm) + F_sc_kN * (d_cm - a_cm)
    residual_M_kNm = (momento_dir_kNcm - momento_esq_kNcm) / 100.0

    estado_oposta = "tracao" if X_cm < d_cm else "compressao"

    return {
        "valido_matematico": True,
        "admissivel": admissivel,
        "X_cm": X_cm,
        "e_cm": e_cm,
        "epsilon_sc": epsilon_sc,
        "epsilon_st": epsilon_st,
        "sigma_sc_MPa": sigma_sc,
        "sigma_st_MPa": sigma_st,
        "sigma_sc_corr_MPa": sigma_sc_corr,
        "compressao_em_cedencia": aco_sc["em_cedencia"],
        "armadura_oposta_em_cedencia": aco_st["em_cedencia"],
        "armadura_oposta_estado": estado_oposta,
        "altura_bloco_cm": altura_bloco_cm,
        "y_Fc_cm": y_Fc_cm,
        "F_c_kN": F_c_kN,
        "F_sc_kN": F_sc_kN,
        "F_st_kN": F_st_kN,
        "Asc_raw_cm2": Asc_raw_cm2,
        "Ast_raw_cm2": Ast_raw_cm2,
        "Asc_cm2": Asc_cm2,
        "Ast_cm2": Ast_cm2,
        "As_total_cm2": As_total_cm2,
        "residual_N_kN": residual_N_kN,
        "residual_M_kNm": residual_M_kNm,
        "sinal_armadura_oposta": sinal_armadura_oposta,
    }


def _bissecao_raiz_flexao_composta(func, x1, x2, tol_x=PILAR_TOL_X_CM, max_iter=PILAR_MAX_ITER):
    f1 = func(x1)
    f2 = func(x2)
    if not (math.isfinite(f1) and math.isfinite(f2)):
        return None
    if abs(f1) <= PILAR_TOL_AREA_CM2:
        return x1
    if abs(f2) <= PILAR_TOL_AREA_CM2:
        return x2
    if f1 * f2 > 0:
        return None

    lo, hi = x1, x2
    flo, fhi = f1, f2
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        fm = func(mid)
        if not math.isfinite(fm):
            return None
        if abs(fm) <= PILAR_TOL_AREA_CM2 or (hi - lo) <= tol_x:
            return mid
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return 0.5 * (lo + hi)


def _secao_aurea_flexao_composta(func, a, b, tol_x=1e-7, max_iter=PILAR_MAX_ITER):
    """Minimização 1D determinística num intervalo já identificado."""
    if b <= a:
        return None
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    c = b - (b - a) / phi
    d = a + (b - a) / phi
    fc = func(c)
    fd = func(d)

    for _ in range(max_iter):
        if (b - a) <= tol_x:
            break
        if fc <= fd:
            b, d, fd = d, c, fc
            c = b - (b - a) / phi
            fc = func(c)
        else:
            a, c, fc = c, d, fd
            d = a + (b - a) / phi
            fd = func(d)
    return 0.5 * (a + b)


def _pontos_especiais_flexao_composta(a_cm, d_cm, h_cm, materiais):
    """Pontos onde a expressão muda de ramo ou se torna singular."""
    eps_yd = materiais["epsilon_yd"]
    f_cd = materiais["f_cd_MPa"]
    pontos = []

    # Posição do eixo neutro associada ao início da cedência da armadura da
    # face oposta. Este ponto delimita uma mudança da lei constitutiva do aço.
    x_st_y = d_cm / (1.0 + eps_yd / PILAR_EPSILON_CU3)
    if a_cm < x_st_y < h_cm:
        pontos.append((x_st_y, "cedencia_armadura_oposta"))

    # Posição do eixo neutro associada ao início da cedência da armadura da
    # face comprimida, usada para separar os ramos elástico e plástico.
    if eps_yd < PILAR_EPSILON_CU3:
        x_sc_y = a_cm / (1.0 - eps_yd / PILAR_EPSILON_CU3)
        if a_cm < x_sc_y < h_cm:
            pontos.append((x_sc_y, "cedencia_armadura_superior"))

    # Posição em que a tensão corrigida da armadura comprimida se anula. Esta
    # condição torna indeterminado o cálculo da área e deve limitar a pesquisa.
    razao = f_cd / (PILAR_E_S_MPA * PILAR_EPSILON_CU3)
    if 0.0 < razao < 1.0:
        x_sig_corr_zero = a_cm / (1.0 - razao)
        if a_cm < x_sig_corr_zero < h_cm:
            pontos.append((x_sig_corr_zero, "sigma_sc_corr_zero"))

    # Quando X coincide com d, a deformação e a tensão da armadura da face
    # oposta anulam-se, tornando singular a determinação da respetiva área.
    if a_cm < d_cm < h_cm:
        pontos.append((d_cm, "X_igual_d"))

    pontos.sort(key=lambda item: item[0])
    return pontos


def _pesquisar_solucao_x_flexao_composta(
    *,
    b_cm,
    h_cm,
    d_cm,
    a_cm,
    N_Ed_kN,
    M_Ed_kNm,
    f_ck_MPa,
    f_yk_MPa,
    alpha_cc,
):
    materiais = _calcular_materiais_flexao_composta(f_ck_MPa, f_yk_MPa, alpha_cc)
    especiais = _pontos_especiais_flexao_composta(a_cm, d_cm, h_cm, materiais)

    def avaliar(x):
        return _avaliar_candidato_x_flexao_composta(
            x,
            b_cm=b_cm,
            h_cm=h_cm,
            d_cm=d_cm,
            a_cm=a_cm,
            N_Ed_kN=N_Ed_kN,
            M_Ed_kNm=M_Ed_kNm,
            f_ck_MPa=f_ck_MPa,
            f_yk_MPa=f_yk_MPa,
            alpha_cc=alpha_cc,
            validar_entradas=False,
        )

    # Pontos que delimitam intervalos regulares. Os pontos especiais que não
    # são singulares são também avaliados explicitamente como candidatos.
    limites = [a_cm] + [x for x, _ in especiais] + [h_cm]
    limites = sorted(set(limites))

    candidatos = []
    raizes_asc = []
    raizes_ast = []

    def adicionar_candidato(x, origem):
        r = avaliar(x)
        if r.get("valido_matematico") and r.get("admissivel"):
            item = dict(r)
            item["origem_numerica"] = origem
            candidatos.append(item)

    # As transições de cedência são avaliadas explicitamente porque podem
    # coincidir com mínimos da área longitudinal total.
    for x, nome in especiais:
        if nome not in {"X_igual_d", "sigma_sc_corr_zero"}:
            adicionar_candidato(x, nome)

    # Exploração por intervalos. A grelha serve apenas para localizar regiões,
    # raízes e mínimos; o resultado final é refinado por bisseção/secção áurea.
    for lo, hi in zip(limites[:-1], limites[1:]):
        span = hi - lo
        if span <= 10.0 * PILAR_TOL_X_CM:
            continue
        margem = max(1e-7, span * 1e-9)
        x_lo = lo + margem
        x_hi = hi - margem
        if x_hi <= x_lo:
            continue

        n = PILAR_SCAN_POR_INTERVALO
        xs = [x_lo + (x_hi - x_lo) * i / n for i in range(n + 1)]
        rs = [avaliar(x) for x in xs]

        for x, r in zip(xs, rs):
            if r.get("valido_matematico") and r.get("admissivel"):
                item = dict(r)
                item["origem_numerica"] = "varredura"
                candidatos.append(item)

        # Localização das fronteiras de área nula. A fronteira Asc = 0 pode
        # representar uma solução sem necessidade resistente na face comprimida;
        # valores Ast < 0 continuam a ser rejeitados como não admissíveis.
        for i in range(len(xs) - 1):
            r1, r2 = rs[i], rs[i + 1]
            if not (r1.get("valido_matematico") and r2.get("valido_matematico")):
                continue

            for chave, colecao, nome in (
                ("Asc_raw_cm2", raizes_asc, "fronteira_Asc_zero"),
                ("Ast_raw_cm2", raizes_ast, "fronteira_Ast_zero"),
            ):
                y1 = r1.get(chave)
                y2 = r2.get(chave)
                if y1 is None or y2 is None or not (math.isfinite(y1) and math.isfinite(y2)):
                    continue
                if y1 == 0.0 or y2 == 0.0 or y1 * y2 < 0.0:
                    def froot(x, chave=chave):
                        rr = avaliar(x)
                        if not rr.get("valido_matematico"):
                            return math.nan
                        return rr[chave]

                    raiz = _bissecao_raiz_flexao_composta(froot, xs[i], xs[i + 1])
                    if raiz is not None and all(abs(raiz - q) > 1e-6 for q in colecao):
                        colecao.append(raiz)
                        adicionar_candidato(raiz, nome)

        # Refinar mínimos interiores observados na grelha.
        for i in range(1, len(xs) - 1):
            r0, r1, r2 = rs[i - 1], rs[i], rs[i + 1]
            if not (r0.get("admissivel") and r1.get("admissivel") and r2.get("admissivel")):
                continue
            a0 = r0["As_total_cm2"]
            a1 = r1["As_total_cm2"]
            a2 = r2["As_total_cm2"]
            if a1 <= a0 and a1 <= a2:
                def objetivo(x):
                    rr = avaliar(x)
                    if not rr.get("admissivel"):
                        return float("inf")
                    return rr["As_total_cm2"]

                xmin = _secao_aurea_flexao_composta(objetivo, xs[i - 1], xs[i + 1])
                if xmin is not None:
                    adicionar_candidato(xmin, "minimo_interior")

    if not candidatos:
        raise ValueError(
            "Não foi encontrada uma solução admissível no domínio a < X < h."
        )

    # Repetibilidade: As é o critério principal, X o desempate numérico.
    candidatos.sort(key=lambda r: (r["As_total_cm2"], r["X_cm"]))
    melhor = candidatos[0]

    return {
        "melhor": melhor,
        "pontos_especiais": [
            {"X_cm": x, "tipo": nome} for x, nome in especiais
        ],
        "raizes_Asc_zero_cm": sorted(raizes_asc),
        "raizes_Ast_zero_cm": sorted(raizes_ast),
        "n_candidatos_admissiveis": len(candidatos),
    }


def dimensionar_pilar_flexao_composta(
    b_cm,
    h_cm,
    d_cm,
    a_cm,
    N_Ed_kN,
    M_Ed_kNm,
    f_ck_MPa,
    f_yk_MPa,
    alpha_cc=1.0,
):
    """Dimensiona o pilar em flexão composta com compressão.

    O motor determina as áreas teóricas das duas faces por compatibilidade de
    deformações e equilíbrio da secção. A apresentação de uma disposição de armaduras, a verificação
    com áreas discretas e a apresentação gráfica são tratadas posteriormente.
    """
    # Conversão explícita para float antes de validar, preservando a mensagem
    # de domínio em vez de erros de tipos dispersos nas equações.
    b_cm = float(b_cm)
    h_cm = float(h_cm)
    d_cm = float(d_cm)
    a_cm = float(a_cm)
    N_Ed_kN = float(N_Ed_kN)
    M_Ed_kNm = float(M_Ed_kNm)
    f_ck_MPa = float(f_ck_MPa)
    f_yk_MPa = float(f_yk_MPa)
    alpha_cc = float(alpha_cc)

    _validar_entradas_flexao_composta(
        b_cm, h_cm, d_cm, a_cm, N_Ed_kN, M_Ed_kNm,
        f_ck_MPa, f_yk_MPa, alpha_cc,
    )
    materiais = _calcular_materiais_flexao_composta(f_ck_MPa, f_yk_MPa, alpha_cc)
    # Excentricidade da resultante axial, utilizada como dado geométrico no
    # equilíbrio de momentos da secção.
    e_cm = 100.0 * M_Ed_kNm / N_Ed_kN

    pesquisa = _pesquisar_solucao_x_flexao_composta(
        b_cm=b_cm,
        h_cm=h_cm,
        d_cm=d_cm,
        a_cm=a_cm,
        N_Ed_kN=N_Ed_kN,
        M_Ed_kNm=M_Ed_kNm,
        f_ck_MPa=f_ck_MPa,
        f_yk_MPa=f_yk_MPa,
        alpha_cc=alpha_cc,
    )
    melhor = pesquisa["melhor"]

    return {
        "status": "Sucesso",
        "mensagem": "Dimensionamento do pilar concluído. Áreas de armadura requeridas determinadas.",
        "tipo_calculo": "flexao_composta_com_compressao",
        "entrada": {
            "b_cm": b_cm,
            "h_cm": h_cm,
            "d_cm": d_cm,
            "a_cm": a_cm,
            "N_Ed_kN": N_Ed_kN,
            "M_Ed_kNm": M_Ed_kNm,
            "f_ck_MPa": f_ck_MPa,
            "f_yk_MPa": f_yk_MPa,
            "alpha_cc": alpha_cc,
        },
        "materiais": materiais,
        "solicitacoes": {
            "N_Ed_kN": N_Ed_kN,
            "M_Ed_kNm": M_Ed_kNm,
            "e_cm": e_cm,
        },
        "solucao_teorica": {
            "X_cm": melhor["X_cm"],
            "epsilon_sc": melhor["epsilon_sc"],
            "epsilon_st": melhor["epsilon_st"],
            "sigma_sc_MPa": melhor["sigma_sc_MPa"],
            "sigma_st_MPa": melhor["sigma_st_MPa"],
            "sigma_sc_corr_MPa": melhor["sigma_sc_corr_MPa"],
            "Asc_req_cm2": melhor["Asc_cm2"],
            "Ast_req_cm2": melhor["Ast_cm2"],
            "As_req_cm2": melhor["As_total_cm2"],
            "compressao_em_cedencia": melhor["compressao_em_cedencia"],
            "armadura_oposta_em_cedencia": melhor["armadura_oposta_em_cedencia"],
            "armadura_oposta_estado": melhor["armadura_oposta_estado"],
        },
        "equilibrio": {
            "F_c_kN": melhor["F_c_kN"],
            "F_sc_kN": melhor["F_sc_kN"],
            "F_st_kN": melhor["F_st_kN"],
            "residual_N_kN": melhor["residual_N_kN"],
            "residual_M_kNm": melhor["residual_M_kNm"],
        },
        "numerico": {
            "metodo": "particao_por_pontos_especiais_varredura_bissecao_e_secao_aurea",
            "origem_solucao": melhor.get("origem_numerica"),
            "origem_solucao_label": _rotulo_origem_solucao(melhor.get("origem_numerica")),
            "convergiu": True,
            "pontos_especiais": pesquisa["pontos_especiais"],
            "raizes_Asc_zero_cm": pesquisa["raizes_Asc_zero_cm"],
            "raizes_Ast_zero_cm": pesquisa["raizes_Ast_zero_cm"],
            "n_candidatos_admissiveis": pesquisa["n_candidatos_admissiveis"],
        },
    }


def gerar_memoria_calculo_pilar_flexao_composta(resultado_pilar):
    """Gera a memória de cálculo detalhada do pilar em flexão composta.

    A estrutura mantém a apresentação histórica da aplicação, com título,
    relação matemática e substituição numérica. A função não recalcula a
    solução e utiliza exclusivamente grandezas já obtidas no dimensionamento,
    no detalhamento construtivo e na verificação resistente final.
    """
    if not isinstance(resultado_pilar, dict) or resultado_pilar.get("status") not in ("Sucesso", "Parcial"):
        raise ValueError("É necessário um resultado de dimensionamento válido para gerar a memória de cálculo.")

    ent = resultado_pilar["entrada"]
    mat = resultado_pilar["materiais"]
    sol = resultado_pilar["solucao_teorica"]
    eq = resultado_pilar["equilibrio"]
    num = resultado_pilar["numerico"]
    arm = resultado_pilar.get("armaduras")
    ver = resultado_pilar.get("verificacao_resistente")

    b = float(ent["b_cm"])
    h = float(ent["h_cm"])
    d = float(ent["d_cm"])
    a = float(ent["a_cm"])
    N = float(ent["N_Ed_kN"])
    M = float(ent["M_Ed_kNm"])
    fck = float(ent["f_ck_MPa"])
    fyk = float(ent["f_yk_MPa"])
    acc = float(ent["alpha_cc"])
    fcd = float(mat["f_cd_MPa"])
    fyd = float(mat["f_yd_MPa"])
    eyd = float(mat["epsilon_yd"])
    e = float(resultado_pilar["solicitacoes"]["e_cm"])
    X = float(sol["X_cm"])
    eps_sc = float(sol["epsilon_sc"])
    eps_st = float(sol["epsilon_st"])
    sig_sc = float(sol["sigma_sc_MPa"])
    sig_st = float(sol["sigma_st_MPa"])
    sig_sc_corr = float(sol["sigma_sc_corr_MPa"])
    Asc = float(sol["Asc_req_cm2"])
    Ast = float(sol["Ast_req_cm2"])
    As = float(sol["As_req_cm2"])
    Fc = float(eq["F_c_kN"])
    Fsc = float(eq["F_sc_kN"])
    Fst = float(eq["F_st_kN"])

    bloco = PILAR_LAMBDA_BLOCO * X
    y_fc = 0.5 * bloco
    num_asc = N * (e + d - h / 2.0) - Fc * (d - y_fc)
    den_asc = 0.1 * sig_sc_corr * (d - a)
    momento_acao = N * (e + d - h / 2.0)
    momento_betao = Fc * (d - y_fc)
    sinal_ast = 1.0 if X < d else -1.0
    num_ast = Fc + Fsc - N
    den_ast = 0.1 * sinal_ast * sig_st

    estado_sc = "em cedência" if sol["compressao_em_cedencia"] else "em regime elástico"
    estado_st = "em cedência" if sol["armadura_oposta_em_cedencia"] else "em regime elástico"
    natureza_st = "tração" if sol["armadura_oposta_estado"] == "tracao" else "compressão"
    sinal_txt = "+" if sinal_ast > 0 else "-"

    passos = []
    passos.append(_passo(
        "1. Resistências de cálculo dos materiais",
        r"f_{cd}=\frac{\alpha_{cc}f_{ck}}{\gamma_c}\ ;\ f_{yd}=\frac{f_{yk}}{\gamma_s}\ ;\ \varepsilon_{yd}=\frac{f_{yd}}{E_s}",
        _html_substituicao(
            f"f_cd = ({_fmt_pt2(acc)} × {_fmt_pt2(fck)}) / {_fmt_pt2(PILAR_GAMMA_C)} = {_fmt_pt2(fcd)} MPa",
            f"f_yd = {_fmt_pt2(fyk)} / {_fmt_pt2(PILAR_GAMMA_S)} = {_fmt_pt2(fyd)} MPa",
            f"ε_yd = {_fmt_pt2(fyd)} / {_fmt_pt2(PILAR_E_S_MPA)} = {_fmt_eps4(eyd)} ≈ {_fmt_eps4(eyd*1000.0)} ‰",
            f"ε_cu3 = {_fmt_eps4(PILAR_EPSILON_CU3)} = {_fmt_eps4(PILAR_EPSILON_CU3*1000.0)} ‰",
        ),
    ))

    passos.append(_passo(
        "2. Excentricidade da força normal",
        r"e=\frac{M_{Ed}}{N_{Ed}}\ ;\ e[cm]=100\frac{M_{Ed}[kNm]}{N_{Ed}[kN]}",
        _html_substituicao(
            f"e = 100 × {_fmt_pt2(M)} / {_fmt_pt2(N)} = {_fmt_pt2(e)} cm",
        ),
    ))

    origem_label = num.get("origem_solucao_label") or _rotulo_origem_solucao(num.get("origem_solucao"))
    passos.append(_passo(
        "3. Pesquisa da posição do eixo neutro X",
        r"a^\prime<X<h\ ;\ X\neq d\ ;\ A_s(X)=A_{sc}(X)+A_{st}(X)",
        _html_substituicao(
            f"Domínio pesquisado: a′ = {_fmt_pt2(a)} cm < X < {_fmt_pt2(h)} cm, com X ≠ d = {_fmt_pt2(d)} cm.",
            "O domínio é dividido nos pontos em que a lei constitutiva ou a admissibilidade mudam. As fronteiras e os mínimos são depois refinados numericamente.",
            f"Origem do candidato selecionado: {origem_label}.",
            f"X_dim = {_fmt_pt2(X)} cm e A_s,req = {_fmt_pt2(As)} cm².",
        ),
    ))

    passos.append(_passo(
        "4. Compatibilidade de deformações",
        r"\varepsilon_{sc}=\varepsilon_{cu3}\left(1-\frac{a^\prime}{X}\right)\ ;\ \varepsilon_{st}=\varepsilon_{cu3}\left(\frac{d}{X}-1\right)",
        _html_substituicao(
            f"a = h − d = {_fmt_pt2(h)} − {_fmt_pt2(d)} = {_fmt_pt2(h-d)} cm; a′ = {_fmt_pt2(a)} cm",
            f"ε_sc = {_fmt_eps4(PILAR_EPSILON_CU3*1000.0)} ‰ × (1 − {_fmt_pt2(a)}/{_fmt_pt2(X)}) ≈ {_fmt_eps4(eps_sc*1000.0)} ‰",
            f"ε_st = {_fmt_eps4(PILAR_EPSILON_CU3*1000.0)} ‰ × ({_fmt_pt2(d)}/{_fmt_pt2(X)} − 1) ≈ {_fmt_eps4(eps_st*1000.0)} ‰",
            f"Face comprimida: {estado_sc}. Face oposta: {natureza_st}, {estado_st}.",
        ),
    ))

    passos.append(_passo(
        "5. Tensões nas armaduras e correção da face comprimida",
        r"|\sigma_s|=\min(E_s|\varepsilon_s|\ ;\ f_{yd})\ ;\ \sigma'_{sc}=\sigma_{sc}-f_{cd}",
        _html_substituicao(
            f"σ_sc = mín({_fmt_pt2(PILAR_E_S_MPA)} × |{_fmt_eps4(eps_sc*1000.0)}| / 1000; {_fmt_pt2(fyd)}) ≈ {_fmt_pt2(sig_sc)} MPa",
            f"σ_st = mín({_fmt_pt2(PILAR_E_S_MPA)} × |{_fmt_eps4(eps_st*1000.0)}| / 1000; {_fmt_pt2(fyd)}) ≈ {_fmt_pt2(sig_st)} MPa",
            f"σ'_sc = {_fmt_pt2(sig_sc)} − {_fmt_pt2(fcd)} ≈ {_fmt_pt2(sig_sc_corr)} MPa.",
        ),
    ))

    passos.append(_passo(
        "6. Resultante do bloco comprimido de betão",
        r"F_c=f_{cd}\,b\,(0.8X)\ ;\ y_c=0.4X",
        _html_substituicao(
            f"0,8X = 0,8 × {_fmt_pt2(X)} ≈ {_fmt_pt2(bloco)} cm",
            f"y_c = 0,4 × {_fmt_pt2(X)} ≈ {_fmt_pt2(y_fc)} cm",
            f"f_cd = {_fmt_eps4(.1*fcd)} kN/cm² (equivalente a {_fmt_pt2(fcd)} MPa)",
            f"F_c ≈ {_fmt_eps4(.1*fcd)} × {_fmt_pt2(b)} × {_fmt_pt2(bloco)} ≈ {_fmt_pt2(Fc)} kN",
        ),
    ))

    passos.append(_passo(
        "7. Área requerida da armadura da face comprimida",
        r"A_{sc}=\frac{N_{Ed}(e+d-h/2)-F_c(d-0.4X)}{\sigma'_{sc}(d-a^\prime)}",
        _html_substituicao(
            f"Parcela das ações: N_Ed(e + d − h/2) = {_fmt_pt2(N)} × ({_fmt_pt2(e)} + {_fmt_pt2(d)} − {_fmt_pt2(h)}/2) ≈ {_fmt_pt2(momento_acao)} kN·cm",
            f"Parcela do betão: F_c(d − 0,4X) = {_fmt_pt2(Fc)} × ({_fmt_pt2(d)} − {_fmt_pt2(y_fc)}) ≈ {_fmt_pt2(momento_betao)} kN·cm",
            f"Diferença de momentos = {_fmt_pt2(momento_acao)} − {_fmt_pt2(momento_betao)} ≈ {_fmt_pt2(num_asc)} kN·cm",
            f"σ′_sc = {_fmt_eps4(.1*sig_sc_corr)} kN/cm² (tensão corrigida convertida de MPa)",
            f"Coeficiente da armadura: σ′_sc(d − a′) ≈ {_fmt_eps4(.1*sig_sc_corr)} × ({_fmt_pt2(d)} − {_fmt_pt2(a)}) ≈ {_fmt_pt2(den_asc)} kN·cm/cm²",
            f"A_sc,req = {_fmt_pt2(num_asc)} / {_fmt_pt2(den_asc)} ≈ {_fmt_pt2(Asc)} cm²",
            "Os valores intermédios impressos estão arredondados; a área é determinada com precisão interna.",
            "Se a área calculada atravessar valores negativos, a pesquisa localiza a fronteira A_sc = 0 e avalia a solução sem armadura resistente requerida nessa face.",
        ),
    ))

    passos.append(_passo(
        "8. Área requerida da armadura da face oposta",
        (r"F_{sc}=\sigma'_{sc}A_{sc};\\ "
         r"F_{st}=|\sigma_{st}|A_{st};\\ "
         r"A_{st}=\frac{F_c+F_{sc}-N_{Ed}}{\pm\sigma_{st}}"),
        _html_substituicao(
            "Tensões em kN/cm², áreas em cm²; 1 MPa = 0,1 kN/cm².",
            f"F_sc ≈ {_fmt_eps4(.1*sig_sc_corr)} × {_fmt_pt2(Asc)} ≈ {_fmt_pt2(Fsc)} kN",
            f"Como X {'<' if X < d else '>'} d, a contribuição da armadura da face oposta é considerada com sinal {sinal_txt}.",
            f"Força necessária na face oposta: F_c + F_sc − N_Ed ≈ {_fmt_pt2(Fc)} + {_fmt_pt2(Fsc)} − {_fmt_pt2(N)} ≈ {_fmt_pt2(num_ast)} kN",
            f"Contribuição por cm²: {sinal_txt}{_fmt_eps4(.1*sig_st)} ≈ {_fmt_pt2(den_ast)} kN/cm²",
            f"A_st,req = {_fmt_pt2(num_ast)} / {_fmt_pt2(den_ast)} ≈ {_fmt_pt2(Ast)} cm²",
            f"F_st ≈ {_fmt_eps4(.1*sig_st)} × {_fmt_pt2(Ast)} ≈ {_fmt_pt2(Fst)} kN (módulo; natureza {'tracionada' if sinal_ast > 0 else 'comprimida'})",
        ),
    ))

    passos.append(_passo(
        "9. Área longitudinal total requerida",
        r"A_s=A_{sc}+A_{st}",
        _html_substituicao(
            f"A_s,req ≈ {_fmt_pt2(Asc)} + {_fmt_pt2(Ast)} ≈ {_fmt_pt2(As)} cm²",
            f"Residual axial do dimensionamento = {_fmt_pt2(eq['residual_N_kN'])} kN",
            f"Residual de momentos do dimensionamento = {_fmt_pt2(eq['residual_M_kNm'])} kNm",
        ),
    ))

    # A memória teórica termina após o equilíbrio das áreas requeridas.
    # Não se apresentam verificações de uma secção fornecida sem varões.
    if arm is None or ver is None:
        resultado = dict(resultado_pilar)
        resultado["passos"] = passos
        resultado["memoria_calculo"] = {
            "versao": "memoria_detalhada",
            "metodologia": "Compatibilidade de deformações, equilíbrio de forças e de momentos",
            "n_passos": len(passos),
            "estado": "dimensionamento_teorico_sem_detalhamento",
        }
        return resultado

    sc = arm["face_comprimida"]
    st = arm["face_oposta"]
    parametros = arm["parametros_construtivos"]
    nota_sc = (
        "A_sc,req = 0, pelo que a camada da face comprimida tem natureza exclusivamente construtiva."
        if not sc.get("teoricamente_necessaria", True)
        else "A camada da face comprimida participa na resistência e satisfaz A_sc,prov ≥ A_sc,req."
    )
    passos.append(_passo(
        "10. Armaduras da secção",
        r"A_{prov}=\sum\frac{\pi\phi_i^2}{4}\ ;\ A_{prov}\geq A_{req}",
        _html_substituicao(
            "A área de cada varão resulta da área geométrica da sua secção circular. As áreas dos varões da face são somadas e a solução só é aceite quando a área fornecida não é inferior à área requerida.",
            f"Parâmetros geométricos: c_nom = {_fmt_pt2(parametros['c_nom_cm'])} cm; Ø_est = {_fmt_pt2(parametros['phi_estribo_mm'])} mm; d_g = {_fmt_pt2(parametros['dg_mm'])} mm.",
            f"Face comprimida: {sc['combinacao_str']} → A_sc,prov = {_fmt_pt2(arm['Asc_prov_cm2'])} cm². {nota_sc}",
            f"Face oposta: {st['combinacao_str']} → A_st,prov = {_fmt_pt2(arm['Ast_prov_cm2'])} cm².",
            f"A_s,prov = {_fmt_pt2(arm['As_prov_cm2'])} cm².",
            "Entre as combinações geometricamente admissíveis, a aplicação ordena as alternativas por menor excesso de área, menor número de varões, menor diversidade de diâmetros e menor diâmetro máximo. Esta ordenação é um critério computacional de seleção, não uma nova relação resistente da secção.",
        ),
    ))

    Xr = float(ver["X_cm"])
    passos.append(_passo(
        "11. Reequilíbrio axial com as armaduras fornecidas",
        r"N_{Rd}(X)=F_c+F_{sc}+F_{st,assinado}=N_{Ed}",
        _html_substituicao(
            "A substituição das áreas requeridas por combinações discretas altera as resultantes internas. Por essa razão, a posição do eixo neutro é novamente determinada impondo o equilíbrio das forças axiais da secção.",
            f"Com A_sc,prov = {_fmt_pt2(arm['Asc_prov_cm2'])} cm² e A_st,prov = {_fmt_pt2(arm['Ast_prov_cm2'])} cm², resolve-se N_Rd(X) = N_Ed.",
            f"X_resistente = {_fmt_pt2(Xr)} cm",
            f"F_c = {_fmt_pt2(ver['F_c_kN'])} kN; F_sc = {_fmt_pt2(ver['F_sc_kN'])} kN; |F_st| = {_fmt_pt2(ver['F_st_kN'])} kN.",
            f"N_Rd = {_fmt_pt2(ver['N_Rd_kN'])} kN; N_Ed = {_fmt_pt2(N)} kN; residual = {_fmt_pt2(ver['residual_N_kN'])} kN.",
        ),
    ))

    verificacao_txt = "SATISFEITA" if ver["verificacao_resistente"] else "NÃO SATISFEITA"
    passos.append(_passo(
        "12. Momento resistente da secção fornecida",
        r"M_{Rd}=\sum F_i z_i\ ;\ M_{Ed}\leq M_{Rd}",
        _html_substituicao(
            "Depois de estabelecido o equilíbrio axial, o momento resistente é obtido pelo somatório dos momentos das resultantes internas relativamente ao centro geométrico da secção. Os braços z_i são as distâncias entre cada resultante e esse ponto de referência.",
            f"M_Rd = {_fmt_pt2(ver['M_Rd_kNm'])} kNm",
            f"M_Ed = {_fmt_pt2(M)} kNm",
            f"Margem M_Rd - M_Ed = {_fmt_pt2(ver['margem_M_kNm'])} kNm",
            f"Utilização = {_fmt_pt2(ver['utilizacao_momento_pct'])} %",
            f"Verificação M_Ed ≤ M_Rd: {verificacao_txt}.",
        ),
    ))

    passos.append(_passo(
        "13. Síntese final",
        r"A_{sc,prov}\geq A_{sc,req}\ ;\ A_{st,prov}\geq A_{st,req}\ ;\ N_{Rd}\approx N_{Ed}\ ;\ M_{Rd}\geq M_{Ed}",
        _html_substituicao(
            "A síntese não introduz uma equação adicional. Reúne as condições já verificadas nas etapas anteriores para apresentar, de forma compacta, a conclusão do dimensionamento.",
            f"A_sc,req = {_fmt_pt2(Asc)} cm²; A_sc,prov = {_fmt_pt2(arm['Asc_prov_cm2'])} cm².",
            f"A_st,req = {_fmt_pt2(Ast)} cm²; A_st,prov = {_fmt_pt2(arm['Ast_prov_cm2'])} cm².",
            f"X_dim = {_fmt_pt2(X)} cm; X_resistente = {_fmt_pt2(Xr)} cm.",
            f"M_Rd = {_fmt_pt2(ver['M_Rd_kNm'])} kNm {'≥' if ver['verificacao_resistente'] else '<'} M_Ed = {_fmt_pt2(M)} kNm.",
            "Resultado final: a secção é validada com as áreas discretas efetivamente selecionadas." if ver["verificacao_resistente"] else "Resultado final: a secção fornecida não satisfaz a verificação resistente.",
        ),
    ))

    resultado = dict(resultado_pilar)
    resultado["mensagem"] = (
        "Dimensionamento do pilar e verificação da secção fornecida concluídos com sucesso."
        if ver["verificacao_resistente"]
        else "Dimensionamento concluído, mas a secção fornecida não satisfaz a verificação resistente."
    )
    resultado["passos"] = passos
    resultado["memoria_calculo"] = {
        "versao": "memoria_detalhada",
        "metodologia": "Compatibilidade de deformações, equilíbrio de forças e equilíbrio de momentos",
        "n_passos": len(passos),
        "estado": "dimensionamento_teorico_detalhamento_e_verificacao_final",
    }
    return resultado


# ==============================================================================
# CAMADA GRÁFICA DO PILAR
# ==============================================================================
#
# As funções abaixo não resolvem novamente o problema resistente. Recebem o
# resultado já dimensionado, detalhado e verificado e representam graficamente
# apenas as grandezas nele armazenadas.


def _resultado_pilar_pronto_para_graficos(resultado_pilar):
    """Lê o estado final fornecido ou o dimensionamento sem depender do seletor.

    No segundo caso, as forças e tensões provêm estritamente da solução
    dimensionada. Não existe MRd de armaduras fornecidas nesse percurso.
    """
    if not isinstance(resultado_pilar, dict) or resultado_pilar.get("status") not in ("Sucesso", "Parcial"):
        raise ValueError("É necessário um resultado de dimensionamento válido para gerar os gráficos.")
    entrada = resultado_pilar["entrada"]
    if "armaduras" in resultado_pilar and "verificacao_resistente" in resultado_pilar:
        return entrada, resultado_pilar["armaduras"], resultado_pilar["verificacao_resistente"]
    sol = resultado_pilar["solucao_teorica"]
    eq = resultado_pilar["equilibrio"]
    estado = {
        **sol,
        **eq,
        "N_Ed_kN": entrada["N_Ed_kN"],
        "F_st_assinado_kN": (-eq["F_st_kN"] if sol["armadura_oposta_estado"] == "tracao"
                              else eq["F_st_kN"]),
    }
    return entrada, None, estado


def gerar_secao_pilar_svg(resultado_pilar):
    """Desenha a secção, armaduras fornecidas e eixo neutro resistente final."""
    from html import escape

    entrada, arm, ver = _resultado_pilar_pronto_para_graficos(resultado_pilar)
    b_mm = float(entrada["b_cm"]) * 10.0
    h_mm = float(entrada["h_cm"]) * 10.0
    a_mm = float(entrada["a_cm"]) * 10.0
    d_mm = float(entrada["d_cm"]) * 10.0
    x_neutro_mm = float(ver["X_cm"]) * 10.0
    c_nom_mm = float(arm["parametros_construtivos"]["c_nom_cm"]) * 10.0 if arm else 0.0
    phi_est_mm = float(arm["parametros_construtivos"]["phi_estribo_mm"]) if arm else 0.0

    width, height = 840.0, 530.0
    max_w, max_h = 400.0, 390.0
    scale = min(max_w / b_mm, max_h / h_mm)
    sec_w, sec_h = b_mm * scale, h_mm * scale
    x0, y0 = 175.0, 70.0

    def px_x(x_mm):
        return x0 + float(x_mm) * scale

    def px_y(y_mm):
        return y0 + float(y_mm) * scale

    out = [f'<svg width="100%" viewBox="0 0 {width:g} {height:g}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Secção resistente do pilar ">']
    out.append('<rect width="840" height="530" fill="white"/>')
    out.append('<defs><marker id="arr-dim-pfc" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto"><path d="M8,0 L0,4 L8,8" fill="none" stroke="#64748b" stroke-width="1.2"/></marker></defs>')
    out.append('<style>.t{font-family:Arial,sans-serif;font-size:13px;fill:#243447}.s{font-family:Arial,sans-serif;font-size:11px;fill:#64748b}.b{font-family:Arial,sans-serif;font-size:14px;font-weight:700;fill:#1f3c58}</style>')

    out.append(f'<rect x="{x0}" y="{y0}" width="{sec_w}" height="{sec_h}" rx="2" fill="#eef2f5" stroke="#475569" stroke-width="2"/>')

    inset = c_nom_mm * scale
    est_stroke = max(1.5, phi_est_mm * scale * 0.28)
    if sec_w > 2 * inset and sec_h > 2 * inset:
        out.append(f'<rect x="{x0+inset}" y="{y0+inset}" width="{sec_w-2*inset}" height="{sec_h-2*inset}" rx="8" fill="none" stroke="#64748b" stroke-width="{est_stroke:.2f}"/>')

    def bars(face_data, fill, stroke):
        for pos in face_data.get("posicoes", []):
            cx = px_x(pos["x_mm"])
            cy = px_y(pos["y_mm"])
            r = max(4.0, float(pos["phi_mm"]) * scale / 2.0)
            out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')

    if arm:
        bars(arm["face_comprimida"], "#d97706", "#92400e")
        bars(arm["face_oposta"], "#2563eb", "#1e3a8a")
    else:
        # No dimensionamento não se desenham varões fictícios: só as cotas
        # da armadura requerida, em linha horizontal tracejada.
        for cota, legenda, cor in ((a_mm, "A_sc,req", "#d97706"),
                                    (d_mm, "A_st,req", "#2563eb")):
            yy = px_y(cota)
            out.append(f'<line x1="{x0+8:.2f}" y1="{yy:.2f}" x2="{x0+sec_w-8:.2f}" y2="{yy:.2f}" stroke="{cor}" stroke-width="2" stroke-dasharray="5 5"/>')

    yn = px_y(x_neutro_mm)
    out.append(f'<line x1="{x0-18}" y1="{yn:.2f}" x2="{x0+sec_w+18}" y2="{yn:.2f}" stroke="#7c3aed" stroke-width="2" stroke-dasharray="7 5"/>')
    out.append(f'<text x="{x0+sec_w+24}" y="{yn+4:.2f}" class="b" fill="#7c3aed">X = {_fmt_pt2(ver["X_cm"])} cm</text>')

    # Cotas principais, sem inferir novas grandezas mecânicas.
    y_dim = y0 - 28
    out.append(f'<line x1="{x0}" y1="{y_dim}" x2="{x0+sec_w}" y2="{y_dim}" stroke="#64748b" marker-start="url(#arr-dim-pfc)" marker-end="url(#arr-dim-pfc)"/>')
    out.append(f'<text x="{x0+sec_w/2:.2f}" y="{y_dim-8}" text-anchor="middle" class="t">b = {_fmt_pt2(entrada["b_cm"])} cm</text>')

    x_dim = x0 - 38
    out.append(f'<line x1="{x_dim}" y1="{y0}" x2="{x_dim}" y2="{y0+sec_h}" stroke="#64748b" marker-start="url(#arr-dim-pfc)" marker-end="url(#arr-dim-pfc)"/>')
    out.append(f'<text x="{x_dim-10}" y="{y0+sec_h/2:.2f}" text-anchor="middle" class="t" transform="rotate(-90 {x_dim-10} {y0+sec_h/2:.2f})">h = {_fmt_pt2(entrada["h_cm"])} cm</text>')

    # Cotas a e d indicadas na lateral direita.
    xr = x0 + sec_w + 135
    for value_mm, label, color in ((a_mm, f'a′ = {_fmt_pt2(entrada["a_cm"])} cm', '#d97706'), (d_mm, f'd = {_fmt_pt2(entrada["d_cm"])} cm', '#2563eb')):
        yy = px_y(value_mm)
        out.append(f'<line x1="{x0+sec_w+8}" y1="{yy:.2f}" x2="{xr-8}" y2="{yy:.2f}" stroke="{color}" stroke-dasharray="3 3"/>')
        out.append(f'<text x="{xr}" y="{yy+4:.2f}" class="t" fill="{color}">{escape(label)}</text>')

    if arm:
        out.append(f'<text x="{x0}" y="{y0+sec_h+38}" class="b">Face comprimida: {escape(arm["face_comprimida"]["combinacao_str"])}</text>')
        out.append(f'<text x="{x0}" y="{y0+sec_h+60}" class="b">Face oposta: {escape(arm["face_oposta"]["combinacao_str"])}</text>')
        out.append(f'<text x="{x0}" y="{y0+sec_h+82}" class="s">A_sc,prov = {_fmt_pt2(arm["Asc_prov_cm2"])} cm²; A_st,prov = {_fmt_pt2(arm["Ast_prov_cm2"])} cm²</text>')
    else:
        out.append(f'<text x="{x0}" y="{y0+sec_h+38}" class="b">Dimensionamento — posições das áreas requeridas</text>')
        out.append(f'<text x="{x0}" y="{y0+sec_h+60}" class="b" style="fill:#d97706">A_sc,req = {_fmt_pt2(ver["Asc_req_cm2"])} cm²</text>')
        out.append(f'<text x="{x0+255}" y="{y0+sec_h+60}" class="b" style="fill:#2563eb">A_st,req = {_fmt_pt2(ver["Ast_req_cm2"])} cm²</text>')
        out.append(f'<text x="{x0}" y="{y0+sec_h+82}" class="s">Secção dimensionada — áreas de armadura requeridas.</text>')
    out.append('</svg>')
    return ''.join(out)


def gerar_diagrama_deformacoes_pilar_svg(resultado_pilar):
    """Representa a compatibilidade linear de deformações do estado resistente final."""
    entrada, _arm, ver = _resultado_pilar_pronto_para_graficos(resultado_pilar)
    h_cm = float(entrada["h_cm"])
    a_cm = float(entrada["a_cm"])
    d_cm = float(entrada["d_cm"])
    X_cm = float(ver["X_cm"])

    # Convenção gráfica: compressão negativa, tração positiva. Os módulos das
    # deformações das armaduras são os já armazenados no resultado resistente.
    eps_top = -PILAR_EPSILON_CU3
    eps_bottom = PILAR_EPSILON_CU3 * (h_cm / X_cm - 1.0)
    eps_sc_plot = -abs(float(ver["epsilon_sc"]))
    eps_st_plot = abs(float(ver["epsilon_st"])) if ver["armadura_oposta_estado"] == "tracao" else -abs(float(ver["epsilon_st"]))

    width, height = 820.0, 440.0
    top, bottom = 60.0, 355.0
    axis_x = 405.0
    geom_h = bottom - top
    max_eps = max(abs(eps_top), abs(eps_bottom), abs(eps_sc_plot), abs(eps_st_plot), 1e-9)
    scale = 175.0 / max_eps

    def yp(y_cm):
        return top + geom_h * y_cm / h_cm

    def xp(eps):
        return axis_x + eps * scale

    out = [f'<svg width="100%" viewBox="0 0 {width:g} {height:g}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Diagrama de deformações do pilar ">']
    out.append('<rect width="820" height="440" fill="white"/>')
    out.append('<style>.t{font-family:Arial,sans-serif;font-size:13px;fill:#243447}.s{font-family:Arial,sans-serif;font-size:11px;fill:#64748b}.b{font-family:Arial,sans-serif;font-size:14px;font-weight:700;fill:#1f3c58}</style>')
    out.append(f'<line x1="{axis_x}" y1="{top-20}" x2="{axis_x}" y2="{bottom+15}" stroke="#475569" stroke-width="1.4"/>')
    out.append(f'<text x="{axis_x-110}" y="{bottom+42}" class="s">compressão ←</text><text x="{axis_x+38}" y="{bottom+42}" class="s">→ tração</text>')

    # Linha linear de deformações ao longo de toda a altura.
    out.append(f'<line x1="{xp(eps_top):.2f}" y1="{top}" x2="{xp(eps_bottom):.2f}" y2="{bottom}" stroke="#334155" stroke-width="3"/>')
    yx = yp(X_cm)
    out.append(f'<line x1="{axis_x-190}" y1="{yx:.2f}" x2="{axis_x+190}" y2="{yx:.2f}" stroke="#7c3aed" stroke-dasharray="6 5"/>')
    out.append(f'<text x="{axis_x+198}" y="{yx+4:.2f}" class="t">X = {_fmt_pt2(X_cm)} cm</text>')

    points = [
        (0.0, eps_top, 'εcu3', '#0f766e'),
        (a_cm, eps_sc_plot, 'εsc', '#d97706'),
        (d_cm, eps_st_plot, 'εst', '#2563eb'),
    ]
    for y_cm, eps, label, color in points:
        yy, xx = yp(y_cm), xp(eps)
        out.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="5" fill="{color}"/>')
        out.append(f'<line x1="{axis_x}" y1="{yy:.2f}" x2="{xx:.2f}" y2="{yy:.2f}" stroke="{color}" stroke-dasharray="3 3"/>')
        out.append(f'<text x="{xx + (10 if eps >= 0 else -10):.2f}" y="{yy-8:.2f}" text-anchor="{"start" if eps >= 0 else "end"}" class="t">{label} = {_fmt_eps4(eps*1000.0)} ‰</text>')

    eps_yd = float(resultado_pilar["materiais"]["epsilon_yd"])
    for e, lbl in ((-eps_yd, '−εyd'), (eps_yd, '+εyd')):
        xx = xp(e)
        out.append(f'<line x1="{xx:.2f}" y1="{top}" x2="{xx:.2f}" y2="{bottom}" stroke="#94a3b8" stroke-dasharray="4 4"/>')
        out.append(f'<text x="{xx:.2f}" y="{top-8}" text-anchor="middle" class="s">{lbl}</text>')
    titulo = "Compatibilidade de deformações, estado resistente final" if _arm else "Compatibilidade de deformações, dimensionamento"
    out.append(f'<text x="28" y="28" class="b">{titulo}</text>')
    out.append('</svg>')
    return ''.join(out)


def gerar_diagrama_tensoes_pilar_svg(resultado_pilar):
    """Representa f_cd e as tensões reais das duas armaduras do estado final."""
    entrada, arm, ver = _resultado_pilar_pronto_para_graficos(resultado_pilar)
    h_cm = float(entrada["h_cm"])
    a_cm = float(entrada["a_cm"])
    d_cm = float(entrada["d_cm"])
    X_cm = float(ver["X_cm"])
    f_cd = float(resultado_pilar["materiais"]["f_cd_MPa"])
    sigma_sc = float(ver["sigma_sc_MPa"])
    sigma_st = float(ver["sigma_st_MPa"])
    sigma_sc_corr = float(ver["sigma_sc_corr_MPa"])
    st_signed = sigma_st if ver["armadura_oposta_estado"] == "tracao" else -sigma_st

    width, height = 820.0, 440.0
    top, bottom = 60.0, 355.0
    axis_x = 405.0
    geom_h = bottom - top
    max_sigma = max(f_cd, sigma_sc, sigma_st, 1.0)
    scale = 180.0 / max_sigma

    def yp(y_cm):
        return top + geom_h * y_cm / h_cm

    def xp(sig):
        # compressão negativa, tração positiva no gráfico.
        return axis_x + sig * scale

    out = [f'<svg width="100%" viewBox="0 0 {width:g} {height:g}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Diagrama de tensões do pilar ">']
    out.append('<rect width="820" height="440" fill="white"/>')
    out.append('<style>.t{font-family:Arial,sans-serif;font-size:13px;fill:#243447}.s{font-family:Arial,sans-serif;font-size:11px;fill:#64748b}.b{font-family:Arial,sans-serif;font-size:14px;font-weight:700;fill:#1f3c58}</style>')
    out.append(f'<line x1="{axis_x}" y1="{top-18}" x2="{axis_x}" y2="{bottom+15}" stroke="#475569"/>')
    out.append(f'<text x="{axis_x-115}" y="{bottom+42}" class="s">compressão ←</text><text x="{axis_x+38}" y="{bottom+42}" class="s">→ tração</text>')

    # Bloco retangular equivalente do betão, 0,8 X, com f_cd constante.
    block_h = yp(min(h_cm, 0.8 * X_cm)) - top
    xfc = xp(-f_cd)
    out.append(f'<rect x="{xfc:.2f}" y="{top}" width="{axis_x-xfc:.2f}" height="{max(0.0,block_h):.2f}" fill="#99f6e4" stroke="#0f766e" stroke-width="1.5"/>')
    out.append(f'<text x="{xfc-8:.2f}" y="{top+18}" text-anchor="end" class="t">fcd = {_fmt_pt2(f_cd)} MPa</text>')

    area_sc = (float(arm['Asc_prov_cm2']) if arm
               else float(ver.get('Asc_req_cm2', 0.0)))
    steel = []
    if area_sc > 1e-10:
        steel.append((a_cm, -sigma_sc, f'σsc = {_fmt_pt2(sigma_sc)} MPa', '#d97706'))
    steel.append((d_cm, st_signed, f'σst = {_fmt_pt2(sigma_st)} MPa', '#2563eb'))
    for y_cm, sig, label, color in steel:
        yy, xx = yp(y_cm), xp(sig)
        out.append(f'<line x1="{axis_x}" y1="{yy:.2f}" x2="{xx:.2f}" y2="{yy:.2f}" stroke="{color}" stroke-width="5"/>')
        out.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="5" fill="{color}"/>')
        out.append(f'<text x="{xx + (10 if sig >= 0 else -10):.2f}" y="{yy-8:.2f}" text-anchor="{"start" if sig >= 0 else "end"}" class="t">{label}</text>')

    out.append(f'<text x="30" y="28" class="b">{"Tensões da secção fornecida" if arm else "Tensões do dimensionamento"}</text>')
    nota_sc = (f'Correção da armadura comprimida usada no equilíbrio: σ′sc = {_fmt_pt2(sigma_sc_corr)} MPa.'
               if area_sc > 1e-10 else
               'Sem armadura superior resistente no dimensionamento; a posição a′ é uma referência geométrica.')
    out.append(f'<text x="30" y="410" class="s">{nota_sc}</text>')
    out.append('</svg>')
    return ''.join(out)


def gerar_diagrama_forcas_pilar_svg(resultado_pilar):
    """Representa as resultantes internas já calculadas no estado resistente."""
    entrada, arm, ver = _resultado_pilar_pronto_para_graficos(resultado_pilar)
    h_cm = float(entrada["h_cm"])
    a_cm = float(entrada["a_cm"])
    d_cm = float(entrada["d_cm"])
    X_cm = float(ver["X_cm"])
    Fc = float(ver["F_c_kN"])
    Fsc = float(ver["F_sc_kN"])
    Fst = float(ver["F_st_kN"])
    Fst_signed = float(ver["F_st_assinado_kN"])
    NEd = float(ver["N_Ed_kN"])
    y_fc = 0.4 * X_cm

    width, height = 820.0, 462.0
    top, bottom = 60.0, 355.0
    axis_x = 405.0
    geom_h = bottom - top
    max_f = max(abs(Fc), abs(Fsc), abs(Fst), abs(NEd), 1.0)
    scale = 155.0 / max_f

    def yp(y_cm):
        return top + geom_h * y_cm / h_cm

    def arrow(y_cm, force_signed, label, color, texto_y=None):
        # Convenção visual comum à viga: compressão à esquerda, tração à direita.
        # Só os sentidos gráficos são invertidos; forças e equilíbrio não mudam.
        yy = yp(y_cm)
        x2 = axis_x - force_signed * scale
        offset = 12.0 if force_signed >= 0 else -12.0
        ponta = (f'{x2:.2f},{yy:.2f} {x2 + offset:.2f},{yy - 7:.2f} '
                 f'{x2 + offset:.2f},{yy + 7:.2f}')
        out.append(f'<line x1="{axis_x}" y1="{yy:.2f}" x2="{x2:.2f}" y2="{yy:.2f}" stroke="{color}" stroke-width="4"/>')
        out.append(f'<polygon points="{ponta}" fill="{color}"/>')
        ly = yy - 8.0 if texto_y is None else texto_y
        if abs(ly - (yy - 8.0)) > 8.0:
            out.append(f'<line x1="{x2:.2f}" y1="{yy:.2f}" x2="{x2-offset:.2f}" y2="{ly+3:.2f}" stroke="{color}" stroke-width="1.2" stroke-dasharray="3 2"/>')
        out.append(f'<text x="{x2 - offset:.2f}" y="{ly:.2f}" text-anchor="{"end" if force_signed >= 0 else "start"}" class="t" style="fill:{color}">{label}</text>')

    out = [f'<svg width="100%" viewBox="0 0 {width:g} {height:g}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Resultantes internas do pilar ">']
    out.append('<rect width="820" height="462" fill="white"/>')
    out.append('<defs><marker id="arr-force-right-pfc" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#475569"/></marker><marker id="arr-force-left-pfc" markerWidth="8" markerHeight="8" refX="1" refY="4" orient="auto"><path d="M8,0 L0,4 L8,8 z" fill="#475569"/></marker></defs>')
    out.append('<style>.t{font-family:Arial,sans-serif;font-size:13px;fill:#243447}.s{font-family:Arial,sans-serif;font-size:11px;fill:#64748b}.b{font-family:Arial,sans-serif;font-size:14px;font-weight:700;fill:#1f3c58}</style>')
    out.append(f'<line x1="{axis_x}" y1="{top-18}" x2="{axis_x}" y2="{bottom+15}" stroke="#475569"/>')
    out.append(f'<text x="{axis_x-155}" y="{bottom+30}" class="s">compressão ←</text><text x="{axis_x+42}" y="{bottom+30}" class="s">→ tração</text>')

    # Fc e Fsc podem atuar praticamente à mesma cota; os rótulos são
    # deliberadamente desencontrados para preservar a leitura.
    # A geometria de Fc e Fsc não muda: apenas separam-se os rótulos.
    area_sc = float(arm['Asc_prov_cm2']) if arm else float(ver.get('Asc_req_cm2', 0.0))
    proximas = area_sc > 1e-10 and abs(yp(y_fc) - yp(a_cm)) < 42.0
    texto_fc = min(yp(y_fc), yp(a_cm)) - 15.0 if proximas else None
    texto_fsc = max(yp(y_fc), yp(a_cm)) + 27.0 if proximas else None
    arrow(y_fc, Fc, f'Fc = {_fmt_pt2(Fc)} kN', '#0f766e', texto_fc)
    if area_sc > 1e-10:
        arrow(a_cm, Fsc, f'Fsc = {_fmt_pt2(Fsc)} kN', '#d97706', texto_fsc)
    arrow(d_cm, Fst_signed, f'Fst = {_fmt_pt2(Fst)} kN', '#2563eb')

    # Resultante axial externa, desenhada no sentido oposto às compressões
    # internas: Fc + Fsc = Fst (se tracionada) + NEd.
    y_mid = yp(h_cm / 2.0)
    n_len = NEd * scale
    x_n = axis_x + n_len
    out.append(f'<line x1="{axis_x}" y1="{y_mid:.2f}" x2="{x_n:.2f}" y2="{y_mid:.2f}" stroke="#7c3aed" stroke-width="3" stroke-dasharray="5 4"/>')
    out.append(f'<polygon points="{x_n:.2f},{y_mid:.2f} {x_n-12:.2f},{y_mid-7:.2f} {x_n-12:.2f},{y_mid+7:.2f}" fill="#7c3aed"/>')
    out.append(f'<text x="{x_n+12:.2f}" y="{y_mid+20:.2f}" text-anchor="start" class="t" style="fill:#7c3aed">NEd (ação) = {_fmt_pt2(NEd)} kN</text>')
    out.append('<text x="30" y="28" class="b">Equilíbrio das forças internas</text>')
    rodape = (f'Residual axial = {_fmt_pt2(ver["residual_N_kN"])} kN; MRd = {_fmt_pt2(ver["M_Rd_kNm"])} kNm.'
              if arm else
              f'Dimensionamento: residual axial = {_fmt_pt2(ver["residual_N_kN"])} kN; sem MRd da secção fornecida.')
    out.append(f'<text x="30" y="413" class="s">NEd é uma ação exterior, em oposição às resultantes internas comprimidas.</text>')
    out.append(f'<text x="30" y="436" class="s">{rodape}</text>')
    out.append('</svg>')
    return ''.join(out)


def gerar_graficos_materiais_svg(f_ck, f_cd, f_yd, E_s, epsilon_c,
                                 epsilon_st=0.0, epsilon_sc=None, marcadores_aco=None,
                                 casas_apresentacao=3, casas_epsilon=None,
                                 estado_teorico=False):
    """Estado resistente final, não estado de serviço sob MEd.

    A curva bilinear de referência é apresentada para fck <= 50 MPa.
    O equilíbrio resistente continua a usar o bloco retangular equivalente.
    Não se apresenta extrapolação para fck > 50 MPa, porque essas classes
    estão fora do âmbito do modelo implementado nesta versão.
    """
    from html import escape

    def fmt_apresentacao(valor):
        numero = float(valor)
        return f"{numero:.{int(casas_apresentacao)}f}".replace(".", ",")

    def fmt_epsilon(valor):
        casas = casas_apresentacao if casas_epsilon is None else casas_epsilon
        numero = float(valor)
        return f"{numero:.{int(casas)}f}".replace(".", ",")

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
                 f'{label}: {fmt_epsilon(e * 1000.0)} ‰; {fmt_apresentacao(s)} MPa', 12, color)

    if f_ck <= 50:
        eps_c3 = PILAR_EPSILON_C3
        concrete = [(0.0, 0.0), (eps_c3, f_cd), (PILAR_EPSILON_CU3, f_cd)]
        sigma_c_ref = f_cd * min(1.0, max(0.0, epsilon_c / eps_c3))
        panel(18, 'Betão — modelo bilinear de referência', 0.0042, f_cd * 1.2,
              concrete, [(epsilon_c, sigma_c_ref, 'Fibra superior', '#0f766e')],
              [(eps_c3, 'c3', fmt_apresentacao(eps_c3 * 1000.0)), (PILAR_EPSILON_CU3, 'cu3', fmt_apresentacao(PILAR_EPSILON_CU3 * 1000.0))])
    else:
        text(18, 27, 'Betão — referência indisponível', 16)
        text(18, 110, 'fck > 50 MPa: rever os parâmetros do modelo.')
        text(18, 135, 'Não se apresenta uma curva extrapolada.')
        text(18, 296, f'Extensão usada no cálculo: {fmt_epsilon(epsilon_c*1000.0)} ‰', 12)

    eps_yd = f_yd / E_s

    # Os marcadores podem ser fornecidos explicitamente para refletir o estado
    # real da armadura. Isto evita identificar como "tração" um varão que, em
    # secções integralmente comprimidas, está apenas menos comprimido.
    if marcadores_aco is not None:
        markers = []
        for i, m in enumerate(marcadores_aco):
            e = max(0.0, float(m.get("epsilon", 0.0)))
            label = str(m.get("label", "Aço"))
            color = str(m.get("color", '#2563eb' if i == 0 else '#c2410c'))
            markers.append((e, min(E_s * e, f_yd), label, color))
        max_eps_aco = max((m[0] for m in markers), default=0.0)
    else:
        # Quando não são fornecidos marcadores explícitos, são usados os estados
        # de deformação das duas armaduras resistentes.
        markers = [(epsilon_st, min(E_s * epsilon_st, f_yd),
                    'Tração (ponto cheio)', '#2563eb')]
        if epsilon_sc is not None:
            markers.append((epsilon_sc, min(E_s * epsilon_sc, f_yd),
                            'Compressão (círculo)', '#c2410c'))
        max_eps_aco = max(epsilon_st, epsilon_sc or 0.0)

    end = 1.2 * max(max_eps_aco, eps_yd)
    panel(398, 'Aço — modelo do cálculo', end, f_yd * 1.2,
          [(0, 0), (eps_yd, f_yd), (end, f_yd)], markers,
          [(eps_yd, 'yd', fmt_epsilon(eps_yd * 1000.0))])
    text(18, 352, ('Dimensionamento — áreas de armadura requeridas.' if estado_teorico else 'Estado resistente em MRd; valores em módulo. Não representa o estado sob MEd.'), 12)
    text(18, 372, 'Betão: modelo bilinear (εc3/εcu3); equilíbrio pelo bloco retangular equivalente. Aço: lei elasto-plástica.', 12)
    out.append('</svg>')
    return ''.join(out)


def gerar_graficos_materiais_pilar_svg(resultado_pilar):
    """Reutiliza os modelos constitutivos existentes com marcadores do estado final."""
    _entrada, _arm, ver = _resultado_pilar_pronto_para_graficos(resultado_pilar)
    materiais = resultado_pilar["materiais"]
    arm = resultado_pilar.get("armaduras")
    area_superior = (float(arm["Asc_prov_cm2"]) if arm
                     else float(resultado_pilar["solucao_teorica"]["Asc_req_cm2"]))
    marcadores = [
        {
            "epsilon": abs(float(ver["epsilon_st"])),
            "label": "Face inferior (oposta)",
            "color": "#2563eb",
        },
    ]
    if area_superior > 1e-10:
        marcadores.append({
            "epsilon": abs(float(ver["epsilon_sc"])),
            "label": "Face superior (comprimida)",
            "color": "#d97706",
        })
    return gerar_graficos_materiais_svg(
        f_ck=float(resultado_pilar["entrada"]["f_ck_MPa"]),
        f_cd=float(materiais["f_cd_MPa"]),
        f_yd=float(materiais["f_yd_MPa"]),
        E_s=PILAR_E_S_MPA,
        epsilon_c=PILAR_EPSILON_CU3,
        marcadores_aco=marcadores,
        casas_apresentacao=2,
        casas_epsilon=4,
        estado_teorico=("verificacao_resistente" not in resultado_pilar),
    )


def gerar_graficos_pilar_flexao_composta(resultado_pilar):
    """Acrescenta a representação gráfica ao resultado resistente já verificado."""
    resultado = dict(resultado_pilar)
    resultado["secao_deformacoes_svg"] = gerar_secao_deformacoes_pilar_svg(resultado_pilar)
    resultado["desenho_svg"] = gerar_secao_pilar_svg(resultado_pilar)
    resultado["diagrama_deformacoes_svg"] = gerar_diagrama_deformacoes_pilar_svg(resultado_pilar)
    resultado["diagrama_tensoes_svg"] = gerar_diagrama_tensoes_pilar_svg(resultado_pilar)
    resultado["diagrama_forcas_svg"] = gerar_diagrama_forcas_pilar_svg(resultado_pilar)
    resultado["graficos_materiais_svg"] = gerar_graficos_materiais_pilar_svg(resultado_pilar)
    fornecida = "verificacao_resistente" in resultado_pilar and "armaduras" in resultado_pilar
    resultado["graficos_pilar"] = {
        "estado": "estado_resistente_final_com_armaduras_fornecidas" if fornecida else "dimensionamento_sem_selecao",
        "X_cm": (resultado_pilar["verificacao_resistente"]["X_cm"] if fornecida
                 else resultado_pilar["solucao_teorica"]["X_cm"]),
        "fonte": "resultado_resistente_final" if fornecida else "equilibrio_do_dimensionamento",
    }
    return resultado


def gerar_secao_deformacoes_pilar_svg(resultado_pilar):
    """Representa a compatibilidade do pilar sem assumir tração na face oposta.

    Quando ainda não existe disposição construtiva, são representadas apenas as
    armaduras teóricas e a posição teórica do eixo neutro.
    """
    from .secao_deformacoes_service import gerar_secao_deformacoes_svg

    entrada = resultado_pilar["entrada"]
    fornecida = ("armaduras" in resultado_pilar
                 and "verificacao_resistente" in resultado_pilar)
    estado = (resultado_pilar["verificacao_resistente"] if fornecida
              else resultado_pilar["solucao_teorica"])
    areas = resultado_pilar["armaduras"] if fornecida else None
    inferior = (areas["Ast_prov_cm2"] if fornecida else estado["Ast_req_cm2"])
    superior = (areas["Asc_prov_cm2"] if fornecida else estado["Asc_req_cm2"])
    estado_oposto = estado["armadura_oposta_estado"]
    eps_oposta = abs(estado["epsilon_st"]) if estado_oposto == "tracao" else -abs(estado["epsilon_st"])
    camadas = ({
        "inferior": areas["face_oposta"],
        "superior": areas["face_comprimida"],
    } if fornecida else None)
    return gerar_secao_deformacoes_svg(
        b_cm=entrada["b_cm"], h_cm=entrada["h_cm"],
        d_cm=entrada["d_cm"], a_cm=entrada["a_cm"],
        X_cm=estado["X_cm"], eps_cu=PILAR_EPSILON_CU3,
        eps_st=eps_oposta, eps_sc=-abs(estado["epsilon_sc"]),
        area_inferior_cm2=inferior, area_superior_cm2=superior,
        designacao_inferior="Face oposta, A_st" if fornecida else "Face oposta, A_st,req",
        designacao_superior="Face comprimida, A_sc" if fornecida else "Face comprimida, A_sc,req",
        legenda=("Pilar — estado resistente final" if fornecida
                 else "Pilar — dimensionamento da secção"),
        estado_inferior=estado_oposto, camadas=camadas,
    )


def preparar_apresentacao_teorica_pilar(resultado_pilar):
    """Gera a memória e TODOS os gráficos apenas a partir do dimensionamento.

    Não cria armaduras fornecidas nem uma capacidade M_Rd fictícia.
    """
    resultado = gerar_memoria_calculo_pilar_flexao_composta(resultado_pilar)
    return gerar_graficos_pilar_flexao_composta(resultado)


def preparar_verificacoes_visuais_pilar(resultado):
    """Disponibiliza as deformações do pilar para leitura em permilagem.

    Mantém a convenção de sinais do motor e utiliza os seus resultados,
    sem repetir a pesquisa do eixo neutro ou a verificação resistente.
    """
    if resultado.get("status") not in ("Sucesso", "Parcial"):
        return resultado
    teorico = resultado["solucao_teorica"]
    resultado["apresentacao_verificacoes"] = {
        "epsilon_sc_permille": 1000.0 * teorico["epsilon_sc"],
        "epsilon_st_permille": 1000.0 * teorico["epsilon_st"],
        "epsilon_st_abs_permille": 1000.0 * abs(teorico["epsilon_st"]),
        "epsilon_yd_permille": 1000.0 * resultado["materiais"]["epsilon_yd"],
    }
    return resultado
