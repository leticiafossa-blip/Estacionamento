"""Tela do aluno: onde há vaga agora? Simples e legível no celular."""

import plotly.express as px
import streamlit as st

import mapa
import sistema
import ui

hora = sistema.horario_atual()
ui.cabecalho('Vagas agora', 'Estacionamento do SENAI Blumenau', hora)
if hora is None:
    ui.vazio('Ainda não há dados', 'Os vídeos das câmeras precisam ser processados.')
    st.stop()

estado = sistema.estado_em(hora)
areas = sistema.por_area(estado)
if estado.empty:
    ui.vazio('Sem imagem das câmeras neste momento', 'Tente novamente em alguns minutos.')
    st.stop()

livres = int(areas['livres'].sum())
capacidade = int(areas['capacidade'].sum())

esquerda, direita = st.columns([2, 1], gap='large')
with esquerda:
    ui.html(ui.hero_aluno(livres, capacidade, hora))
    ui.html(ui.melhor_opcao(sistema.melhor_area(estado), sistema.melhores_setores(estado, 3)))
    ui.secao('Por área')
    ui.html(ui.grade([ui.cartao_area(a, ui.observacao_area(a)) for a in areas.itertuples()], 3))
with direita:
    ui.secao('Mapa')
    # Só a parte do campus com as áreas: o corte (y=184) passa logo abaixo dos
    # blocos G e F, sem cortar prédio nenhum; cantos arredondados e altura igual
    # à da coluna da esquerda, para as duas colunas ficarem do mesmo tamanho
    desenho = (mapa.svg(areas, sistema.tema_escuro())
               .replace('viewBox="0 0 400 940"', 'viewBox="0 184 400 750"', 1)
               .replace('width:100%;max-width:440px;',
                        'height:440px;width:auto;max-width:100%;border-radius:12px;overflow:hidden;', 1))
    ui.html(f'<div class="ei-card" style="padding:10px;margin-bottom:18px">{desenho}</div>')

# Ajuda o aluno a escolher o horário de chegada
dia = sistema.serie_por_area('5min')
with st.expander('Como o estacionamento enche ao longo do dia'):
    figura = px.line(dia, x='horario', y='ocupacao', color='area',
                     labels={'horario': '', 'ocupacao': 'ocupação', 'area': 'Área'},
                     color_discrete_map=ui.COR_AREA)
    figura.update_yaxes(tickformat='.0%', range=[0, 1.05])
    figura.add_vline(x=hora, line_dash='dot')
    figura.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(figura, width='stretch')
