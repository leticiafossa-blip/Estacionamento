"""Camada de dados do site: câmeras, resultados processados e relógio.

As páginas não leem CSV nem JSON diretamente; usam as funções daqui.
Como o sistema trabalha com GRAVAÇÕES (não com as câmeras ao vivo), o
"agora" é um relógio simulado que percorre o dia gravado.
"""

import glob
import json
import os
import threading
import time
from datetime import datetime, timedelta

import cv2
import numpy as np
import pandas as pd
import streamlit as st

import estacionamento as est
import relogio

RAIZ = os.path.dirname(os.path.abspath(__file__))
PASTA_CONFIG = os.path.join(RAIZ, 'config')
PASTA_DADOS = os.path.join(RAIZ, 'dados')
PASTA_VIDEOS = os.path.join(RAIZ, 'videos')


# ---------------------------------------------------------------------------
# Câmeras
# ---------------------------------------------------------------------------
def listar_cameras():
    """{id: config} ordenado pelo campo 'ordem' de cada JSON.

    Se a câmera foi processada a partir de um vídeo longo do NVR, o relógio lido
    na imagem (dados/<camera>/relogio.json) vale no lugar do que está na config.
    """
    cameras = {}
    for caminho in glob.glob(os.path.join(PASTA_CONFIG, '*.json')):
        id_camera = os.path.splitext(os.path.basename(caminho))[0]
        config = est.carregar_config(caminho)
        lido = os.path.join(PASTA_DADOS, id_camera, 'relogio.json')
        if os.path.exists(lido):
            with open(lido, encoding='utf-8') as arquivo:
                config['relogio'] = json.load(arquivo)
            config['inicio_gravacao'] = config['relogio'][0][1]
            # Gravação por movimento: sem imagem, nada se mexeu, então o último
            # estado continua valendo durante o intervalo sem gravação
            config['persistir_estado_s'] = 12 * 3600
        cameras[id_camera] = config
    return dict(sorted(cameras.items(), key=lambda c: c[1].get('ordem', 99)))


def video_do_nvr(caminho):
    """True para os arquivos longos do gravador (NVR_chXX_..._AAAAMMDDhhmmss_AAAAMMDDhhmmss.mp4)."""
    return bool(caminho) and relogio.data_do_arquivo(os.path.basename(caminho)) is not None


def salvar_config(id_camera, config):
    caminho = os.path.join(PASTA_CONFIG, f'{id_camera}.json')
    with open(caminho, 'w', encoding='utf-8') as arquivo:
        json.dump(est.config_para_json(config), arquivo, ensure_ascii=False, indent=2)


def tema_escuro():
    """True quando o visitante está no modo escuro (para os desenhos do site)."""
    return st.context.theme.type == 'dark'


def modelos_disponiveis():
    """Pesos .pt na pasta do projeto (não dependem de download).

    Para usar outra variante (n, m, l), baixe o .pt do YOLO26 e coloque-o
    na pasta do projeto.
    """
    modelos = sorted(os.path.basename(p) for p in glob.glob(os.path.join(RAIZ, '*.pt')))
    return modelos or ['yolo26s.pt']


def video(config):
    return est.localizar_video(config, PASTA_VIDEOS)


def progresso(id_camera):
    caminho = os.path.join(PASTA_DADOS, id_camera, 'progresso.json')
    if not os.path.exists(caminho):
        return None
    try:
        with open(caminho, encoding='utf-8') as arquivo:
            dados = json.load(arquivo)
    except (json.JSONDecodeError, OSError):
        return None
    # O processador grava o progresso a cada poucos segundos; se parou de
    # gravar, o processo morreu (computador desligado, sessão encerrada...)
    parado_ha = time.time() - os.path.getmtime(caminho)
    if dados['status'] in ('iniciando', 'processando', 'relogio') and parado_ha > 300:
        dados = {**dados, 'status': 'erro',
                 'erro': 'Processamento interrompido (sem atualização há mais de 5 min). '
                         'Clique em Processar novamente.'}
    return dados


