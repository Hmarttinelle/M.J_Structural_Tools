"""Ensaios essenciais dos módulos de cálculo e da integração.

Um único ficheiro de testes: resultados de referência, equilíbrio, modelos,
interface Django, persistência e identificação do PDF.

Os valores de regressão são provenientes dos casos de comparação anteriormente
validados anteriormente; não são recalculados por um segundo algoritmo.
"""
import math
import re
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from .services import viga_service as viga, pilar_service as pilar

BASE = Path(__file__).resolve().parent
B = dict(b_cm=26, h_cm=50, d_cm=44, f_ck_MPa=25,
         f_yk_MPa=500, alpha_cc=.85)
P = dict(b_cm=30, h_cm=40, d_cm=34, a_cm=8, N_Ed_kN=1100,
         M_Ed_kNm=230, f_ck_MPa=25, f_yk_MPa=500, alpha_cc=.85)
MR = dict(b_cm=30, h_cm=56.8, d_cm=52, f_ck_MPa=25,
          f_yk_MPa=500, alpha_cc=1.0, Ast_cm2=14.73, Asc_cm2=0)


def viga_dimensionada(M=185):
    return viga.dimensionar_viga_flexao_simples(**B, M_Ed_kNm=M)


def pilar_dimensionado():
    return pilar.dimensionar_pilar_flexao_composta(**P)


