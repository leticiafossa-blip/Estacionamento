# IntelPark — Estacionamento Inteligente (SENAI Blumenau)

Em 15/12/2026 o produto passou a se chamar **IntelPark** (mesmo nome da série de notebooks do professor, intelpark1/2): logo do site (`assets/logo.svg`), título da aba, capa dos slides (artefato renomeado "IntelPark — apresentação"), roteiro e arquivos da pasta de cima (`Apresentação - IntelPark.pdf/.pptx`, `Roteiro - IntelPark.docx`). O nome da pasta e do repositório continua o mesmo.

Responda sempre em português. Esta pasta (`Desktop\Claude\...`) é a cópia de trabalho e o repositório Git
(remoto: `https://github.com/leticiafossa-blip/Estacionamento.git`, branch `main`). A cópia antiga em
`Downloads\estacionamento-inteligente-projeto\estacionamento-inteligente` tem conteúdo idêntico (conferido em
07/12/2026), mas **não deve mais ser editada**: trabalhe só aqui.

## Objetivo
Trabalho em grupo da disciplina de Big Data (prof. Leonardo Vianna), **entrega final em 15/12/2026**. Protótipo
que estima vagas livres do estacionamento do SENAI a partir das gravações de 7 câmeras (Estac. H 1/H 2/H 3,
A/B 1, A/B 2, C Rampa, C Esc.), de dia e de noite, com um modelo de visão pré-treinado (YOLO26). O resultado é um
site com cara de produto real: tela do aluno, painel do guarda, demonstração de detecção ao vivo para a sala e
páginas de administração. Não precisa ser 100% preciso, mas precisa ajudar e parecer o que seria usado de verdade.

Critérios de avaliação: entendimento do problema 20%, planejamento da solução de IA 20%, conceitos de IA 10%,
implementação 20%, apresentação 10%, trabalho em equipe 20%. Roteiro do relatório em `ROTEIRO_RELATORIO.md`.

## O que já foi decidido e feito
**Pipeline (estacionamento.py, processar.py, processar_tudo.py)**
- YOLO26 `yolo26s.pt` local (a rede do SENAI bloqueia o download por SSL; só os `.pt` da pasta aparecem no site).
  Classes COCO 2, 3, 5, 7 (carro, moto, ônibus, caminhão). Rastreamento ByteTrack.
- Contagem por **setor** (polígono com capacidade), não vaga a vaga: o piso de paver quase não tem vagas pintadas.
  O setor do carro é decidido pelo ponto onde ele toca o chão (base da caixa). Só conta carro parado há ≥ 10 s.
- Período dia/noite decidido pelo **horário da gravação** (noite 18:00 às 06:00), não pelo brilho. Confiança
  mínima 0,25 de dia e 0,20 à noite. O realce CLAHE foi testado, não ajudou e ficou desligado.
- Suavização: quantil 0,8 numa janela de 120 s (`regras.janela_suavizacao_s`, `quantil_suavizacao`), recalculada
  pelo site a partir de `deteccoes_brutas`. Mudar capacidade ou regra **não exige reprocessar**.
- Intervalo de análise automático: 1 imagem a cada 3 s (câmeras sem linha de portão) ou 1 s (com linha).
  Vídeos longos (24 h) são lidos só nos quadros-chave (PyAV, `modo='chave'`).
- Zoom na fileira do fundo da C Esc. (recorta, amplia 3× e detecta de novo): passou de 3–4 para 8–11 carros.
  Na C Rampa o zoom piora (carros grandes); lá o problema é o poste ofuscando a fileira da frente à noite.
- Entradas/saídas por linha de portão: **uma linha marcada, na A/B 1** ("Entrada A/B (frente)", ao lado da
  placa LOTADO; 10/12/2026). A/B 1 reprocessada a 1 imagem/s (resultado anterior em
  `dados_backup\ab1_antes_linha`). Conferido no vídeo: 6 passagens reais 18:00–19:00 (saídas 18:05, 18:11,
  18:30; entradas 18:23, 18:31, 18:36), todas contadas; às 18:23 o rastreador trocou o ID e gerou saída+entrada,
  resolvido por `sistema._limpar_passagens` (sentidos opostos em ≤ 3 s = mesmo carro, vale o último).
  Acessos confirmados pela Leticia (11/12): Área H tem um único acesso, no fundo da imagem da H 1 (a passagem à
  esquerda da H 1 só liga os pátios da H; à direita é parede); Área C tem entrada e saída separadas na C Esc.
  **Decidido não pôr linha na H nem na C**: o mapa de trajetos (18h00–18h30, `fotos_cameras/trajetos_*.jpg`) mostrou
  que na H 1 o acesso fica na borda da imagem (o carro entra pelo canto e vira para as fileiras; ao vivo seria igual) e na C Esc a entrada fica atrás de bandeiras/postes e quase não
  passou carro. Explicado no slide 13 ("Por que a Área H não tem linha"); próximo passo = câmera de frente para os portões.
  Antes disso, a nota antiga dizia: as outras câmeras não mostram um portão claro; a A/B provavelmente tem um 2º acesso no fundo (lado da A/B 2),
  sem linha.