def status(id_camera, config):
    """Etapa em que a câmera está, para a tabela da administração."""
    p = progresso(id_camera)
    if p and p['status'] in ('iniciando', 'processando', 'relogio'):
        etapa = 'lendo o relógio' if p['status'] == 'relogio' else 'processando'
        return f"⏳ {etapa} {p['pct']:.0%}"
    if p and p['status'] == 'erro':
        return '❌ erro no processamento'
    arquivo_video = video(config)
    if p and p['status'] == 'concluido':
        processado_em = os.path.getmtime(os.path.join(PASTA_DADOS, id_camera, 'progresso.json'))
        if arquivo_video and os.path.getmtime(arquivo_video) > processado_em:
            return '🟦 vídeo novo: processe de novo'
        return '✅ processado'
    if arquivo_video is None:
        return '⬜ sem vídeo'
    if not config['setores']:
        return '🟨 falta calibrar setores'
    if not config.get('inicio_gravacao') and not video_do_nvr(arquivo_video):
        return '🟨 falta horário de início'
    return '🟦 pronto para processar'


# ---------------------------------------------------------------------------
# Resultados processados (cache invalidado quando os arquivos mudam)
# ---------------------------------------------------------------------------
def _assinatura(nome):
    # Inclui as configs: mudar o relógio de uma câmera recalcula os horários
    arquivos = sorted(glob.glob(os.path.join(PASTA_DADOS, '*', nome))
                      + glob.glob(os.path.join(PASTA_CONFIG, '*.json')))
    return tuple((a, os.path.getmtime(a)) for a in arquivos)


def _reavaliar_ocupacao(df, config):
    """Refaz ocupadas/livres a partir da contagem bruta de cada imagem.

    Usa a capacidade e a suavização ATUAIS da config, então corrigir o número
    de vagas de um setor vale na hora, sem reprocessar o vídeo. Setores que
    foram apagados da config somem dos resultados.
    """
    capacidades = {s['nome']: s['capacidade'] for s in config['setores']}
    janela_s, quantil = est.parametros_suavizacao(config)
    partes = []
    for setor, grupo in df[df['setor'].isin(capacidades)].groupby('setor'):
        grupo = grupo.sort_values('horario').copy()
        suavizado = (grupo.set_index('horario')['deteccoes_brutas']
                     .rolling(f'{int(janela_s)}s').quantile(quantil).round().to_numpy())
        capacidade = capacidades[setor]
        grupo['capacidade'] = capacidade
        livres = capacidade - np.minimum(suavizado, capacidade).astype(int)
        # Margem opcional (regras.margem_livres): esconde sobras de até N vagas.
        # Padrão 0: as capacidades já são calibradas pelo que a câmera enxerga
        # com a fileira cheia, e esconder "1 livre" sumia com vagas de verdade.
        margem = int(config.get('regras', {}).get('margem_livres', 0))
        livres = np.where(livres <= margem, 0, livres)
        grupo['livres'] = livres
        grupo['ocupadas'] = capacidade - livres
        grupo['taxa'] = grupo['ocupadas'] / capacidade if capacidade else 0.0
        partes.append(grupo)
    return pd.concat(partes) if partes else df.iloc[0:0]


@st.cache_data
def _ler(nome, assinatura):
    tabelas = []
    cameras = listar_cameras()
    for caminho, _ in assinatura:
        id_camera = os.path.basename(os.path.dirname(caminho))
        if not caminho.endswith(nome) or id_camera not in cameras:
            continue
        df = pd.read_csv(caminho)
        config = cameras[id_camera]
        base, segundos = est.segundos_relogio(config, df['tempo_s'])
        if df.empty or base is None:
            continue
        df['camera_id'] = id_camera
        df['camera'] = config['camera']
        df['area'] = config.get('area', '-')
        # Recalcula pelo relógio da config (não pelo CSV): corrigir o relógio
        # de uma câmera não exige reprocessar o vídeo
        df['horario'] = (pd.Timestamp(base) + pd.to_timedelta(segundos, unit='s')).round('ms')
        if nome == 'ocupacao.csv':
            df = _reavaliar_ocupacao(df, config)
        tabelas.append(df)
    return pd.concat(tabelas, ignore_index=True) if tabelas else pd.DataFrame()


def ocupacao():
    return _ler('ocupacao.csv', _assinatura('ocupacao.csv'))


def _limpar_passagens(df, janela_s=3):
    """Tira passagens duplicadas pela troca de número do rastreador.

    Às vezes o rastreador perde o carro bem em cima da linha e o reencontra com
    outro número: o mesmo carro gera "saída" e "entrada" com 1 s de diferença
    (A/B 1, 18:23 — no vídeo, só uma entrada). Sentidos opostos na mesma linha
    em até `janela_s` segundos são o mesmo carro, e vale o último sentido.
    """
    if df.empty:
        return df
    df = df.sort_values(['camera_id', 'linha', 'tempo_s']).reset_index(drop=True)
    proximo = df.groupby(['camera_id', 'linha']).shift(-1)
    duplicada = ((proximo['tempo_s'] - df['tempo_s'] <= janela_s)
                 & (proximo['sentido'] != df['sentido']) & proximo['sentido'].notna())
    return df[~duplicada].reset_index(drop=True)


