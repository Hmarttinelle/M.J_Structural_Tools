# calculos/views.py
from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib import messages
from django.db import transaction
from django.views.decorators.cache import never_cache
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST, require_GET
from weasyprint import HTML
from .services.nomenclatura_service import normalizar_memoria_antiga_para_apresentacao
from .services import viga_service, pilar_service, historico_service
from .models import HistoricoCalculo, SystemConfiguration
from .forms import SystemConfigurationForm
from types import SimpleNamespace

from .services.formatacao_matematica import formatar_latex_para_html

TIPOS_CALCULO_VIGA_ATUAIS = {
    'dimensionamento_viga_flexao_simples',
    'momento_resistente_viga_flexao_simples',
}


def _resultado_para_apresentacao(resultado, elemento):
    """Normaliza descrições antigas apenas na vista, preservando o histórico."""
    apresentado = normalizar_memoria_antiga_para_apresentacao(resultado)
    if isinstance(apresentado, dict) and apresentado.get('status') == 'Parcial':
        apresentado = dict(apresentado)
        modulo = 'pilar' if elemento == 'Pilar' else 'viga'
        apresentado['mensagem'] = (
            f'Dimensionamento da viga concluído. Áreas de armadura requeridas determinadas.'
            if modulo == 'viga' else
            'Dimensionamento do pilar concluído. Áreas de armadura requeridas determinadas.'
        )
    return apresentado


def _salvar_calculo_no_historico(request, elemento, resultado):
    """Guarda os dados numéricos e a memória, sem duplicar os gráficos SVG."""
    if (
        resultado.get('status') == 'Sucesso'
        or (
            elemento == 'Viga'
            and resultado.get('status') == 'Parcial'
            and resultado.get('dimensionamento_teorico_concluido') is True
            and resultado.get('tipo_calculo') == 'dimensionamento_viga_flexao_simples'
        )
        or (
            elemento == 'Pilar'
            and resultado.get('status') == 'Parcial'
            and resultado.get('dimensionamento_teorico_concluido') is True
            and resultado.get('tipo_calculo') == 'flexao_composta_com_compressao'
        )
    ):
        input_data_copy = request.POST.copy().dict()
        input_data_copy.pop('csrfmiddlewaretoken', None)
        # São guardados apenas os dados utilizados pelo formulário, mesmo que um pedido
        # antigo ou manual continue a enviá-las.
        for chave in ('procurar_armaduras', 'c_nom_cm',
                      'phi_estribo_mm', 'dg_mm'):
            input_data_copy.pop(chave, None)
        resultado_final_para_db = historico_service.preparar_resultado_para_historico(
            resultado
        )
        calculo_obj = HistoricoCalculo.objects.create(
            elemento=elemento,
            input_data=input_data_copy,
            resultado_final=resultado_final_para_db
        )
        return calculo_obj
    return None


CLASSES_BETAO = {
    '20': 'C20/25',
    '25': 'C25/30',
    '30': 'C30/37',
    '35': 'C35/45',
    '40': 'C40/50',
    '45': 'C45/55',
    '50': 'C50/60',
}


def _normalizar_numero_input(value):
    """Normaliza valores numéricos guardados como texto para apresentação."""
    try:
        numero = float(value)
    except (TypeError, ValueError):
        return str(value)

    if numero.is_integer():
        return str(int(numero))

    return str(value)


def _formatar_numero_pt2(value):
    """Formata um valor numérico para apresentação com duas casas decimais."""
    try:
        numero = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return value
    if abs(numero) < 0.005:
        numero = 0.0
    return f"{numero:.2f}".replace(".", ",")


def _formatar_valor_input(key, value, elemento=None, input_data=None):
    if key == 'f_ck':
        valor = _normalizar_numero_input(value)
        return CLASSES_BETAO.get(valor, valor)

    if key == 'f_yk':
        valor = _normalizar_numero_input(value)
        return f"A{valor}"

    if elemento in ('Pilar', 'Viga'):
        return _formatar_numero_pt2(value)

    return value


