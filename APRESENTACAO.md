# Roteiro da apresentação

Versão para o grupo ler, comentar e dividir as falas: [Roteiro da apresentação (Claude Docs)](https://claude.ai/artifact/9XsrYTN2sab1reUpf1qrf9).

Slides: artefato **Estacionamento Inteligente — apresentação** (link no Claude; dá para apresentar direto ou baixar em PowerPoint/PDF).
Imagens dos slides: pasta `slides/` (`fotos/` = imagens tiradas dos vídeos; `site_*.png` = telas do site; gráficos `.png`).

Tempo total: cerca de 13 minutos (17 slides). Cada slide abaixo tem o que falar; o mesmo texto está nas notas do apresentador.

Grupo: Leticia Barcellos (slides 1–8) e Mateus Vargas (slides 9–17). Item para preencher antes: erro médio do acerto (slide Resultados, depois da planilha de contagem).

## 1. Estacionamento Inteligente  (0:20)
Boa noite, pessoal. Eu sou a Leticia, e esse é o Mateus. Nosso projeto é o Estacionamento Inteligente. A ideia é bem simples: o SENAI já tem câmeras no estacionamento. A gente usou essas câmeras, junto com uma inteligência artificial, para descobrir quantas vagas estão livres, sem instalar nenhum sensor novo.

## 2. À noite, ninguém sabe onde há vaga  (0:40)
Quem estuda à noite aqui conhece essa cena: às sete horas o estacionamento lota, e a gente fica dando voltas atrás de vaga. Às vezes chega atrasado na aula por causa disso. E o guarda também não consegue ajudar muito, porque ele só enxerga o pedaço que está na frente dele. A gente foi lá e contou: são 170 vagas, em três áreas. A H tem 90, a A/B tem 32 e a C tem 48. E já existem sete câmeras gravando tudo isso. Um detalhe importante: o chão é de paver, quase não tem vaga pintada. Então não dava para contar vaga por vaga, e isso mudou o jeito que a gente resolveu o problema.

## 3. As câmeras viram sensores de vaga  (0:40)
Então a nossa ideia foi transformar as câmeras em sensores de vaga. A inteligência artificial olha a imagem, conta os carros parados em cada fileira, e o site mostra quantas vagas sobram. No meio vocês veem o mapa do campus: verde quer dizer que tem vaga, laranja que tem pouca e vermelho que está quase cheio. Do lado é a tela do guarda: as sete câmeras ao mesmo tempo, com cada fileira pintada da sua cor.

## 4. Da imagem da câmera à vaga livre  (1:00)
Funciona em três passos. Primeiro, a câmera: a gente pega uma foto a cada três segundos. Não precisa mais que isso, porque carro estacionado não sai andando. Segundo, o YOLO, que é o modelo de inteligência artificial, encontra os veículos na foto: carro, moto, ônibus e caminhão. Terceiro, a gente desenhou as fileiras de vagas na imagem e conta quantos carros tem em cada uma. A conta é simples: as vagas da fileira menos os carros que estão nela dá as vagas livres. E tem três cuidados: o sistema acompanha cada carro, só conta quem está parado há pelo menos 10 segundos e faz uma média de 2 minutos, para o número não ficar pulando.

## 5. O mesmo YOLO do professor, usado de outro jeito  (1:00)
A gente não começou do zero: partimos do código que o professor passou. Um dos exemplos conta os carros dentro de uma área da imagem; o outro conta quem passa por uma linha. A gente usou o mesmo modelo, o YOLO26, só que numa versão menor, que roda no notebook sem placa de vídeo. E não treinamos o modelo de novo. O que a gente mudou foi tudo em volta dele: em vez de uma área só, 17 fileiras, cada uma com o seu número de vagas; em vez de contar carros, a gente conta vagas livres; e só vale carro parado. A linha do professor também está no sistema, na entrada da área A/B.

## 6. Mesma imagem, duas respostas  (0:30)
Aqui dá para ver bem a diferença. É a mesma foto dos dois lados. À esquerda, do jeito do exemplo, o modelo diz: 25 veículos. Está certo, mas isso não ajuda quem está procurando vaga. À direita, com as fileiras: 3 vagas livres de 28, duas na fileira da direita e uma lá no fundo. Isso sim o motorista consegue usar.

## 7. Cada ajuste veio de um problema visto nos testes  (1:00)
Tudo o que a gente mudou veio de um problema que apareceu nos testes. Vou contar dois. O primeiro: a gente achou que ia precisar clarear a imagem à noite. Mas, por causa dos postes, a imagem da noite é quase tão clara quanto a do dia, e clarear não ajudou. O que funcionou foi usar o horário para saber se é noite e deixar o modelo um pouco menos exigente nesse horário. O segundo: quando um carro passa na frente de outro, o de trás some por uns segundos, e parecia que tinha aberto uma vaga. Com a média de dois minutos, esse sobe e desce caiu mais ou menos quatro vezes.

## 8. Carro pequeno no fundo: recortar e ampliar  (0:30)
Esse foi um problema bem visível. Nessa câmera, a fileira do fundo fica longe, os carros aparecem pequenininhos, e o modelo só achava três ou quatro. Então a gente recorta só esse pedaço, aumenta três vezes e pede para o modelo olhar de novo. Aí ele achou de oito a onze carros. Na câmera da rampa isso piorou, porque lá os carros já aparecem grandes, então o zoom ficou só onde ajuda. Agora o Mateus continua.

## 9. O mesmo sistema funciona nas 24 horas  (0:40)
Obrigado, Leticia. O professor pediu para funcionar de dia e de noite. Então a gente rodou o sistema nas 24 horas de uma das câmeras, a H 3, sem mudar nada na configuração. Esse gráfico é o dia inteiro: de madrugada está quase vazio, às oito da manhã enche, no almoço esvazia um pouco, e o pico é às oito da noite, com 75% ocupado. É bem a rotina do SENAI. Ou seja: o sistema funciona tanto com a luz do dia quanto com a luz dos postes.

## 10. 24 horas da H 3 em 40 segundos  (0:40)
Vídeo `slides/timelapse_h3.mp4` (toca sozinho no slide; refazer com `python gerar_timelapse.py`).
E esse vídeo mostra esse mesmo dia, as 24 horas, em 40 segundos. Cada segundo é mais ou menos meia hora. Reparem: cada carro parado ganha um quadrado vermelho, a fileira muda de cor conforme vai enchendo, o número de vagas livres do lado vai mudando, e embaixo o gráfico vai se desenhando. Dá para ver a manhã enchendo, o almoço esvaziando e a noite enchendo de novo, com a troca de luz no meio.

## 11. Quem entra e quem sai da Área A/B  (0:40)
Agora a linha, que também veio do código do professor. A gente marcou uma linha na entrada da área A/B, do lado da placa de lotado. Quando um carro passa por ela, o sistema sabe se ele entrou ou saiu pelo lado para onde ele foi. Entre seis e sete da noite passaram seis carros por ali, e o sistema contou os seis. Teve um caso em que ele se confundiu e contou uma saída e uma entrada para o mesmo carro. A gente resolveu com uma regra simples: se isso acontece em até três segundos, conta como um carro só.

## 12. A linha conta quem passa, as câmeras conferem  (0:40)
Por que usar a linha e as câmeras juntas? A linha conta quem entra e quem sai. Mas, se um carro entra por outro lugar, ela erra, e esse erro fica lá para sempre. As câmeras não têm esse problema, porque elas olham as fileiras e veem quantos carros estão parados. No gráfico, as duas começam a se separar, porque entraram carros pelo fundo, onde não tem linha. Às 18:16 a diferença passou de três carros por três minutos seguidos, e as câmeras corrigiram o número da linha. Depois disso, as duas andam juntas.

## 13. Por que a Área H não tem linha  (0:40)
E por que não tem linha na área H? Essas linhas amarelas são o caminho de cada carro. A entrada da área H fica bem na borda de cima da imagem: a rua de onde os carros vêm já está fora da câmera. O carro aparece no canto e já vira para as vagas. Não existe um ponto por onde todos passam, então não tem onde colocar a linha. E isso não muda se for ao vivo, porque o problema é onde a câmera está, não o modelo. Na A/B funciona porque a entrada aparece no meio da imagem. A solução seria uma câmera virada para a entrada de cada área. Na área C acontece algo parecido: a entrada fica atrás de bandeiras e postes.

## 14. Uma tela para o aluno, outra para o guarda  (0:30)
No final, tudo isso vira um site. À esquerda, a tela do aluno, que daria para colocar numa TV na entrada ou abrir no celular: quantas vagas livres tem, qual a melhor opção e o mapa. Ela se atualiza sozinha a cada 10 segundos. À direita, o painel do guarda: para onde mandar o motorista, as sete câmeras, a entrada da A/B e o histórico do dia.

## 15. O que o sistema já processou  (0:40)
Em números: sete câmeras, dezessete fileiras, as 170 vagas, quase doze horas de vídeo e mais de treze mil fotos analisadas. A gente separou nove situações e conferiu olhando a imagem. Toda vez que mudávamos alguma coisa, rodávamos de novo para ver se continuavam certas. A linha contou as seis passagens. E, para medir o acerto, a gente contou os carros nas fotos na mão e comparou com o sistema: o erro médio foi de [preencher] carro por fileira.

## 16. O que ainda falta para usar de verdade  (0:40)
Claro que ainda não está perfeito. Nas fileiras muito longe ou escondidas, o sistema erra um ou dois carros. E algumas vagas nenhuma câmera enxerga; essas a gente estima pela ocupação das que aparecem. Para virar um produto de verdade, os próximos passos são: ligar nas câmeras ao vivo, colocar uma câmera virada para as entradas da H e da C e treinar o modelo com fotos do próprio SENAI. O dia inteiro a gente rodou só na H 3; nas outras câmeras testamos uma hora. O sistema é o mesmo, só falta rodar com as gravações completas.

## 17. Quem apresentou  (0:40)
Mateus: "Esse trabalho foi feito por nós dois. A Leticia apresentou o problema e como o sistema funciona, e eu apresentei o dia e a noite, a linha, o site e os resultados." Os dois: "Obrigado! Se tiverem perguntas, a gente responde."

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
- **Por que não contar vaga a vaga?** Porque o chão é de paver e quase não tem vaga pintada. E os carros ficam escondidos uns atrás dos outros. Contando por fileira, o número fica bem mais estável.
- **Como sabem que está certo?** De três jeitos. Separamos nove situações e conferimos olhando a imagem, e toda vez que mudamos algo elas rodam de novo. Conferimos no vídeo as seis passagens pela linha. E contamos os carros nas fotos na mão e comparamos com o sistema (o erro médio está no slide 15).
- **Por que a linha só na A/B?** Na área H, a entrada fica bem na borda da imagem: o carro aparece no canto e já vira para as vagas, então não tem um ponto por onde todos passam. Ao vivo seria igual, porque o problema é a posição da câmera. Na C, a entrada fica atrás de bandeiras e postes. Com uma câmera virada para cada entrada, a mesma linha funcionaria nas três áreas.
- **Funciona ao vivo?** Hoje ele lê os vídeos gravados. Para ficar ao vivo, é trocar o vídeo pelo endereço da câmera, e esse é o próximo passo. Uma foto a cada 3 segundos por câmera roda num computador comum.
- **Por que o dia inteiro só na H 3?** Por falta de tempo: rodar 24 horas leva algumas horas por câmera, e nas outras o horário da gravação teria que ser marcado à mão. Escolhemos a H 3 para mostrar o dia e a noite; nas outras testamos das 18h às 19h. O sistema é o mesmo, só falta rodar com as gravações completas.
- **E as vagas que nenhuma câmera vê?** A gente estima usando a mesma ocupação das vagas que aparecem naquela área. Por isso o site mostra um "~" antes do total, para deixar claro que é aproximado.