def eventos():
    return _limpar_passagens(_ler('eventos.csv', _assinatura('eventos.csv')))


def intervalo():
    """(início, fim) do período coberto pelas gravações processadas."""
    df = ocupacao()
    if df.empty:
        return None
    return df['horario'].min().to_pydatetime(), df['horario'].max().to_pydatetime()


def estado_em(horario, tolerancia_s=120):
    """Situação de cada setor no horário: último registro de cada câmera.

    Câmeras cuja gravação não cobre o horário ficam de fora (sem dados), exceto
    as de gravação por movimento (persistir_estado_s), que seguram o último
    estado: se o gravador não gravou, é porque nada se mexeu.
    """
    df = ocupacao()
    if df.empty:
        return df
    cameras = listar_cameras()
    ate = df[df['horario'] <= horario].sort_values('tempo_s')
    ultimos = ate.groupby(['camera_id', 'setor']).tail(1)
    limite = ultimos['camera_id'].map(lambda c: cameras[c].get('persistir_estado_s', tolerancia_s))
    recentes = (horario - ultimos['horario']).dt.total_seconds() <= limite
    return ultimos[recentes].reset_index(drop=True)


def passagens_ate(horario):
    df = eventos()
    if df.empty:
        return {'ENTRADA': 0, 'SAIDA': 0}
    contagem = df[df['horario'] <= horario]['sentido'].value_counts()
    return {'ENTRADA': int(contagem.get('ENTRADA', 0)), 'SAIDA': int(contagem.get('SAIDA', 0))}


def imagem_camera(id_camera, config, horario, estado):
    """Foto da câmera no horário com os setores pintados pela ocupação ATUAL.

    As fotos são salvas limpas no processamento; as cores e o "X livres" são
    desenhados aqui, a partir do mesmo estado mostrado nos números do site.
    Devolve uma imagem RGB, ou None se não houver foto.
    """
    caminho = foto_em(id_camera, config, horario)
    if caminho is None:
        return None
    # Imagem do segundo exato (todas as câmeras no mesmo horário); as caixas
    # vêm da foto mais próxima. Sem o vídeo, usa a própria foto salva.
    foto = quadro_em(config, horario)
    if foto is None:
        foto = cv2.imread(caminho)
    altura, largura = foto.shape[:2]
    setores, linhas = est.escalar(config, largura, altura)
    da_camera = estado[estado['camera_id'] == id_camera] if not estado.empty else estado
    por_setor = {r.setor: r for r in da_camera.itertuples()}
    setores = [s for s in setores if s['nome'] in por_setor]
    resumo = dict(periodo='', eventos=[], veiculos=[], setores=[
        dict(setor=s['nome'], capacidade=por_setor[s['nome']].capacidade,
             ocupadas=por_setor[s['nome']].ocupadas, livres=por_setor[s['nome']].livres,
             taxa=por_setor[s['nome']].taxa) for s in setores])
    caixas = caixas_em(id_camera, config, horario)
    if caixas and os.path.exists(caixas):
        with open(caixas, encoding='utf-8') as arquivo:
            resumo['veiculos'] = [dict(caixa=np.array(v['caixa'], dtype=float),
                                       estacionado=v['estacionado']) for v in json.load(arquivo)]
    # Os números ("X livres") não são escritos na foto, para não cobrir os carros:
    # o site mostra uma legenda embaixo de cada câmera.
    # Câmeras que olham o mesmo estacionamento (A/B 1 e A/B 2): cada uma vê um
    # pedaço diferente, então as fileiras recebem a cor da ÁREA inteira —
    # as duas fotos contam a mesma história.
    rotulos = False
    area = por_area(estado)
    area = area[area['area'] == config.get('area')] if not area.empty else area
    if not area.empty and bool(area['sobreposta'].iloc[0]):
        for s in resumo['setores']:
            s['taxa'] = float(area['taxa'].iloc[0])
    imagem = est.desenhar(foto, resumo, setores, linhas, largura_saida=largura, painel=False,
                          rotulos=rotulos)
    return cv2.cvtColor(imagem, cv2.COLOR_BGR2RGB)