class CalculoSecoes(unittest.TestCase):
    def test_cinco_exercicios_de_dimensionamento_excel(self):
        # Áreas de referência em cm², sem arredondamento à apresentação.
        # Casos FSA_Dim1, FSA_Dim2, FDA_Dim3, FDA_Dim4 e FDA_Dim5.
        exercicios = (
            (25,50,45,250,30,1.0,14.93203563476112,0.0),
            (26,50,44,185,25,.85,11.419741253905375,0.0),
            (30,60,53,800,30,1.0,41.453896,15.123496),
            (26,49,44,285,25,.85,17.812405907692306,4.393285907692307),
            (40,60,50,800,30,1.0,45.172,13.474285714285713),
        )
        for b,h,d,med,fck,acc,ast,asc in exercicios:
            with self.subTest(b=b,h=h,med=med):
                r=viga.dimensionar_viga_flexao_simples(
                    b_cm=b,h_cm=h,d_cm=d,M_Ed_kNm=med,
                    f_ck_MPa=fck,f_yk_MPa=500,alpha_cc=acc)
                self.assertAlmostEqual(r['solucao_teorica']['Ast_req_cm2'],ast,6)
                self.assertAlmostEqual(r['solucao_teorica']['Asc_req_cm2'],asc,6)

    def test_tres_exercicios_de_momento_resistente(self):
        exercicios = (
            (28,52,51,5,25,.85,24.10,6.28,445.0725643754666),
            (30,60,53,7,30,1.00,44.5,8.9,798.7006931316951),
            (30,60,53,10,30,1.00,60,9,828.105789690),
        )
        for b,h,d,a,fck,acc,ast,asc,mrd in exercicios:
            with self.subTest(b=b,mrd=mrd):
                r=viga.calcular_momento_resistente_viga_flexao_simples(
                    b_cm=b,h_cm=h,d_cm=d,a_cm=a,f_ck_MPa=fck,
                    f_yk_MPa=500,alpha_cc=acc,Ast_cm2=ast,Asc_cm2=asc)
                self.assertAlmostEqual(r['estado_resistente']['M_Rd_kNm'],mrd,5)
                self.assertLess(abs(r['estado_resistente']['residual_N_kN']),1e-5)

    def test_seis_relatorios_da_auditoria_final(self):
        # Dados recolhidos dos seis PDF de auditoria (casos independentes).
        # Áreas em cm²; momentos em kNm; os valores são confrontados
        # também com os exercícios correspondentes do Excel de referência.
        casos_viga = (
            ((25, 50, 45, 250, 30, 1.0), 14.93203563476112, 0.0, 16.23047351604469),
            ((30, 60, 53, 800, 30, 1.0), 41.453896, 15.123496, 23.85),
        )
        for (b,h,d,med,fck,acc),ast,asc,x in casos_viga:
            with self.subTest(modulo='viga',med=med):
                r=viga.dimensionar_viga_flexao_simples(
                    b_cm=b,h_cm=h,d_cm=d,M_Ed_kNm=med,f_ck_MPa=fck,
                    f_yk_MPa=500,alpha_cc=acc)
                sol=r['solucao_teorica']
                self.assertAlmostEqual(sol['Ast_req_cm2'],ast,5)
                self.assertAlmostEqual(sol['Asc_req_cm2'],asc,5)
                self.assertAlmostEqual(sol['X_cm'],x,5)
        casos_mrd = (
            ((25,50,45,5,30,1.0,30.0,0.0), 387.3610664029673),
            ((28,52,51,5,25,0.85,24.10,6.28), 445.0725643754666),
        )
        for (b,h,d,a,fck,acc,ast,asc),mrd in casos_mrd:
            with self.subTest(modulo='momento_resistente',ast=ast):
                r=viga.calcular_momento_resistente_viga_flexao_simples(
                    b_cm=b,h_cm=h,d_cm=d,a_cm=a,f_ck_MPa=fck,f_yk_MPa=500,
                    alpha_cc=acc,Ast_cm2=ast,Asc_cm2=asc)
                self.assertAlmostEqual(r['estado_resistente']['M_Rd_kNm'],mrd,5)
                self.assertAlmostEqual(r['estado_resistente']['residual_N_kN'],0,5)
        casos_pilar = (
            ((30,40,34,8,1100,230,25,0.85), 18.49245123226883, 8.914786962113798, 20.9731800766),
            ((40,60,54,6,1000,500,35,1.0), 0.0, 14.624450531, 21.908647436),
        )
        for (b,h,d,a,n,med,fck,acc),asc,ast,x in casos_pilar:
            with self.subTest(modulo='pilar',med=med):
                r=pilar.dimensionar_pilar_flexao_composta(
                    b_cm=b,h_cm=h,d_cm=d,a_cm=a,N_Ed_kN=n,M_Ed_kNm=med,
                    f_ck_MPa=fck,f_yk_MPa=500,alpha_cc=acc)
                sol=r['solucao_teorica']
                self.assertAlmostEqual(sol['Ast_req_cm2'],ast,5)
                self.assertAlmostEqual(sol['Asc_req_cm2'],asc,5)
                self.assertAlmostEqual(sol['X_cm'],x,5)
                self.assertAlmostEqual(r['equilibrio']['residual_N_kN'],0,5)
                self.assertAlmostEqual(r['equilibrio']['residual_M_kNm'],0,5)

    def test_viga_simples_area_requerida_exercicio(self):
        r=viga_dimensionada()
        self.assertEqual(r['status'],'Sucesso')
        self.assertEqual(r['tipo_secao'],'simplesmente_armada')
        self.assertAlmostEqual(r['solucao_teorica']['Ast_req_cm2'],11.4197412539,8)
        self.assertAlmostEqual(r['solucao_teorica']['Asc_req_cm2'],0,9)

    def test_viga_simples_eixo_neutro(self):
        self.assertAlmostEqual(viga_dimensionada()['solucao_teorica']['X_cm'],16.8499034830,8)

    def test_viga_dupla_areas_requeridas_exercicio(self):
        r=viga_dimensionada(400)
        self.assertEqual(r['tipo_secao'],'duplamente_armada')
        self.assertAlmostEqual(r['solucao_teorica']['Ast_req_cm2'],24.8885450105,7)
        self.assertAlmostEqual(r['solucao_teorica']['Asc_req_cm2'],11.4694250105,7)
        self.assertAlmostEqual(r['solucao_teorica']['X_cm'],19.8,7)

    def test_viga_dupla_area_total_sem_arredondamento_intermedio(self):
        s=viga_dimensionada(400)['solucao_teorica']
        self.assertAlmostEqual(s['As_total_req_cm2'],s['Ast_req_cm2']+s['Asc_req_cm2'],10)

    def test_viga_flexao_limite_x_sobre_d(self):
        self.assertAlmostEqual(viga_dimensionada(400)['solucao_teorica']['xi'],.45,7)

    def test_viga_dim_teorico_nao_cria_armaduras_fornecidas(self):
        r=viga.preparar_dimensionamento_teorico(viga_dimensionada())
        r=viga.preparar_apresentacao_teorica_viga(r)
        self.assertEqual(r['status'],'Parcial')
        self.assertNotIn('armaduras_fornecidas',r)
        self.assertNotIn('verificacao_final',r)
        self.assertIn('A_{st}',str(r['passos']))
        self.assertTrue(r['diagrama_forcas_svg'])

    def test_viga_teorica_equilibrio_interno(self):
        r=viga.preparar_apresentacao_teorica_viga(
            viga.preparar_dimensionamento_teorico(viga_dimensionada(400)))
        self.assertIn('Forças internas do dimensionamento',str(r['passos']))
        self.assertIn('Betão',r['graficos_materiais_svg'])
        self.assertIn('cu3',r['graficos_materiais_svg'])

    def test_momento_resistente_areas_introduzidas_manual(self):
        r=viga.calcular_momento_resistente_viga_flexao_simples(**MR)
        self.assertAlmostEqual(r['estado_resistente']['M_Rd_kNm'],292.0104158790,7)
        self.assertAlmostEqual(r['estado_resistente']['X_cm'],16.0108695652,7)
        self.assertAlmostEqual(r['entrada']['Ast_cm2'],14.73,10)

    def test_momento_resistente_equilibrio(self):
        r=viga.calcular_momento_resistente_viga_flexao_simples(**MR)
        estado=r['estado_resistente']
        self.assertAlmostEqual(estado['F_st_kN']-estado['F_sc_kN']-estado['F_c_kN'],0,6)

    def test_momento_resistente_avaliacao_med_opcional(self):
        r=viga.calcular_momento_resistente_viga_flexao_simples(**MR, M_Ed_kNm=280)
        self.assertTrue(r['verificacoes']['verificacao_resistente'])
        self.assertTrue(r['verificacoes']['M_Ed_fornecido'])

    def test_momento_resistente_alerta_quando_med_ultrapassa(self):
        r=viga.calcular_momento_resistente_viga_flexao_simples(**MR, M_Ed_kNm=350)
        self.assertFalse(r['verificacoes']['verificacao_resistente'])

    def test_pilar_fc1_areas_requeridas_exercicio(self):
        r=pilar_dimensionado();s=r['solucao_teorica']
        self.assertAlmostEqual(s['Asc_req_cm2'],18.4924512323,7)
        self.assertAlmostEqual(s['Ast_req_cm2'],8.9147869621,7)
        self.assertAlmostEqual(s['As_req_cm2'],27.4072381944,7)

    def test_pilar_fc1_eixo_neutro_exercicio(self):
        self.assertAlmostEqual(pilar_dimensionado()['solucao_teorica']['X_cm'],20.9731800766,7)

    def test_pilar_areas_sao_independentes_de_selecao(self):
        r=pilar_dimensionado()
        r['status']='Parcial'
        r=pilar.preparar_apresentacao_teorica_pilar(r)
        self.assertNotIn('armaduras',r)
        self.assertNotIn('verificacao_resistente',r)
        self.assertTrue(r['graficos_materiais_svg'])
        self.assertTrue(r['secao_deformacoes_svg'])

    def test_pilar_equilibrio_axial(self):
        r=pilar_dimensionado()
        self.assertAlmostEqual(r['equilibrio']['residual_N_kN'],0,5)
        self.assertAlmostEqual(r['equilibrio']['residual_M_kNm'],0,5)

    def test_pilar_fc2_sem_armadura_comprimida_requerida(self):
        r=pilar.dimensionar_pilar_flexao_composta(
            b_cm=40,h_cm=60,d_cm=54,a_cm=6,N_Ed_kN=1000,
            M_Ed_kNm=500,f_ck_MPa=35,f_yk_MPa=500,alpha_cc=1.0)
        s=r['solucao_teorica']
        self.assertAlmostEqual(s['X_cm'],21.908647436,6)
        self.assertAlmostEqual(s['Asc_req_cm2'],0,8)
        self.assertAlmostEqual(s['Ast_req_cm2'],14.624450531,6)
        r['status']='Parcial'
        r=pilar.preparar_apresentacao_teorica_pilar(r)
        self.assertNotIn('Fsc = 0,00',r['diagrama_forcas_svg'])


