"""Estacionamento inteligente — ocupação por setor e entradas/saídas.

Módulo compartilhado pelo notebook, pelo processador (processar.py) e
pelo site (app.py). Evolui os experimentos 1 e 2:

* Experimento 1 contava TODOS os veículos dentro de uma ROI única,
  inclusive os que estavam apenas circulando.
* Aqui a imagem é dividida em SETORES, cada um com uma capacidade.
  Um veículo só ocupa uma vaga quando o seu ponto de contato com o chão
  (centro da base da caixa) está dentro do setor E ele está parado.
* Experimento 2 contava passagens numa linha com o ObjectCounter; aqui a
  mesma ideia roda junto, no MESMO rastreamento: cada câmera pode ter
  linhas de entrada/saída, e o lado "de dentro" define o sentido.
* O período (dia/noite) vem do horário da gravação; o brilho só é usado
  quando o horário é desconhecido (as câmeras são bem iluminadas à noite).
* A contagem é suavizada no tempo para não oscilar a cada oclusão ou
  falha pontual do detector (ver suavizar()).
"""

import json
import os
from collections import defaultdict, deque
from datetime import datetime, timedelta

import cv2
import numpy as np

# COCO: carro, moto, ônibus e caminhão
CLASSES_VEICULO = [2, 3, 5, 7]


# ---------------------------------------------------------------------------
# Configuração da câmera
# ---------------------------------------------------------------------------
def carregar_config(caminho):
    """Lê o JSON com resolução de referência, setores, linhas e parâmetros."""
    with open(caminho, encoding='utf-8') as arquivo:
        return preparar_config(json.load(arquivo))


def preparar_config(config):
    """Converte as listas de pontos do JSON em arrays do NumPy."""
    config.setdefault('setores', [])
    config.setdefault('linhas', [])
    for setor in config['setores']:
        setor['poligono'] = np.array(setor['poligono'], dtype=np.int32)
    return config


def config_para_json(config):
    """Inverso de preparar_config: pronto para json.dump."""
    copia = dict(config)
    copia['setores'] = [{**s, 'poligono': np.asarray(s['poligono']).tolist()}
                        for s in config['setores']]
    return copia


def escalar(config, largura, altura):
    """Ajusta setores e linhas quando o frame tem outra resolução."""
    ref_l, ref_a = config['resolucao']
    fx, fy = largura / ref_l, altura / ref_a
    setores = [{**s, 'poligono': (s['poligono'] * [fx, fy]).astype(np.int32)}
               for s in config['setores']]
    linhas = [{**l,
               'pontos': [(x * fx, y * fy) for x, y in l['pontos']],
               'ponto_interno': (l['ponto_interno'][0] * fx, l['ponto_interno'][1] * fy)}
              for l in config['linhas']]
    return setores, linhas


EXTENSOES_VIDEO = ('.mp4', '.avi', '.mov', '.mkv')


def videos_na_pasta(config, pasta_videos):
    """Vídeos deixados em videos/<pasta da câmera>/, em ordem de nome."""
    pasta = os.path.join(pasta_videos, config.get('pasta', ''))
    if not config.get('pasta') or not os.path.isdir(pasta):
        return []
    return sorted(os.path.join(pasta, nome) for nome in os.listdir(pasta)
                  if nome.lower().endswith(EXTENSOES_VIDEO))


def localizar_video(config, pasta_videos):
    """Vídeo da câmera: o escolhido no site ou o primeiro da pasta dela."""
    if config.get('video') and os.path.exists(config['video']):
        return config['video']
    encontrados = videos_na_pasta(config, pasta_videos)
    return encontrados[0] if encontrados else None


def horario_inicio(config):
    texto = config.get('inicio_gravacao')
    return datetime.fromisoformat(texto) if texto else None


