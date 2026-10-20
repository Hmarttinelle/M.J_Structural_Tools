"""Utilitários de persistência dos resultados dos cálculos estruturais."""

CAMPOS_SVG_RESULTADO = (
    "desenho_svg",
    "secao_deformacoes_svg",
    "diagrama_deformacoes_svg",
    "diagrama_tensoes_svg",
    "diagrama_forcas_svg",
    "graficos_materiais_svg",
)


def preparar_resultado_para_historico(resultado):
    """Copia o resultado numérico e remove os gráficos que podem ser regenerados.

    A memória de cálculo e os resultados numéricos são mantidos. Os SVG são
    reconstruídos no detalhe do histórico e no relatório PDF, evitando duplicar
    conteúdo gráfico extenso no campo JSON da base de dados.
    """
    resultado_guardado = dict(resultado)
    for campo_svg in CAMPOS_SVG_RESULTADO:
        resultado_guardado.pop(campo_svg, None)
    resultado_guardado.pop("calculo_id", None)
    return resultado_guardado