class GraficosUnidadesEIsolamento(unittest.TestCase):
    def test_dependencias_dos_motores(self):
        self.assertFalse((BASE/'services/armadura_service.py').exists())
        self.assertNotIn('armadura_service',(BASE/'services/viga_service.py').read_text(encoding='utf-8'))
        self.assertNotIn('armadura_service',(BASE/'services/pilar_service.py').read_text(encoding='utf-8'))

    def test_interface_publica_dos_motores(self):
        for servico,nomes in [(viga,('detalhar_armaduras_viga_flexao_simples','verificar_armaduras_fornecidas_viga_flexao_simples','dimensionar_viga')),
                             (pilar,('detalhar_armaduras_pilar_flexao_composta','verificar_armaduras_fornecidas_pilar_flexao_composta'))]:
            for nome in nomes:
                with self.subTest(nome=nome):self.assertFalse(hasattr(servico,nome))

    def test_campos_dos_formularios(self):
        for name in ('viga_dimensionamento.html','pilar_dimensionamento.html'):
            with self.subTest(name=name):
                html=(BASE/'templates/calculos'/name).read_text(encoding='utf-8')
                self.assertNotIn('name="procurar_armaduras"',html)
                self.assertNotIn('parametros-construtivos-',html)
                self.assertNotIn('atualizarConstrutiva',html)
                self.assertNotIn('AT' + '2',html)
                self.assertNotIn('sem seleção',html.lower())
                self.assertNotIn('funções excluídas',html.lower())
        for name in ('index.html', 'historico.html', 'historico_detalhe.html',
                     'relatorio_pdf.html', 'base.html'):
            with self.subTest(name=name):
                html=(BASE/'templates/calculos'/name).read_text(encoding='utf-8')
                self.assertNotIn('AT' + '2', html)
                self.assertNotIn('sem seleção automática', html.lower())
                self.assertNotIn('em desenvolvimento', html.lower())

    def test_momento_resistente_formulario_mantem_areas_input(self):
        html=(BASE/'templates/calculos/viga_dimensionamento.html').read_text(encoding='utf-8')
        self.assertIn('name="Ast"',html)
        self.assertIn('name="Asc"',html)
        self.assertIn('name="modo_calculo" value="momento_resistente"',html)

    def test_unico_arquivo_de_testes(self):
        files=list(BASE.glob('test*.py'))
        self.assertEqual([p.name for p in files],['tests.py'])

    def test_curva_bilinear_viga_e_pilar(self):
        for svg in (
            viga.gerar_graficos_materiais_svg(25,14.17,434.78,200000,.0035,.004,None),
            pilar.gerar_graficos_materiais_svg(25,14.17,434.78,200000,.0035,.002),
        ):
            with self.subTest(svg=svg[:30]):
                ET.fromstring(svg)
                self.assertIn('modelo bilinear',svg)
                self.assertIn('cu3',svg)
                self.assertIn('c3',svg)

    def test_graficos_pilar_sem_barra_superior_ficticia(self):
        r=pilar_dimensionado();r['status']='Parcial'
        r=pilar.preparar_apresentacao_teorica_pilar(r)
        ET.fromstring(r['diagrama_forcas_svg'])

    def test_memorias_nao_exigem_conversao_repetida(self):
        r=viga.preparar_apresentacao_teorica_viga(
            viga.preparar_dimensionamento_teorico(viga_dimensionada()))
        texto=str(r['passos'])
        self.assertIn('kN/cm²',texto)

    def test_cartoes_resultado_final_uniformes_apos_calculo(self):
        css=(BASE/'static/calculos/style.css').read_text(encoding='utf-8')
        pdf=(BASE/'templates/calculos/relatorio_pdf.html').read_text(encoding='utf-8')
        viga_html=(BASE/'templates/calculos/viga_dimensionamento.html').read_text(encoding='utf-8')
        pilar_html=(BASE/'templates/calculos/pilar_dimensionamento.html').read_text(encoding='utf-8')
        self.assertIn('.result-detail-card.result-partial { border-top: 3px solid #20ad70 !important; }',css)
        self.assertIn('.result-detail-card.result-partial .status-dot { color: #20ad70; }',css)
        self.assertNotIn('#d69e22',css)
        self.assertIn("{% if resultado.status != 'Erro' %}fa-circle-check",viga_html)
        self.assertIn("{% if resultado.status != 'Erro' %}fa-circle-check",pilar_html)
        self.assertIn('.resultado-teorico { border-color: #c8ead7; border-left-color: #16a765;',pdf)
        # O dimensionamento mantém o seu estado interno próprio.
        self.assertIn("{% elif resultado.status == 'Parcial' %}result-partial",viga_html)
        self.assertIn("{% elif resultado.status == 'Parcial' %}result-partial",pilar_html)

    def test_relatorio_preserva_id(self):
        doc=(BASE/'templates/calculos/relatorio_pdf.html').read_text(encoding='utf-8')
        self.assertIn('{{ calculo.nome_ficheiro }}',doc)


