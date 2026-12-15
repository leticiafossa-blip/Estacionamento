"""Painel do guarda: todas as áreas e câmeras, e para onde mandar o próximo carro."""

import re

import cv2
import plotly.express as px
import streamlit as st

import mapa
import sistema
import ui

hora = sistema.horario_atual()
ui.cabecalho('Painel do guarda', 'Situação de todas as áreas e câmeras, para orientar os motoristas', hora)
if hora is None:
    ui.vazio('Nenhum vídeo processado ainda', 'Use Configurar câmeras, no menu lateral.')
    st.stop()

cameras = dict(sorted(sistema.listar_cameras().items(), key=lambda c: c[1]['camera']))  # ordem alfabética
estado = sistema.estado_em(hora)
areas = sistema.por_area(estado)
if estado.empty:
    ui.vazio('Sem imagem das câmeras neste momento', 'Nenhuma câmera tem gravação neste horário.')
    st.stop()

livres = int(areas['livres'].sum())
capacidade = int(areas['capacidade'].sum())
ocupacao = 1 - livres / capacidade if capacidade else 0
periodo = estado['periodo'].iloc[0]
ativas = estado['camera_id'].nunique()

_imagens = {}


def imagem_da(id_camera, config):
    """Foto da câmera agora (tirada uma vez só e usada nas duas abas)."""
    if id_camera not in _imagens:
        sem_estado = estado[estado['camera_id'] == id_camera].empty
        _imagens[id_camera] = None if sem_estado else sistema.imagem_camera(id_camera, config, hora, estado)
    return _imagens[id_camera]


