"""Conversão das expressões matemáticas da memória para HTML de impressão.

O módulo limita-se à representação tipográfica. As grandezas, as equações e
os critérios de verificação são definidos exclusivamente pelos serviços de
cálculo estrutural.
"""

from html import escape
import re

_SIMBOLOS = {
    "varepsilon": "ε", "epsilon": "ε", "alpha": "α", "beta": "β",
    "gamma": "γ", "Delta": "Δ", "lambda": "λ", "eta": "η",
    "mu": "μ", "phi": "φ", "psi": "ψ", "sigma": "σ", "xi": "ξ",
    "omega": "ω", "rho": "ρ", "zeta": "ζ", "pi": "π",
    "geq": "≥", "leq": "≤", "ge": "≥", "le": "≤", "neq": "≠",
    "approx": "≈", "rightarrow": "→", "Rightarrow": "⇒",
    "implies": "⇒", "pm": "±", "cdot": "×", "times": "×",
    "sum": "Σ", "prime": "′", "max": "máx", "min": "mín", "ln": "ln",
}


def formatar_latex_para_html(expressao):
    """Representa a notação utilizada nas memórias, preservando índices e frações.

    O processamento dos grupos é recursivo, para permitir frações com índices
    ou outras frações no numerador e no denominador. O texto simples é escapado
    antes de ser incluído no HTML do relatório.
    """
    if not expressao:
        return ""
    texto = str(expressao)

    def converter(texto_local):
        resultado = []
        i = 0
        while i < len(texto_local):
            char = texto_local[i]
            if char == "\\":
                if i + 1 < len(texto_local) and texto_local[i + 1] == "\\":
                    resultado.append("<br>")
                    i += 2
                    continue
                # Recuperação de memórias antigas com o comando de espaçamento
                # imediatamente adjacente a uma variável (por exemplo, \quadA_s).
                # É uma correção exclusivamente tipográfica, sem alterar a equação.
                if texto_local.startswith(r"\qquad", i):
                    resultado.append("&emsp;&emsp;")
                    i += len(r"\qquad")
                    continue
                if texto_local.startswith(r"\quad", i):
                    resultado.append("&emsp;")
                    i += len(r"\quad")
                    continue
                match = re.match(r"\\([a-zA-Z]+|[^a-zA-Z])", texto_local[i:])
                if not match:
                    resultado.append("\\")
                    i += 1
                    continue
                comando = match.group(1)
                i += len(match.group(0))
                if comando == "frac" and i < len(texto_local) and texto_local[i] == "{":
                    # O grupo é extraído no contexto local para incluir aninhamentos.
                    def obter_grupo(posicao):
                        if posicao >= len(texto_local) or texto_local[posicao] != "{":
                            return None, posicao
                        profundidade = 1
                        j = posicao + 1
                        while j < len(texto_local) and profundidade:
                            profundidade += (texto_local[j] == "{") - (texto_local[j] == "}")
                            j += 1
                        if profundidade:
                            return None, posicao
                        return texto_local[posicao + 1:j - 1], j
                    numerador, j = obter_grupo(i)
                    denominador, fim = obter_grupo(j)
                    if numerador is not None and denominador is not None:
                        resultado.append(
                            '<span class="fracao"><span class="numerador">'
                            + converter(numerador)
                            + '</span><span class="denominador">'
                            + converter(denominador)
                            + '</span></span>'
                        )
                        i = fim
                        continue
                if comando in ("mathrm", "text", "sqrt") and i < len(texto_local) and texto_local[i] == "{":
                    profundidade, j = 1, i + 1
                    while j < len(texto_local) and profundidade:
                        profundidade += (texto_local[j] == "{") - (texto_local[j] == "}")
                        j += 1
                    if not profundidade:
                        interior = converter(texto_local[i + 1:j - 1])
                        resultado.append("√(" + interior + ")" if comando == "sqrt" else interior)
                        i = j
                        continue
                if comando in ("left", "right", "displaylines"):
                    continue
                if comando in ("quad", "qquad"):
                    resultado.append("&emsp;")
                    continue
                if comando in (",", ";", " ", "!"):
                    resultado.append(" ")
                    continue
                resultado.append(escape(_SIMBOLOS.get(comando, "\\" + comando)))
                continue
            if char in ("_", "^"):
                # O acento primo identifica uma coordenada ou armadura distinta,
                # não uma potência, pelo que se representa junto ao símbolo.
                if char == "^" and texto_local[i + 1:].startswith(r"\prime"):
                    resultado.append("′")
                    i += len(r"^\prime")
                    continue
                etiqueta = "sub" if char == "_" else "sup"
                i += 1
                if i < len(texto_local) and texto_local[i] == "{":
                    profundidade, j = 1, i + 1
                    while j < len(texto_local) and profundidade:
                        profundidade += (texto_local[j] == "{") - (texto_local[j] == "}")
                        j += 1
                    if not profundidade:
                        resultado.append(f"<{etiqueta}>" + converter(texto_local[i + 1:j - 1]) + f"</{etiqueta}>")
                        i = j
                        continue
                match = re.match(r"[a-zA-Z0-9,]+", texto_local[i:])
                if match:
                    resultado.append(f"<{etiqueta}>" + escape(match.group(0)) + f"</{etiqueta}>")
                    i += len(match.group(0))
                    continue
                resultado.append(char)
                continue
            if char not in "{}":
                resultado.append("," if char == "." and 0 < i < len(texto_local)-1
                                 and texto_local[i-1].isdigit() and texto_local[i+1].isdigit()
                                 else escape(char))
            i += 1
        return "".join(resultado)

    return converter(texto)