def _rotulo_input(elemento, key, rotulo_padrao, input_data=None):
    """Adapta o rótulo ao significado físico do parâmetro em cada modo."""
    if elemento == 'Pilar' and key == 'M_Ed':
        return 'Momento fletor de cálculo'

    if elemento == 'Pilar' and key == 'N_Ed':
        return 'Esforço normal de cálculo'

    if elemento in ('Pilar', 'Viga') and key == 'a':
        return 'Posição da armadura superior (a′)'

    if elemento == 'Viga' and key == 'a_superior':
        return 'Posição da armadura superior (a′)'

    if elemento == 'Viga' and key == 'M_Ed':
        modo_calculo = (input_data or {}).get(
            'modo_calculo',
            'dimensionamento'
        )
        if modo_calculo == 'momento_resistente':
            return 'Momento atuante (opcional)'
        return 'Momento fletor de cálculo'

    return rotulo_padrao


def _input_deve_ser_mostrado(elemento, input_data, key):
    """Filtra metadados e campos vazios sem significado físico no registo."""
    # O modo é metadado de controlo e não um parâmetro físico de entrada.
    if key in ('modo_calculo', 'procurar_armaduras', 'c_nom_cm', 'phi_estribo_mm', 'dg_mm'):
        return False

    valor = input_data.get(key)
    if valor in (None, ''):
        return False

    if elemento == 'Viga':
        modo_calculo = input_data.get('modo_calculo', 'dimensionamento')

        # A posição da camada comprimida só é relevante quando existe essa armadura.
        if key == 'a':
            try:
                area_comprimida = float(str(input_data.get('Asc', '0')).replace(',', '.'))
            except (TypeError, ValueError):
                area_comprimida = 0.0
            if modo_calculo != 'momento_resistente' or area_comprimida <= 0.0:
                return False

        # Uma área nula de armadura comprimida não acrescenta informação útil.
        if key == 'Asc':
            try:
                if float(str(valor).replace(',', '.')) <= 0.0:
                    return False
            except (TypeError, ValueError):
                return False

        # No cálculo de M_Rd, M_Ed é opcional e só aparece se tiver sido fornecido.
        if modo_calculo == 'momento_resistente' and key == 'M_Ed' and valor in (None, ''):
            return False

        return True

    if elemento == 'Pilar':
        return key in {
            'b', 'h', 'd', 'a', 'N_Ed', 'M_Ed',
            'f_ck', 'f_yk', 'alpha_cc',
                    }

    return True


def _obter_input_map():
    """Mapa único dos parâmetros apresentados no histórico e no relatório PDF."""
    return {
        'b': {
            'label': 'Largura',
            'symbol': 'b',
            'unit': 'mm',
        },
        'h': {
            'label': 'Altura',
            'symbol': 'h',
            'unit': 'mm',
        },
        'd': {
            'label': 'Altura útil',
            'symbol': 'd',
            'unit': 'cm',
        },
        'a': {
            'label': 'Posição da armadura superior',
            'symbol': 'a′',
            'unit': 'cm',
        },
        'a_superior': {
            'label': 'Posição da armadura superior',
            'symbol': 'a′',
            'unit': 'cm',
        },

        'alpha_cc': {
            'label': 'Coeficiente do betão',
            'symbol': r'\alpha_{cc}',
            'unit': '',
        },
        'N_Ed': {
            'label': 'Esforço normal de cálculo',
            'symbol': 'N_{Ed}',
            'unit': 'kN',
        },
        'f_ck': {
            'label': 'Classe do Betão',
            'symbol': 'f_{ck}',
            'unit': '',
        },
        'f_yk': {
            'label': 'Classe do Aço',
            'symbol': 'f_{yk}',
            'unit': '',
        },
        'f_cd': {
            'label': 'Resistência de cálculo do betão',
            'symbol': 'f_{cd}',
            'unit': 'MPa',
        },
        'f_yd': {
            'label': 'Tensão de cedência de cálculo do aço',
            'symbol': 'f_{yd}',
            'unit': 'MPa',
        },
        'M_Ed': {
            'label': 'Momento de 1.ª Ordem',
            'symbol': 'M_{Ed}',
            'unit': 'kNm',
        },
        'c_nom': {
            'label': 'Recobrimento',
            'symbol': 'c_{nom}',
            'unit': 'mm',
        },
        'phi_long': {
            'label': 'Diâmetro longitudinal',
            'symbol': r'\phi',
            'unit': 'mm',
        },
        'As': {
            'label': 'Área de armadura existente',
            'symbol': 'A_s',
            'unit': 'cm²',
        },
        'Ast': {
            'label': 'Área de armadura tracionada fornecida',
            'symbol': 'A_{st}',
            'unit': 'cm²',
        },
        'Asc': {
            'label': 'Área de armadura comprimida fornecida',
            'symbol': 'A_{sc}',
            'unit': 'cm²',
        },
    }