- Linha + fileiras juntas (`sistema.controle_por_linha`, `portao_ate`): contador começa no número das fileiras,
  soma entradas/subtrai saídas e é corrigido pelas fileiras se divergir > 3 carros por 3 min seguidos (1 correção
  às 18:16 na A/B). O número de vagas livres do site continua vindo das fileiras; a linha aparece no painel do
  guarda (bloco "Portão da Área A/B" e gráfico "Controle em números", os dois na aba Histórico; em 15/12 a Visão geral trocou a tabela por fileira pelas miniaturas das 7 câmeras, e a tabela foi para a aba Câmeras).

**Dados e relógio**
- Vídeos: cortes de 1 h de 27/08/2026, 18:00–19:00 (`videos\<câmera>\corte_chXX.mp4`: ch87 A/B 1, ch88 A/B 2,
  ch92 C Esc., ch93 C Rampa, ch96 H 1, ch97 H 2, ch98 H 3). O gravador só grava com movimento e pula trechos, então
  cada câmera tem pontos de relógio (`relogio` no config) lidos na própria imagem; o site converte tempo do vídeo
  em horário real. Em 26/11 as 7 câmeras foram recalibradas: diferença entre elas de 1 a 3 s.
- H 3 também tem o vídeo NVR de 24 h (`NVR_ch98_...mp4`, 2,1 GB), já processado (dia inteiro, `dados/h3/relogio.json`).
  Resultado antigo do corte da H 3 em `dados_backup\h3_corte`.
- OCR automático do relógio (`relogio.py`, rapidocr) só é confiável na H 3 e H 2; nas outras acerta pouco
  (C Esc. 1/12, H 1 6/13). **Decisão:** não processar as 24 h das outras 6 câmeras; ficam como trabalho futuro.
  O notebook do Colab (`intelpark4_colab.ipynb`) existe, mas nunca foi executado.

**Vagas e áreas** (`areas.json`, `config/*.json`)
- Totais contados pelo grupo: H = 90, A/B = 32, C = 48 (C Rampa 14 + C Esc. 34). Total 170.
- A/B 1 e A/B 2 olham o **mesmo** estacionamento: a área usa a taxa combinada das duas (`sobreposta`), e as fotos
  dessas câmeras são pintadas pela situação da área, sem número por fileira.
- Vagas fora da visão das câmeras são estimadas com a mesma taxa de ocupação das vistas (por isso o "~" nos totais).
- Capacidades de setor = quantos carros a câmera vê quando a fileira está cheia. Mudanças pedidas pela Leticia:
  removidos os setores "C Rampa junto à rampa" e "C Esc canto direito" (não são vagas); H2 redesenhada pelas
  posições reais dos carros (fileira esquerda 9, fundo/muro 5, fileira direita **14**); A/B 2 fundo 12 e diagonal 8;
  H 1 frente com 1 vaga visível de cada lado; primeira vaga da calçada da A/B 1 devolvida (só os cones ficam fora).
- A margem de segurança ("1 livre vira lotado") foi **retirada** depois de calibrar as fileiras; com poucas vagas
  o rótulo é "Últimas vagas".
- "Melhor opção" escolhe primeiro a área com mais vagas livres e depois a fileira dentro dela.

