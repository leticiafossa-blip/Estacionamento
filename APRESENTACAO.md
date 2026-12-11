# Roteiro da apresentação (slides + demonstração no site)

Os slides contam a história; o site entra só na hora de mostrar o produto funcionando.
Números e gráficos: rode `python gerar_slides.py` e use o que sai na pasta `slides/`
(`dia_noite_h3.png`, `acerto.png`, `numeros.txt`). Rode de novo depois que a planilha de contagem for preenchida.

Tempo sugerido: ~10 minutos.

## Slide 1 — O problema (critério 1)
- Achar vaga no SENAI à noite é difícil: o motorista roda o estacionamento sem saber onde tem lugar.
- O guarda não tem visão do todo para orientar quem chega.
- Já existem 7 câmeras nos estacionamentos H, A/B e C. A ideia: usar as gravações delas.

## Slide 2 — A solução em uma frase
- As câmeras viram "sensores de vaga": um modelo de visão conta os carros parados em cada fileira e o site mostra
  as vagas livres para o aluno e para o guarda.
- Números (de `numeros.txt`): 7 câmeras, 170 vagas, 17 fileiras calibradas, horas de vídeo analisadas.

## Slide 3 — Como funciona (critério 2)
Fluxo, de preferência como desenho com setas:
1. **Câmera**: 1 imagem a cada 3 s basta, porque carro parado não muda.
2. **Detecção (YOLO26)**: modelo pré-treinado acha cada veículo (carro, moto, ônibus, caminhão).
3. **Rastreamento (ByteTrack)**: segue cada carro; só conta quem está parado há 10 s.
4. **Fileira**: o ponto onde o carro toca o chão diz em qual fileira ele está.
5. **Vagas livres** = capacidade da fileira − carros parados, suavizado em 2 minutos.
6. **Área e site**: soma por área, estima as vagas que a câmera não vê e mostra no site.

## Slide 4 — Decisões tomadas a partir dos testes (critérios 2 e 3)
Formato "o que aconteceu → o que mudou". Escolha 4 ou 5:
- **Por fileira, não vaga a vaga**: o piso de paver quase não tem vagas pintadas.
- **Ponto de contato com o chão**: o centro da caixa do carro caía na fileira de trás.
- **Noite pelo horário**: o brilho não separa dia de noite (noite 79–100, dia 104–129); à noite a confiança mínima
  cai de 0,25 para 0,20. O realce de imagem (CLAHE) foi testado e não ajudou.
- **Suavização de 2 min**: carro escondido atrás de outro "abria" vaga falsa; as oscilações caíram ~4×
  (de 951 para 246 por hora).
- **1 imagem a cada 3 s**: no teste, o tempo caiu de 83 s para 40 s com o mesmo resultado.
- **Relógio lido na imagem**: as câmeras só gravam com movimento e pulam trechos; as 7 ficaram sincronizadas
  com 1 a 3 s de diferença.
- **Zoom na fileira distante** (C Esc.): de 3–4 para 8–11 carros encontrados.
- **Câmeras do mesmo lugar** (A/B 1 e A/B 2): o número da área junta as duas, sem contar em dobro.
- **Lugares que não são vaga**: o grupo apontou e eles saíram da contagem.
- **Linha do portão + fileiras**: a linha na entrada da A/B conta quem entra e sai (6 passagens entre 18h e 19h,
  todas conferidas no vídeo). O contador começa com o número das câmeras e é corrigido por elas quando diverge,
  para o erro não acumular (1 correção, provavelmente carros entrando por outro acesso).

## Demonstração no site (critério 4) — ~4 minutos
Antes: deixe o site aberto (`iniciar_site.bat`) e já tenha passado por todas as páginas uma vez.
1. **Vagas agora** (tela do aluno): total de vagas livres, "melhor opção" e a planta colorida.
   O "~" é porque parte das vagas fica fora da visão das câmeras e é estimada.
2. **Painel do guarda**: "Direcionar para"; o bloco **Portão da Área A/B** (entradas, saídas e o contador do
   portão comparado com as câmeras); as 7 câmeras no mesmo horário, com a linha do portão desenhada na A/B 1
   (aba Câmeras); o dia inteiro da área H e o gráfico "Controle em números: portão × câmeras" (aba Histórico).
3. **O estacionamento mudando**: em **Configurar câmeras → ⏱️ Relógio do site**, começar às 18:00 em **30×**
   e voltar ao painel. A planta e os números mudam sozinhos (1 hora em 2 minutos). "Congelado" para a tela
   num horário, para explicar com calma. Depois, **Voltar ao tempo real**.
4. **Detecção dos carros**: Estac. H 2 ou C Esc. → Iniciar. Se estiver lento, modo "Vídeo já anotado".

## Slide 5 — Resultados (critério 4)
- Gráfico `dia_noite_h3.png`: o mesmo sistema funciona de dia e de noite (pico de 75% às 20h, madrugada ~5%).
- Acerto (de `numeros.txt` e `acerto.png`): erro médio por fileira, % de fileiras exatas, dia × noite,
  e quem contou (mostra a participação do grupo, critério 6).

## Slide 6 — Limitações e próximos passos
- Contagem por fileira: em fileiras distantes ou encobertas, erro de 1 a 2 carros.
- Parte das vagas fica fora da visão e é estimada.
- Só a H 3 tem o dia inteiro; as outras câmeras, 18h–19h de 27/08/2026.
- Entradas e saídas: só a frente da A/B tem linha; os outros acessos não aparecem nas câmeras.
- Próximos passos: ligar nas câmeras ao vivo (o computador já dá conta de 7 câmeras a 1 imagem a cada 3 s),
  linhas em todos os portões, treinar o modelo com imagens do próprio SENAI.

## Slide 7 — Organização da equipe (critério 6)
Quem fez o quê (calibração, contagem no local das 170 vagas, contagem de acerto, testes, relatório, slides).

## Antes de entrar na sala
- No projetor, use o **tema claro** do site (três pontinhos → Settings → Theme).
- Deixe a pasta `videos` no computador: o painel tira as imagens das câmeras dela (sem ela, usa as fotos salvas).
- Plano B: grave a tela fazendo a demonstração uma vez (Windows: **Win + Alt + R**).
- Depois de ensaiar com 30× ou congelado, volte o relógio para o tempo real.
