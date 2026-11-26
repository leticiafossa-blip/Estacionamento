"""Leitura automática do relógio gravado na imagem (OSD do gravador).

Os vídeos de 24 h do NVR são gravados por movimento: o vídeo só tem os trechos
com atividade, então o relógio da imagem "pula" (por exemplo 00:14 -> 06:34).
Sem ler o relógio, não há como saber a que horas cada imagem corresponde.

Como funciona:
1. Lê o relógio por OCR em pontos espaçados do vídeo (só quadros-chave).
2. O primeiro dígito da hora vem cortado no OSD ("Thu8:16:24" = 18:16:24); a
   hora é completada porque o vídeo é cronológico: o relógio nunca volta e
   avança pelo menos tanto quanto o vídeo (escolhe a cadeia de leituras
   consistentes e descarta as que o OCR errou).
3. Entre duas leituras, se o relógio andou mais do que o vídeo, há um salto
   no meio: lê no ponto médio, repetidamente, até localizá-lo em poucos s.

Resultado: lista [(segundo do vídeo, segundo do dia)] em ordem, com os saltos
em degrau, pronta para config['relogio'].
"""

import re
from datetime import datetime, timedelta

import cv2
import numpy as np

TOLERANCIA_S = 4.0      # erro aceito na leitura dos segundos / pequenos furos de PTS
RESOLUCAO_S = 4.0       # os saltos são localizados com esta precisão (no vídeo)

_TROCAS = str.maketrans({'O': '0', 'o': '0', 'D': '0', 'l': '1', 'I': '1', '|': '1',
                         'S': '5', 'B': '8',
                         '：': ':', '︰': ':', '﹕': ':', '；': ':', '·': ':', '、': ':', '。': '.',
                         '，': '.', '－': '-', '—': '-', '–': '-'})


# ---------------------------------------------------------------------------
# Texto -> horário
# ---------------------------------------------------------------------------
def interpretar(texto):
    """Extrai (dezena da hora | None, unidade da hora, minuto, segundo) do texto do OCR.

    O relógio é a última sequência numérica do texto ("...Thu 18:25:16"). Quando
    só há 5 dígitos, o primeiro dígito da hora foi perdido: fica só a unidade.
    """
    t = texto.translate(_TROCAS)
    m = re.search(r'([0-9:;.\-\s]{4,14})\W*$', t)
    if not m:
        return None
    digitos = re.sub(r'\D', '', m.group(1))
    if len(digitos) >= 6:
        h, mi, se = digitos[-6:-4], digitos[-4:-2], digitos[-2:]
        dezena, unidade = int(h[0]), int(h[1])
        if dezena * 10 + unidade > 23:
            dezena = None
    elif len(digitos) == 5:
        dezena, unidade, mi, se = None, int(digitos[0]), digitos[1:3], digitos[3:5]
    else:
        return None
    if int(mi) > 59 or int(se) > 59:
        return None
    return dict(dezena=dezena, unidade=unidade, minuto=int(mi), segundo=int(se))


# Dígitos que o OCR troca na UNIDADE DA HORA (medido em 2.900 leituras do vídeo da H 3):
# lido -> verdadeiros possíveis. O erro se repete igual em todos os quadros do mesmo trecho
# (por isso o voto entre quadros não o corrige); quem decide é a ordem do relógio.
CONFUSOES_HORA = {2: (7,), 1: (7, 4, 5, 3), 0: (7, 8), 9: (5, 3), 6: (7, 8), 4: (5,)}
PESO_CONFUSAO = 0.45


def horas_candidatas(leitura):
    """[(hora, peso)] da mais para a menos provável: a unidade lida e as que o OCR costuma trocar."""
    candidatas = []
    unidades = [(leitura['unidade'], 1.0)]
    unidades += [(u, PESO_CONFUSAO) for u in CONFUSOES_HORA.get(leitura['unidade'], ())]
    for unidade, fator in unidades:
        for hora in (unidade, unidade + 10, unidade + 20):
            if hora > 23:
                continue
            if leitura['dezena'] is None:
                peso = 0.8
            else:
                peso = 1.0 if hora // 10 == leitura['dezena'] else 0.5
            candidatas.append((hora, peso * fator))
    return sorted(candidatas, key=lambda c: -c[1])