# ---------------------------------------------------------------------------
# Relógio: tempo do vídeo -> horário real
# ---------------------------------------------------------------------------
def _pontos_relogio(config):
    """[(segundos do vídeo, horário lido na imagem)], em ordem.

    Algumas gravações pulam trechos (a H 2 tem 60 min de vídeo cobrindo
    2 h 10 de relógio), então "início + tempo do vídeo" não serve. O campo
    'relogio' guarda horários lidos na imagem em vários pontos do vídeo;
    sem ele, assume-se que o vídeo anda em tempo real a partir do início.
    """
    pontos = sorted((float(t), datetime.fromisoformat(h)) for t, h in config.get('relogio', []))
    if not pontos and horario_inicio(config):
        pontos = [(0.0, horario_inicio(config))]
    return pontos


def _interpolar(x, xs, ys):
    """Interpolação linear; fora dos pontos lidos o relógio anda 1 s por 1 s."""
    x = np.asarray(x, dtype=float)
    y = np.interp(x, xs, ys)
    y = np.where(x < xs[0], ys[0] - (xs[0] - x), y)
    return np.where(x > xs[-1], ys[-1] + (x - xs[-1]), y)


def segundos_relogio(config, tempo_s):
    """(horário de referência, segundos de relógio desde ele) para tempo_s."""
    pontos = _pontos_relogio(config)
    if not pontos:
        return None, None
    base = pontos[0][1]
    xs = [t for t, _ in pontos]
    ys = [(h - base).total_seconds() for _, h in pontos]
    return base, _interpolar(tempo_s, xs, ys)


def horario_em(config, tempo_s):
    """Horário real de um instante do vídeo (None se o início é desconhecido)."""
    base, segundos = segundos_relogio(config, tempo_s)
    return base + timedelta(seconds=float(segundos)) if base else None


def tempo_em(config, horario):
    """Inverso de horario_em: em que segundo do vídeo aparece este horário."""
    pontos = _pontos_relogio(config)
    if not pontos:
        return None
    base = pontos[0][1]
    xs = [(h - base).total_seconds() for _, h in pontos]
    ys = [t for t, _ in pontos]
    return float(_interpolar((horario - base).total_seconds(), xs, ys))


# ---------------------------------------------------------------------------
# Pré-processamento: dia x noite
# ---------------------------------------------------------------------------
def brilho_medio(frame):
    return float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean())


def periodo(frame, config, horario=None):
    """'dia' ou 'noite'. Usa o relógio da gravação quando conhecido.

    Nas câmeras do SENAI as imagens noturnas têm brilho médio 79-100 e as
    diurnas 104-129: perto demais para um limiar confiável, por isso o
    horário tem prioridade.
    """
    p = config.get('pre_processamento', {})
    if horario is not None:
        inicio = p.get('noite_inicio', '18:00')
        fim = p.get('noite_fim', '06:00')
        agora = horario.strftime('%H:%M')
        return 'noite' if agora >= inicio or agora < fim else 'dia'
    return 'noite' if brilho_medio(frame) < p.get('limiar_noite', 100) else 'dia'


def realcar_noite(frame, gama=1.6):
    """CLAHE no canal L (LAB) + correção gama para clarear as sombras.

    Útil para câmeras escuras. Nos testes com as câmeras do SENAI não
    aumentou as detecções, por isso fica desligado por padrão
    (pre_processamento.realce_noite).
    """
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    realcado = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
    tabela = np.array([((i / 255.0) ** (1 / gama)) * 255 for i in range(256)],
                      dtype=np.uint8)
    return cv2.LUT(realcado, tabela)


def preparar(frame, config, horario=None):
    """Devolve (imagem para o modelo, período, confiança mínima)."""
    p = config.get('pre_processamento', {})
    fase = periodo(frame, config, horario)
    if fase == 'noite':
        imagem = realcar_noite(frame, p.get('gama', 1.6)) if p.get('realce_noite') else frame
        return imagem, fase, p.get('conf_noite', 0.20)
    return frame, fase, p.get('conf_dia', 0.25)


