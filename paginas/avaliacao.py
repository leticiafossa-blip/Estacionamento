"""Avaliação: o grupo conta os carros à mão e o site mede o acerto do sistema.

A foto aparece só com os setores contornados (sem a contagem do sistema,
para não influenciar quem conta). As respostas ficam em dados/avaliacao.csv.
"""

import glob
import os
import random

import cv2
import pandas as pd
import plotly.express as px
import streamlit as st

import estacionamento as est
import sistema

ARQUIVO = os.path.join(sistema.PASTA_DADOS, 'avaliacao.csv')

st.title('✅ Avaliação do sistema')
st.write('Conte os carros **estacionados** que você vê em cada setor. Depois de algumas fotos, '
         'o site compara com a contagem do sistema e mostra o acerto.')


def respostas():
    return pd.read_csv(ARQUIVO) if os.path.exists(ARQUIVO) else pd.DataFrame(
        columns=['avaliador', 'camera_id', 'tempo_s', 'horario', 'setor', 'real', 'sistema'])


def fotos_disponiveis(cameras, feitas):
    """(camera, segundos) de todas as fotos ainda não avaliadas."""
    avaliadas = set(zip(feitas['camera_id'], feitas['tempo_s'].astype(int)))
    opcoes = []
    for id_camera, config in cameras.items():
        if not config['setores']:
            continue
        for foto in glob.glob(os.path.join(sistema.PASTA_DADOS, id_camera, 'fotos', '*.jpg')):
            segundos = int(os.path.basename(foto)[:-4])
            if (id_camera, segundos) not in avaliadas:
                opcoes.append((id_camera, segundos))
    return opcoes