def segundos_do_dia(hora, leitura):
    return hora * 3600 + leitura['minuto'] * 60 + leitura['segundo']


# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------
def criar_ocr():
    """OCR sem o classificador de ângulo.

    O relógio do OSD nunca fica de cabeça para baixo, mas o classificador da
    biblioteca vira a linha 180 graus em parte das imagens (letra preta em fundo
    claro, por exemplo) e o texto sai ao contrário. A chamada ignora o parâmetro
    use_cls; só vale o atributo.
    """
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    ocr.use_angle_cls = False
    return ocr


def _faixa(imagem):
    """Faixa superior esquerda da imagem, onde o NVR grava data e hora, com 120 px de altura."""
    h, w = imagem.shape[:2]
    faixa = imagem[int(h * 0.03): int(h * 0.14), 0: int(w * 0.6)]
    return cv2.resize(faixa, None, fx=120 / faixa.shape[0], fy=120 / faixa.shape[0],
                      interpolation=cv2.INTER_CUBIC)


def _texto(ocr, imagem_bgr):
    resultado, _ = ocr(imagem_bgr)
    if not resultado:
        return ''
    return ' '.join(r[1] for r in sorted(resultado, key=lambda r: r[0][0][0]))


def texto_do_relogio(ocr, imagem):
    """Texto da faixa do relógio, como o OCR a lê."""
    return _texto(ocr, _faixa(imagem))


def ler_imagem(ocr, imagem):
    """Leitura do relógio de UMA imagem (ou None), com uma segunda tentativa.

    1ª: a faixa como está (a melhor na maioria das câmeras).
    2ª: só os pixels brancos puros do texto, em preto sobre branco. Resolve boa
        parte dos quadros em que o relógio fica sobre carros claros (câmera H 1),
        mas sozinha é pior; por isso só roda quando a primeira falha.
    """
    faixa = _faixa(imagem)
    leitura = interpretar(_texto(ocr, faixa))
    if leitura:
        return leitura
    cinza = cv2.cvtColor(faixa, cv2.COLOR_BGR2GRAY)
    mascara = np.where(cinza >= 235, 0, 255).astype(np.uint8)
    return interpretar(_texto(ocr, cv2.cvtColor(mascara, cv2.COLOR_GRAY2BGR)))


# ---------------------------------------------------------------------------
# Vídeo: leitor de quadros-chave
# ---------------------------------------------------------------------------
class LeitorDeRelogio:
    def __init__(self, video, ocr=None):
        import av
        self.container = av.open(video)
        self.stream = self.container.streams.video[0]
        self.stream.codec_context.skip_frame = 'NONKEY'
        self.base = float(self.stream.time_base)
        self.duracao = float(self.container.duration) / 1e6
        self.ocr = ocr or criar_ocr()
        self.leituras = 0

    def fechar(self):
        self.container.close()

    def _quadros_desde(self, t, n):
        """Até n quadros-chave seguidos a partir de t: (tempo real, imagem)."""
        self.container.seek(int(max(t, 0) / self.base), stream=self.stream, backward=True)
        for i, quadro in enumerate(self.container.decode(self.stream)):
            if i >= n:
                break
            yield float(quadro.time), quadro.to_ndarray(format='bgr24')

    def ler(self, t, max_quadros=6):
        """Leitura do relógio perto de t: (tempo do vídeo, leitura, fraca) ou None.

        Lê quadros-chave seguidos até achar DOIS que concordam entre si (o relógio
        anda o mesmo que o vídeo, ~1,7 s); isso descarta os erros isolados do OCR.
        Se só um quadro tiver leitura válida, devolve-o marcado como fraco.
        """
        validos = []
        for tempo, imagem in self._quadros_desde(t, max_quadros):
            self.leituras += 1
            leitura = ler_imagem(self.ocr, imagem)
            if not leitura:
                continue
            for tv0, anterior in validos:
                fundida = _consistentes(tv0, anterior, tempo, leitura)
                if fundida:
                    return tv0, fundida, False
            validos.append((tempo, leitura))
        return (validos[0][0], validos[0][1], True) if validos else None


