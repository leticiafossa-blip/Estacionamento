# Contexto do projeto (para continuar em outra conversa)

Cole este arquivo no início de uma nova conversa com o Claude.

## O trabalho
- Disciplina de Big Data, Prof. Leonardo Vianna — "Projeto Sistema de Estacionamento Inteligente",
  SENAI Blumenau. Grupo de 2–3 pessoas. Entrega final: 15/12/2026 (aula 31).
- Entregáveis: aplicação funcional que recebe imagens e mostra a situação das vagas; modelo de
  Visão Computacional pré-treinado e adaptado; relatório técnico (problema, modelo, adaptação,
  resultados); apresentação com demonstração.
- Critérios: compreensão do problema 20%, planejamento da solução de IA 20%, conceitos de IA 10%,
  implementação/funcionamento 20%, apresentação 10%, trabalho em equipe 20%.
- Código de partida do professor: `intelpark1.ipynb` (YOLO26-L contando carros numa ROI, Kaggle GPU)
  e `intelpark2.ipynb` (ObjectCounter com linha de passagem IN/OUT).

## Dados
- 7 câmeras, gravações de 27/08/2026 (`corte_chXX.mp4`, 250–740 MB cada, 1920×1080, ~30 fps):
  Estac. H 1, H 2, H 3, A/B 1, A/B 2, C Rampa, C Esc. Áreas: H, A/B, C.
- Data/hora gravadas no canto superior esquerdo da imagem.
- Manhã cedo (6h30–7h) quase vazio; 19h–20h lotado. Piso de paver, vagas pouco demarcadas.

## O que foi construído (este pacote)
- `estacionamento.py`: núcleo — período dia/noite pelo horário da gravação, YOLO26 + ByteTrack,
  ponto de contato (base da caixa) dentro de setores com capacidade, filtro "parado ≥ 10 s",
  suavização por quantil 0,8 em 2 min, linhas de entrada/saída com "ponto de dentro".
- `processar.py`: processa o vídeo de uma câmera → `dados/<camera>/` (ocupacao.csv, eventos.csv,
  fotos/, progresso.json).
- Vídeos ficam em `videos/<pasta da câmera>/` (H1, H2, H3, AB1, AB2, C_Rampa, C_Esc); `processar_tudo.py` processa todas as prontas.
- Site Streamlit (`python -m streamlit run app.py`): páginas Vagas agora (aluno), Painel do guarda,
  Vídeos e câmeras (upload, horário de início, calibração por cliques, processar, importar zip
  do Kaggle), Testar imagem. Horário simulado com slider e reprodução ▶️.
- `intelpark3_vagas.ipynb`: Kaggle GPU — recebe config.zip do site, processa as 7 câmeras,
  gera dados.zip, gráficos e avaliação com gabarito manual (MAE dia × noite).
- `config/<camera>.json`: só a H 2 tem setores (capacidades 14/8/5 são ESTIMATIVAS a conferir).

## Achados dos testes
- Noite: brilho médio das imagens noturnas 79–100 × diurnas 104–129 (não separa) → período pelo
  relógio. CLAHE + gama não aumentou detecções; baixar a confiança 0,25 → 0,20 ajudou.
- Amostra H 2: detecções brutas do setor direito variavam 6–11; suavizado ficou 9–10.
- Um carro cruzando o corredor às 18:01 virou ENTRADA e não foi contado como vaga ocupada.

## Próximos passos
1. Calibrar as outras 6 câmeras (cada vaga em UMA só câmera; C Rampa e C Esc. se sobrepõem).
2. Marcar linhas de entrada/saída nas câmeras que veem portões.
3. Processar no Kaggle e importar; preencher o gabarito; escrever o relatório (ver ROTEIRO_RELATORIO.md).