# ---------------------------------------------------------------------------
# Geometria
# ---------------------------------------------------------------------------
def ponto_base(caixa):
    """Centro da base da caixa: aproxima o ponto em que o carro toca o chão.

    Em câmeras inclinadas o centro da caixa "flutua" sobre o setor de trás;
    a base é bem mais fiel à vaga realmente ocupada.
    """
    x1, y1, x2, y2 = caixa
    return (x1 + x2) / 2, y2 - 0.1 * (y2 - y1)


def setor_do_ponto(ponto, setores):
    for setor in setores:
        if cv2.pointPolygonTest(setor['poligono'], ponto, False) >= 0:
            return setor['nome']
    return None


def _lado(a, b, p):
    """Sinal do produto vetorial: de que lado da reta AB está o ponto P."""
    return np.sign((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]))


def cruzou(linha, antes, depois):
    """'ENTRADA', 'SAIDA' ou None para o deslocamento antes -> depois."""
    a, b = linha['pontos']
    lado_antes, lado_depois = _lado(a, b, antes), _lado(a, b, depois)
    if lado_antes == lado_depois or 0 in (lado_antes, lado_depois):
        return None
    # O deslocamento precisa atravessar o SEGMENTO, não só a reta infinita
    if _lado(antes, depois, a) == _lado(antes, depois, b):
        return None
    dentro = _lado(a, b, linha['ponto_interno'])
    return 'ENTRADA' if lado_depois == dentro else 'SAIDA'


# ---------------------------------------------------------------------------
# Suavização da contagem
# ---------------------------------------------------------------------------
def parametros_suavizacao(config):
    """(janela em segundos, quantil) usados para suavizar a contagem.

    O erro típico é DEIXAR DE VER um carro escondido atrás de outro, não ver
    carro onde não há. Por isso não se usa a mediana: o quantil 0,8 numa
    janela de 2 min faz uma vaga só "abrir" quando falta carro em 80% das
    imagens (~1,5 min), e um carro novo aparece em ~25 s. Na A/B 1, com a
    cena parada, a contagem deixou de oscilar entre 5 e 7 carros.
    """
    r = config.get('regras', {})
    return r.get('janela_suavizacao_s', 120), r.get('quantil_suavizacao', 0.8)


