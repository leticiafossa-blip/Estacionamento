# Roteiro do Relatório Técnico

Estrutura pensada para os critérios de avaliação (pesos entre parênteses).
Preencher com os números do notebook (`intelpark3_vagas.ipynb`, seções 5 e 6).

## 1. Definição do problema (critério 1 — 20%)
- Contexto: estacionamento grande, motoristas não sabem onde há vaga; guardas não enxergam tudo.
- Objetivos: (a) **vagas livres por setor** para alunos e guardas; (b) **entradas e saídas**
  para controle em números; (c) apoiar o guarda a **direcionar** o carro.
- Câmeras: 7 (H 1/2/3, A/B 1/2, C Rampa, C Esc.), 1920×1080, ~30 fps, data/hora gravadas na imagem.
- Desafios observados nas imagens:
  - vagas **sem demarcação** clara (piso de paver, só algumas linhas vermelhas);
  - **oclusão** em fileiras inclinadas e **perspectiva** (fundo com poucos pixels);
  - câmeras com **áreas sobrepostas** (risco de contar a mesma vaga duas vezes);
  - carros **circulando** × estacionados;
  - **noite**: iluminação forte de postes, faróis e reflexos.
- Uso real: de manhã cedo (6h30–7h) o estacionamento está quase vazio; às 19h–20h, lotado.
- **Gravações com trechos pulados:** os 7 vídeos têm 60 min, mas o relógio gravado na imagem
  cobre de 1 h (A/B 1, A/B 2, C Esc.) até 2 h 15 (H 3). Solução: ler o relógio na imagem a cada
  5 min de vídeo e converter "tempo do vídeo → horário real" por interpolação; sem isso, o painel
  misturava imagens de 18:59 e 20:14 como se fossem do mesmo momento.

## 2. Arquitetura da solução (critério 2 — 20%)
Diagrama: `vídeo → período (relógio) → YOLO26 → ByteTrack → regras (setor + parado | linha cruzada)
→ suavização (quantil 0,8 em 2 min) → CSV/fotos → site (aluno, guarda, administração)`.
- Modelo: YOLO26 pré-treinado no COCO (classes 2, 3, 5, 7). Por quê: não exige rotular dados,
  é rápido e detecta bem carros de dia e de noite nessas câmeras. Comparar as variantes N/S/L.
- Por que **setores com capacidade** e não vaga individual (vagas não demarcadas, oclusão).
- Por que **ponto de contato** (base da caixa) e não o centro.
- Rastreamento único para **duas tarefas**: ocupação (parado no setor) e passagem (cruzou a linha).

## 3. Adaptação ao contexto (critério 3 — 10%)
Mostrar a evolução, com um resultado para cada passo:
1. Experimento 1 (ROI única): conta carros circulando; o centro da caixa erra a fileira.
2. Experimento 2 (linha de passagem): mede o fluxo, mas sozinho os erros acumulam no saldo.
3. Setores + ponto de contato + filtro de parados + suavização.
   *Exemplo medido:* na amostra da H 2 as detecções brutas do setor da direita variaram de 6 a 11;
   depois da suavização ficaram estáveis entre 9 e 10.
4. **Noite — resultado contraintuitivo:** o brilho médio das imagens noturnas (79–100) é quase o
   das diurnas (104–129), então o período passou a vir do relógio da gravação. O realce CLAHE + gama
   **não aumentou** as detecções (ex.: H 1 noite: 30 sem realce × 23 com realce, confiança 0,15);
   baixar a confiança de 0,25 para 0,20 foi mais útil.
5. **Suavização revista:** com a mediana de 30 s, a A/B 1 "abria" vagas que não existiam (contagem
   oscilando 5–7 com a cena parada, porque carros escondidos atrás de outros somem por instantes).
   Trocar por quantil 0,8 numa janela de 2 min estabilizou a contagem e reduziu ~4x as oscilações,
   ao custo de ~1,5 min de atraso para mostrar uma vaga que realmente abriu.
6. Filtro de movimento: na amostra, um carro que atravessa o corredor às 18:01 foi registrado como
   ENTRADA e **não** foi contado como vaga ocupada.

## 4. Implementação e resultados (critério 4 — 20%)
- O site: prints das 3 telas (aluno, guarda, calibração por cliques).
- Gráfico de vagas livres por área ao longo do dia; entradas/saídas a cada 15 min.
- **Controle em números**: contagem visual × (inicial + entradas − saídas). Discutir as diferenças.
- Tabela MAE e acerto exato por câmera, **dia × noite** (gabarito manual, seção 6 do notebook).
- Exemplos de acertos e de erros (fotos do painel).

## 5. Limitações e trabalhos futuros
- Oclusão, perspectiva, chuva; capacidade dos setores configurada à mão.
- Entradas/saídas só fecham a conta se todos os portões tiverem linha de contagem.
- Futuro: fine-tuning com frames rotulados do próprio estacionamento, câmeras ao vivo (RTSP)
  no lugar das gravações, aviso automático quando uma área lotar.

## 6. Organização da equipe (critério 6 — 20%)
Sugestão de divisão (cada integrante cita a sua na apresentação):
- Calibração das 7 câmeras (setores, capacidades conferidas no local, linhas dos portões).
- Processamento no Kaggle e avaliação com gabarito manual.
- Site (telas do aluno e do guarda) e apresentação.
- Decisões tomadas e o que aprenderam com elas (ex.: abandonar o realce noturno).