# O grupo seguinte é executado por `python manage.py test` no Windows.
# O bloco independente acima também pode ser executado sem Django.
try:
    from django.test import TestCase, Client
    from django.urls import reverse
    from .models import HistoricoCalculo
except ImportError:
    TestCase=None


if TestCase is not None:
    class IntegracaoDjango(TestCase):
        def test_get_viga_sem_campos_construtivos(self):
            r=self.client.get(reverse('viga_dimensionamento'))
            self.assertEqual(r.status_code,200)
            self.assertNotContains(r,'name="procurar_armaduras"')
            self.assertContains(r,'Momento resistente')

        def test_get_pilar_sem_campos_construtivos(self):
            r=self.client.get(reverse('pilar_dimensionamento'))
            self.assertEqual(r.status_code,200)
            self.assertNotContains(r,'name="procurar_armaduras"')

        def test_post_viga_dimensiona_e_guarda(self):
            d={'modo_calculo':'dimensionamento','b':'26','h':'50','d':'44',
               'M_Ed':'185','f_ck':'25','f_yk':'500','alpha_cc':'0.85'}
            r=self.client.post(reverse('viga_dimensionamento'),d)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.context['resultado']['status'],'Parcial')
            self.assertAlmostEqual(r.context['resultado']['solucao_teorica']['Ast_req_cm2'],11.4197412539,7)
            self.assertFalse('armaduras_fornecidas' in r.context['resultado'])
            self.assertEqual(HistoricoCalculo.objects.count(),1)

        def test_post_viga_ignora_tentativa_forcar_pesquisa(self):
            d={'modo_calculo':'dimensionamento','b':'26','h':'50','d':'44',
               'M_Ed':'185','f_ck':'25','f_yk':'500','alpha_cc':'0.85',
               'procurar_armaduras':'1','c_nom_cm':'3','phi_estribo_mm':'8'}
            r=self.client.post(reverse('viga_dimensionamento'),d)
            self.assertEqual(r.status_code,200)
            self.assertNotIn('armaduras_fornecidas',r.context['resultado'])
            obj=HistoricoCalculo.objects.get()
            self.assertNotIn('procurar_armaduras',obj.input_data)
            self.assertNotIn('c_nom_cm',obj.input_data)

        def test_post_momento_resistente_preserva_dados_manuais(self):
            d={'modo_calculo':'momento_resistente','b':'30','h':'56.8','d':'52',
               'Ast':'14.73','Asc':'0','f_ck':'25','f_yk':'500','alpha_cc':'1.0'}
            r=self.client.post(reverse('viga_dimensionamento'),d)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.context['resultado']['status'],'Sucesso')
            self.assertAlmostEqual(r.context['resultado']['estado_resistente']['M_Rd_kNm'],292.0104158790,7)

        def test_post_pilar_dimensiona_e_guarda(self):
            d={'b':'30','h':'40','d':'34','a':'8','N_Ed':'1100',
               'M_Ed':'230','f_ck':'25','f_yk':'500','alpha_cc':'0.85'}
            r=self.client.post(reverse('pilar_dimensionamento'),d)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.context['resultado']['status'],'Parcial')
            self.assertAlmostEqual(r.context['resultado']['solucao_teorica']['Asc_req_cm2'],18.4924512323,7)
            self.assertEqual(HistoricoCalculo.objects.count(),1)

        def test_historico_eliminacao_por_post(self):
            d={'modo_calculo':'dimensionamento','b':'26','h':'50','d':'44',
               'M_Ed':'185','f_ck':'25','f_yk':'500','alpha_cc':'0.85'}
            self.client.post(reverse('viga_dimensionamento'),d)
            ids=list(HistoricoCalculo.objects.values_list('id',flat=True))
            resposta=self.client.post(reverse('historico_delete_selected'),{'calculo_ids':ids},follow=True)
            self.assertEqual(resposta.status_code,200)
            self.assertEqual(HistoricoCalculo.objects.count(),0)

        def test_relatorio_pdf_identificado(self):
            d={'modo_calculo':'dimensionamento','b':'26','h':'50','d':'44',
               'M_Ed':'185','f_ck':'25','f_yk':'500','alpha_cc':'0.85'}
            self.client.post(reverse('viga_dimensionamento'),d)
            obj=HistoricoCalculo.objects.get()
            r=self.client.get(reverse('gerar_relatorio_pdf',args=(obj.id,)))
            self.assertEqual(r.status_code,200)
            self.assertIn(f'dimensionamento_{obj.id}.pdf',r['Content-Disposition'])
            self.assertTrue(r.content.startswith(b'%PDF'))
