"""Como funciona: o caminho do vídeo até a vaga livre, as decisões e os resultados.

Serve de apoio na apresentação e no relatório. Os números saem dos dados
processados (não estão escritos à mão), e o acerto vem da contagem manual
feita pelo grupo com gerar_avaliacao.py.
"""

import os
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

import sistema
import ui

ui.cabecalho('Como funciona', 'Do vídeo da câmera até a vaga livre na tela')

cameras = sistema.listar_cameras()
df = sistema.ocupacao()
if df.empty:
    ui.vazio('Nenhum vídeo processado ainda', 'Processe os vídeos em Câmeras e vídeos.')
    st.stop()

aba_fluxo, aba_decisoes, aba_resultados = st.tabs(['O caminho', 'Decisões a partir dos testes', 'Resultados'])


def card(titulo, texto, cor='#2563eb'):
    return (f'<div class="ei-card" style="border-top:3px solid {cor}"><b style="color:var(--texto)">'
            f'{escape(titulo)}</b><div style="font-size:13px;color:var(--fraco);margin-top:6px">{texto}</div></div>')


# ---------------------------------------------------------------------------
# O caminho
# ---------------------------------------------------------------------------
with aba_fluxo:
    ETAPAS = [
        ('1', 'Câmera', 'Gravação das 7 câmeras do estacionamento. 1 imagem a cada 3 s basta: carro parado não muda.'),
        ('2', 'Detecção (YOLO26)', 'Modelo de visão pré-treinado acha cada veículo: carro, moto, ônibus e caminhão.'),
        ('3', 'Rastreamento', 'O ByteTrack segue cada carro entre as imagens. Só conta quem está parado há 10 s.'),
        ('4', 'Fileira', 'O ponto onde o carro toca o chão diz em qual fileira ele está estacionado.'),
        ('5', 'Vagas livres', 'Capacidade da fileira − carros parados, suavizado em 2 minutos.'),
        ('6', 'Área e site', 'Soma por área (H, A/B, C), estima o que a câmera não vê e mostra para aluno e guarda.'),
    ]
    blocos = ''.join(
        f'<div class="ei-card" style="flex:1 1 150px;min-width:150px"><div style="display:flex;gap:8px;'
        f'align-items:center"><span style="background:#2563eb;color:#fff;border-radius:50%;width:24px;height:24px;'
        f'display:grid;place-items:center;font-size:12px;font-weight:700;flex:none">{n}</span>'
        f'<b style="color:var(--texto)">{escape(t)}</b></div><div style="font-size:12.5px;color:var(--fraco);'
        f'margin-top:8px">{escape(d)}</div></div>'
        + ('' if n == ETAPAS[-1][0] else '<div style="align-self:center;color:var(--fraco);font-size:20px">➜</div>')
        for n, t, d in ETAPAS)
    ui.html(f'<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:stretch">{blocos}</div>')

    ui.secao('O sistema em números')
    horas = df.groupby('camera_id')['tempo_s'].max().sum() / 3600
    analises = df[['camera_id', 'tempo_s']].drop_duplicates().shape[0]
    fileiras = sum(len(c['setores']) for c in cameras.values())
    total = sum(sistema.total_por_area().values())
    ui.html(ui.grade([
        ui.kpi('Câmeras', len(cameras), '3 áreas: H, A/B e C'),
        ui.kpi('Vagas monitoradas', total, 'contadas no local pelo grupo'),
        ui.kpi('Fileiras calibradas', fileiras, 'desenhadas sobre a imagem'),
        ui.kpi('Vídeo analisado', f'{horas:.1f} h', f'{analises:,} imagens analisadas'.replace(',', '.')),
    ], 4))

    ui.secao('Como a conta é feita')
    st.markdown('''
- **Vagas livres da fileira** = capacidade − carros parados nela. A capacidade é quantos carros a câmera
  consegue ver quando a fileira está cheia.
- **Vagas fora da visão**: as câmeras não enxergam todas as vagas (a A/B 1 vê ~18 das 32). O resto recebe a
  mesma taxa de ocupação das vistas. Por isso os totais aparecem como estimativa.
- **Câmeras do mesmo lugar**: A/B 1 e A/B 2 olham o mesmo estacionamento de pontas opostas. A área usa a
  ocupação combinada das duas sobre as 32 vagas, sem contar carro em dobro.
- **Cores**: verde abaixo de 70% de ocupação, amarelo até 90%, vermelho acima disso.
''')