def _consistentes(tv1, l1, tv2, l2, tolerancia=3.5):
    """Duas leituras do mesmo trecho: o relógio andou o mesmo que o vídeo?

    Devolve a leitura fundida (com a dezena da hora, se alguma das duas a leu) ou None.
    """
    for h1, _ in horas_candidatas(l1):
        for h2, _ in horas_candidatas(l2):
            dc = segundos_do_dia(h2, l2) - segundos_do_dia(h1, l1)
            if abs(dc - (tv2 - tv1)) <= tolerancia:
                dezena = l1['dezena'] if l1['dezena'] is not None else l2['dezena']
                if l1['dezena'] is not None and l2['dezena'] is not None and l1['dezena'] != l2['dezena']:
                    dezena = None
                return dict(l1, dezena=dezena)
    return None


# ---------------------------------------------------------------------------
# Escolha da cadeia consistente de leituras
# ---------------------------------------------------------------------------
def escolher_cadeia(leituras, tolerancia=TOLERANCIA_S, limites=(0, 86399)):
    """Entre as leituras [(t_video, leitura, fraca)], devolve as consistentes: [(t_video, T, i)].

    Cada leitura tem até 3 horas possíveis (unidade + 0/10/20). Procura a
    sequência de maior peso em que o relógio nunca volta e avança pelo menos
    tanto quanto o vídeo. Uma leitura errada pelo OCR fica de fora.
    """
    cand = []
    for i, (tv, leitura, fraca) in enumerate(leituras):
        for hora, peso in horas_candidatas(leitura):
            T = segundos_do_dia(hora, leitura)
            if limites[0] <= T <= limites[1]:
                cand.append((i, tv, T, peso * (0.4 if fraca else 1.0)))
    if not cand:
        return []
    idx, tv, T, peso = (np.array(x, dtype=float) for x in zip(*cand))
    n = len(cand)
    melhor = peso.copy()
    anterior = -np.ones(n, dtype=int)
    for k in range(n):
        ok = (idx < idx[k]) & ((T[k] - T) >= (tv[k] - tv) - tolerancia)
        if ok.any():
            l = int(np.argmax(np.where(ok, melhor, -1.0)))
            melhor[k] = peso[k] + melhor[l]
            anterior[k] = l
    k = int(np.argmax(melhor))
    cadeia = []
    while k >= 0:
        cadeia.append((float(tv[k]), float(T[k]), int(idx[k])))
        k = anterior[k]
    return cadeia[::-1]


# ---------------------------------------------------------------------------
# Âncoras do vídeo inteiro
# ---------------------------------------------------------------------------
def _hora_entre(leitura, a, b, t, tolerancia):
    """Hora (em segundos do dia) da leitura compatível com os vizinhos a e b."""
    minimo = a[1] + (t - a[0]) - tolerancia
    maximo = b[1] - (b[0] - t) + tolerancia
    for hora, _ in horas_candidatas(leitura):
        T = segundos_do_dia(hora, leitura)
        if minimo <= T <= maximo:
            return T
    return None


def ancoras_cegas(video, amostra_s=60.0, ocr=None, tolerancia=TOLERANCIA_S, resolucao=RESOLUCAO_S,
            limites=(0, 86399), progresso=None):
    """Versão às cegas (sem as marcas do arquivo): bisseção por tempo do vídeo."""
    leitor = LeitorDeRelogio(video, ocr)
    try:
        brutas = []
        t = 0.0
        while t < leitor.duracao - 1:
            achou = leitor.ler(t)
            if achou:
                brutas.append(achou)
            if progresso:
                progresso(t / leitor.duracao)
            t += amostra_s
        fim = leitor.ler(leitor.duracao - 2.0)
        if fim:
            brutas.append(fim)
        brutas.sort(key=lambda x: x[0])
        base = [(tv, T) for tv, T, _ in escolher_cadeia(brutas, tolerancia, limites)]
        fortes = sum(1 for b in brutas if not b[2])
        if len(base) < 2:
            return [], dict(brutas=len(brutas), fortes=fortes, aceitas=len(base),
                            leituras=leitor.leituras, saltos=0, incertos=0)

        # Refina: se o relógio andou mais que o vídeo entre duas âncoras, há um salto no meio
        saltos, incertos = [], []
        pilha = [(base[i], base[i + 1]) for i in range(len(base) - 1)]
        pontos = list(base)
        while pilha:
            a, b = pilha.pop()
            dv, dc = b[0] - a[0], b[1] - a[1]
            if dc - dv <= tolerancia:
                continue                      # contínuo
            if dv <= resolucao:
                saltos.append((a, b))         # salto localizado
                continue
            achou = leitor.ler((a[0] + b[0]) / 2)
            m = None
            if achou:
                tv, leitura, _ = achou
                if a[0] < tv < b[0]:
                    T = _hora_entre(leitura, a, b, tv, tolerancia)
                    if T is not None:
                        m = (tv, T)
            if m is None:
                incertos.append((a, b))       # não deu para ler aqui; interpola
                continue
            pontos.append(m)
            pilha.append((a, m))
            pilha.append((m, b))
        pontos.sort()
        resultado = _com_degraus(pontos, tolerancia)
        return resultado, dict(brutas=len(brutas), fortes=fortes, aceitas=len(base),
                               leituras=leitor.leituras, saltos=len(saltos),
                               incertos=len(incertos))
    finally:
        leitor.fechar()


