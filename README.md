# Estacionamento Inteligente — SENAI Blumenau

Site que mostra **vagas livres por setor** e **entradas/saídas** do estacionamento a partir das
gravações das 7 câmeras, usando YOLO26 (pré-treinado no COCO) + ByteTrack.

## Como rodar

```bash
pip install -r requirements.txt
```

```bash
python -m streamlit run app.py
```

## Páginas

| Página | Para quem | O que mostra |
|---|---|---|
| **Vagas agora** | Alunos | Total de vagas livres, melhor opção, cartões por área (H, A/B, C) e como o estacionamento enche ao longo do dia |
| **Painel do guarda** | Guardas | Vagas livres, entradas/saídas, saldo, para onde direcionar o carro, imagens de todas as câmeras e gráficos do dia |
| **Vídeos e câmeras** | Equipe | Enviar o vídeo de cada câmera, informar o horário de início, calibrar setores e linhas **clicando na imagem**, processar e importar resultados |
| **Detecção ao vivo** | Apresentação | O vídeo rodando e o modelo detectando os carros ao vivo, com setores, caixas e vagas livres; ou o vídeo já anotado (plano B) |
| **Testar imagem** | Equipe | Envia uma foto e vê a ocupação na hora |

As telas de **aluno** e **guarda** funcionam como um painel ao vivo: não têm controle de horário e se
atualizam sozinhas a cada 10 s. Como o sistema usa **gravações**, o "agora" é o horário real quando ele
cai dentro das gravações; fora disso, a gravação é reproduzida em tempo real e recomeça no fim.
Para a demonstração (começar às 18:00, acelerar, congelar num horário, voltar ao tempo real), use
**Câmeras e vídeos → Relógio do site**. O roteiro da apresentação (slides + demonstração) está em
`APRESENTACAO.md`.

## Passo a passo para as 7 câmeras

1. **Copie cada vídeo para a pasta da câmera** (um vídeo por pasta):

   | Câmera | Pasta |
   |---|---|
   | Estac. H 1 / H 2 / H 3 | `videos/H1`, `videos/H2`, `videos/H3` |
   | Estac. A/B 1 / A/B 2 | `videos/AB1`, `videos/AB2` |
   | Estac. C Rampa / C Esc. | `videos/C_Rampa`, `videos/C_Esc` |

   O site encontra o vídeo sozinho (também dá para enviar pela página, que salva na mesma pasta).
2. **Vídeos e câmeras → 1. Vídeo e horário**: digite a data/hora que aparece no primeiro frame.
3. **2. Setores e linhas**: escolha um momento com o estacionamento cheio e clique nos cantos de cada
   setor (onde as rodas tocam o chão); informe nome e nº de vagas. Nas câmeras que enxergam portões,
   marque uma **linha de entrada/saída** (2 pontos) e um 3º ponto do lado de dentro.
4. **Processar todas de uma vez** (pula as que não estão prontas e diz o que falta):
   ```bash
   python processar_tudo.py
   ```
   Ou uma por vez no site (aba **3. Processar**), ou no Kaggle com GPU:
   *Baixar config.zip* → notebook `intelpark3_vagas.ipynb` → *Importar* o `dados.zip` gerado.

> **Velocidade:** cada câmera é analisada a cada 3 s (só ocupação) ou 1 s (câmera com linha de
> entrada/saída): carro estacionado fica parado por horas, não precisa olhar 30 imagens por segundo.
> É também o ritmo que o sistema precisaria acompanhar com as câmeras **ao vivo** — lá ele só
> analisa a imagem de "agora", então não há fila de horas de gravação para recuperar.
>
> O modelo `yolo26s.pt` já vem na pasta; na rede do
> SENAI o download automático de outros modelos pode falhar (certificado), então baixe o `.pt`
> em outra rede e coloque-o na pasta do projeto — o site passa a oferecê-lo.

> Cada vaga deve pertencer a **um** setor de **uma** câmera. Se duas câmeras veem a mesma fileira,
> calibre-a em só uma delas, senão a vaga é contada duas vezes.

## Medir o acerto (contagem manual)

```bash
python gerar_avaliacao.py
```

Cria `avaliacao/fotos` (32 fotos: 4 por câmera entre 18h e 19h e mais 4 de dia na H 3, com as fileiras
numeradas e sem a contagem do sistema) e `avaliacao/planilha_contagem.csv`. O grupo preenche
`carros_contados` e `avaliador` no Excel e salva no mesmo arquivo. Instruções em
`avaliacao/COMO_PREENCHER.txt`. `--refazer` gera de novo (apaga o que foi preenchido).

## Material para os slides

```bash
python gerar_slides.py
```

Cria `slides/dia_noite_h3.png` (ocupação da H 3 no dia inteiro), `slides/acerto.png` (contagem manual ×
sistema) e `slides/numeros.txt` (números do projeto, erro médio por câmera e por dia/noite, quem contou).

## Demonstração em sala

Não é preciso levar os vídeos grandes: a demonstração usa trechos de 90 s (`demo/`, ~80 MB no total).
- **Detecção ao vivo** (menu *Demonstração*): roda o modelo agora sobre o vídeo. Em um computador comum
  faz de 2 a 4 análises por segundo; dá para trocar o modelo, a resolução e as análises por segundo.
- **Vídeo já anotado**: o mesmo resultado, gravado antes (`demo/<camera>_anotado.mp4`). Toca na hora,
  sem depender do computador. Use como plano B.
