from django import template
import re

register = template.Library()


@register.filter(name="num4")
def num4(value):
    """Apresenta valores numéricos com quatro casas decimais e vírgula decimal.

    O filtro destina-se apenas à apresentação. Os valores usados nos cálculos
    mantêm a precisão integral em ponto flutuante no serviço de cálculo.
    """
    if value in (None, ""):
        return ""
    try:
        return f"{float(value.replace(',', '.') if isinstance(value, str) else value):.4f}".replace(".", ",")
    except (TypeError, ValueError):
        return value


@register.filter(name="num2")
def num2(value):
    """Apresenta valores numéricos com duas casas decimais e vírgula decimal.

    O filtro atua apenas na apresentação. A precisão integral dos valores
    mantém-se no serviço de cálculo e não é afetada pelo arredondamento visual.
    """
    if value in (None, ""):
        return ""
    try:
        numero = float(value.replace(',', '.') if isinstance(value, str) else value)
        if abs(numero) < 0.005:
            numero = 0.0
        return f"{numero:.2f}".replace(".", ",")
    except (TypeError, ValueError):
        return value


@register.filter(name="normalizar_latex_memoria")
def normalizar_latex_memoria(expressao):
    """Reconstitui o espaçamento entre comandos e variáveis nas memórias antigas.

    Algumas expressões persistidas contêm o comando de espaçamento seguido
    imediatamente de uma variável. A separação destina-se exclusivamente à
    composição tipográfica e não modifica o conteúdo matemático da expressão.
    """
    if not expressao:
        return ""
    return re.sub(r"(\\q?quad)(?=[A-Za-z])", r"\1 ", str(expressao))
