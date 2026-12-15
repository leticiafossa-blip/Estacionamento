# Roteiro da apresentação

Versão para o grupo ler, comentar e dividir as falas: [Roteiro da apresentação (Claude Docs)](https://claude.ai/artifact/9XsrYTN2sab1reUpf1qrf9).

Slides: artefato **Estacionamento Inteligente — apresentação** (link no Claude; dá para apresentar direto ou baixar em PowerPoint/PDF).
Imagens dos slides: pasta `slides/` (`fotos/` = imagens tiradas dos vídeos; `site_*.png` = telas do site; gráficos `.png`).

Tempo total: cerca de 5 minutos (13 slides). Cada slide abaixo tem o que falar; o mesmo texto está nas notas do apresentador.

Grupo: Leticia Barcellos (slides 1–6) e Mateus Vargas (slides 7–13). Erro médio do acerto (slide 11): 0,9 carro por fileira, em 34 fileiras de 14 fotos (planilha avaliacao/planilha_contagem.csv).

## 1. IntelPark  (0:15)
Boa noite, pessoal. Eu sou a Leticia, e esse é o Mateus. Vamos mostrar o IntelPark, o caminho que o nosso grupo seguiu no projeto do estacionamento.

## 2. À noite, ninguém sabe onde há vaga  (0:20)
Dois detalhes guiaram o nosso trabalho. A gente contou as vagas uma a uma no local: são 170, em três áreas. Mas, como o chão quase não tem vaga pintada, a câmera não tem como marcar cada vaga. Então o sistema olha a fileira: conta os carros parados nela e compara com quantas vagas ela tem.

## 3. Da imagem da câmera à vaga livre  (0:25)
O sistema funciona assim: a cada três segundos ele pega uma foto de cada câmera, o YOLO acha os carros, e o sistema conta quantos estão parados em cada fileira. As vagas da fileira menos os carros parados dá as vagas livres.

## 4. Mesma imagem, duas respostas  (0:25)
Partimos do código do professor, com o mesmo YOLO, e o que acrescentamos foram as fileiras. Na mesma foto: contando a área toda, são 25 veículos. Com as fileiras, dá para ver que sobram 3 vagas de 28, e onde elas estão.

## 5. Carro pequeno no fundo: recortar e ampliar  (0:20)
Um ajuste que fez diferença: na fileira do fundo, os carros aparecem pequenos e o modelo achava só três ou quatro. Recortando e aumentando esse pedaço, ele passou a achar de oito a onze.

## 6. 24 horas da H 3 em 40 segundos  (0:45)
Vídeo `slides/timelapse_h3.mp4` (toca sozinho no slide; refazer com `python gerar_timelapse.py`).
E o sistema funciona de dia e de noite. Esse vídeo mostra as 24 horas de uma câmera em 40 segundos: de manhã enche, no almoço esvazia, e o pico é às oito da noite. Agora o Mateus continua.

## 7. Quem entra e quem sai da Área A/B  (0:20)
Obrigado, Leticia. Também usamos a linha do código do professor, na entrada da área A/B. Entre seis e sete da noite passaram seis carros por ali, e o sistema contou os seis.

## 8. A linha conta quem passa, as câmeras conferem  (0:20)
A linha e as câmeras se ajudam. Se um carro entra por outro lugar, a linha erra; as câmeras veem os carros parados e corrigem esse número, como aconteceu às 18:16.

## 9. Por que a Área H não tem linha  (0:20)
Na área H a gente não colocou linha porque a entrada fica na borda da imagem: o carro aparece no canto e já vira para as vagas. Para ter linha lá, seria preciso uma câmera virada para a entrada.

## 10. Uma tela para o aluno, outra para o guarda  (0:15)
No final, tudo vira um site. O aluno vê quantas vagas tem, qual área é a melhor e o mapa. O guarda vê o mapa e as sete câmeras ao mesmo tempo. Cada um entra com o seu login, e o aluno só vê números: as imagens das câmeras, que mostram pessoas e placas, ficam só com o guarda e a administração.

## 11. O que o sistema já processou  (0:20)
Processamos as sete câmeras, quase doze horas de vídeo. Conferimos nove situações na imagem e as seis passagens da linha. E contamos os carros em 14 fotos, uma de cada câmera às 18h04 e às 18h34: o sistema errou em média menos de 1 carro por fileira. Metade das fileiras deu exato. O pior caso foi a H 3 à noite, onde os carros do fundo ficam escondidos.

## 12. O sistema funciona, e dá para ir além  (0:15)
O sistema já funciona do jeito que está: lê as gravações e mostra as vagas. Aqui mostramos como ele pode crescer, se o SENAI quiser usar: ligar direto nas câmeras ao vivo, ter uma câmera de frente para cada entrada e rodar o dia inteiro em todas. Nada disso muda o que já está pronto.

## 13. Quem fez o quê  (0:15)
Mateus: "Eu fiz o levantamento das vagas, a Leticia cuidou do visual do site, e a validação e as decisões, como a linha do portão, a gente fez junto." Os dois: "Obrigado! Se tiverem perguntas, a gente responde."

## Demonstração no site (sem slide; só se der tempo)  (4:00)
Troque para o site. Siga a ordem: 1) Vagas agora: total, melhor opção, mapa; explique o "~" das vagas estimadas. 2) Painel do guarda: Direcionar para, bloco Portão da Área A/B, aba Câmeras com a linha azul na A/B 1, aba Histórico. 3) Configurar câmeras, Relógio do site: começar às 18:00 em 30× e voltar ao painel; os números mudam sozinhos. No fim, Voltar ao tempo real. 4) Detecção dos carros: Estac. H 2 ou C Esc., Iniciar; se estiver lento, modo Vídeo já anotado. Cerca de 4 minutos.