@st.cache_resource
def _leitor_video(caminho):
    # Um leitor por vídeo, compartilhado entre visitantes: a trava evita duas
    # leituras ao mesmo tempo no mesmo arquivo
    return cv2.VideoCapture(caminho), threading.Lock()


@st.cache_data(max_entries=64, show_spinner=False)
def _quadro(caminho, segundo):
    leitor, trava = _leitor_video(caminho)
    with trava:
        leitor.set(cv2.CAP_PROP_POS_MSEC, segundo * 1000)
        ok, quadro = leitor.read()
    if not ok:
        return None
    return cv2.resize(quadro, None, fx=960 / quadro.shape[1], fy=960 / quadro.shape[1])


# Pausa do gravador a partir da qual o trecho é tratado como "sem gravação".
# Com 30 s, pausas curtas (10–20 s) passavam e a imagem ficava atrasada em
# relação às outras câmeras (ex.: H 3 às 18:17 mostrava 18:17:29).
SALTO_MINIMO_S = 3


def momento_gravado(config, horario):
    """(segundo do vídeo, horário real desse quadro) para mostrar no horário pedido.

    As câmeras só gravam com movimento: entre dois pontos do relógio em que o
    horário anda bem mais que o vídeo, houve um intervalo sem gravação. Nele o
    site mostra o ÚLTIMO quadro gravado (como um monitor parado), com o horário
    verdadeiro desse quadro, em vez de um quadro "esticado" de outro momento.
    """
    pontos = est._pontos_relogio(config)
    horario = pd.Timestamp(horario).to_pydatetime()
    for (t1, h1), (t2, h2) in zip(pontos, pontos[1:]):
        if h1 <= horario < h2:
            dv, dh = t2 - t1, (h2 - h1).total_seconds()
            if dh > dv + SALTO_MINIMO_S:
                # Houve salto em algum ponto deste trecho, mas não se sabe onde:
                # fica no último quadro de horário conferido (nunca mostra um
                # quadro "do futuro", de depois do salto)
                return t1, pd.Timestamp(h1)
            break
    segundos = est.tempo_em(config, horario)
    return segundos, pd.Timestamp(horario)


def quadro_em(config, horario):
    """Frame do vídeo no horário pedido (960 px de largura), ou None."""
    caminho = video(config)
    segundos, _ = momento_gravado(config, horario)
    if not caminho or segundos is None:
        return None
    try:
        return _quadro(caminho, round(segundos, 1))
    except cv2.error:
        return None


def foto_em(id_camera, config, horario):
    """Caminho da foto mais próxima (anterior) do horário."""
    fotos = sorted(glob.glob(os.path.join(PASTA_DADOS, id_camera, 'fotos', '*.jpg')))
    segundos = est.tempo_em(config, horario)
    if not fotos or segundos is None:
        return None
    anteriores = [f for f in fotos if int(os.path.basename(f)[:-4]) <= segundos]
    return anteriores[-1] if anteriores else None


def caixas_em(id_camera, config, horario):
    """Caixas (JSON) da foto salva mais PRÓXIMA do horário, antes ou depois."""
    caixas = glob.glob(os.path.join(PASTA_DADOS, id_camera, 'fotos', '*.json'))
    segundos = est.tempo_em(config, horario)
    if not caixas or segundos is None:
        return None
    return min(caixas, key=lambda f: abs(int(os.path.basename(f)[:-5]) - segundos))


def vagas_fora_da_visao(config):
    """Vagas da câmera que ela não enxerga (vagas_total informado − setores)."""
    vistas = sum(s['capacidade'] for s in config['setores'])
    return max(0, config.get('vagas_total', vistas) - vistas)


def total_por_area():
    """Vagas de cada área: o total contado no local (areas.json), ou a soma
    das câmeras (vagas_total de cada uma, ou seus setores)."""
    caminho = os.path.join(RAIZ, 'areas.json')
    informados = {}
    if os.path.exists(caminho):
        with open(caminho, encoding='utf-8') as arquivo:
            informados = json.load(arquivo)
    totais = {}
    for config in listar_cameras().values():
        vistas = sum(s['capacidade'] for s in config['setores'])
        area = config.get('area', '-')
        totais[area] = totais.get(area, 0) + config.get('vagas_total', vistas)
    for area, dados in informados.items():
        if dados.get('vagas_total'):
            totais[area] = dados['vagas_total']
    return totais