# ---------------------------------------------------------------------------
# Monitor: detecção + rastreamento + regras de ocupação e passagem
# ---------------------------------------------------------------------------
class MonitorVagas:
    """Mantém o estado entre frames de um mesmo vídeo.

    Para imagens isoladas use `analisar_imagem`, que dispensa histórico.
    """

    def __init__(self, modelo, config, fps_processado=1.0):
        self.modelo = modelo
        self.config = config
        r = config.get('regras', {})
        # Quantos frames processados um veículo precisa ficar parado
        self.frames_parado = max(1, round(r.get('segundos_parado', 10) * fps_processado))
        # Deslocamento máximo, em fração da largura da caixa
        self.tolerancia = r.get('tolerancia_movimento', 0.15)
        # Janela da suavização aplicada à contagem de cada setor
        self.janela_s, self.quantil = parametros_suavizacao(config)
        self.janela = deque(maxlen=max(1, round(self.janela_s * fps_processado)))
        self.trilhas = defaultdict(lambda: deque(maxlen=self.frames_parado))
        self.ja_contados = set()  # (id, linha): cada veículo passa uma vez por linha
        self.setores = self.linhas = None
        self.processados = 0
        # O ByteTrack guarda estado no próprio modelo: zera ao trocar de vídeo
        preditor = getattr(modelo, 'predictor', None)
        for rastreador in getattr(preditor, 'trackers', None) or []:
            rastreador.reset()

    def _detectar(self, frame, rastrear, horario):
        imagem, fase, conf = preparar(frame, self.config, horario)
        if self.setores is None:
            altura, largura = frame.shape[:2]
            self.setores, self.linhas = escalar(self.config, largura, altura)
        args = dict(imgsz=self.config.get('imgsz', 960), conf=conf,
                    classes=CLASSES_VEICULO, verbose=False)
        if self.config.get('half'):
            args['half'] = True        # só em GPU; passar half=False gera aviso a cada imagem
        if rastrear:
            resultado = self.modelo.track(imagem, persist=True,
                                          tracker='bytetrack.yaml', **args)[0]
        else:
            resultado = self.modelo.predict(imagem, **args)[0]
        caixas = resultado.boxes.xyxy.cpu().numpy()
        ids = (resultado.boxes.id.cpu().numpy().astype(int)
               if rastrear and resultado.boxes.id is not None
               else [None] * len(caixas))
        caixas, ids = self._zoom(imagem, caixas, list(ids), args)
        return caixas, ids, fase

    def _zoom(self, imagem, caixas, ids, args):
        """Fileiras distantes: detecta de novo num recorte ampliado.

        Carros no fundo da imagem ficam pequenos e um atrás do outro, e o modelo
        acha só uma parte deles (C Esc: 3–4 de 10). Setores com "zoom": N na
        config são recortados, ampliados N vezes e analisados à parte; nesses
        setores valem só as caixas do recorte (sem contar duas vezes).
        Os carros do recorte não são rastreados: a suavização de 2 min já
        descarta quem só está passando.
        """
        ampliados = [s for s in self.setores if s.get('zoom')]
        if not ampliados:
            return caixas, ids
        nomes = {s['nome'] for s in ampliados}
        manter = [setor_do_ponto(ponto_base(c), self.setores) not in nomes for c in caixas]
        caixas = [c for c, m in zip(caixas, manter) if m]
        ids = [i for i, m in zip(ids, manter) if m]
        altura, largura = imagem.shape[:2]
        for setor in ampliados:
            fator = float(setor['zoom'])
            x1, y1 = setor['poligono'].min(axis=0)
            x2, y2 = setor['poligono'].max(axis=0)
            folga = int(0.15 * (y2 - y1)) + 10   # o carro sobe acima da linha da vaga
            x1, y1 = max(0, int(x1) - 10), max(0, int(y1) - 3 * folga)
            x2, y2 = min(largura, int(x2) + 10), min(altura, int(y2) + folga)
            recorte = cv2.resize(imagem[y1:y2, x1:x2], None, fx=fator, fy=fator,
                                 interpolation=cv2.INTER_CUBIC)
            extra = dict(args, imgsz=max(args['imgsz'], 1280))
            achadas = self.modelo.predict(recorte, **extra)[0].boxes.xyxy.cpu().numpy()
            for c in achadas / fator + np.array([x1, y1, x1, y1]):
                if setor_do_ponto(ponto_base(c), [setor]) is not None:
                    caixas.append(c)
                    ids.append(None)
        return np.array(caixas).reshape(-1, 4), ids

    def _parado(self, trilha, caixa):
        """True quando o veículo se moveu pouco nos últimos N frames."""
        if trilha is None:
            return True  # sem rastreio: a suavização temporal filtra os que passam
        if len(trilha) < trilha.maxlen:
            # Início do vídeo: ainda não há histórico para ninguém, então
            # confia na detecção em vez de mostrar tudo livre
            return self.processados < self.frames_parado
        pontos = np.array(trilha)
        deslocamento = np.linalg.norm(pontos.max(axis=0) - pontos.min(axis=0))
        return deslocamento <= self.tolerancia * (caixa[2] - caixa[0])

    def _passagens(self, id_trilha, trilha):
        """Eventos de entrada/saída do veículo neste frame."""
        if id_trilha is None or len(trilha) < 2:
            return []
        eventos = []
        for linha in self.linhas:
            chave = (id_trilha, linha['nome'])
            if chave in self.ja_contados:
                continue
            sentido = cruzou(linha, trilha[-2], trilha[-1])
            if sentido:
                self.ja_contados.add(chave)
                eventos.append(dict(linha=linha['nome'], sentido=sentido))
        return eventos

    def processar(self, frame, horario=None, rastrear=True):
        """Analisa um frame do vídeo e devolve o resumo suavizado."""
        caixas, ids, fase = self._detectar(frame, rastrear, horario)
        veiculos, eventos = [], []
        contagem = {s['nome']: 0 for s in self.setores}
        for caixa, id_trilha in zip(caixas, ids):
            trilha = None
            if id_trilha is not None:
                trilha = self.trilhas[id_trilha]
                trilha.append(ponto_base(caixa))
                eventos += self._passagens(id_trilha, trilha)
            setor = setor_do_ponto(ponto_base(caixa), self.setores)
            estacionado = setor is not None and self._parado(trilha, caixa)
            if estacionado:
                contagem[setor] += 1
            veiculos.append(dict(caixa=caixa, id=id_trilha, setor=setor,
                                 estacionado=estacionado))
        self.processados += 1
        self.janela.append(contagem)
        suavizada = {nome: int(round(np.quantile([c[nome] for c in self.janela], self.quantil)))
                     for nome in contagem}
        return self._resumo(suavizada, contagem, veiculos, fase, eventos)

    def analisar_imagem(self, frame, horario=None):
        """Imagem isolada: sem rastreio e sem histórico (foto da câmera)."""
        self.setores = None
        caixas, _, fase = self._detectar(frame, False, horario)
        veiculos, contagem = [], {s['nome']: 0 for s in self.setores}
        for caixa in caixas:
            setor = setor_do_ponto(ponto_base(caixa), self.setores)
            if setor is not None:
                contagem[setor] += 1
            veiculos.append(dict(caixa=caixa, id=None, setor=setor,
                                 estacionado=setor is not None))
        return self._resumo(contagem, contagem, veiculos, fase, [])

    def _resumo(self, ocupadas, bruto, veiculos, fase, eventos):
        setores = []
        for s in self.setores:
            capacidade = s['capacidade']
            ocup = min(ocupadas[s['nome']], capacidade)
            setores.append(dict(setor=s['nome'], capacidade=capacidade,
                                ocupadas=ocup, livres=capacidade - ocup,
                                deteccoes_brutas=bruto[s['nome']],
                                taxa=ocup / capacidade if capacidade else 0.0))
        return dict(periodo=fase, setores=setores, veiculos=veiculos,
                    eventos=eventos)


