"""Gera intelpark4_colab.ipynb: processa os vídeos de 24 h do NVR no Google Colab (GPU).

O notebook embute o código do projeto (estacionamento.py, relogio.py, processar.py)
e as configurações das câmeras (config/*.json), então basta abri-lo no Colab.
Rode de novo este script depois de mudar qualquer um desses arquivos:

    python gerar_colab.py
"""

import glob
import json
import os

RAIZ = os.path.dirname(os.path.abspath(__file__))
ler = lambda nome: open(os.path.join(RAIZ, nome), encoding='utf-8').read()

# canal do NVR -> id da câmera (o número do canal está no nome do arquivo: NVR_ch98_...)
CANAIS = {87: 'ab1', 88: 'ab2', 92: 'c_esc', 93: 'c_rampa', 96: 'h1', 97: 'h2', 98: 'h3'}

configs = {}
for caminho in sorted(glob.glob(os.path.join(RAIZ, 'config', '*.json'))):
    c = json.load(open(caminho, encoding='utf-8'))
    for chave in ('relogio', 'video', 'inicio_gravacao'):   # vêm da leitura automática
        c.pop(chave, None)
    configs[os.path.splitext(os.path.basename(caminho))[0]] = c

celulas = []
md = lambda t: celulas.append(dict(cell_type='markdown', metadata={}, source=t.strip('\n')))
codigo = lambda t: celulas.append(dict(cell_type='code', metadata={}, execution_count=None,
                                       outputs=[], source=t.strip('\n')))

md('''
# Estacionamento inteligente — processamento dos vídeos de 24 h (Google Colab)

Este notebook lê os vídeos `NVR_chXX_main_..._20260827000000_20260827235959.mp4` **direto do Google Drive**
(sem baixar nada), processa com a **GPU gratuita** do Colab e salva o resultado no seu Drive.
Depois você baixa **um** arquivo pequeno (`dados.zip`) e importa no site.

**Antes de começar**
1. No Drive, a pasta **Cortes** (do professor) precisa estar no **Meu Drive** como atalho
   (botão direito → *Organizar* → *Adicionar atalho*).
2. Ative a GPU: menu **Ambiente de execução → Alterar o tipo de ambiente de execução → T4 GPU**.
3. Rode tudo: **Ambiente de execução → Executar tudo**. Deixe esta aba aberta.

**Como funciona (por câmera)**
1. Lê o relógio gravado na imagem (o NVR só grava quando há movimento, então o vídeo "pula" no tempo).
2. Detecta os carros (YOLO26-L) só nos quadros-chave, uma imagem a cada ~3 s.
3. Salva o resultado no Drive assim que a câmera termina. Se a sessão cair, é só rodar de novo:
   as câmeras já prontas são puladas.
''')

md('## 1. Ambiente')
codigo('''
import torch
assert torch.cuda.is_available(), 'Sem GPU: Ambiente de execução → Alterar o tipo → T4 GPU, e rode de novo.'
print('GPU:', torch.cuda.get_device_name(0))
''')
codigo('%pip install -q ultralytics av rapidocr_onnxruntime lap')

md('## 2. Google Drive')
codigo('''
from google.colab import drive
drive.mount('/content/drive')
''')

md('## 3. Código do projeto (embutido neste notebook)')
for nome in ('estacionamento.py', 'relogio.py', 'processar.py'):
    codigo(f'%%writefile {nome}\n' + ler(nome))
codigo('''
import json, os
os.makedirs('config', exist_ok=True)
CONFIGS = json.loads(r\'\'\'''' + json.dumps(configs, ensure_ascii=False) + '''\'\'\')
for camera, config in CONFIGS.items():
    json.dump(config, open(f'config/{camera}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('configurações das câmeras:', ', '.join(CONFIGS))
''')

md('''
## 4. Vídeos no Drive

Procura os 7 arquivos na pasta **Cortes**. Se ela estiver em outro lugar, mude `PASTA_VIDEOS`.
''')
codigo('''
import glob, re

PASTA_VIDEOS = '/content/drive/MyDrive/Cortes'          # atalho da pasta do professor
SAIDA = '/content/drive/MyDrive/estacionamento_dados'     # onde os resultados ficam no seu Drive
CANAIS = ''' + json.dumps(CANAIS) + '''
os.makedirs(SAIDA, exist_ok=True)

videos = {}
for canal, camera in CANAIS.items():
    achados = sorted(glob.glob(f'{PASTA_VIDEOS}/NVR_ch{canal}_main_*.mp4'))
    if achados:
        videos[camera] = achados[0]

for canal, camera in CANAIS.items():
    if camera in videos:
        print(f'ok   {camera:8s} canal {canal}: {os.path.basename(videos[camera])} ({os.path.getsize(videos[camera]) / 1e9:.1f} GB)')
    else:
        print(f'FALTA {camera:8s} canal {canal}')
if len(videos) < len(CANAIS):
    print('\\nNão achei todos os vídeos. Confira se o atalho "Cortes" está no Meu Drive (ver o início do notebook).')
    print('Pastas visíveis no seu Meu Drive:', sorted(os.listdir('/content/drive/MyDrive'))[:40])
''')