## Antes de entrar na sala
- Deixe o site aberto (`iniciar_site.bat`) e passe por todas as páginas uma vez.
- No projetor, use o **tema claro** do site (três pontinhos → Settings → Theme).
- Deixe a pasta `videos` no computador: o painel tira as imagens das câmeras dela.
- Plano B: grave a tela fazendo a demonstração uma vez (Windows: **Win + Alt + R**).
- Depois de ensaiar com 30× ou congelado, volte o relógio para o tempo real.

## Perguntas que o professor pode fazer
- **Vocês usaram o mesmo YOLO?** Sim, o mesmo YOLO26 do professor, só que numa versão menor, para rodar no notebook sem placa de vídeo. A gente não treinou o modelo de novo. O que mudou foram as regras em volta dele: as fileiras, só contar carro parado, o ajuste para a noite, a média de 2 minutos, o zoom e a linha.
- **Por que o sistema olha a fileira e não cada vaga?** As vagas nós contamos uma a uma no local. Mas na imagem não dá para marcar cada vaga: o chão é de paver, quase sem pintura, e os carros ficam escondidos uns atrás dos outros. Então o sistema conta os carros de cada fileira e compara com quantas vagas ela tem; assim o número fica bem mais estável.
- **Como sabem que está certo?** De três jeitos. Separamos nove situações e conferimos olhando a imagem, e toda vez que mudamos algo elas rodam de novo. Conferimos no vídeo as seis passagens pela linha. E contamos os carros nas fotos na mão e comparamos com o sistema (o erro médio está no slide 11).
- **Por que a linha só na A/B?** Na área H, a entrada fica bem na borda da imagem: o carro aparece no canto e já vira para as vagas, então não tem um ponto por onde todos passam. Ao vivo seria igual, porque o problema é a posição da câmera. Na C, a entrada fica atrás de bandeiras e postes. Com uma câmera virada para cada entrada, a mesma linha funcionaria nas três áreas.
- **Funciona ao vivo?** Hoje ele lê os vídeos gravados e já funciona assim. Para ficar ao vivo, bastaria trocar o arquivo de vídeo pelo endereço da câmera; o resto do sistema é o mesmo. Uma foto a cada 3 segundos por câmera roda num computador comum.
- **Por que o dia inteiro só na H 3?** Por tempo: rodar 24 horas leva algumas horas por câmera, e nas outras o horário da gravação teria que ser marcado à mão. Escolhemos a H 3 para mostrar o dia e a noite; nas outras testamos das 18h às 19h. O sistema é o mesmo: com as gravações completas, ele roda igual, sem mudar nada.
- **E as vagas que nenhuma câmera vê?** O sistema estima usando a mesma ocupação das vagas que aparecem naquela área. Por isso o site mostra um "~" antes do total, para deixar claro que é aproximado.
