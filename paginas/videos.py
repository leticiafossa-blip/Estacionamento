"""Configurar câmeras: enviar os vídeos, calibrar setores/linhas, processar e ajustar o relógio do site."""

import io
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import date, datetime, time

import cv2
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_image_coordinates import streamlit_image_coordinates

import estacionamento as est
import sistema
import ui

ui.cabecalho('Configurar câmeras',
             'Marque as fileiras de vagas e a linha do portão de cada câmera, processe os vídeos '
             'e controle o relógio do site')
cameras = sistema.listar_cameras()

st.dataframe(pd.DataFrame([dict(
    camera=c['camera'], area=c.get('area', '-'),
    inicio=c.get('inicio_gravacao') or '—', setores=len(c['setores']),
    vagas=sum(s['capacidade'] for s in c['setores']), linhas=len(c['linhas']),
    status=sistema.status(i, c)) for i, c in cameras.items()]),
    hide_index=True, width='stretch')

# ---------------------------------------------------------------------------
# Relógio do site (as telas de aluno e guarda não têm controle de horário)
# ---------------------------------------------------------------------------
with st.expander('⏱️ Relógio do site (ensaio da apresentação)'):
    janela = sistema.janela_gravada()
    if janela is None:
        st.info('Sem vídeos processados ainda.')
    else:
        ajuste = sistema.ajuste_relogio()
        agora = sistema.horario_atual()
        st.write(f"As telas de **aluno** e **guarda** mostram agora: **{agora:%H:%M:%S}**. "
                 f"Gravações com as câmeras juntas: das {janela[0]:%H:%M} às {janela[1]:%H:%M} de "
                 f"{janela[0]:%d/%m}.")
        st.caption('Se o horário real estiver dentro desse período, as telas usam o horário real. '
                   'Fora dele, reproduzem a gravação em tempo real a partir do início escolhido '
                   'e recomeçam no fim.')
        c1, c2, c3 = st.columns(3)
        partida = c1.time_input('Começar em', (datetime.fromisoformat(ajuste['inicio'])
                                               if ajuste['inicio'] else janela[0]).time(), step=60)
        # 0 = congelado: a tela fica parada no horário escolhido (para explicar com calma)
        velocidade = c2.select_slider('Velocidade', [0, 1, 2, 5, 10, 30, 60],
                                      value=ajuste['velocidade'] if ajuste['velocidade'] in
                                      (0, 1, 2, 5, 10, 30, 60) else 1,
                                      format_func=lambda v: {0: 'congelado', 1: 'tempo real'}.get(v, f'{v}×'))
        horario_real = c3.toggle('Usar o horário real quando possível', ajuste['horario_real'])
        trecho = st.select_slider('Modo apresentação: repetir só um trecho', [0, 10, 20, 30],
                                  value=ajuste.get('trecho_min', 0) if ajuste.get('trecho_min', 0) in (0, 10, 20, 30) else 0,
                                  format_func=lambda v: 'desligado (gravação inteira)' if v == 0 else f'{v} min',
                                  help='Repete só esse trecho a partir de "Começar em". Cada vez que o site é '
                                       'aberto, o trecho recomeça do início.')
        st.caption(f'Modo atual: **{sistema.modo_relogio()}**. Para a demonstração: começar às 18:00 em 30× '
                   'passa 1 hora de gravação em 2 minutos; "congelado" para a tela no horário escolhido.')
        b1, b2 = st.columns(2)
        if b1.button('Aplicar e recomeçar agora', type='primary'):
            sistema.salvar_ajuste_relogio(datetime.combine(janela[0].date(), partida), velocidade,
                                          horario_real and velocidade == 1 and not trecho, trecho)
            st.success('Pronto. As telas de aluno e guarda seguem o novo relógio na próxima atualização (até 10 s).')
        if b2.button('Voltar ao tempo real'):
            sistema.salvar_ajuste_relogio(None, 1, True)
            st.success('Pronto. As telas voltaram ao tempo real.')

