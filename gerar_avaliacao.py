"""Kit para medir o acerto do sistema: fotos com as fileiras numeradas + planilha.

O grupo conta à mão os carros estacionados em cada fileira e preenche a
planilha. Depois, `python gerar_slides.py` compara com a contagem do sistema e
gera o erro médio (por câmera e por dia/noite) para os slides e o relatório.

    python gerar_avaliacao.py            # cria avaliacao/fotos e avaliacao/planilha_contagem.csv
    python gerar_avaliacao.py --refazer  # apaga e gera de novo (perde o que foi preenchido!)

As fotos não mostram a contagem do sistema, para não influenciar quem conta.
"""

import argparse
import os
import shutil
import sys
import warnings
from datetime import datetime

warnings.filterwarnings('ignore')

import cv2  # noqa: E402
import pandas as pd  # noqa: E402

import estacionamento as est  # noqa: E402
import sistema  # noqa: E402

# Horários das fotos: 4 por câmera na hora em que todas gravaram (noite) e,
# na H 3, que tem o dia inteiro, 4 de dia para a comparação dia × noite
HORARIOS_NOITE = ['18:05', '18:20', '18:35', '18:50']
HORARIOS_DIA_H3 = ['09:00', '11:30', '14:00', '16:30']
COR = (0, 230, 255)


def foto_numerada(caminho, config):
    """Foto limpa com as fileiras contornadas e numeradas (sem contagem)."""
    foto = cv2.imread(caminho)
    altura, largura = foto.shape[:2]
    setores, _ = est.escalar(config, largura, altura)
    for n, s in enumerate(setores, start=1):
        cv2.polylines(foto, [s['poligono']], True, COR, 3)
        x, y = s['poligono'].mean(axis=0).astype(int)
        cv2.circle(foto, (x, y), 22, (0, 0, 0), -1)
        cv2.circle(foto, (x, y), 22, COR, 2)
        cv2.putText(foto, str(n), (x - 9, y + 9), cv2.FONT_HERSHEY_SIMPLEX, 0.9, COR, 2)
    return foto, setores


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--refazer', action='store_true', help='apaga o kit atual e gera de novo')
    args = parser.parse_args()

    pasta_fotos = os.path.join(sistema.PASTA_AVALIACAO, 'fotos')
    if os.path.exists(sistema.PLANILHA_AVALIACAO) and not args.refazer:
        print(f'O kit já existe em {sistema.PASTA_AVALIACAO}.')
        print('Para gerar de novo (e perder o que já foi preenchido), use --refazer.')
        return 1
    shutil.rmtree(sistema.PASTA_AVALIACAO, ignore_errors=True)
    os.makedirs(pasta_fotos)

    cameras = sistema.listar_cameras()
    dia = sistema.janela_gravada()[0].date()
    linhas = []
    numero = 0
    for id_camera, config in cameras.items():
        horarios = HORARIOS_NOITE + (HORARIOS_DIA_H3 if id_camera == 'h3' else [])
        for texto in horarios:
            horario = datetime.combine(dia, datetime.strptime(texto, '%H:%M').time())
            caminho = sistema.foto_em(id_camera, config, horario)
            if caminho is None:
                print(f'  {config["camera"]} {texto}: sem foto, pulei')
                continue
            tempo_s = int(os.path.basename(caminho)[:-4])
            momento = est.horario_em(config, tempo_s)
            numero += 1
            nome = f'{numero:02d}_{id_camera}_{momento:%H%M}.jpg'
            foto, setores = foto_numerada(caminho, config)
            cv2.imwrite(os.path.join(pasta_fotos, nome), foto, [cv2.IMWRITE_JPEG_QUALITY, 90])
            for n, s in enumerate(setores, start=1):
                linhas.append(dict(foto=nome, camera=config['camera'], horario=f'{momento:%Y-%m-%d %H:%M:%S}',
                                   numero_fileira=n, setor=s['nome'], carros_contados='', avaliador='',
                                   camera_id=id_camera, tempo_s=tempo_s))
    planilha = pd.DataFrame(linhas)
    # ; e utf-8 com BOM: abre direto no Excel em português, com acentos certos
    planilha.to_csv(sistema.PLANILHA_AVALIACAO, sep=';', index=False, encoding='utf-8-sig')
    with open(os.path.join(sistema.PASTA_AVALIACAO, 'COMO_PREENCHER.txt'), 'w', encoding='utf-8') as arquivo:
        arquivo.write(
            'Medir o acerto do sistema\n'
            '=========================\n\n'
            '1. Abra planilha_contagem.csv no Excel.\n'
            '2. Para cada linha, abra a foto indicada (pasta fotos). As fileiras estão\n'
            '   contornadas em amarelo e numeradas; a coluna numero_fileira diz qual é.\n'
            '3. Conte os carros ESTACIONADOS dentro da fileira (não conte quem está passando)\n'
            '   e escreva em carros_contados. Fileira vazia = 0. Se não der para contar\n'
            '   (imagem escura, tudo encoberto), deixe em branco.\n'
            '4. Escreva seu nome em avaliador. Dá para dividir as fotos entre o grupo.\n'
            '5. Salve no MESMO arquivo e formato (CSV). Não mude os nomes das colunas.\n'
            '6. No terminal, rode: python gerar_slides.py  (gera o acerto e os gráficos na pasta slides).\n')
    print(f'{numero} fotos e {len(planilha)} fileiras para contar em {sistema.PASTA_AVALIACAO}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
