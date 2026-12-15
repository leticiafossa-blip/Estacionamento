# IntelPark: entrega final (15/12/2026)

Trabalho de Big Data, SENAI Blumenau, prof. Leonardo Vianna. Grupo: Leticia Barcellos e Mateus Vargas.

| Arquivo | O que é |
| --- | --- |
| `Apresentação - IntelPark.pdf` | Os 13 slides da apresentação |
| `Apresentação - IntelPark.pptx` | Os mesmos slides no PowerPoint, com as falas nas notas e o vídeo de 24 h da H 3 (slide 6) |
| `Roteiro - IntelPark.docx` | Roteiro de fala, checklist e perguntas que o professor pode fazer |
| `Relatório técnico - IntelPark.pdf` / `.docx` | Relatório técnico: demonstração, fluxo e armazenamento dos dados, técnicas de IA, imagens de entrada e resultados, indicadores, avaliação, limitações e decisões |
| `Dossiê - IntelPark.pdf` / `.docx` | Dossiê da aplicação: problema, como funciona, ajustes, telas, resultados, limitações, tecnologia e equipe |

O roteiro em texto também está em `../APRESENTACAO.md`, e as imagens dos slides em `../slides/`.
O acerto do sistema (erro médio de 0,9 carro por fileira) vem de `../avaliacao/planilha_contagem.csv`.

Para rodar o site: `python -m streamlit run app.py` (ou `iniciar_site.bat`). Os usuários são aluno, guarda e admin.
As senhas ficam só no computador do grupo; no projeto vai apenas a versão cifrada (`usuarios.json`).
