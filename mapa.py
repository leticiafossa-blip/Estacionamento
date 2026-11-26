"""Planta do SENAI Blumenau com as áreas de estacionamento pintadas pela ocupação.

Redesenhada a partir da placa do campus, fora de escala, num quadro de
400 × 940. Para mover uma área ou ligá-la a outra câmera, edite ZONAS.
As cores do desenho acompanham o tema do site (claro ou escuro).
"""

from html import escape

import sistema

TEMAS = {
    'claro': dict(fundo='#eef5e6', grama='#d7eac6', rua='#c5cbd3', asfalto='#7d8792', faixa='white',
                  predio='#3f6fbf', rotulo_fundo='white', rotulo='#1f3f7a', arvore='#86c062',
                  arvore_borda='#5f9c40', cartao='white', texto='#1f2a37', texto_fraco='#5b6470',
                  sombra=0.28),
    'escuro': dict(fundo='#111a24', grama='#1b2b22', rua='#3a4553', asfalto='#4b5563', faixa='#cfd6df',
                   predio='#3563b0', rotulo_fundo='#0f1720', rotulo='#cfe0ff', arvore='#3f7f3b',
                   arvore_borda='#2d5f2a', cartao='#1f2a37', texto='#e6edf3', texto_fraco='#9aa7b6',
                   sombra=0.6),
}
CORES = {'🟢': '#23a455', '🟡': '#f0a400', '🔴': '#e0442e'}
SEM_DADOS = '#98a2ae'

# Prédios: (nome, caminho SVG, posição da etiqueta)
PREDIOS = [
    ('Bloco G', 'M45 22 H108 V178 H45 Z', (76, 100)),
    ('Bloco F', 'M140 62 H252 V172 H176 V150 H140 Z', (200, 112)),
    ('Bloco H', 'M42 200 H126 V250 L150 286 L126 322 V372 H42 Z', (86, 286)),
    ('Bloco E', 'M70 410 H150 Q182 440 152 474 V486 H96 V472 H70 Z', (114, 446)),
    ('Cantina', 'M264 416 H334 V464 H264 Z', (299, 440)),
    ('Bloco D', 'M46 526 H336 V566 H46 Z', (191, 546)),
    ('Bloco C', 'M150 580 H184 V652 H206 V580 H240 V702 H150 Z', (195, 682)),
    ('Bloco B', 'M76 716 H326 V758 H76 Z', (201, 737)),
    ('Bloco A', 'M76 826 H330 V884 H76 Z', (203, 855)),
]
PREDIOS_ESTREITOS = [('B1', 'M20 618 H46 V708 H20 Z', (33, 663)), ('A1', 'M20 722 H46 V884 H20 Z', (33, 803))]

ARVORES = [(330, 100), (312, 152), (24, 318), (26, 396), (197, 400), (300, 398),
           (130, 400), (58, 506), (24, 200)]

# Estacionamentos sem câmera (só contexto): (x, y, largura, altura)
OUTROS = [(264, 64, 40, 104), (54, 580, 88, 88)]

# Áreas monitoradas: (área, x, y, largura, altura, vagas inclinadas, mostrar cartão)
ZONAS = [
    ('H', 152, 184, 172, 186, False, True),
    ('C', 254, 580, 80, 124, False, True),
    ('C', 376, 580, 18, 214, True, False),
    ('A/B', 164, 766, 162, 52, False, True),
]


def _defs(t):
    return (
        '<defs>'
        '<filter id="sombra" x="-10%" y="-10%" width="120%" height="130%">'
        f'<feDropShadow dx="0" dy="1.5" stdDeviation="1.6" flood-opacity="{t["sombra"]}"/></filter>'
        # Fileiras duplas de vagas com corredor
        f'<pattern id="vagas" width="11" height="50" patternUnits="userSpaceOnUse">'
        f'<rect width="11" height="50" fill="{t["asfalto"]}"/>'
        f'<path d="M0 3 V17 M0 19 V33 M0 18 H11" stroke="{t["faixa"]}" stroke-width="1.2" opacity="0.85"/>'
        '</pattern>'
        f'<pattern id="inclinadas" width="9" height="9" patternUnits="userSpaceOnUse" '
        f'patternTransform="rotate(45)"><rect width="9" height="9" fill="{t["asfalto"]}"/>'
        f'<path d="M0 0 V9" stroke="{t["faixa"]}" stroke-width="1.4" opacity="0.85"/></pattern>'
        '</defs>')


def _cartao(cx, cy, area, dados, t):
    """Etiqueta flutuante: círculo colorido com as vagas livres + nome da área."""
    if dados is None:
        cor, numero, linha2 = SEM_DADOS, '–', 'sem dados'
    else:
        icone, texto = sistema.faixa(dados.taxa, dados.livres)
        cor, numero, linha2 = CORES[icone], str(int(dados.livres)), f'livres · {texto.lower()}'
    largura = 146
    x, y = cx - largura / 2, cy - 23
    return (
        f'<g filter="url(#sombra)"><rect x="{x}" y="{y}" width="{largura}" height="46" rx="23" '
        f'fill="{t["cartao"]}"/></g>'
        f'<circle cx="{x + 23}" cy="{cy}" r="18" fill="{cor}"/>'
        f'<text x="{x + 23}" y="{cy + 6}" text-anchor="middle" font-size="{17 if len(numero) < 3 else 14}" '
        f'font-weight="800" fill="white">{numero}</text>'
        f'<text x="{x + 48}" y="{cy - 3}" font-size="13" font-weight="700" fill="{t["texto"]}">'
        f'Área {escape(area)}</text>'
        f'<text x="{x + 48}" y="{cy + 12}" font-size="9.5" fill="{t["texto_fraco"]}">{escape(linha2)}</text>')