# ---------------------------------------------------------------------------
# Visualização
# ---------------------------------------------------------------------------
VERDE, AMARELO, VERMELHO = (80, 200, 80), (40, 200, 230), (60, 60, 220)
AZUL = (230, 160, 40)


def cor_taxa(taxa):
    if taxa < 0.7:
        return VERDE
    return AMARELO if taxa < 0.9 else VERMELHO


def desenhar(frame, resumo, setores, linhas=(), largura_saida=1280, painel=True, rotulos=True):
    """Desenha setores, linhas, veículos e um painel com vagas livres.

    rotulos=False pinta os setores sem escrever "X livres" (câmeras que olham
    o mesmo estacionamento: o número que vale é o da área, não o da fileira).
    """
    imagem = frame.copy()
    camada = imagem.copy()
    por_nome = {s['setor']: s for s in resumo['setores']}
    espessura = max(2, frame.shape[1] // 640)

    for setor in setores:
        cv2.fillPoly(camada, [setor['poligono']], cor_taxa(por_nome[setor['nome']]['taxa']))
    imagem = cv2.addWeighted(camada, 0.25, imagem, 0.75, 0)

    for setor in setores:
        info = por_nome[setor['nome']]
        cv2.polylines(imagem, [setor['poligono']], True, cor_taxa(info['taxa']), espessura)
        if not rotulos:
            continue
        x, y = setor['poligono'].mean(axis=0).astype(int)
        texto = f"{setor['nome']}: {info['livres']} livres"
        cv2.putText(imagem, texto, (x - 120, y), cv2.FONT_HERSHEY_SIMPLEX,
                    1.1, (0, 0, 0), 6)
        cv2.putText(imagem, texto, (x - 120, y), cv2.FONT_HERSHEY_SIMPLEX,
                    1.1, (255, 255, 255), 2)

    for linha in linhas:
        # Linha do portão bem visível: contorno escuro + cor forte, e o nome numa
        # etiqueta no meio da linha, sempre dentro da imagem
        a, b = [tuple(map(int, p)) for p in linha['pontos']]
        grossura = max(4, imagem.shape[1] // 200)
        cv2.line(imagem, a, b, (0, 0, 0), grossura + 4, cv2.LINE_AA)
        cv2.line(imagem, a, b, AZUL, grossura, cv2.LINE_AA)
        escala = imagem.shape[1] / 1600
        (tw, th), _ = cv2.getTextSize(linha['nome'], cv2.FONT_HERSHEY_SIMPLEX, escala, 2)
        mx, my = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2
        x = min(max(mx - tw // 2, 6), imagem.shape[1] - tw - 12)
        y = min(max(my, th + 12), imagem.shape[0] - 10)
        cv2.rectangle(imagem, (x - 6, y - th - 8), (x + tw + 6, y + 8), (0, 0, 0), -1)
        cv2.putText(imagem, linha['nome'], (x, y), cv2.FONT_HERSHEY_SIMPLEX, escala, AZUL, 2, cv2.LINE_AA)

    for v in resumo['veiculos']:
        x1, y1, x2, y2 = v['caixa'].astype(int)
        cor = VERMELHO if v['estacionado'] else (200, 200, 200)
        cv2.rectangle(imagem, (x1, y1), (x2, y2), cor, 2)
        bx, by = map(int, ponto_base(v['caixa']))
        cv2.circle(imagem, (bx, by), 6, cor, -1)

    escala = largura_saida / imagem.shape[1]
    imagem = cv2.resize(imagem, None, fx=escala, fy=escala)
    if not painel:
        return imagem

    altura_painel = 50 + 40 * len(resumo['setores'])
    imagem = cv2.copyMakeBorder(imagem, 0, altura_painel, 0, 0,
                                cv2.BORDER_CONSTANT, value=(30, 30, 30))
    base = imagem.shape[0] - altura_painel
    total_livres = sum(s['livres'] for s in resumo['setores'])
    total_cap = sum(s['capacidade'] for s in resumo['setores'])
    cv2.putText(imagem, f"VAGAS LIVRES: {total_livres} de {total_cap}   ({resumo['periodo']})",
                (20, base + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    for i, s in enumerate(resumo['setores']):
        y = base + 75 + 40 * i
        cv2.putText(imagem, f"{s['setor']}"[:24], (20, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (255, 255, 255), 2)
        largura_barra = int(imagem.shape[1] * 0.3)
        cv2.rectangle(imagem, (300, y - 20), (300 + largura_barra, y), (80, 80, 80), -1)
        cv2.rectangle(imagem, (300, y - 20), (300 + int(largura_barra * s['taxa']), y),
                      cor_taxa(s['taxa']), -1)
        cv2.putText(imagem, f"{s['ocupadas']}/{s['capacidade']} - {s['livres']} livres",
                    (320 + largura_barra, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return imagem


# ---------------------------------------------------------------------------
# Processamento de vídeo completo
# ---------------------------------------------------------------------------
def intervalo_analise(config):
    """Segundos entre duas análises de uma câmera.

    Ocupação muda devagar (um carro fica parado por horas): 1 imagem a cada
    3 s basta. Contar passagens exige acompanhar o carro em movimento, por
    isso câmeras com linha de entrada/saída analisam 1 imagem por segundo.
    É o mesmo ritmo que uma câmera ao vivo precisaria acompanhar.
    """
    padrao = 1.0 if config.get('linhas') else 3.0
    return config.get('regras', {}).get('intervalo_s', padrao)


def _fonte_cv2(origem, passo):
    """(tempo, frame) a cada `passo` frames, decodificando todos (vídeos curtos)."""
    video = cv2.VideoCapture(origem)
    fps = video.get(cv2.CAP_PROP_FPS) or 30
    total = int(video.get(cv2.CAP_PROP_FRAME_COUNT) / passo)

    def gerar():
        quadro = 0
        try:
            while True:
                ok = True
                for _ in range(passo):
                    ok = video.grab()
                    quadro += 1
                    if not ok:
                        return
                ok, frame = video.retrieve()
                if not ok:
                    return
                yield round(quadro / fps, 2), frame
        finally:
            video.release()
    return gerar(), total, fps / passo


def _fonte_chave(origem, intervalo_s):
    """(tempo, frame) só dos quadros-chave, um a cada ~intervalo_s.

    Gravadores de câmera têm um quadro-chave a cada ~1,7 s. Decodificar só eles
    é cerca de 10x mais rápido que decodificar o vídeo todo, e dá o ritmo de
    análise que a ocupação precisa (carro estacionado fica parado por horas).
    """
    import av
    container = av.open(origem)
    stream = container.streams.video[0]
    stream.codec_context.skip_frame = 'NONKEY'
    total = int(float(container.duration) / 1e6 / intervalo_s)

    def gerar():
        ultimo = -1e9
        try:
            for quadro in container.decode(stream):
                tempo = float(quadro.time)
                if tempo - ultimo >= intervalo_s - 0.3:   # tolera o ritmo do quadro-chave
                    ultimo = tempo
                    yield round(tempo, 2), quadro.to_ndarray(format='bgr24')
        finally:
            container.close()
    return gerar(), total, 1.0 / intervalo_s


def processar_video(modelo, config, origem, passo=None, saida=None,
                    callback=None, max_frames=None, modo='todos'):
    """Percorre o vídeo e devolve (registros de ocupação, eventos de passagem).

    modo='todos': decodifica o vídeo inteiro e analisa 1 a cada `passo` frames
        (como o vid_stride do YOLO); se omitido, `passo` vem de intervalo_analise().
    modo='chave': analisa só quadros-chave, a cada intervalo_analise() segundos
        (vídeos de 24 h; requer o pacote av).
    saida: caminho opcional de um MP4 anotado.
    callback(i, total, frame, resumo, monitor, tempo_s): chamado a cada
    frame processado (progresso, gráficos, fotos do painel).
    """
    if modo == 'chave':
        fonte, total, fps_processado = _fonte_chave(origem, intervalo_analise(config))
    else:
        if passo is None:
            fps = cv2.VideoCapture(origem).get(cv2.CAP_PROP_FPS) or 30
            passo = max(1, round(fps * intervalo_analise(config)))
        fonte, total, fps_processado = _fonte_cv2(origem, passo)
    inicio = horario_inicio(config)
    monitor = MonitorVagas(modelo, config, fps_processado=fps_processado)
    gravador, registros, eventos = None, [], []

    for i, (tempo, frame) in enumerate(fonte):
        horario = horario_em(config, tempo) if inicio else None
        resumo = monitor.processar(frame, horario)
        texto_horario = horario.isoformat(timespec='milliseconds') if horario else None
        for s in resumo['setores']:
            registros.append(dict(tempo_s=tempo, horario=texto_horario,
                                  periodo=resumo['periodo'], **s))
        for e in resumo['eventos']:
            eventos.append(dict(tempo_s=tempo, horario=texto_horario, **e))

        if saida is not None:
            anotado = desenhar(frame, resumo, monitor.setores, monitor.linhas,
                               largura_saida=960)
            if gravador is None:
                altura, largura = anotado.shape[:2]
                gravador = cv2.VideoWriter(saida, cv2.VideoWriter_fourcc(*'mp4v'),
                                           fps_processado, (largura, altura))
            gravador.write(anotado)
        if callback is not None:
            callback(i, total, frame, resumo, monitor, tempo)
        if max_frames is not None and i + 1 >= max_frames:
            break

    fonte.close()
    if gravador is not None:
        gravador.release()
    return registros, eventos