def por_area(estado):
    """Resumo por área, incluindo as vagas que as câmeras não enxergam.

    As câmeras não cobrem o estacionamento inteiro (a A/B 1 vê ~18 das 32
    vagas). As vagas fora da visão recebem a mesma taxa de ocupação das
    vistas na área: se o que se vê está 90% cheio, o resto também deve estar.
    Quando as câmeras de uma área somam MAIS vagas do que a área tem, elas
    estão vendo os mesmos carros por ângulos diferentes (A/B 1 e A/B 2 olham
    o mesmo estacionamento de 32 vagas). Aí vale a taxa de ocupação combinada
    das câmeras aplicada ao total real, sem somar vagas em dobro.
    Colunas: capacidade/ocupadas/livres/taxa (área inteira, com estimativa),
    vistas (vagas que as câmeras enxergam agora), estimadas (as demais) e
    sobreposta (True quando as câmeras se sobrepõem).
    """
    if estado.empty:
        return estado
    resumo = estado.groupby('area', as_index=False).agg(
        vistas=('capacidade', 'sum'), ocupadas_vistas=('ocupadas', 'sum'),
        livres_vistas=('livres', 'sum'))
    totais = total_por_area()
    resumo['capacidade'] = [totais.get(a, v) for a, v in zip(resumo['area'], resumo['vistas'])]
    resumo['sobreposta'] = resumo['vistas'] > resumo['capacidade']
    resumo['estimadas'] = (resumo['capacidade'] - resumo['vistas']).clip(lower=0)
    taxa_vista = resumo['ocupadas_vistas'] / resumo['vistas']
    resumo['livres'] = (resumo['livres_vistas'] + (resumo['estimadas'] * (1 - taxa_vista)).round()).astype(int)
    combinada = (resumo['capacidade'] * (1 - taxa_vista)).round().astype(int)
    resumo.loc[resumo['sobreposta'], 'livres'] = combinada[resumo['sobreposta']]
    resumo['ocupadas'] = resumo['capacidade'] - resumo['livres']
    resumo['taxa'] = resumo['ocupadas'] / resumo['capacidade']
    return resumo