**Site (Streamlit 1.64: app.py, sistema.py, ui.py, mapa.py, paginas/)**
- Público: **Vagas agora** (aluno). Operação: **Painel do guarda** (abas Visão geral, Câmeras, Histórico).
  Inteligência artificial: **Detecção dos carros** (trechos de 90 s em `demo\`, e vídeo já anotado como plano B).
  **A apresentação é feita nos slides, não no site** (decisão da Leticia em 10/12): nada de páginas de
  roteiro, "como funciona" ou avaliação no menu. O site é só o produto.
  Configuração: **Configurar câmeras** (calibração por clique, processar, relógio do site, importar `dados.zip`).
  As páginas Avaliação (`paginas/avaliacao.py`) e Testar imagem (`paginas/imagem.py`, em 11/12: "o professor não
  solicitou") foram tiradas do menu a pedido da Leticia; os arquivos continuam no projeto.
  Em 11/12 os nomes do menu ficaram mais diretos (antes: Demonstração/Detecção ao vivo, Administração/Câmeras e vídeos).
- Sem controle de horário nas telas públicas: o site mostra "ao vivo" (hora real se cair em 18–19 h, senão
  reproduz a gravação em tempo real em loop) e se atualiza a cada 10 s. Controle da demonstração em
  Configurar câmeras → ⏱️ Relógio do site (início, velocidade 1–60× ou congelado, voltar ao tempo real). Em 15/12 ganhou o **modo apresentação** (`trecho_min` em `dados/relogio_site.json`): repete só um trecho (10/20/30 min) a partir do início escolhido, e cada vez que o site é aberto o trecho recomeça (relógio por sessão do navegador). Deixado ligado em 18:00:30 + 20 min para a apresentação; "Voltar ao tempo real" desliga. Ainda em 15/12 o site ganhou **login** (`usuarios.py`, `usuarios.json` com senhas PBKDF2; senhas iniciais em `SENHAS_INICIAIS.txt`, fora do Git): perfil aluno vê só Vagas agora, guarda só o Painel do guarda, admin vê Vagas agora e Painel do guarda; Detecção e Configurar saíram do menu (15/12, pedido da Leticia) e abrem com o admin em `http://localhost:8602/?config=1`. Substituiu o atalho `?admin=1`. Trocar senha: `python usuarios.py <usuario> <perfil> <senha>`. Recarregar a página pede login de novo (sessão do Streamlit).
- Planta do campus redesenhada em SVG (`mapa.py`), modos claro e escuro, visual "profissional" aprovado.
- O painel tira a imagem direto do vídeo no segundo do relógio do site; sem gravação naquele horário, mostra a
  última imagem com aviso.

## Melhorias de 10/12/2026 (foco na apresentação)
- Cópia do estado anterior: pasta `..\copia_2026-12-10_antes-das-melhorias` (sem vídeos) e tag Git
  `antes-melhorias-2026-12-10`.
- Criadas e depois REMOVIDAS do site as páginas Roteiro e Como funciona: a Leticia quer a apresentação nos
  slides. O conteúdo foi para `APRESENTACAO.md` (roteiro slide a slide + demonstração) e para
  `python gerar_slides.py` (pasta `slides/`: `dia_noite_h3.png`, `acerto.png`, `numeros.txt`).
- Relógio do site aceita velocidade 0 (congelado) e tem botão "Voltar ao tempo real"; `sistema.modo_relogio()`.
- Kit de acerto: `python gerar_avaliacao.py` → `avaliacao/fotos` (32 fotos) + `avaliacao/planilha_contagem.csv`
  (76 fileiras). `sistema.resultado_avaliacao()` junta a planilha preenchida e o antigo `dados/avaliacao.csv`
  e compara com a contagem do sistema no mesmo segundo do vídeo. A planilha ainda não foi preenchida.
- Decidido NÃO fazer: QR Code (o site roda no notebook, os celulares da sala provavelmente não alcançam) e
  previsão de lotação (só 1 h de dados com todas as câmeras; pouco confiável).
- Slides (11/12/2026): artefato do Claude "Estacionamento Inteligente — apresentação"
  (https://claude.ai/artifact/PEpti8jND7EG6YkYnFbLmT), 16 slides com notas de fala; o mesmo roteiro está em
  `APRESENTACAO.md`. Imagens em `slides/` (`python gerar_imagens_slides.py` refaz as fotos dos vídeos; as telas
  `site_*.png`, `mapa.png` e `guarda_cameras.png` (slide 3) foram capturadas do site no tema claro). Grupo: Leticia Barcellos e Mateus Vargas, os dois apresentam. Em 15/12 a apresentação foi enxugada a pedido da Leticia ("muito complexa"): 13 slides, ~5 min, falas curtas; saíram os slides "As câmeras viram sensores" (solucao), "O mesmo YOLO do professor" (professor), "Cada ajuste veio de um problema" (melhorias) e "O mesmo sistema nas 24 horas" (dia-noite) (voltam pelo histórico de versões dos slides). Leticia slides 1–6, Mateus 7–13. Acerto medido em 15/12: o Claude contou os carros em 14 fotos do kit (uma por câmera às 18:04 e 18:34, 34 fileiras, recortes do vídeo original), com avaliador "Claude (contagem nas fotos, conferir)" na planilha: erro médio 0,9 carro por fileira, 17/34 exatas, 32/34 com até 2; pior caso H 3 fileira direita às 18:34 (12 contados × 5 do sistema). Slide 10 agora usa prints reais do site (`slides/print_*_recorte.png`, tirados logado como admin) e o slide 13 diz quem fez o quê (Mateus: levantamento das vagas; Leticia: visual do site; os dois: validação e decisões). Cópias em PDF/PowerPoint (com o vídeo)/Word do roteiro ficam na pasta de cima (`..\`), geradas a partir dos slides do Claude.
  Slide "Agora, ao vivo" removido a pedido da Leticia (11/12); slide 13 "Por que a Área H não tem linha" criado; 17 slides. Slide 10 = vídeo time-lapse de 24 h da H 3 (`slides/timelapse_h3.mp4`, 40 s a 15 quadros/s, `python gerar_timelapse.py`).
  Roteiro de fala para o grupo (4 blocos, checklist, perguntas): doc do Claude https://claude.ai/artifact/9XsrYTN2sab1reUpf1qrf9 (11/12).
  Slide 12 (portão × câmeras) usa `slides/controle_portao.png`, feito por `python gerar_grafico_portao.py`.
  Comparação com o professor: intelpark1 = YOLO26-L numa ROI única; intelpark2 = linha IN/OUT; nós = YOLO26-S
  (mesmo modelo pré-treinado, sem retreino) + fileiras, parado 10 s, noite, suavização, zoom e linha corrigida.
- Observação: nas fotos de dia da H 3, o horário calculado pode diferir alguns minutos do relógio gravado na
  imagem (trechos sem gravação); a comparação usa o segundo do vídeo, então o acerto não é afetado.

## Estado atual (26/11/2026, último trabalho registrado)
- As 7 câmeras estão calibradas e processadas (18:00–19:00; H 3 com o dia inteiro, 00:14–22:23).
- `python verificar.py`: **9 de 9 casos certos** (8 casos visuais da lista `CASOS` + a recomendação).
- Curva do dia da área H (H 3): ~5% de madrugada, ~65% às 8 h, queda no almoço, ~67% às 18 h, esvazia às 22 h.
- Exemplos de números: às 18:45 a área H ficava com ~25 livres de 90; após as correções de H2, cerca de 9 livres
  só na H2 às 18:03. Detecção ao vivo testada a ~1,7 análises/s (com o PC ocupado).
- Processamento local de 1 h de corte: 8 a 15 min por câmera com o intervalo de 3 s.
- Projeto enviado ao GitHub (commits `459401b` e `d389812`, 26/11). `videos/`, `dados_backup/` e `*.zip` ficam fora
  do Git (`.gitignore`); `dados/` (251 MB) e `demo/` (99 MB) foram enviados.
- Limitações conhecidas: contagem por fileira com erro de 1 a 2 carros em fileiras distantes/encobertas; A/B
  depende de capacidades estimadas; dia × noite só na H 3; linha de portão só na frente da A/B; sem número
  de acerto medido (gabarito manual nunca foi feito).

## Próximos passos
1. Ver com a Leticia o que ela notou de novo no site (ela vinha apontando casos câmera a câmera). Cada caso novo
   vira uma linha em `CASOS` no `verificar.py`; rodar a verificação depois de qualquer mudança.
2. O grupo preencher `avaliacao/planilha_contagem.csv` e rodar `python gerar_slides.py` para o acerto.
3. Escrever o relatório com `ROTEIRO_RELATORIO.md` e preparar a apresentação (demo ao vivo + plano B gravado).
4. Opcionais: confirmar com a Leticia se a A/B tem outro acesso no fundo (e se alguma câmera o vê), mapear fileiras equivalentes entre
   A/B 1 e A/B 2, previsão de lotação, QR Code para a tela do aluno.
5. Pendências da Leticia: apagar `C:\kaggle` (criado por engano num teste antigo) e, quando quiser, a cópia de
   Downloads.

## Como rodar
```powershell
pip install -r requirements.txt
```
```powershell
python -m streamlit run app.py
```
(ou dois cliques em `iniciar_site.bat`; se `python` não for encontrado, use `py`). Abre em `http://localhost:8501`.
Depois de mudar `sistema.py`/`estacionamento.py`, reinicie o Streamlit (ele nem sempre recarrega esses módulos).

- Processar todas as câmeras prontas: `python processar_tudo.py` (`--refazer` para refazer).
- Uma câmera: `python processar.py ...` (ver `--help`; `--modo auto|todos|chave`, `--foto-s`, `--refazer-relogio`).
- Conferir os casos validados: `python verificar.py`.
- Kit de contagem para medir o acerto: `python gerar_avaliacao.py`.
- Gráficos e números para os slides: `python gerar_slides.py`.
- Trechos da demo: `python gerar_demo.py` (`--anotar --cameras ab1 ab2 ...`).

## Histórico
Conversa da conta antiga (22/10 a 26/11/2026), convertida em Markdown:
`C:\Users\Leticia.fossa\Desktop\Claude\_Historico-Conta-Antiga\claude-code\2026-10-22_224f2794.md`
Resumo antigo também em `CONTEXTO_PARA_O_CLAUDE.md` (pode estar desatualizado em relação a este arquivo).