def foto_com_setores(id_camera, config, segundos):
    """Foto limpa com os setores contornados e numerados (sem contagem)."""
    foto = cv2.imread(os.path.join(sistema.PASTA_DADOS, id_camera, 'fotos', f'{segundos:06d}.jpg'))
    altura, largura = foto.shape[:2]
    setores, _ = est.escalar(config, largura, altura)
    for n, s in enumerate(setores, start=1):
        cv2.polylines(foto, [s['poligono']], True, (0, 255, 255), 2)
        x, y = s['poligono'].mean(axis=0).astype(int)
        cv2.circle(foto, (x, y), 16, (0, 0, 0), -1)
        cv2.putText(foto, str(n), (x - 7, y + 7), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    return cv2.cvtColor(foto, cv2.COLOR_BGR2RGB), setores


def contagem_do_sistema(id_camera, segundos):
    """O que o sistema mostrava para cada setor no instante da foto."""
    df = sistema.ocupacao()
    df = df[df['camera_id'] == id_camera]
    if df.empty:
        return {}, None
    instante = df.loc[(df['tempo_s'] - segundos).abs().idxmin(), 'tempo_s']
    linhas = df[df['tempo_s'] == instante]
    return dict(zip(linhas['setor'], linhas['ocupadas'])), linhas['horario'].iloc[0]


cameras = sistema.listar_cameras()
feitas = respostas()
aba_contar, aba_resultado = st.tabs(['🔢 Contar', '📊 Resultado'])

# ---------------------------------------------------------------------------
# Contar
# ---------------------------------------------------------------------------
with aba_contar:
    avaliador = st.text_input('Seu nome', key='avaliador',
                              help='Aparece no resultado: mostra quem participou da avaliação.')
    filtro = st.selectbox('Câmera', ['Sortear entre todas'] + list(cameras),
                          format_func=lambda i: i if i == 'Sortear entre todas' else cameras[i]['camera'])

    opcoes = fotos_disponiveis(cameras, feitas)
    if filtro != 'Sortear entre todas':
        opcoes = [o for o in opcoes if o[0] == filtro]
    atual = st.session_state.get('foto_avaliada')
    if atual not in opcoes:
        atual = random.choice(opcoes) if opcoes else None
        st.session_state['foto_avaliada'] = atual

    if atual is None:
        st.info('Não há fotos para avaliar. Processe os vídeos primeiro.')
    else:
        id_camera, segundos = atual
        config = cameras[id_camera]
        imagem, setores = foto_com_setores(id_camera, config, segundos)
        previsto, horario = contagem_do_sistema(id_camera, segundos)
        st.caption(f"{config['camera']} · {horario:%H:%M:%S}" if horario is not None else config['camera'])
        st.image(imagem, width='stretch')

        with st.form('contagem', clear_on_submit=True):
            colunas = st.columns(min(len(setores), 4))
            valores = {}
            for n, s in enumerate(setores, start=1):
                valores[s['nome']] = colunas[(n - 1) % len(colunas)].number_input(
                    f"{n}. {s['nome']}", min_value=0, max_value=60, step=1, value=None,
                    placeholder='carros')
            c1, c2 = st.columns([1, 1])
            salvar = c1.form_submit_button('Salvar e próxima', type='primary')
            pular = c2.form_submit_button('Pular foto (não dá para contar)')

        if pular:
            st.session_state.pop('foto_avaliada', None)
            st.rerun()
        if salvar:
            if not avaliador.strip():
                st.error('Digite seu nome antes de salvar.')
            elif any(v is None for v in valores.values()):
                st.error('Preencha todos os setores (use 0 se estiver vazio).')
            else:
                novas = pd.DataFrame([dict(
                    avaliador=avaliador.strip(), camera_id=id_camera, tempo_s=segundos,
                    horario=horario, setor=nome, real=int(real), sistema=int(previsto.get(nome, 0)))
                    for nome, real in valores.items()])
                pd.concat([feitas, novas]).to_csv(ARQUIVO, index=False)
                st.session_state.pop('foto_avaliada', None)
                st.toast(f'Salvo! {len(feitas.drop_duplicates(["camera_id", "tempo_s"])) + 1} fotos avaliadas.')
                st.rerun()

    st.caption(f"{feitas.drop_duplicates(['camera_id', 'tempo_s']).shape[0]} fotos avaliadas até agora · "
               f'{len(fotos_disponiveis(cameras, feitas))} disponíveis')

# ---------------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------------
with aba_resultado:
    if feitas.empty:
        st.info('Ainda não há contagens. Comece pela aba **Contar**.')
    else:
        df = feitas.copy()
        df['camera'] = df['camera_id'].map(lambda i: cameras[i]['camera'] if i in cameras else i)
        df['erro'] = df['sistema'] - df['real']
        df['erro_abs'] = df['erro'].abs()
        df['hora'] = pd.to_datetime(df['horario']).dt.strftime('%Hh')

        c1, c2, c3, c4 = st.columns(4)
        c1.metric('Fotos avaliadas', df.drop_duplicates(['camera_id', 'tempo_s']).shape[0])
        c2.metric('Erro médio por setor', f"{df['erro_abs'].mean():.1f} carro")
        c3.metric('Setores com contagem exata', f"{(df['erro'] == 0).mean():.0%}")
        c4.metric('Tendência', f"{df['erro'].mean():+.1f}",
                  help='Negativo: o sistema conta MENOS carros do que existem (perde carros '
                       'escondidos). Positivo: conta a mais.')

        def resumo(por):
            return (df.groupby(por).agg(avaliacoes=('erro', 'size'), erro_medio=('erro_abs', 'mean'),
                                        exatos=('erro', lambda e: (e == 0).mean()),
                                        tendencia=('erro', 'mean')).round(2).reset_index())

        st.subheader('Por câmera')
        st.dataframe(resumo('camera'), hide_index=True, width='stretch',
                     column_config={'exatos': st.column_config.ProgressColumn(
                         'contagem exata', format='percent', min_value=0, max_value=1)})
        st.subheader('Por horário')
        st.dataframe(resumo('hora'), hide_index=True, width='stretch',
                     column_config={'exatos': st.column_config.ProgressColumn(
                         'contagem exata', format='percent', min_value=0, max_value=1)})

        figura = px.scatter(df, x='real', y='sistema', color='camera', hover_data=['setor', 'horario'],
                            title='Contagem manual × contagem do sistema (por setor)',
                            labels={'real': 'carros contados à mão', 'sistema': 'carros contados pelo sistema'})
        limite = max(df['real'].max(), df['sistema'].max()) + 1
        figura.add_shape(type='line', x0=0, y0=0, x1=limite, y1=limite, line=dict(dash='dot', color='gray'))
        st.plotly_chart(figura, width='stretch')
        st.caption('Pontos na linha pontilhada = acerto exato. Abaixo dela = o sistema perdeu carros.')

        st.subheader('Participação')
        st.dataframe(df.drop_duplicates(['camera_id', 'tempo_s', 'avaliador'])
                     .groupby('avaliador').size().rename('fotos avaliadas').reset_index(),
                     hide_index=True)
        st.download_button('Baixar avaliacao.csv', df.to_csv(index=False).encode('utf-8'),
                           'avaliacao.csv', 'text/csv')