def serie_por_area(frequencia='5min'):
    """Ocupação por área ao longo do dia.

    Cada câmera registra em instantes diferentes; primeiro cada setor é
    resumido em janelas fixas e só depois os setores são somados.
    """
    df = ocupacao()
    if df.empty:
        return df
    persistir = {i: c.get('persistir_estado_s', 0) for i, c in listar_cameras().items()}
    partes = []
    for (area, camera, setor), grupo in df.groupby(['area', 'camera_id', 'setor']):
        janelas = grupo.set_index('horario')[['ocupadas', 'livres', 'capacidade']].resample(frequencia).mean()
        if persistir.get(camera):
            # Gravação por movimento: sem imagem, nada mudou; mantém o último valor
            limite = int(persistir[camera] // pd.Timedelta(frequencia).total_seconds())
            janelas = janelas.ffill(limit=limite)
        # Janelas sem nenhum dado ficam de fora (somar "sem dado" daria 0 vaga livre)
        janelas = janelas.dropna().assign(area=area, camera_id=camera, setor=setor)
        partes.append(janelas.reset_index())
    janelas = pd.concat(partes, ignore_index=True)
    serie = janelas.groupby(['horario', 'area'], as_index=False)[
        ['ocupadas', 'livres', 'capacidade']].sum()
    serie['ocupacao'] = serie['ocupadas'] / serie['capacidade']
    return serie


def passagens_por_janela(frequencia='15min'):
    df = eventos()
    if df.empty:
        return df
    return (df.set_index('horario').groupby('sentido').resample(frequencia).size()
            .rename('veiculos').reset_index())


# ---------------------------------------------------------------------------
# Linha do portão + fileiras: as duas contagens juntas
# ---------------------------------------------------------------------------
# A linha conta quem ENTRA e quem SAI; as fileiras contam quantos carros estão
# PARADOS agora. Juntas: o contador da linha começa com o número das fileiras e
# soma entradas/subtrai saídas. Se ele se afastar das fileiras por mais de
# TOLERANCIA_LINHA carros durante MINUTOS_PARA_CORRIGIR minutos seguidos (um
# carro que passou sem ser visto, ou entrou por outro acesso), é corrigido
# pelas fileiras. Assim o erro da linha não se acumula para sempre.
TOLERANCIA_LINHA = 3
MINUTOS_PARA_CORRIGIR = 3


def areas_com_linha():
    """Áreas que têm pelo menos uma câmera com linha de portão."""
    return sorted({c.get('area') for c in listar_cameras().values() if c.get('linhas')})


@st.cache_data(show_spinner=False)
def _controle_por_linha(assinatura_ocupacao, assinatura_eventos, inicio, fim):
    passagens = eventos()
    areas = areas_com_linha()
    if passagens.empty or not areas:
        return pd.DataFrame()
    minutos = pd.date_range(inicio.replace(second=0), fim, freq='1min')
    linhas = []
    for area in areas:
        do_portao = passagens[passagens['area'] == area]
        contador, fora, correcoes = None, 0, 0
        anterior = minutos[0]
        for minuto in minutos:
            resumo = por_area(estado_em(minuto))
            resumo = resumo[resumo['area'] == area] if not resumo.empty else resumo
            if resumo.empty:
                continue
            fileiras = int(resumo['ocupadas'].iloc[0])
            capacidade = int(resumo['capacidade'].iloc[0])
            janela = do_portao[(do_portao['horario'] > anterior) & (do_portao['horario'] <= minuto)]
            entradas = int((janela['sentido'] == 'ENTRADA').sum())
            saidas = int((janela['sentido'] == 'SAIDA').sum())
            anterior = minuto
            corrigido = False
            if contador is None:
                contador = fileiras
            else:
                contador = min(max(contador + entradas - saidas, 0), capacidade)
                fora = fora + 1 if abs(contador - fileiras) > TOLERANCIA_LINHA else 0
                if fora >= MINUTOS_PARA_CORRIGIR:
                    contador, fora, corrigido = fileiras, 0, True
                    correcoes += 1
            linhas.append(dict(horario=minuto, area=area, capacidade=capacidade, fileiras=fileiras,
                               linha=contador, entradas=entradas, saidas=saidas, corrigido=corrigido))
    return pd.DataFrame(linhas)


def controle_por_linha():
    """Minuto a minuto, por área com linha: carros pelas fileiras e pelo contador da linha.

    Colunas: horario, area, capacidade, fileiras, linha, entradas, saidas
    (no minuto) e corrigido (True quando o contador foi acertado pelas fileiras).
    """
    janela = janela_gravada()
    if janela is None:
        return pd.DataFrame()
    return _controle_por_linha(_assinatura('ocupacao.csv'), _assinatura('eventos.csv'), *janela)


def portao_ate(horario):
    """{area: dict(entradas, saidas, linha, fileiras, correcoes)} até o horário, só áreas com linha."""
    df = controle_por_linha()
    if df.empty:
        return {}
    df = df[df['horario'] <= horario]
    resultado = {}
    for area, grupo in df.groupby('area'):
        ultimo = grupo.iloc[-1]
        resultado[area] = dict(entradas=int(grupo['entradas'].sum()), saidas=int(grupo['saidas'].sum()),
                               linha=int(ultimo['linha']), fileiras=int(ultimo['fileiras']),
                               capacidade=int(ultimo['capacidade']), correcoes=int(grupo['corrigido'].sum()))
    return resultado


def melhores_setores(estado, n=3):
    """Fileiras para onde mandar o motorista, da melhor área para a pior.

    Primeiro a ÁREA com mais vagas livres (contando as estimadas fora da
    câmera), depois, dentro dela, a fileira com mais vagas. Assim a
    recomendação concorda com os cartões: se a H tem 34 livres e a C tem 9,
    a sugestão é a H, mesmo que uma fileira da C pareça mais vazia.
    """
    if estado.empty:
        return estado
    livres_area = por_area(estado).set_index('area')['livres']
    com_vaga = estado[estado['livres'] > 0].copy()
    com_vaga['livres_area'] = com_vaga['area'].map(livres_area).fillna(0)
    return com_vaga.sort_values(['livres_area', 'livres'], ascending=False).head(n)


def melhor_area(estado):
    """Área com mais vagas livres (linha de por_area) ou None se tudo lotado."""
    areas = por_area(estado)
    areas = areas[areas['livres'] > 0]
    return None if areas.empty else areas.sort_values('livres', ascending=False).iloc[0]


def faixa(taxa, livres=None):
    """(ícone, rótulo). "Lotado" só quando não sobra nenhuma vaga."""
    if livres is not None and livres > 0 and taxa >= 0.9:
        return '🔴', 'Últimas vagas'
    if taxa < 0.7:
        return '🟢', 'Muitas vagas'
    if taxa < 0.9:
        return '🟡', 'Poucas vagas'
    return '🔴', 'Lotado'


# ---------------------------------------------------------------------------
# Relógio simulado (barra lateral das páginas de aluno e guarda)
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Relógio do site
# ---------------------------------------------------------------------------
# O sistema funciona com GRAVAÇÕES, mas as telas de aluno e guarda se comportam
# como um produto ao vivo: não há controle de horário nelas. O "agora" é:
#   * o horário real do dia, quando ele cai dentro das gravações;
#   * fora disso, a gravação reproduzida em tempo real (recomeça ao chegar no fim).
# Início e velocidade só são ajustáveis na Administração (ensaio da apresentação).
ARQUIVO_RELOGIO = os.path.join(PASTA_DADOS, 'relogio_site.json')
INICIO_SERVIDOR = time.time()
ATUALIZAR_A_CADA_S = 10


def janela_gravada():
    """(início, fim) do período em que TODAS as câmeras processadas têm gravação.

    Se não houver um período comum, usa o período total coberto.
    """
    df = ocupacao()
    if df.empty:
        return None
    faixas = df.groupby('camera_id')['horario'].agg(['min', 'max'])
    inicio, fim = faixas['min'].max(), faixas['max'].min()
    if inicio >= fim:
        inicio, fim = df['horario'].min(), df['horario'].max()
    return (inicio.to_pydatetime().replace(microsecond=0),
            fim.to_pydatetime().replace(microsecond=0))


def ajuste_relogio():
    """Ajuste salvo na Administração: {inicio, velocidade, marco} (ou o padrão)."""
    padrao = dict(inicio=None, velocidade=1, marco=INICIO_SERVIDOR, horario_real=True, trecho_min=0)
    if os.path.exists(ARQUIVO_RELOGIO):
        try:
            with open(ARQUIVO_RELOGIO, encoding='utf-8') as arquivo:
                return {**padrao, **json.load(arquivo)}
        except (json.JSONDecodeError, OSError):
            pass
    return padrao


def salvar_ajuste_relogio(inicio=None, velocidade=1, horario_real=True, trecho_min=0):
    """Recomeça o relógio agora, a partir de `inicio` (datetime) e na velocidade dada.

    trecho_min > 0 = modo apresentação: repete só esse trecho da gravação, e
    cada vez que o site é aberto o trecho recomeça do início.
    """
    os.makedirs(PASTA_DADOS, exist_ok=True)
    with open(ARQUIVO_RELOGIO, 'w', encoding='utf-8') as arquivo:
        json.dump(dict(inicio=inicio.isoformat() if inicio else None, velocidade=velocidade,
                       marco=time.time(), horario_real=horario_real, trecho_min=int(trecho_min)), arquivo)


def horario_atual():
    """O "agora" do site (datetime no dia gravado) ou None se não há dados."""
    janela = janela_gravada()
    if janela is None:
        return None
    inicio_janela, fim_janela = janela
    ajuste = ajuste_relogio()
    if ajuste.get('trecho_min'):
        # Modo apresentação: o mesmo trecho em loop, contado a partir de quando
        # esta aba do site foi aberta (abrir de novo = recomeçar do início)
        partida = datetime.fromisoformat(ajuste['inicio']) if ajuste['inicio'] else inicio_janela
        partida = min(max(partida, inicio_janela), fim_janela)
        trecho = max(min(ajuste['trecho_min'] * 60, (fim_janela - partida).total_seconds()), 1)
        marco = st.session_state.setdefault('marco_apresentacao', time.time())
        decorrido = (time.time() - marco) * ajuste['velocidade']
        return partida + timedelta(seconds=int(decorrido % trecho))
    if ajuste['horario_real']:
        agora = datetime.combine(inicio_janela.date(), datetime.now().time()).replace(microsecond=0)
        if inicio_janela <= agora <= fim_janela:
            return agora
    partida = datetime.fromisoformat(ajuste['inicio']) if ajuste['inicio'] else inicio_janela
    partida = min(max(partida, inicio_janela), fim_janela)
    total = max((fim_janela - inicio_janela).total_seconds(), 1)
    decorrido = (time.time() - ajuste['marco']) * ajuste['velocidade']
    posicao = ((partida - inicio_janela).total_seconds() + decorrido) % total
    return inicio_janela + timedelta(seconds=int(posicao))


def modo_relogio():
    """Descrição curta do relógio atual, para a página de apresentação."""
    ajuste = ajuste_relogio()
    if ajuste.get('trecho_min'):
        return f"Apresentação: {ajuste['trecho_min']} min em loop"
    if ajuste['velocidade'] == 0:
        return 'Congelado'
    if ajuste['velocidade'] > 1:
        return f"{ajuste['velocidade']}× mais rápido"
    return 'Ao vivo'


# ---------------------------------------------------------------------------
# Avaliação do acerto (contagem manual feita pelo grupo, fora do site)
# ---------------------------------------------------------------------------
# gerar_avaliacao.py exporta fotos com as fileiras numeradas e uma planilha;
# o grupo preenche quantos carros vê em cada fileira. Aqui as contagens são
# comparadas com o que o sistema mostrava no mesmo instante.
PASTA_AVALIACAO = os.path.join(RAIZ, 'avaliacao')
PLANILHA_AVALIACAO = os.path.join(PASTA_AVALIACAO, 'planilha_contagem.csv')


def contagem_do_sistema(id_camera, tempo_s):
    """{fileira: carros que o sistema contava} no registro mais próximo do segundo do vídeo."""
    df = ocupacao()
    df = df[df['camera_id'] == id_camera]
    if df.empty:
        return {}
    instante = df.loc[(df['tempo_s'] - tempo_s).abs().idxmin(), 'tempo_s']
    linhas = df[df['tempo_s'] == instante]
    return dict(zip(linhas['setor'], linhas['ocupadas']))


def _ler_planilha(caminho):
    # A planilha pode ter sido salva pelo Excel em português (separador ;)
    # ou com vírgula; o sep=None descobre sozinho
    for codificacao in ('utf-8-sig', 'cp1252'):
        try:
            return pd.read_csv(caminho, sep=None, engine='python', encoding=codificacao)
        except UnicodeDecodeError:
            continue
    return pd.DataFrame()


def resultado_avaliacao():
    """Contagens manuais preenchidas, com a contagem do sistema e o erro.

    Colunas: avaliador, camera_id, camera, tempo_s, horario, setor, real,
    sistema, erro (sistema − real), erro_abs, periodo ('dia'/'noite').
    """
    partes = []
    if os.path.exists(PLANILHA_AVALIACAO):
        p = _ler_planilha(PLANILHA_AVALIACAO)
        if 'carros_contados' in p.columns:
            p = p.rename(columns={'carros_contados': 'real'})
            partes.append(p[['avaliador', 'camera_id', 'tempo_s', 'horario', 'setor', 'real']])
    antigo = os.path.join(PASTA_DADOS, 'avaliacao.csv')  # contagens da antiga página Avaliação
    if os.path.exists(antigo):
        partes.append(pd.read_csv(antigo)[['avaliador', 'camera_id', 'tempo_s', 'horario', 'setor', 'real']])
    if not partes:
        return pd.DataFrame()
    df = pd.concat(partes, ignore_index=True)
    df['real'] = pd.to_numeric(df['real'], errors='coerce')
    df = df.dropna(subset=['real'])
    if df.empty:
        return df
    cameras = listar_cameras()
    df = df[df['camera_id'].isin(cameras)].copy()
    df['avaliador'] = df['avaliador'].fillna('(sem nome)').astype(str).str.strip().replace('', '(sem nome)')
    df['camera'] = df['camera_id'].map(lambda i: cameras[i]['camera'])
    sistema_por_foto = {(c, t): contagem_do_sistema(c, t)
                        for c, t in df[['camera_id', 'tempo_s']].drop_duplicates().itertuples(index=False)}
    df['sistema'] = [sistema_por_foto[(c, t)].get(s) for c, t, s in
                     zip(df['camera_id'], df['tempo_s'], df['setor'])]
    df = df.dropna(subset=['sistema'])
    df['erro'] = df['sistema'] - df['real']
    df['erro_abs'] = df['erro'].abs()
    hora = pd.to_datetime(df['horario'], format='mixed').dt.hour  # a planilha e o CSV antigo gravam o horário de jeitos diferentes
    df['periodo'] = np.where((hora >= 18) | (hora < 6), 'noite', 'dia')
    return df


def atualizar_sozinho():
    """Recarrega a página a cada ATUALIZAR_A_CADA_S segundos, como um painel ao vivo."""
    st.session_state['ultima_atualizacao'] = time.time()

    @st.fragment(run_every=ATUALIZAR_A_CADA_S)
    def _tique():
        # O fragmento também roda junto com a página inteira; só recarrega se a
        # última atualização completa já tem pelo menos ~ATUALIZAR_A_CADA_S segundos
        if time.time() - st.session_state.get('ultima_atualizacao', 0) >= ATUALIZAR_A_CADA_S - 1:
            st.rerun(scope='app')

    with st.sidebar:
        _tique()