def miniatura(imagem, largura=640, altura=360):
    """Recorta o centro da foto em 16:9, para todas as miniaturas ficarem do mesmo tamanho."""
    h, w = imagem.shape[:2]
    if w / h > largura / altura:
        novo = round(h * largura / altura)
        imagem = imagem[:, (w - novo) // 2:(w - novo) // 2 + novo]
    else:
        # Foto mais alta que 16:9 (C Rampa): corta embaixo, para o relógio do topo continuar visível
        novo = round(w * altura / largura)
        imagem = imagem[:novo]
    return cv2.resize(imagem, (largura, altura), interpolation=cv2.INTER_AREA)


def legenda_fileiras(id_camera):
    """Legenda embaixo da foto: cada fileira com sua cor e as vagas livres."""
    da_camera = estado[estado['camera_id'] == id_camera].sort_values('setor')
    itens = []
    for r in da_camera.itertuples():
        cor = mapa.CORES[sistema.faixa(r.taxa, r.livres)[0]]
        nome = re.sub(r'^(A/B ?\d|H ?\d|C Esc\.?|C Rampa)\s+', '', r.setor)
        itens.append(f'<span style="display:inline-flex;align-items:center;gap:6px;margin:0 14px 4px 0">'
                     f'<i style="width:10px;height:10px;border-radius:3px;background:{cor};display:inline-block"></i>'
                     f'{nome}: <b>{int(r.livres)}</b>/{int(r.capacidade)}</span>')
    return ('<div style="font-size:12.5px;color:var(--fraco);margin:6px 2px 0;'
            'display:flex;flex-wrap:wrap">' + ''.join(itens) + '</div>')


def resumo_camera(id_camera, config):
    """'X livres de Y' da câmera (ou da área, nas câmeras que olham o mesmo pátio)."""
    area = areas[areas['area'] == config.get('area')]
    if not area.empty and area['sobreposta'].iloc[0]:
        a = area.iloc[0]
        return f'área {int(a["livres"])}/{int(a["capacidade"])} livres'
    da_camera = estado[estado['camera_id'] == id_camera]
    return f'{int(da_camera["livres"].sum())}/{int(da_camera["capacidade"].sum())} livres'


aba_geral, aba_cameras, aba_historico = st.tabs(['Visão geral', 'Câmeras', 'Histórico'])

# ---------------------------------------------------------------------------
# Visão geral
# ---------------------------------------------------------------------------
with aba_geral:
    ui.html(ui.grade([
        ui.kpi('Vagas livres', livres, f'de {capacidade} vagas · parte estimada'),
        ui.kpi('Ocupação', f'{ocupacao:.0%}', barra=ocupacao),
        ui.kpi('Câmeras ativas', f'{ativas}/{len(cameras)}', 'com imagem agora'),
        ui.kpi('Período', 'Noite' if periodo == 'noite' else 'Dia',
               'detecção ajustada para baixa luz' if periodo == 'noite' else 'detecção padrão'),
    ], 4))
    ui.html(ui.direcionar(sistema.melhores_setores(estado, 3)))

    coluna_mapa, coluna_dados = st.columns([2, 3], gap='medium')
    with coluna_mapa:
        ui.html(f'<div class="ei-card" style="padding:10px">{mapa.svg(areas, sistema.tema_escuro())}</div>')
    with coluna_dados:
        ui.html(ui.grade([ui.cartao_area(a, ui.observacao_area(a)) for a in areas.itertuples()], 3))
        # As câmeras em miniatura, para o guarda ver o pátio de relance
        ui.secao('Câmeras agora')
        miniaturas = st.columns(3, gap='small')
        for i, (id_camera, config) in enumerate(cameras.items()):
            with miniaturas[i % 3]:
                imagem = imagem_da(id_camera, config)
                if imagem is None:
                    ui.html(f'<div class="ei-card ei-vazio" style="padding:24px 8px"><b>{config["camera"]}</b>'
                            'sem gravação neste horário</div>')
                    continue
                st.image(miniatura(imagem), width='stretch')
                ui.html(f'<div class="ei-cam" style="justify-content:flex-start">'
                        f'<span class="ei-ponto" style="margin-left:0"></span>'
                        f'<b>{config["camera"].replace("Estac. ", "")}</b>'
                        f'<span style="margin-left:auto">{resumo_camera(id_camera, config)}</span></div>'
                        '<div style="height:8px"></div>')

# ---------------------------------------------------------------------------
# Câmeras
# ---------------------------------------------------------------------------
with aba_cameras:
    colunas = st.columns(3, gap='medium')
    for i, (id_camera, config) in enumerate(cameras.items()):
        with colunas[i % 3]:
            da_camera = estado[estado['camera_id'] == id_camera]
            if da_camera.empty:
                ui.html(f'<div class="ei-card ei-vazio" style="padding:40px 10px"><b>{config["camera"]}</b>'
                        'sem gravação neste horário</div>')
                continue
            imagem = imagem_da(id_camera, config)
            if imagem is not None:
                st.image(miniatura(imagem, 1280, 720), width='stretch')
            area = areas[areas['area'] == config.get('area')]
            if not area.empty and area['sobreposta'].iloc[0]:
                # Câmeras que olham o mesmo estacionamento: cada uma só vê parte dele,
                # então o número que vale é o da área (as duas câmeras juntas)
                outras = [c['camera'] for i, c in cameras.items()
                          if i != id_camera and c.get('area') == config.get('area')]
                a = area.iloc[0]
                texto = (f'Área {a["area"]}: {int(a["livres"])} livres de {int(a["capacidade"])}'
                         f'<br><small>mesmo estacionamento de {", ".join(outras)}, outro ângulo</small>')
            else:
                fora = sistema.vagas_fora_da_visao(config)
                extra = f' (+{fora} fora da visão)' if fora else ''
                texto = (f'{int(da_camera["livres"].sum())} livres de {int(da_camera["capacidade"].sum())}'
                         f'{extra}')
            _, gravado = sistema.momento_gravado(config, hora)
            if (hora - gravado).total_seconds() > 30:
                # A câmera só grava com movimento: a imagem é a última gravada
                texto += f'<br><small>última imagem gravada: {gravado:%H:%M:%S} (a câmera grava só com movimento)</small>'
            legenda = '' if (not area.empty and area['sobreposta'].iloc[0]) else legenda_fileiras(id_camera)
            ui.html(f'<div class="ei-cam"><span class="ei-ponto"></span><b>{config["camera"]}</b>'
                    f'<span style="text-align:right">{texto}</span></div>{legenda}<div style="height:14px"></div>')

    ui.secao('Detalhe por fileira')
    ui.html(ui.tabela_setores(estado))
    for a in areas[areas['sobreposta']].itertuples():
        nomes = sorted(estado[estado['area'] == a.area]['camera'].unique())
        ui.html(f'<div class="ei-obs" style="margin:8px 4px">{" e ".join(nomes)} enxergam o mesmo '
                f'estacionamento por ângulos diferentes: as linhas delas se sobrepõem, e o total da '
                f'Área {a.area} ({int(a.livres)} livres de {int(a.capacidade)}) junta as duas.</div>')


# ---------------------------------------------------------------------------
# Histórico
# ---------------------------------------------------------------------------
with aba_historico:
    # Linha do portão: quem entrou e saiu, comparado com a contagem das fileiras
    for area, p in sistema.portao_ate(hora).items():
        diferenca = p['linha'] - p['fileiras']
        confere = ('confere com as câmeras' if abs(diferenca) <= sistema.TOLERANCIA_LINHA else
                   f'{abs(diferenca)} carro(s) de diferença das câmeras')
        ui.secao(f'Portão da Área {area}')
        ui.html(ui.grade([
            ui.kpi('Entradas', p['entradas'], 'desde o início da gravação'),
            ui.kpi('Saídas', p['saidas'], 'desde o início da gravação'),
            ui.kpi('Carros pelo portão', p['linha'], confere),
            ui.kpi('Carros pelas fileiras', p['fileiras'], f'de {p["capacidade"]} vagas'),
        ], 4))
        if p['correcoes']:
            ui.html(f'<div class="ei-obs" style="margin:8px 4px">O contador do portão foi acertado pelas '
                    f'câmeras {p["correcoes"]} vez(es): algum carro passou sem ser visto ou usou '
                    'outro acesso.</div>')
    serie = sistema.serie_por_area('5min')
    figura = px.line(serie, x='horario', y='ocupacao', color='area',
                     labels={'horario': '', 'ocupacao': 'ocupação', 'area': 'Área'},
                     color_discrete_map=ui.COR_AREA)
    figura.add_vline(x=hora, line_dash='dot', line_color='#94a3b8')
    figura.update_traces(line_width=2.5)
    figura.update_yaxes(tickformat='.0%', range=[0, 1.05])
    figura.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), legend_title_text='')
    ui.secao('Ocupação de cada área ao longo do dia')
    with st.container(border=True):
        st.plotly_chart(figura, width='stretch')

    picos = []
    for area, grupo in serie.groupby('area'):
        linha = grupo.loc[grupo['ocupacao'].idxmax()]
        picos.append(ui.kpi(f'Área {area} · mais cheia', f'{linha["ocupacao"]:.0%}',
                            f'às {linha["horario"]:%H:%M}'))
    ui.secao('Momento mais cheio de cada área')
    ui.html(ui.grade(picos, 3))

    controle = sistema.controle_por_linha()
    if not controle.empty:
        ui.secao('Controle em números: portão × câmeras')
        for area, grupo in controle.groupby('area'):
            longo = grupo.melt(id_vars='horario', value_vars=['fileiras', 'linha'],
                               var_name='contagem', value_name='carros')
            longo['contagem'] = longo['contagem'].map({'fileiras': 'câmeras (fileiras)',
                                                       'linha': 'portão (entradas − saídas)'})
            figura = px.line(longo, x='horario', y='carros', color='contagem', line_shape='hv',
                             labels={'horario': '', 'carros': 'carros na área', 'contagem': ''},
                             title=f'Área {area}')
            for x in grupo.loc[grupo['corrigido'], 'horario']:
                figura.add_vline(x=x, line_dash='dash', line_color='#d97706')
            figura.add_vline(x=hora, line_dash='dot', line_color='#94a3b8')
            figura.update_layout(height=320, margin=dict(l=0, r=0, t=40, b=0),
                                 legend=dict(orientation='h', yanchor='top', y=-0.15, x=0))
            with st.container(border=True):
                st.plotly_chart(figura, width='stretch')
        st.caption('O contador do portão começa com o número das câmeras e soma entradas e subtrai saídas. '
                   'Linhas laranjas: momentos em que ele foi acertado pelas câmeras (diferença de mais de '
                   f'{sistema.TOLERANCIA_LINHA} carros por {sistema.MINUTOS_PARA_CORRIGIR} minutos).')

    janelas = sistema.passagens_por_janela('15min')
    if not janelas.empty:
        figura = px.bar(janelas, x='horario', y='veiculos', color='sentido', barmode='group',
                        labels={'horario': '', 'veiculos': 'veículos', 'sentido': ''})
        figura.add_vline(x=hora, line_dash='dot', line_color='#94a3b8')
        figura.update_layout(height=280, margin=dict(l=0, r=0, t=10, b=0))
        ui.secao('Entradas e saídas a cada 15 minutos')
        with st.container(border=True):
            st.plotly_chart(figura, width='stretch')

ui.html(f'<div class="ei-rodape">Dados das gravações de {hora:%d/%m/%Y}, reproduzidas em tempo real.</div>')