id_camera = st.selectbox('Câmera', list(cameras), format_func=lambda i: cameras[i]['camera'])
config = cameras[id_camera]
video = sistema.video(config)
tem_video = video is not None
pasta_camera = os.path.join(sistema.PASTA_VIDEOS, config['pasta'])


@st.cache_data
def info_video(caminho):
    v = cv2.VideoCapture(caminho)
    fps = v.get(cv2.CAP_PROP_FPS) or 30
    info = dict(largura=int(v.get(cv2.CAP_PROP_FRAME_WIDTH)),
                altura=int(v.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                fps=fps, duracao=v.get(cv2.CAP_PROP_FRAME_COUNT) / fps)
    v.release()
    return info


@st.cache_data
def ler_frame(caminho, segundos):
    v = cv2.VideoCapture(caminho)
    v.set(cv2.CAP_PROP_POS_MSEC, segundos * 1000)
    ok, frame = v.read()
    v.release()
    return frame if ok else None


aba_video, aba_calibrar, aba_processar = st.tabs(
    ['1. Vídeo e horário', '2. Setores e linhas', '3. Processar'])

# ---------------------------------------------------------------------------
# 1. Vídeo e horário de início
# ---------------------------------------------------------------------------
with aba_video:
    if tem_video:
        i = info_video(video)
        st.success(f"Vídeo: `{os.path.relpath(video, sistema.RAIZ)}` · "
                   f"{i['largura']}×{i['altura']} · {i['duracao'] / 60:.1f} min · {i['fps']:.1f} fps")
        na_pasta = est.videos_na_pasta(config, sistema.PASTA_VIDEOS)
        if len(na_pasta) > 1:
            st.warning(f"Há {len(na_pasta)} vídeos em `videos/{config['pasta']}`; "
                       'só o primeiro (em ordem de nome) é usado.')
    else:
        st.info(f"**Jeito mais fácil:** copie o vídeo desta câmera para a pasta "
                f"`videos/{config['pasta']}` do projeto e recarregue a página.")

    enviado = st.file_uploader('…ou envie o vídeo por aqui', type=['mp4', 'avi', 'mov', 'mkv'])
    if enviado and st.button('Salvar vídeo enviado', type='primary'):
        os.makedirs(pasta_camera, exist_ok=True)
        destino = os.path.join(pasta_camera, os.path.basename(enviado.name))
        with open(destino, 'wb') as arquivo:
            shutil.copyfileobj(enviado, arquivo, length=16 * 1024 * 1024)
        config['video'] = destino
        sistema.salvar_config(id_camera, config)
        st.rerun()

    with st.expander('…ou usar um arquivo que já está no computador (vídeos grandes)'):
        caminho = st.text_input('Caminho completo do arquivo', placeholder=r'C:\videos\corte_ch87.mp4')
        if st.button('Usar este arquivo'):
            if os.path.exists(caminho):
                config['video'] = caminho
                sistema.salvar_config(id_camera, config)
                st.rerun()
            else:
                st.error('Arquivo não encontrado.')

    if tem_video:
        st.subheader('Horário de início da gravação')
        st.caption('Leia a data e a hora gravadas no canto da imagem do primeiro frame.')
        frame = ler_frame(video, 0)
        if frame is not None:
            topo = frame[: frame.shape[0] // 6, : frame.shape[1] // 2]
            st.image(cv2.cvtColor(topo, cv2.COLOR_BGR2RGB), width='stretch')
        atual = est.horario_inicio(config) or datetime(2026, 8, 27, 7, 0)
        c1, c2 = st.columns(2)
        dia = c1.date_input('Data', atual.date(), format='DD/MM/YYYY')
        hora = c2.time_input('Hora (do 1º frame)', atual.time(), step=60)
        segundos = st.number_input('Segundos', 0, 59, atual.second)
        if st.button('Salvar horário'):
            inicio = datetime.combine(dia, time(hora.hour, hora.minute, int(segundos)))
            config['inicio_gravacao'] = inicio.isoformat(sep=' ')
            sistema.salvar_config(id_camera, config)
            st.success(f'Início salvo: {inicio:%d/%m/%Y %H:%M:%S}')

# ---------------------------------------------------------------------------
# 2. Calibração por cliques
# ---------------------------------------------------------------------------
with aba_calibrar:
    if not tem_video:
        st.info('Envie o vídeo na aba 1 para calibrar sobre uma imagem real.')
    else:
        i = info_video(video)
        if not config['setores'] and not config['linhas']:
            # Sem nada calibrado ainda: adota a resolução do próprio vídeo
            config['resolucao'] = [i['largura'], i['altura']]
        ref_l, ref_a = config['resolucao']

        segundo = st.slider('Momento do vídeo usado como referência (s)', 0,
                            max(int(i['duracao']) - 1, 0), 0,
                            help='Escolha um momento com o estacionamento cheio para ver as vagas.')
        frame = ler_frame(video, segundo)

        modo = st.radio('O que você está marcando?',
                        ['Setor de vagas', 'Linha de entrada/saída'], horizontal=True)
        chave = f'pontos_{id_camera}_{modo}'
        pontos = st.session_state.setdefault(chave, [])
        if modo == 'Setor de vagas':
            st.caption('Clique nos cantos do setor, em ordem, contornando onde as rodas '
                       'dos carros estacionados tocam o chão. Depois dê nome e capacidade.')
        else:
            st.caption('Clique 2 pontos para a linha que os carros cruzam no portão e um '
                       '3º ponto do lado de DENTRO do estacionamento (define o que é entrada).')

        # Desenho: setores e linhas salvos + pontos em edição
        frame_l, frame_a = frame.shape[1], frame.shape[0]
        desenho = frame.copy()
        setores, linhas = est.escalar(config, frame_l, frame_a)
        for s in setores:
            cv2.polylines(desenho, [s['poligono']], True, (0, 255, 255), 3)
            x, y = s['poligono'].mean(axis=0).astype(int)
            cv2.putText(desenho, f"{s['nome']} ({s['capacidade']})", (x - 100, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        for l in linhas:
            a, b = [tuple(map(int, p)) for p in l['pontos']]
            cv2.line(desenho, a, b, (255, 160, 40), 4)
            cv2.circle(desenho, tuple(map(int, l['ponto_interno'])), 10, (255, 160, 40), -1)
        em_frame = [(int(x * frame_l / ref_l), int(y * frame_a / ref_a)) for x, y in pontos]
        for p in em_frame:
            cv2.circle(desenho, p, 9, (255, 0, 255), -1)
        if len(em_frame) > 1:
            fechado = modo == 'Setor de vagas'
            trecho = em_frame if fechado else em_frame[:2]
            cv2.polylines(desenho, [np.array(trecho)], fechado, (255, 0, 255), 3)

        # Largura fixa: o componente dimensiona o quadro pela imagem enviada
        largura_tela = 900
        exibida = cv2.resize(desenho, (largura_tela, round(largura_tela * frame_a / frame_l)))
        clique = streamlit_image_coordinates(cv2.cvtColor(exibida, cv2.COLOR_BGR2RGB),
                                             width=largura_tela, key=f'clique_{id_camera}',
                                             image_format='JPEG')
        if clique and clique.get('unix_time') != st.session_state.get('ultimo_clique'):
            st.session_state['ultimo_clique'] = clique.get('unix_time')
            limite = 3 if modo == 'Linha de entrada/saída' else 30
            if len(pontos) < limite:
                # Clique (pixels exibidos) -> pixels da resolução de referência
                pontos.append([round(clique['x'] * ref_l / clique['width']),
                               round(clique['y'] * ref_a / clique['height'])])
                st.rerun()

        c1, c2, _ = st.columns([1, 1, 4])
        if c1.button('↩️ Desfazer ponto', disabled=not pontos):
            pontos.pop()
            st.rerun()
        if c2.button('🗑️ Limpar pontos', disabled=not pontos):
            pontos.clear()
            st.rerun()

        if modo == 'Setor de vagas':
            with st.form('novo_setor', clear_on_submit=True):
                c1, c2 = st.columns([3, 1])
                nome = c1.text_input('Nome do setor', placeholder='ex.: H1 fileira da árvore')
                capacidade = c2.number_input('Vagas', 1, 300, 10)
                if st.form_submit_button('Salvar setor', type='primary'):
                    if len(pontos) < 3 or not nome:
                        st.error('Marque pelo menos 3 pontos e dê um nome ao setor.')
                    else:
                        config['setores'].append(dict(nome=nome, capacidade=int(capacidade),
                                                      poligono=np.array(pontos, np.int32)))
                        sistema.salvar_config(id_camera, config)
                        pontos.clear()
                        st.rerun()
        else:
            with st.form('nova_linha', clear_on_submit=True):
                nome = st.text_input('Nome da linha', placeholder='ex.: Portão principal')
                if st.form_submit_button('Salvar linha', type='primary'):
                    if len(pontos) != 3 or not nome:
                        st.error('Marque exatamente 3 pontos e dê um nome à linha.')
                    else:
                        config['linhas'].append(dict(nome=nome, pontos=pontos[:2],
                                                     ponto_interno=pontos[2]))
                        sistema.salvar_config(id_camera, config)
                        pontos.clear()
                        st.rerun()

        st.subheader('Calibração salva')
        if config['setores']:
            tabela = pd.DataFrame([dict(nome=s['nome'], capacidade=s['capacidade'], excluir=False)
                                   for s in config['setores']])
            editada = st.data_editor(tabela, hide_index=True, width='stretch',
                                     disabled=['nome'], key=f'editor_{id_camera}')
            if st.button('Salvar alterações dos setores'):
                novos = []
                for s, (_, linha) in zip(config['setores'], editada.iterrows()):
                    if not linha['excluir']:
                        novos.append({**s, 'capacidade': int(linha['capacidade'])})
                config['setores'] = novos
                sistema.salvar_config(id_camera, config)
                st.rerun()
        for n, l in enumerate(config['linhas']):
            c1, c2 = st.columns([5, 1])
            c1.write(f"➖ Linha **{l['nome']}**")
            if c2.button('Excluir', key=f'excluir_linha_{n}'):
                config['linhas'].pop(n)
                sistema.salvar_config(id_camera, config)
                st.rerun()
        st.caption('⚠️ Cada vaga deve pertencer a UM setor de UMA câmera; se duas câmeras '
                   'enxergam a mesma fileira, calibre-a em apenas uma delas.')

# ---------------------------------------------------------------------------
# 3. Processamento em segundo plano
# ---------------------------------------------------------------------------
with aba_processar:
    pendencias = []
    if not tem_video:
        pendencias.append('enviar o vídeo')
    if not config['setores']:
        pendencias.append('calibrar pelo menos um setor')
    if not config.get('inicio_gravacao') and not sistema.video_do_nvr(video):
        pendencias.append('informar o horário de início')

    progresso = sistema.progresso(id_camera)
    rodando = progresso is not None and progresso['status'] in ('iniciando', 'processando', 'relogio')

    if pendencias:
        st.warning('Antes de processar: ' + ', '.join(pendencias) + '.')
    else:
        c1, c2 = st.columns(2)
        modelo = c1.selectbox('Modelo', sistema.modelos_disponiveis(),
                              help='Em CPU use n ou s. O L (mais preciso) é para GPU/Kaggle.')
        intervalo = c2.select_slider(
            'Analisar 1 imagem a cada', [1.0, 2.0, 3.0, 5.0],
            value=est.intervalo_analise(config), format_func=lambda s: f'{s:g} s',
            help='Automático: 3 s (só ocupação) ou 1 s (câmera com linha de entrada/saída).')
        info = info_video(video)
        passo = max(1, round(info['fps'] * intervalo))
        st.caption(f"Serão {info['duracao'] / intervalo:,.0f} análises. Para os 7 vídeos de "
                   'uma vez, use `python processar_tudo.py` ou o Kaggle (GPU).')
        if st.button('▶️ Processar vídeo', type='primary', disabled=rodando):
            pasta = os.path.join(sistema.PASTA_DADOS, id_camera)
            os.makedirs(pasta, exist_ok=True)
            # Marca já como iniciado: a página recarrega antes do processo gravar
            with open(os.path.join(pasta, 'progresso.json'), 'w', encoding='utf-8') as arq:
                arq.write('{"status": "iniciando", "pct": 0}')
            log = open(os.path.join(sistema.PASTA_DADOS, f'{id_camera}.log'), 'w')
            subprocess.Popen([sys.executable, 'processar.py', id_camera, video,
                              '--modelo', modelo, '--passo', str(passo)],
                             stdout=log, stderr=subprocess.STDOUT, cwd=sistema.RAIZ)
            st.rerun()

    @st.fragment(run_every=3 if rodando else None)
    def acompanhar():
        p = sistema.progresso(id_camera)
        if p is None:
            return
        if p['status'] in ('iniciando', 'processando', 'relogio'):
            restante = p.get('restante_s')
            st.progress(p['pct'], text=f"Processando… {p['pct']:.0%}"
                        + (f' · faltam ~{restante // 60} min' if restante else ''))
        elif p['status'] == 'concluido':
            st.success(f"Processado em {p.get('duracao_s', 0) // 60} min. "
                       'Veja o resultado no **Painel do guarda**.')
            if rodando:
                st.rerun(scope='app')
        elif p['status'] == 'erro':
            st.error('O processamento falhou.')
            st.code(p.get('erro', ''))

    acompanhar()

    st.divider()
    st.subheader('Processar no Kaggle (GPU)')
    st.caption('1) Baixe a calibração de todas as câmeras · 2) envie-a ao notebook '
               '`intelpark3_vagas.ipynb` · 3) importe aqui o dados.zip que ele gerar.')
    pacote_config = io.BytesIO()
    with zipfile.ZipFile(pacote_config, 'w') as pacote:
        for nome in sorted(os.listdir(sistema.PASTA_CONFIG)):
            if nome.endswith('.json'):
                pacote.write(os.path.join(sistema.PASTA_CONFIG, nome), f'config/{nome}')
    st.download_button('⬇️ Baixar config.zip', pacote_config.getvalue(), 'config.zip',
                       'application/zip')

    st.subheader('Importar resultados processados no Kaggle')
    arquivo_zip = st.file_uploader('dados.zip gerado pelo notebook', type='zip')
    if arquivo_zip and st.button('Importar'):
        with zipfile.ZipFile(arquivo_zip) as pacote:
            importados = set()
            for membro in pacote.namelist():
                partes = os.path.normpath(membro).replace('\\', '/').split('/')
                if partes and partes[0] == 'dados':
                    partes = partes[1:]
                # Só aceita dados/<camera conhecida>/... (evita sobrescrever outros arquivos)
                if len(partes) < 2 or partes[0] not in cameras or '..' in partes or membro.endswith('/'):
                    continue
                destino = os.path.join(sistema.PASTA_DADOS, *partes)
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                with pacote.open(membro) as origem, open(destino, 'wb') as saida:
                    shutil.copyfileobj(origem, saida)
                importados.add(partes[0])
        st.success('Importado: ' + (', '.join(sorted(importados)) or 'nada reconhecido'))