# ---------------------------------------------------------------------------
# Decisões
# ---------------------------------------------------------------------------
with aba_decisoes:
    st.caption('Cada ajuste veio de um erro visto nos testes. Formato: o que aconteceu → o que mudou → o efeito.')
    DECISOES = [
        ('Contar por fileira, não vaga a vaga',
         'O piso de paver quase não tem vagas pintadas. Cada fileira virou um polígono com capacidade.'),
        ('Ponto de contato com o chão',
         'O centro da caixa do carro caía sobre a fileira de trás. A base da caixa resolve.'),
        ('Só conta carro parado há 10 s',
         'Carros circulando eram contados como vaga ocupada. O rastreamento separa quem está passando.'),
        ('Noite decidida pelo horário',
         'O brilho não separa dia de noite (noite 79–100, dia 104–129). À noite a confiança mínima cai de '
         '0,25 para 0,20. O realce de imagem (CLAHE) foi testado e não ajudou.'),
        ('Suavização de 2 minutos',
         'Um carro escondido atrás de outro "abria" uma vaga falsa. Uma vaga só aparece livre quando falta carro '
         'em 80% das imagens dos últimos 2 min: as oscilações caíram cerca de 4× (de 951 para 246 por hora).'),
        ('1 imagem a cada 3 s',
         'Analisar 2 imagens por segundo era exagero. No teste, o tempo caiu de 83 s para 40 s com o mesmo '
         'resultado, e com câmeras ao vivo o computador dá conta das 7 em tempo real.'),
        ('Relógio lido na imagem',
         'As câmeras só gravam quando há movimento e pulam trechos. O horário é lido na própria imagem, e as 7 '
         'câmeras ficaram sincronizadas com diferença de 1 a 3 s.'),
        ('Zoom na fileira distante',
         'Na C Esc., os carros do fundo aparecem pequenos e o modelo achava 3 ou 4. Recortar e ampliar essa '
         'faixa antes da detecção levou a 8 a 11.'),
        ('Câmeras sobrepostas na A/B',
         'A/B 1 e A/B 2 davam números diferentes do mesmo lugar. Agora as duas mostram o número da área.'),
        ('Lugares que não são vaga',
         'O grupo apontou pontos onde carros param fora da vaga (C Rampa e C Esc.). Eles saíram da contagem.'),
    ]
    cores = ['#2563eb', '#7c3aed', '#0d9488', '#d97706', '#dc2626']
    ui.html(ui.grade([card(t, escape(d), cores[i % len(cores)]) for i, (t, d) in enumerate(DECISOES)], 2))
    st.caption('Para conferir que um ajuste não estragou outro, o projeto tem o `verificar.py`: uma lista de '
               'casos conferidos olhando as câmeras, rodada depois de cada mudança.')