- Os trechos e os vídeos anotados são gerados por `python gerar_demo.py --anotar` (acha a janela de
  90 s com mais movimento em cada corte).
- Plano B do plano B: gravar a tela fazendo a demonstração antes.

## Vídeos de 24 h do NVR (Google Colab)

Os vídeos `NVR_chXX_main_AAAAMMDDhhmmss_AAAAMMDDhhmmss.mp4` (um por câmera, 2 a 11 GB) **não
precisam ser enviados para o site**: o site só usa os resultados do processamento (`dados/`).
O processamento é feito no Google Colab, que lê os vídeos direto do Drive:

1. Adicione a pasta **Cortes** ao seu Meu Drive como atalho (botão direito → *Organizar* → *Adicionar atalho*).
2. Abra `intelpark4_colab.ipynb` no Colab, ative a GPU (T4) e use *Executar tudo*.
3. Baixe `estacionamento_dados/dados.zip` do seu Drive e importe no site
   (**Vídeos e câmeras → 3. Processar → Importar resultados**).

Por baixo:
- O NVR **grava só quando há movimento** e remenda os trechos num arquivo: 24 h de relógio cabem em
  2 a 15 h de vídeo, e o relógio da imagem salta a cada poucas dezenas de segundos. `relogio.py` lê a
  data/hora gravada na imagem (OCR), usa as emendas do arquivo (furos no tempo interno e
  quadros-chave fora do ritmo) para saber onde procurar os saltos e guarda o resultado em
  `dados/<camera>/relogio.json`.
- Só os **quadros-chave** são decodificados (~1 a cada 1,7 s): cerca de 10x mais rápido que ler o vídeo
  inteiro, e basta para a ocupação.
- Nos horários em que o gravador não gravou, o site **mantém o último estado** (sem movimento, nada mudou).

`gerar_colab.py` recria o notebook depois de mudanças no código ou nas configurações das câmeras.

## Arquivos

| Arquivo | Para quê |
|---|---|
| `estacionamento.py` | Núcleo: dia/noite, detecção, rastreamento, regras de ocupação e de passagem, desenho |
| `processar.py` | Processa o vídeo de uma câmera → `dados/<camera>/` (CSV + fotos do painel) |
| `processar_tudo.py` | Processa em sequência todas as câmeras prontas |
| `relogio.py` | Lê o relógio gravado na imagem dos vídeos longos do NVR (OCR + emendas do arquivo) |
| `gerar_demo.py` | Gera os trechos curtos e os vídeos anotados da demonstração (`demo/`) |
| `iniciar_site.bat` | Abre o site com dois cliques |
| `gerar_colab.py` | Gera `intelpark4_colab.ipynb` (processamento dos vídeos de 24 h no Colab, GPU) |
| `videos/<pasta>/` | Onde ficam os vídeos de cada câmera |
| `sistema.py` | Camada de dados do site (resultados, relógio do site, resumos por área) |
| `app.py`, `paginas/` | Site Streamlit |
| `config/<camera>.json` | Setores, capacidades, linhas, horário de início, `relogio` (horários lidos na imagem ao longo do vídeo, para gravações com trechos pulados) e `vagas_total` (vagas contadas no local para a área daquela câmera) |
| `mapa.py` | Planta simplificada do campus (redesenhada da placa, fora de escala) com as áreas pintadas pela ocupação. Para mover uma área ou ligá-la a outra câmera, edite `ZONAS` |
| `areas.json` | Total de vagas contado no local por área (ex.: H = 90). Vagas que as câmeras não enxergam recebem a mesma taxa de ocupação das vistas |
| `intelpark3_vagas.ipynb` | Notebook Kaggle (GPU): processa as 7 câmeras, gráficos e avaliação |

`videos/H2/amostra_h2.mp4` e `dados/h2/` são a amostra de 2 minutos usada nos testes.

## Como a ocupação é calculada

1. **Período**: pelo horário da gravação (noite das 18h às 6h). As câmeras são bem iluminadas e o
   brilho da imagem não separa dia e noite de forma confiável.
2. **Detecção**: YOLO26, classes carro/moto/ônibus/caminhão; confiança 0,25 de dia e 0,20 à noite.
3. **Ponto de contato**: centro da base da caixa (mais fiel à vaga do que o centro da caixa).
4. **Setor**: o ponto precisa estar dentro do polígono.
5. **Parado**: o ByteTrack exige ≥ 10 s sem se mover, então quem está circulando não ocupa vaga.
6. **Suavização**: quantil 0,8 numa janela de 2 min por setor — o erro típico é não ver um carro escondido, então uma vaga só "abre" quando falta carro em 80% das imagens (~1,5 min de atraso). Reduziu ~4x as oscilações.
7. **Vagas livres** = capacidade − ocupadas.
8. **Entradas/saídas**: o mesmo rastreamento detecta quando a base do carro cruza uma linha;
   o lado do "ponto de dentro" define se foi entrada ou saída (cada carro conta uma vez por linha).
   Sentidos opostos na mesma linha em até 3 s são o mesmo carro (troca de número do rastreador).
9. **Portão + fileiras**: nas áreas com linha, um contador começa com o número das fileiras e soma
   entradas/subtrai saídas; se divergir das fileiras por mais de 3 carros durante 3 minutos, é corrigido
   por elas. O painel do guarda mostra o bloco "Portão" e o gráfico "Controle em números". Hoje só a
   frente da A/B (câmera A/B 1) tem linha.