def index_view(request):
    return render(request, 'calculos/index.html')


def _numero_entrada_pt(valor):
    """Converte vírgula ou ponto decimal sem limitar a precisão da entrada."""
    return float(str(valor).strip().replace(",", "."))


def viga_view(request):
    context = {
        'modo_calculo': 'dimensionamento',
    }

    if request.method == 'POST':
        modo_calculo = request.POST.get(
            'modo_calculo',
            'dimensionamento'
        )

        context['modo_calculo'] = modo_calculo
        context['input_data'] = request.POST

        try:
            if modo_calculo not in (
                'dimensionamento',
                'momento_resistente',
            ):
                raise ValueError(
                    "Modo de cálculo de viga não reconhecido."
                )

            if modo_calculo == 'momento_resistente':
                b_cm = _numero_entrada_pt(request.POST.get('b'))
                h_cm = _numero_entrada_pt(request.POST.get('h'))
                d_cm = _numero_entrada_pt(request.POST.get('d'))
                f_ck_MPa = _numero_entrada_pt(request.POST.get('f_ck'))
                f_yk_MPa = _numero_entrada_pt(request.POST.get('f_yk'))
                alpha_cc = _numero_entrada_pt(request.POST.get('alpha_cc', '1.00'))
                Ast_cm2 = _numero_entrada_pt(request.POST.get('Ast'))

                Asc_raw = request.POST.get('Asc')
                Asc_cm2 = (
                    _numero_entrada_pt(Asc_raw)
                    if Asc_raw not in (None, '')
                    else 0.0
                )

                a_raw = request.POST.get('a')
                a_cm = (
                    _numero_entrada_pt(a_raw)
                    if a_raw not in (None, '')
                    else None
                )

                M_Ed_raw = request.POST.get('M_Ed')
                M_Ed_kNm = (
                    _numero_entrada_pt(M_Ed_raw)
                    if M_Ed_raw not in (None, '')
                    else None
                )

                resultado = viga_service.calcular_momento_resistente_viga_flexao_simples(
                    b_cm=b_cm,
                    h_cm=h_cm,
                    d_cm=d_cm,
                    f_ck_MPa=f_ck_MPa,
                    f_yk_MPa=f_yk_MPa,
                    alpha_cc=alpha_cc,
                    Ast_cm2=Ast_cm2,
                    Asc_cm2=Asc_cm2,
                    a_cm=a_cm,
                    M_Ed_kNm=M_Ed_kNm,
                )
                resultado['modo_calculo'] = 'momento_resistente'

                resultado = viga_service.preparar_apresentacao_momento_resistente_viga(
                    resultado
                )
                verificacoes = resultado['verificacoes']

                if verificacoes['M_Ed_fornecido']:
                    resultado['mensagem'] = (
                        'Momento resistente determinado. O momento atuante '
                        'fornecido satisfaz a resistência da secção.'
                        if verificacoes['verificacao_resistente']
                        else 'Momento resistente determinado. O momento atuante '
                        'fornecido ultrapassa a resistência da secção.'
                    )
                else:
                    resultado['mensagem'] = (
                        'Momento resistente determinado para as áreas de armadura fornecidas.'
                    )

                calculo_obj = _salvar_calculo_no_historico(
                    request, 'Viga', resultado
                )
                if calculo_obj:
                    resultado['calculo_id'] = calculo_obj.id
                context['resultado'] = resultado

            else:
                b_cm = _numero_entrada_pt(request.POST.get('b'))
                h_cm = _numero_entrada_pt(request.POST.get('h'))
                d_cm = _numero_entrada_pt(request.POST.get('d'))
                f_ck_MPa = _numero_entrada_pt(request.POST.get('f_ck'))
                f_yk_MPa = _numero_entrada_pt(request.POST.get('f_yk'))
                M_Ed_kNm = _numero_entrada_pt(request.POST.get('M_Ed'))
                alpha_cc = _numero_entrada_pt(request.POST.get('alpha_cc', '1.00'))
                a_superior_raw = request.POST.get('a_superior')
                a_superior_cm = (
                    _numero_entrada_pt(a_superior_raw)
                    if a_superior_raw not in (None, '')
                    else None
                )

                resultado = viga_service.dimensionar_viga_flexao_simples(
                    b_cm=b_cm,
                    h_cm=h_cm,
                    d_cm=d_cm,
                    M_Ed_kNm=M_Ed_kNm,
                    f_ck_MPa=f_ck_MPa,
                    f_yk_MPa=f_yk_MPa,
                    alpha_cc=alpha_cc,
                    a_superior_cm=a_superior_cm,
                )
                resultado['modo_calculo'] = 'dimensionamento'

                # O resultado apresenta as áreas requeridas pelo dimensionamento.
                # Uma área superior ao limite adotado não constitui uma solução
                # válida, mesmo que o sistema de equações tenha convergido.
                resultado = viga_service.preparar_dimensionamento_teorico(resultado)
                resultado['dimensionamento_teorico_concluido'] = True
                if not resultado.get('area_maxima_satisfeita', True):
                    resultado['mensagem'] = (
                        'Dimensionamento calculado, mas o limite máximo de aço '
                        'adotado para a secção foi ultrapassado. '
                        'As áreas requeridas não constituem uma solução admissível.'
                    )

                # As áreas dimensionadas possuem resultados autónomos
                # e ficam disponíveis no histórico.
                # Os gráficos são reconstruídos a partir do estado teórico,
                # sem criar uma resistência de secção fornecida.
                if resultado.get('status') == 'Parcial':
                    resultado = viga_service.preparar_apresentacao_teorica_viga(resultado)
                calculo_obj = _salvar_calculo_no_historico(request, 'Viga', resultado)
                if calculo_obj:
                    resultado['calculo_id'] = calculo_obj.id
                # Mantém a via de relatório da sessão apenas como compatibilidade
                # para instalações anteriores sem registos teóricos guardados.
                request.session.pop('ultimo_dimensionamento_teorico_viga', None)
                context['resultado'] = resultado

        except (ValueError, TypeError, ZeroDivisionError) as e:
            mensagem_erro = f'Erro no cálculo: {e}'
            if modo_calculo == 'momento_resistente':
                try:
                    area_tracao = _numero_entrada_pt(request.POST.get('Ast'))
                    area_compressao = _numero_entrada_pt(request.POST.get('Asc') or '0')
                except (TypeError, ValueError):
                    pass
                else:
                    if area_compressao > area_tracao:
                        mensagem_erro += (
                            ' Confirme a correspondência das áreas: A_st refere-se'
                            ' à armadura inferior tracionada e A_sc à superior comprimida.'
                        )
            context['resultado'] = {
                'status': 'Erro',
                'modo_calculo': modo_calculo,
                'mensagem': mensagem_erro,
            }

    return render(
        request,
        'calculos/viga_dimensionamento.html',
        context,
    )