md('''
## 5. Processar as câmeras

Para cada câmera: lê o relógio, detecta os carros e salva `estacionamento_dados/<câmera>.zip` no Drive.
Leva de 20 a 60 min por câmera (a maior parte é a leitura do relógio, que usa a CPU). Pode deixar rodando.
''')
codigo(r'''
import shutil, subprocess, sys, time, zipfile

MODELO = 'yolo26l.pt'
LOCAL = '/content/dados'
resumo, falhas = [], {}


def empacotar(camera):
    destino = f'/content/{camera}.zip'
    with zipfile.ZipFile(destino, 'w', zipfile.ZIP_DEFLATED) as pacote:
        for raiz, _, arquivos in os.walk(f'{LOCAL}/{camera}'):
            for arquivo in arquivos:
                caminho = os.path.join(raiz, arquivo)
                pacote.write(caminho, os.path.join('dados', os.path.relpath(caminho, LOCAL)))
    shutil.copy(destino, f'{SAIDA}/{camera}.zip')


for camera, video in videos.items():
    if os.path.exists(f'{SAIDA}/{camera}.zip'):
        print(f'{camera}: já processada (apague {SAIDA}/{camera}.zip para refazer)')
        continue
    print(f'\n=== {camera}: {os.path.basename(video)}', flush=True)
    t0 = time.time()
    resultado = subprocess.run([sys.executable, 'processar.py', camera, video, '--modelo', MODELO,
                                '--device', '0', '--dados', LOCAL])
    if resultado.returncode != 0:
        falhas[camera] = 'veja o erro acima'
        print(f'\n{camera}: FALHOU, seguindo para a próxima câmera', flush=True)
        continue
    empacotar(camera)
    resumo.append((camera, round((time.time() - t0) / 60)))
    print(f'\n{camera}: pronta em {resumo[-1][1]} min e salva no Drive', flush=True)

print('\nProntas:', [c for c, _ in resumo] or 'nenhuma')
if falhas:
    print('Falharam:', list(falhas), '- rode esta célula de novo (as prontas são puladas) ou me mande o erro.')
''')

md('## 6. Pacote final para o site')
codigo('''
final = f'{SAIDA}/dados.zip'
with zipfile.ZipFile(final, 'w', zipfile.ZIP_DEFLATED) as saida:
    for camera in CANAIS.values():
        origem = f'{SAIDA}/{camera}.zip'
        if not os.path.exists(origem):
            print('sem resultado:', camera)
            continue
        with zipfile.ZipFile(origem) as pacote:
            for nome in pacote.namelist():
                saida.writestr(nome, pacote.read(nome))
print(f'pronto: {final} ({os.path.getsize(final) / 1e6:.0f} MB)')
print('Baixe esse arquivo do Drive e importe no site: Vídeos e câmeras → Processar → Importar resultados.')
''')

md('''
## 7. Conferência do relógio

Para cada câmera, quantas leituras do relógio foram necessárias e quantos saltos de tempo o vídeo tinha.
Se alguma câmera tiver muitos "incertos", me avise antes de usar os horários dela.
''')
codigo('''
import pandas as pd
linhas = []
for camera in CANAIS.values():
    caminho = f'{LOCAL}/{camera}/relogio_info.json'
    if os.path.exists(caminho):
        linhas.append(dict(camera=camera, **json.load(open(caminho))))
pd.DataFrame(linhas)
''')

nb = dict(cells=celulas, metadata=dict(
    kernelspec=dict(display_name='Python 3', language='python', name='python3'),
    language_info=dict(name='python'), accelerator='GPU',
    colab=dict(gpuType='T4', provenance=[])), nbformat=4, nbformat_minor=5)
destino = os.path.join(RAIZ, 'intelpark4_colab.ipynb')
with open(destino, 'w', encoding='utf-8') as arquivo:
    json.dump(nb, arquivo, ensure_ascii=False, indent=1)
print('gerado:', destino, f'({len(celulas)} células)')