def _com_degraus(pontos, tolerancia):
    """Onde o relógio salta, insere um ponto que mantém a continuidade até o degrau.

    Sem isso, a interpolação linear entre os dois lados do salto espalharia as
    imagens do trecho curto de dúvida por horas de relógio.
    """
    saida = [pontos[0]]
    for a, b in zip(pontos, pontos[1:]):
        if (b[1] - a[1]) - (b[0] - a[0]) > tolerancia:
            saida.append((b[0] - 0.001, a[1] + (b[0] - 0.001 - a[0])))
        saida.append(b)
    return saida


def para_config(pontos, data):
    """Formata para config['relogio']: [[segundos do vídeo, 'AAAA-MM-DD HH:MM:SS'], ...]."""
    dia = datetime.fromisoformat(data) if isinstance(data, str) else data
    dia = dia.replace(hour=0, minute=0, second=0, microsecond=0)
    return [[round(tv, 3), (dia + timedelta(seconds=float(T))).strftime('%Y-%m-%d %H:%M:%S')]
            for tv, T in pontos]


def data_do_arquivo(nome):
    """'NVR_ch98_main_20260827000000_20260827235959.mp4' -> (data, início, fim em s do dia)."""
    m = re.search(r'(\d{8})(\d{6})_(\d{8})(\d{6})', nome)
    if not m:
        return None
    ini = datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
    fim = datetime.strptime(m.group(3) + m.group(4), '%Y%m%d%H%M%S')
    seg = lambda d: d.hour * 3600 + d.minute * 60 + d.second
    return ini.date().isoformat(), seg(ini), seg(fim)


# ---------------------------------------------------------------------------
# Versão guiada pelas emendas do arquivo (a que o projeto usa)
# ---------------------------------------------------------------------------
def varrer_marcas(video, furo_s=0.2, ritmo=(1.5, 1.9)):
    """(tempos dos quadros-chave, índices dos quadros-chave que começam um trecho novo).

    O gravador remenda os trechos com movimento num único arquivo. Onde o relógio
    salta, o arquivo quase sempre tem um furo no tempo interno entre quadros ou
    um quadro-chave fora do ritmo (~1,67 s). Essas marcas são só CANDIDATAS a
    emenda (podem sobrar marcas falsas): servem para testar poucos pontos.
    """
    import av
    c = av.open(video)
    s = c.streams.video[0]
    base = float(s.time_base)
    pts, chave = [], []
    for pacote in c.demux(s):
        if pacote.pts is not None:
            pts.append(pacote.pts)
            chave.append(pacote.is_keyframe)
    c.close()
    pts = np.array(pts, dtype=float) * base
    chave = np.array(chave)
    ordem = np.argsort(pts, kind='stable')
    pts, chave = pts[ordem], chave[ordem]
    k = pts[chave]
    fronteira = np.zeros(len(k), dtype=bool)
    dk = np.diff(k)
    fronteira[1:] |= (dk < ritmo[0]) | (dk > ritmo[1])
    furos = pts[1:][np.diff(pts) > furo_s]
    for i in np.searchsorted(k, furos - 1e-6, side='left'):
        if 1 <= i < len(k):
            fronteira[i] = True
    return k, np.where(fronteira)[0]