def pilar_view(request):
    """Dimensionamento da flexão composta do pilar."""
    context = {
    }

    if request.method == 'POST':
        context['input_data'] = request.POST
        try:
            b_cm = _numero_entrada_pt(request.POST.get('b'))
            h_cm = _numero_entrada_pt(request.POST.get('h'))
            d_cm = _numero_entrada_pt(request.POST.get('d'))
            a_cm = _numero_entrada_pt(request.POST.get('a'))
            N_Ed_kN = _numero_entrada_pt(request.POST.get('N_Ed'))
            M_Ed_kNm = _numero_entrada_pt(request.POST.get('M_Ed'))
            f_ck_MPa = _numero_entrada_pt(request.POST.get('f_ck'))
            f_yk_MPa = _numero_entrada_pt(request.POST.get('f_yk'))
            alpha_cc = _numero_entrada_pt(request.POST.get('alpha_cc', '1.00'))

            resultado = pilar_service.dimensionar_pilar_flexao_composta(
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

            # O resultado deste módulo representa as áreas de armadura requeridas.
            resultado['status'] = 'Parcial'
            resultado['dimensionamento_teorico_concluido'] = True
            resultado['mensagem'] = (
                'Dimensionamento do pilar concluído. '
                'Áreas de armadura requeridas determinadas.'
            )
            resultado = pilar_service.preparar_apresentacao_teorica_pilar(resultado)

            # Guarda apenas o resultado teórico na base de dados.
            calculo_obj = _salvar_calculo_no_historico(request, 'Pilar', resultado)
            if calculo_obj:
                resultado['calculo_id'] = calculo_obj.id

            context['resultado'] = pilar_service.preparar_verificacoes_visuais_pilar(resultado)

        except (ValueError, TypeError, ZeroDivisionError) as e:
            context['resultado'] = {
                'status': 'Erro',
                'mensagem': f'Erro: {e}',
            }

    return render(request, 'calculos/pilar_dimensionamento.html', context)


def sapata_view(request):
    """Mantém compatibilidade com uma rota antiga da aplicação."""
    return redirect('pagina_inicial')


@never_cache
def historico_view(request):
    todos_os_calculos = HistoricoCalculo.objects.filter(
        elemento__in=('Viga', 'Pilar')
    ).order_by('-timestamp')

    # Apenas os registos produzidos pelos motores atuais são apresentados como
    # cálculos reproduzíveis. Os registos anteriores permanecem na base de dados.
    calculos = [
        calculo for calculo in todos_os_calculos
        if (
            calculo.elemento == 'Pilar'
            and calculo.resultado_final.get('tipo_calculo') == 'flexao_composta_com_compressao'
        ) or (
            calculo.elemento == 'Viga'
            and calculo.resultado_final.get('tipo_calculo') in TIPOS_CALCULO_VIGA_ATUAIS
        )
    ]
    context = {'calculos': calculos}
    return render(request, 'calculos/historico.html', context)


def historico_detalhe_view(request, calculo_id):
    try:
        calculo = HistoricoCalculo.objects.get(id=calculo_id)

        if calculo.elemento not in ('Viga', 'Pilar'):
            return redirect('historico_calculos')

        if (
            calculo.elemento == 'Pilar'
            and calculo.resultado_final.get('tipo_calculo') != 'flexao_composta_com_compressao'
        ):
            return redirect('historico_calculos')
        if (
            calculo.elemento == 'Viga'
            and calculo.resultado_final.get('tipo_calculo') not in TIPOS_CALCULO_VIGA_ATUAIS
        ):
            return redirect('historico_calculos')

        resultado_final = calculo.resultado_final
        input_data = calculo.input_data
        modo_calculo = resultado_final.get(
            'modo_calculo',
            input_data.get('modo_calculo', 'dimensionamento'),
        )

        context = {
            'calculo': {
                'id': calculo.id,
                'elemento': calculo.elemento,
                'timestamp': calculo.timestamp,
                'resultado_final': resultado_final,
                'modo_calculo': modo_calculo,
            }
        }

        if (
            calculo.elemento == 'Pilar'
            and resultado_final.get('tipo_calculo') == 'flexao_composta_com_compressao'
        ):
            resultado_render = (
                pilar_service.preparar_apresentacao_teorica_pilar(resultado_final)
                if resultado_final.get('status') == 'Parcial'
                else pilar_service.gerar_graficos_pilar_flexao_composta(resultado_final)
            )
            context['calculo']['resultado_final'] = resultado_render
            context['calculo']['desenho_svg'] = resultado_render.get('desenho_svg', '')
            resultado_final = resultado_render

        # Os SVG são reconstruídos a partir dos resultados numéricos guardados.
        # A apresentação não volta a executar o dimensionamento ou a resistência.
        if calculo.elemento == 'Viga':
            if modo_calculo == 'momento_resistente':
                resultado_render = viga_service.preparar_apresentacao_momento_resistente_viga(
                    resultado_final
                )
            else:
                resultado_render = (
                    viga_service.preparar_apresentacao_teorica_viga(resultado_final)
                    if resultado_final.get('status') == 'Parcial'
                    else viga_service.preparar_apresentacao_dimensionamento_viga(resultado_final)
                )
            context['calculo']['resultado_final'] = resultado_render
            context['calculo']['desenho_svg'] = resultado_render.get('desenho_svg', '')
            resultado_final = resultado_render

        # A normalização editorial de históricos não altera o registo persistido.
        context['calculo']['resultado_final'] = _resultado_para_apresentacao(resultado_final, calculo.elemento)

        input_map = _obter_input_map()
        input_formatado = []

        for key, value in input_data.items():
            if not _input_deve_ser_mostrado(
                calculo.elemento,
                input_data,
                key,
            ):
                continue

            if key in input_map:
                info = input_map[key]
                unit = info['unit']
                if calculo.elemento == 'Pilar' and key in ('b', 'h'):
                    unit = 'cm'
                if calculo.elemento == 'Viga' and key in ('b', 'h', 'd', 'a', 'a_superior'):
                    unit = 'cm'
                if calculo.elemento == 'Viga' and key in ('Ast', 'Asc', 'As'):
                    unit = 'cm²'
                input_formatado.append({
                    'label': _rotulo_input(
                        calculo.elemento,
                        key,
                        info['label'],
                        input_data,
                    ),
                    'symbol': info['symbol'],
                    'value': _formatar_valor_input(
                        key,
                        value,
                        calculo.elemento,
                        input_data,
                    ),
                    'unit': unit,
                })

        context['calculo']['input_data_formatado'] = input_formatado

        return render(
            request,
            'calculos/historico_detalhe.html',
            context,
        )

    except HistoricoCalculo.DoesNotExist:
        return redirect('historico_calculos')


@require_POST
def historico_delete_view(request, calculo_id):
    """
    Elimina um registo do histórico apenas através de POST.

    A interface envia o token CSRF no pedido, pelo que a operação destrutiva
    fica protegida contra pedidos GET acidentais.
    """
    eliminados, _ = HistoricoCalculo.objects.filter(id=calculo_id).delete()
    if eliminados:
        messages.success(request, f'Registo #{calculo_id} eliminado do histórico.')
    else:
        messages.warning(request, f'O registo #{calculo_id} já não existe no histórico.')
    return redirect('historico_calculos')


@require_POST
def historico_delete_selected_view(request):
    """Elimina apenas os registos selecionados, num único POST atómico.

    O redirect subsequente reconstrói o histórico diretamente da base de dados;
    evita-se o ciclo de vários fetch() com redirecionamentos invisíveis.
    """
    selecionados = request.POST.getlist('calculo_ids')
    if (not selecionados or len(selecionados) > 1000 or
            any(not valor.isdecimal() or int(valor) <= 0 for valor in selecionados)):
        messages.error(request, 'Selecione registos válidos para eliminar.')
        return redirect('historico_calculos')

    identificadores = set(map(int, selecionados))
    with transaction.atomic():
        # Evita que o pedido inclua registos de módulos fora do histórico atual.
        registos = HistoricoCalculo.objects.filter(
            id__in=identificadores, elemento__in=('Viga', 'Pilar')
        )
        ids_atuais = [reg.id for reg in registos if (
            (reg.elemento == 'Pilar' and
             reg.resultado_final.get('tipo_calculo') == 'flexao_composta_com_compressao') or
            (reg.elemento == 'Viga' and
             reg.resultado_final.get('tipo_calculo') in TIPOS_CALCULO_VIGA_ATUAIS)
        )]
        eliminados = len(ids_atuais)
        if eliminados:
            HistoricoCalculo.objects.filter(id__in=ids_atuais).delete()

    if eliminados:
        messages.success(request, f'{eliminados} registo(s) eliminado(s) do histórico.')
    else:
        messages.warning(request, 'Nenhum dos registos selecionados foi encontrado.')
    return redirect('historico_calculos')


def configuracao_view(request):
    config, created = SystemConfiguration.objects.get_or_create(id=1)

    if request.method == 'POST':
        form = SystemConfigurationForm(
            request.POST, request.FILES, instance=config
        )
        if form.is_valid():
            form.save()
            return redirect('pagina_inicial')
    else:
        form = SystemConfigurationForm(instance=config)

    return render(
        request,
        'calculos/configuracao.html',
        {'form': form}
    )


@require_GET
def gerar_relatorio_teorico_viga_view(request):
    """Gera o PDF da última análise teórica da viga sem guardar uma solução fictícia."""
    dados = request.session.get('ultimo_dimensionamento_teorico_viga')
    if not dados or not isinstance(dados, dict):
        return HttpResponse(
            'Não existe um dimensionamento recente nesta sessão.',
            status=404,
        )

    resultado = dados.get('resultado', {})
    if (
        resultado.get('status') != 'Parcial'
        or resultado.get('tipo_calculo') != 'dimensionamento_viga_flexao_simples'
        or resultado.get('modo_calculo') != 'dimensionamento'
    ):
        return HttpResponse('Relatório do dimensionamento não disponível.', status=404)

    calculo = SimpleNamespace(
        elemento='Viga',
        id='teorico',
        input_data=dados.get('entrada', {}),
        resultado_final=resultado,
    )
    return _gerar_pdf_de_calculo(request, calculo)


def gerar_relatorio_pdf_view(request, calculo_id):
    try:
        calculo = HistoricoCalculo.objects.get(id=calculo_id)
    except HistoricoCalculo.DoesNotExist:
        return HttpResponse(
            "Cálculo não encontrado.",
            status=404,
        )

    if calculo.elemento not in ('Viga', 'Pilar'):
        return HttpResponse(
            "Relatório não disponível para este módulo.",
            status=404,
        )

    if (
        calculo.elemento == 'Pilar'
        and calculo.resultado_final.get('tipo_calculo') != 'flexao_composta_com_compressao'
    ):
        return HttpResponse(
            "O relatório deste registo pertence a uma versão anterior do módulo do pilar.",
            status=404,
        )
    if (
        calculo.elemento == 'Viga'
        and calculo.resultado_final.get('tipo_calculo') not in TIPOS_CALCULO_VIGA_ATUAIS
    ):
        return HttpResponse(
            "O relatório deste registo pertence a uma versão anterior do módulo da viga.",
            status=404,
        )

    return _gerar_pdf_de_calculo(request, calculo)


def _nome_relatorio_calculo(calculo):
    """Nome previsível para guardar PDF; o sufixo é o ID real do histórico."""
    identificador = str(calculo.id)
    # A via legada de sessão não corresponde a qualquer registo persistido.
    if not identificador.isdecimal():
        identificador = 'sem_registo'
    if calculo.elemento == 'Viga':
        modo = getattr(calculo, 'modo_calculo', 'dimensionamento')
        categoria = ('momento_resistente' if modo == 'momento_resistente'
                     else 'dimensionamento')
        return f'relatorio_viga_{categoria}_{identificador}.pdf'
    if calculo.elemento == 'Pilar':
        return f'relatorio_pilar_{identificador}.pdf'
    raise ValueError('Elemento sem relatório PDF disponível.')


def _gerar_pdf_de_calculo(request, calculo):
    """Apresenta relatório de registo histórico ou de cálculo teórico transitório."""
    resultado_final = calculo.resultado_final
    calculo.modo_calculo = resultado_final.get(
        'modo_calculo',
        calculo.input_data.get(
            'modo_calculo',
            'dimensionamento',
        ),
    )

    if (
        calculo.elemento == 'Pilar'
        and resultado_final.get('tipo_calculo') == 'flexao_composta_com_compressao'
    ):
        resultado_render = (
            pilar_service.preparar_apresentacao_teorica_pilar(resultado_final)
            if resultado_final.get('status') == 'Parcial'
            else pilar_service.gerar_graficos_pilar_flexao_composta(resultado_final)
        )
        calculo.resultado_final = resultado_render
        calculo.desenho_svg = resultado_render.get('desenho_svg', '')
        resultado_final = resultado_render

    # Reconstrói os gráficos a partir do estado numérico guardado, sem repetir
    # o dimensionamento ou o cálculo do momento resistente.
    if calculo.elemento == 'Viga':
        if calculo.modo_calculo == 'momento_resistente':
            resultado_render = viga_service.preparar_apresentacao_momento_resistente_viga(
                resultado_final
            )
        elif resultado_final.get('status') == 'Parcial':
            # Regenera apenas as representações da solução teórica existente.
            resultado_render = viga_service.preparar_apresentacao_teorica_viga(
                dict(resultado_final)
            )
        else:
            resultado_render = viga_service.preparar_apresentacao_dimensionamento_viga(
                resultado_final
            )
        calculo.resultado_final = resultado_render
        calculo.desenho_svg = resultado_render.get('desenho_svg', '')
        resultado_final = resultado_render

    calculo.resultado_final = _resultado_para_apresentacao(resultado_final, calculo.elemento)

    input_map = _obter_input_map()
    input_formatado = []

    for key, value in calculo.input_data.items():
        if not _input_deve_ser_mostrado(
            calculo.elemento,
            calculo.input_data,
            key,
        ):
            continue

        if key in input_map:
            info = input_map[key]
            unit = info['unit']
            if calculo.elemento == 'Pilar' and key in ('b', 'h'):
                unit = 'cm'
            if calculo.elemento == 'Viga' and key in ('b', 'h', 'd', 'a', 'a_superior'):
                unit = 'cm'
            if calculo.elemento == 'Viga' and key in ('Ast', 'Asc', 'As'):
                unit = 'cm²'
            input_formatado.append({
                'label': _rotulo_input(
                    calculo.elemento,
                    key,
                    info['label'],
                    calculo.input_data,
                ),
                'value': _formatar_valor_input(
                    key,
                    value,
                    calculo.elemento,
                    calculo.input_data,
                ),
                'unit': unit,
            })

    calculo.input_data_formatado = input_formatado

    # Converte as fórmulas guardadas para a apresentação HTML usada
    # pelo WeasyPrint.
    if calculo.resultado_final.get('passos'):
        for passo in calculo.resultado_final['passos']:
            if passo.get('formula'):
                passo['formula_formatada'] = (
                    formatar_latex_para_html(
                        passo['formula']
                    )
                )

    # O nome do relatório identifica sempre o módulo, o modo e o registo.
    # A via de compatibilidade de sessão não possui um ID de histórico.
    nome_ficheiro = _nome_relatorio_calculo(calculo)
    calculo.nome_ficheiro = nome_ficheiro

    html_string = render_to_string(
        'calculos/relatorio_pdf.html',
        {'calculo': calculo},
        request=request,
    )

    pdf = HTML(
        string=html_string,
        base_url=request.build_absolute_uri(),
    ).write_pdf()

    response = HttpResponse(
        pdf,
        content_type='application/pdf',
    )
    disposicao = 'attachment' if request.GET.get('download') == '1' else 'inline'
    response['Content-Disposition'] = f'{disposicao}; filename="{nome_ficheiro}"'

    return response


