# calculos/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # URL para a página inicial
    path('', views.index_view, name='pagina_inicial'),

    # URL para a página de vigas
    path('viga/', views.viga_view, name='viga_dimensionamento'),
    
    # URL para a página de pilares
    path('pilar/', views.pilar_view, name='pilar_dimensionamento'),

    # Compatibilidade de uma rota antiga (redireciona para a página inicial).
    path('sapata/', views.sapata_view, name='sapata_modulo'),
    
    # URL para a página de historico
    path('historico/', views.historico_view, name='historico_calculos'),

    # URL para a página de historico detalhe
    path('historico/<int:calculo_id>/', views.historico_detalhe_view, name='historico_detalhe'),

    # URL para deletar historico
    path('historico/delete/<int:calculo_id>/', views.historico_delete_view, name='historico_delete'),
    path('historico/eliminar-selecionados/', views.historico_delete_selected_view, name='historico_delete_selected'),

    # URL de configuração
    path('configuracao/', views.configuracao_view, name='configuracao_sistema'),

    # O PDF pode ser gerado a partir dos resultados guardados na sessão.
    path('viga/relatorio-teorico/pdf/', views.gerar_relatorio_teorico_viga_view, name='gerar_relatorio_teorico_viga'),

    # URL PARA GERAR O RELATÓRIO PDF
    path('relatorio/<int:calculo_id>/pdf/', views.gerar_relatorio_pdf_view, name='gerar_relatorio_pdf'),
]