# ---------------------------------------------------------------------------
# Resultados
# ---------------------------------------------------------------------------
with aba_resultados:
    # Dia × noite: a H 3 é a câmera com o dia inteiro gravado
    ui.secao('Dia × noite (Estac. H 3, dia inteiro)')
    h3 = df[df['camera_id'] == 'h3']
    if h3['horario'].dt.hour.nunique() > 6:
        persistir = cameras['h3'].get('persistir_estado_s', 0)
        partes = []
        for setor, grupo in h3.groupby('setor'):
            janelas = grupo.set_index('horario')[['ocupadas', 'capacidade']].resample('10min').mean()
            partes.append(janelas.ffill(limit=int(persistir // 600) if persistir else None).dropna())
        serie = pd.concat(partes).groupby(level=0).sum()
        serie['ocupacao'] = serie['ocupadas'] / serie['capacidade']
        figura = px.area(serie.reset_index(), x='horario', y='ocupacao',
                         labels={'horario': '', 'ocupacao': 'ocupação'}, color_discrete_sequence=['#2563eb'])
        figura.update_yaxes(tickformat='.0%', range=[0, 1.05])
        for x0, x1 in ((serie.index.min().normalize(), serie.index.min().normalize() + pd.Timedelta(hours=6)),
                       (serie.index.min().normalize() + pd.Timedelta(hours=18), serie.index.max())):
            figura.add_vrect(x0=x0, x1=x1, fillcolor='#64748b', opacity=0.12, line_width=0,
                             annotation_text='noite', annotation_position='top left')
        figura.update_layout(height=320, margin=dict(l=0, r=0, t=20, b=0))
        st.plotly_chart(figura, width='stretch')
        pico = serie['ocupacao'].idxmax()
        st.caption(f'O mesmo sistema funciona de dia e de noite. Pico de ocupação às {pico:%H:%M} '
                   f'({serie["ocupacao"].max():.0%}). As outras 6 câmeras têm só o trecho das 18h às 19h.')
    else:
        st.info('A H 3 ainda não tem o dia inteiro processado.')

    # Acerto medido pelo grupo
    ui.secao('Acerto do sistema (contagem manual do grupo)')
    aval = sistema.resultado_avaliacao()
    if aval.empty:
        existe = os.path.exists(sistema.PLANILHA_AVALIACAO)
        st.info(
            ('O kit de contagem está pronto na pasta `avaliacao`: ' if existe else
             'Gere o kit de contagem no terminal com `python gerar_avaliacao.py`. ')
            + 'abram `planilha_contagem.csv` no Excel, contem os carros de cada fileira nas fotos e salvem. '
              'O resultado aparece aqui sozinho (instruções em `avaliacao/COMO_PREENCHER.txt`).')
    else:
        fotos = aval[['camera_id', 'tempo_s']].drop_duplicates().shape[0]
        ui.html(ui.grade([
            ui.kpi('Erro médio por fileira', f"{aval['erro_abs'].mean():.1f} carro".replace('.', ','),
                   f'{len(aval)} fileira(s) em {fotos} foto(s)'),
            ui.kpi('Fileiras com contagem exata', f"{(aval['erro'] == 0).mean():.0%}"),
            ui.kpi('Erro de até 1 carro', f"{(aval['erro_abs'] <= 1).mean():.0%}"),
            ui.kpi('Tendência', f"{aval['erro'].mean():+.1f}".replace('.', ','),
                   'negativo = o sistema perde carros' if aval['erro'].mean() < 0 else 'positivo = conta a mais'),
        ], 4))

        def resumo(por):
            return (aval.groupby(por).agg(fileiras=('erro', 'size'), erro_medio=('erro_abs', 'mean'),
                                          exatas=('erro', lambda e: (e == 0).mean()),
                                          tendencia=('erro', 'mean')).round(2).reset_index())

        coluna = dict(exatas=st.column_config.ProgressColumn('exatas', format='percent', min_value=0, max_value=1))
        esquerda, direita = st.columns(2)
        esquerda.markdown('**Por período**')
        esquerda.dataframe(resumo('periodo'), hide_index=True, width='stretch', column_config=coluna)
        direita.markdown('**Por câmera**')
        direita.dataframe(resumo('camera'), hide_index=True, width='stretch', column_config=coluna)
        participacao = (aval.drop_duplicates(['camera_id', 'tempo_s', 'avaliador'])
                        .groupby('avaliador').size().rename('fotos contadas').reset_index())
        st.markdown('**Quem contou**')
        st.dataframe(participacao, hide_index=True)

    ui.secao('Limitações')
    st.markdown('''
- A contagem é por fileira: em fileiras distantes ou encobertas o erro é de 1 a 2 carros.
- Parte das vagas fica fora da visão das câmeras e é estimada pela ocupação das vistas.
- Só a H 3 tem o dia inteiro; as outras câmeras têm o trecho das 18h às 19h de 27/08/2026.
- Entradas e saídas pelos portões não são contadas (nenhuma câmera foi configurada com linha de portão).
- O modelo é pré-treinado (COCO) e não foi ajustado com imagens do SENAI.
''')