class LeitorPorChaves(LeitorDeRelogio):
    """Lê o relógio de um quadro-chave pelo índice, sempre dentro do mesmo trecho.

    Cada quadro-chave é lido (OCR) no máximo uma vez: o resultado fica em `cache`.
    """

    def __init__(self, video, ocr=None, cache=None):
        super().__init__(video, ocr)
        self.k, self.fronteiras = varrer_marcas(video)
        self.n = len(self.k)
        self.cache = {} if cache is None else cache      # índice -> (tempo, leitura | None)
        self._iterador, self._proximo = None, -1
        self.motivos = {}

    def fim_do_trecho(self, i):
        j = int(np.searchsorted(self.fronteiras, i, side='right'))
        return int(self.fronteiras[j]) - 1 if j < len(self.fronteiras) else self.n - 1

    def _imagem(self, j):
        alvo = float(self.k[j])
        if self._iterador is None or self._proximo != j:
            self.container.seek(int(alvo / self.base), stream=self.stream, backward=True)
            self._iterador = iter(self.container.decode(self.stream))
            while True:
                quadro = next(self._iterador, None)
                if quadro is None or float(quadro.time) >= alvo - 0.02:
                    break
        else:
            quadro = next(self._iterador, None)
        if quadro is None:
            return None
        self._proximo = j + 1
        return float(quadro.time), quadro.to_ndarray(format='bgr24')

    def leitura_do_indice(self, j):
        """(tempo, leitura | None) do quadro-chave j."""
        if j not in self.cache:
            achado = self._imagem(j)
            if achado is None:
                self.cache[j] = (None, None)
            else:
                self.leituras += 1
                self.cache[j] = (achado[0], ler_imagem(self.ocr, achado[1]))
        return self.cache[j]

    def ler_indice(self, i, ate=None, max_quadros=6):
        """(índice, tempo, leitura, fraca) lendo a partir do quadro-chave i, sem sair do trecho."""
        ate = min(self.fim_do_trecho(i), self.n - 1 if ate is None else ate, i + max_quadros - 1)
        validos = []
        for j in range(i, ate + 1):
            tempo, leitura = self.leitura_do_indice(j)
            if leitura is None:
                continue
            for i0, tv0, anterior in validos:
                fundida = _consistentes(tv0, anterior, tempo, leitura)
                if fundida:
                    return i0, tv0, fundida, False
            validos.append((j, tempo, leitura))
        return (validos[0][0], validos[0][1], validos[0][2], True) if validos else None

    def cortes_entre(self, ia, ib, quantos=6):
        """Pontos candidatos a dividir (ia, ib): emendas marcadas, da mais central à menos."""
        lo = np.searchsorted(self.fronteiras, ia, side='right')
        hi = np.searchsorted(self.fronteiras, ib, side='left')
        internas = self.fronteiras[lo:hi]
        meio = (ia + ib) // 2
        cortes = [int(x) for x in internas[np.argsort(np.abs(internas - meio))][:quantos]]
        if ib - ia > 1 and meio not in cortes:
            cortes.append(int(meio))
        return cortes

    def _contar(self, motivo):
        self.motivos[motivo] = self.motivos.get(motivo, 0) + 1

    def ler_entre(self, a, b, tolerancia):
        """Nova leitura estritamente entre os pontos a e b (índice, tv, T), compatível com eles."""
        for corte in self.cortes_entre(a[0], b[0]):
            for inicio in (corte, corte + 3):          # se o começo do trecho não deu, tenta mais adiante
                if not a[0] < inicio < b[0]:
                    continue
                achou = self.ler_indice(inicio, ate=b[0] - 1)
                if not achou:
                    self._contar('sem leitura')
                    continue
                i, tv, leitura, _ = achou
                if not a[0] < i < b[0]:
                    self._contar('fora do intervalo')
                    continue
                T = _hora_entre(leitura, a[1:], b[1:], tv, tolerancia)
                if T is None:
                    self._contar('hora incompatível')
                    continue
                return (i, tv, T)
        return None


