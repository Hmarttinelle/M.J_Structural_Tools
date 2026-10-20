"""Normalização exclusivamente editorial de memórias antigas para apresentação.

A função não altera dados, equações, entradas, verificações ou registos guardados.
Conservam-se os identificadores internos para permitir ler históricos anteriores.
"""

_SUBSTITUICOES = (
    ("Tensões da solução teórica", "Tensões do dimensionamento"),
    ("Equilíbrio da solução teórica", "Equilíbrio das forças internas"),
    ("Área teórica da armadura tracionada", "Área requerida da armadura tracionada"),
    ("Áreas teóricas das armaduras", "Áreas de armadura requeridas"),
    ("Área teórica da armadura da face comprimida", "Área requerida da armadura da face comprimida"),
    ("Área teórica da armadura da face oposta", "Área requerida da armadura da face oposta"),
    ("Área longitudinal teórica total", "Área longitudinal total requerida"),
    ("Forças internas do modelo teórico", "Forças internas do dimensionamento"),
    ("Deformações e verificação final do modelo teórico", "Deformações e verificação final do dimensionamento"),
    ("Verificação das áreas teóricas", "Verificação das áreas requeridas"),
    ("Dimensionamento teórico concluído", "Dimensionamento concluído"),
    ("X_teórico", "X_dim"),
)


def normalizar_memoria_antiga_para_apresentacao(resultado):
    """Devolve cópia com textos normalizados, sem modificar a memória guardada."""
    if not isinstance(resultado, dict):
        return resultado
    novo = dict(resultado)
    if isinstance(novo.get("mensagem"), str):
        texto = novo["mensagem"]
        for anterior, atual in _SUBSTITUICOES:
            texto = texto.replace(anterior, atual)
        novo["mensagem"] = texto
    passos = novo.get("passos")
    if isinstance(passos, list):
        copia_passos = []
        for passo in passos:
            if not isinstance(passo, dict):
                copia_passos.append(passo)
                continue
            copia = dict(passo)
            for chave in ("titulo", "calculo", "observacao", "resultado", "substituicao"):
                if isinstance(copia.get(chave), str):
                    texto = copia[chave]
                    for anterior, atual in _SUBSTITUICOES:
                        texto = texto.replace(anterior, atual)
                    copia[chave] = texto
            copia_passos.append(copia)
        novo["passos"] = copia_passos
    return novo