def svg(areas, escuro=False):
    """SVG da planta com cada área pintada pela ocupação (DataFrame por_area)."""
    t = TEMAS['escuro' if escuro else 'claro']
    por_area = {} if areas.empty else {a.area: a for a in areas.itertuples()}
    p = ['<svg viewBox="0 0 400 940" xmlns="http://www.w3.org/2000/svg" '
         'style="width:100%;max-width:440px;display:block;margin:auto;'
         'font-family:Segoe UI,Roboto,Helvetica,Arial,sans-serif">', _defs(t),
         f'<rect width="400" height="940" rx="16" fill="{t["fundo"]}"/>',
         f'<rect x="8" y="8" width="384" height="884" rx="12" fill="{t["grama"]}"/>']

    # Ruas (com faixa central tracejada)
    for x, y, w, h in [(340, 26, 32, 866), (116, 26, 256, 26), (26, 498, 346, 22), (50, 580, 20, 312),
                       (70, 762, 270, 4)]:
        p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{t["rua"]}"/>')
    p.append(f'<path d="M356 40 V880 M130 39 H352 M36 509 H350" stroke="{t["faixa"]}" stroke-width="1.5" '
             'stroke-dasharray="7 7" opacity="0.8"/>')
    # Rotatória
    p.append(f'<circle cx="232" cy="445" r="27" fill="{t["rua"]}"/>'
             f'<circle cx="232" cy="445" r="12" fill="{t["grama"]}"/>'
             f'<circle cx="232" cy="445" r="7" fill="{t["arvore"]}"/>')

    for x, y, w, h in OUTROS:
        p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="url(#vagas)" opacity="0.55"/>')

    for cx, cy in ARVORES:
        p.append(f'<circle cx="{cx}" cy="{cy}" r="9" fill="{t["arvore"]}" stroke="{t["arvore_borda"]}" '
                 'stroke-width="1.5"/>')

    for nome, caminho, (lx, ly) in PREDIOS:
        largura = 9 + 6.2 * len(nome)
        p.append(f'<path d="{caminho}" fill="{t["predio"]}" filter="url(#sombra)"/>'
                 f'<rect x="{lx - largura / 2}" y="{ly - 9}" width="{largura}" height="18" rx="9" '
                 f'fill="{t["rotulo_fundo"]}"/>'
                 f'<text x="{lx}" y="{ly + 4}" text-anchor="middle" font-size="10.5" font-weight="700" '
                 f'fill="{t["rotulo"]}">{escape(nome)}</text>')
    for nome, caminho, (lx, ly) in PREDIOS_ESTREITOS:
        p.append(f'<path d="{caminho}" fill="{t["predio"]}" filter="url(#sombra)"/>'
                 f'<text x="{lx}" y="{ly + 4}" text-anchor="middle" font-size="10" font-weight="700" '
                 f'fill="white" transform="rotate(-90 {lx} {ly})">{nome}</text>')

    # Guarita e entrada
    p.append(f'<rect x="334" y="822" width="44" height="16" rx="3" fill="{t["predio"]}"/>'
             '<text x="356" y="833" text-anchor="middle" font-size="8" fill="white" font-weight="700">Guarita</text>'
             f'<path d="M356 905 V884 M349 892 L356 884 L363 892" stroke="{t["texto"]}" stroke-width="2" '
             'fill="none"/>'
             f'<text x="356" y="917" text-anchor="middle" font-size="9" fill="{t["texto"]}" '
             'font-weight="600">Entrada</text>')

    # Áreas monitoradas: vagas desenhadas + cor da ocupação por cima
    cartoes = []
    for area, x, y, w, h, inclinadas, com_cartao in ZONAS:
        dados = por_area.get(area)
        cor = SEM_DADOS if dados is None else CORES[sistema.faixa(dados.taxa, dados.livres)[0]]
        dica = (f'Área {area}: sem gravação neste horário' if dados is None
                else f'Área {area}: {int(dados.livres)} livres de {int(dados.capacidade)}')
        padrao = 'inclinadas' if inclinadas else 'vagas'
        p.append(f'<g><title>{escape(dica)}</title>'
                 f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="url(#{padrao})"/>'
                 f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{cor}" fill-opacity="0.45" '
                 f'stroke="{cor}" stroke-width="3"/></g>')
        if com_cartao:
            cartoes.append(_cartao(x + w / 2, y + h / 2, area, dados, t))
    p.extend(cartoes)  # por último, para ficarem por cima de tudo

    # Legenda
    p.append(f'<g font-size="10.5" fill="{t["texto"]}">')
    for i, (cor, nome) in enumerate([(CORES['🟢'], 'Muitas vagas'), (CORES['🟡'], 'Poucas vagas'),
                                     (CORES['🔴'], 'Lotado'), (SEM_DADOS, 'Sem dados')]):
        x = 16 + i * 82
        p.append(f'<circle cx="{x + 6}" cy="912" r="6" fill="{cor}"/><text x="{x + 16}" y="916">{nome}</text>')
    p.append('</g></svg>')
    return ''.join(p)