def ancoras_por_marcas(video, amostra_s=60.0, ocr=None, tolerancia=TOLERANCIA_S,
                       limites=(0, 86399), progresso=None, cache=None, leitor=None, depurar=False):
    """Lê o relógio do vídeo inteiro: ([(segundo do vídeo, segundo do dia)], estatísticas).

    1. Esqueleto: lê o relógio a cada ~amostra_s e fica com a cadeia consistente.
    2. Entre duas leituras do esqueleto, se o relógio andou mais que o vídeo há um
       salto no meio. Como o offset (relógio - vídeo) nunca diminui, leituras
       iguais nas pontas garantem que nada mudou no meio; senão, lê numa emenda
       marcada do arquivo e repete dos dois lados, até a emenda exata.
    """
    L = leitor or LeitorPorChaves(video, ocr, cache)
    try:
        # --- esqueleto
        brutas = []
        for t in np.arange(0.0, L.duracao, amostra_s):
            i = min(int(np.searchsorted(L.k, t)), L.n - 1)
            achou = L.ler_indice(i)
            if achou:
                brutas.append(achou)
            if progresso:
                progresso(t / L.duracao * 0.5)
        ultimo = L.ler_indice(max(L.n - 2, 0))
        if ultimo:
            brutas.append(ultimo)
        brutas.sort(key=lambda x: x[1])
        brutas = [b for n, b in enumerate(brutas) if n == 0 or b[0] != brutas[n - 1][0]]
        cadeia = escolher_cadeia([(tv, leit, fraca) for _, tv, leit, fraca in brutas], tolerancia, limites)
        fortes = sum(1 for b in brutas if not b[3])
        trechos = len(L.fronteiras) + 1
        if len(cadeia) < 2:
            return [], dict(brutas=len(brutas), fortes=fortes, aceitas=len(cadeia),
                            leituras=L.leituras, saltos=0, incertos=0, trechos=trechos)
        pontos = [(brutas[n][0], tv, T) for tv, T, n in cadeia]       # (índice, tv, T)

        # --- refinamento guiado pelas emendas
        saltos, incertos = [], []
        pilha = [(pontos[n], pontos[n + 1]) for n in range(len(pontos) - 1)]
        total_inicial = max(len(pilha), 1)
        while pilha:
            a, b = pilha.pop()
            if progresso:
                progresso(0.5 + 0.5 * max(0.0, 1 - len(pilha) / total_inicial))
            if (b[2] - a[2]) - (b[1] - a[1]) <= tolerancia:
                continue                                              # contínuo
            if b[0] - a[0] <= 1:
                saltos.append((a, b))                                 # emenda exata
                continue
            novo = L.ler_entre(a, b, tolerancia)
            if novo is None:
                incertos.append((a, b))
                saltos.append((a, b))
                continue
            pontos.append(novo)
            pilha.append((a, novo))
            pilha.append((novo, b))
        pontos.sort()
        resultado = _degraus_por_indice(pontos, L.k, tolerancia, L.fronteiras)
        return resultado, dict(brutas=len(brutas), fortes=fortes, aceitas=len(cadeia),
                               leituras=L.leituras, saltos=len(saltos), incertos=len(incertos),
                               trechos=trechos, motivos=L.motivos,
                               **(dict(lista_incertos=incertos) if depurar else {}))
    finally:
        if leitor is None:
            L.fechar()


def _degraus_por_indice(pontos, k, tolerancia, fronteiras=()):
    """Pontos [(índice, tv, T)] -> [(tv, T)] com o salto em degrau na emenda exata.

    Se as duas leituras são vizinhas, o salto está no primeiro quadro-chave do
    trecho novo. Se não deu para localizá-lo (trecho incerto), vai na emenda
    marcada do arquivo mais central do intervalo, ou no meio dele.
    """
    saida = [(pontos[0][1], pontos[0][2])]
    for a, b in zip(pontos, pontos[1:]):
        if (b[2] - a[2]) - (b[1] - a[1]) > tolerancia:
            if b[0] - a[0] <= 1:
                tv_salto = float(k[b[0]])
            else:
                internas = [f for f in fronteiras if a[0] < f <= b[0]]
                tv_salto = float(k[min(internas, key=lambda f: abs(f - (a[0] + b[0]) / 2))])                     if internas else (a[1] + b[1]) / 2
            tv_salto = min(max(tv_salto, a[1] + 0.002), b[1])
            saida.append((tv_salto - 0.001, a[2] + (tv_salto - 0.001 - a[1])))
            saida.append((tv_salto, b[2] - (b[1] - tv_salto)))
        saida.append((b[1], b[2]))
    return saida


ancoras = ancoras_por_marcas
