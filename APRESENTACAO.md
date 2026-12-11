# Roteiro da apresentação

Versão para o grupo ler, comentar e dividir as falas: [Roteiro da apresentação (Claude Docs)](https://claude.ai/artifact/9XsrYTN2sab1reUpf1qrf9).

Slides: artefato **Estacionamento Inteligente — apresentação** (link no Claude; dá para apresentar direto ou baixar em PowerPoint/PDF).
Imagens dos slides: pasta `slides/` (`fotos/` = imagens tiradas dos vídeos; `site_*.png` = telas do site; gráficos `.png`).

Tempo total: cerca de 13 minutos (17 slides). Cada slide abaixo tem o que falar; o mesmo texto está nas notas do apresentador.

Grupo: Leticia Barcellos (slides 1–8) e Mateus Vargas (slides 9–17). Item para preencher antes: erro médio do acerto (slide Resultados, depois da planilha de contagem).

## 1. Estacionamento Inteligente  (0:20)
Boa noite. Nosso projeto é o Estacionamento Inteligente. A ideia é simples: o SENAI já tem câmeras nos estacionamentos. Em vez de instalar sensores, usamos um modelo de inteligência artificial que olha essas câmeras e diz quantas vagas estão livres, para o aluno e para o guarda.

## 2. À noite, ninguém sabe onde há vaga  (0:40)
Às 19h o estacionamento lota. Quem chega roda procurando vaga e o guarda não enxerga o todo. Contamos no local: são 170 vagas em três áreas, e já existem sete câmeras gravando. Um detalhe importante: o piso é de paver e quase não tem vaga pintada, então não dá para olhar vaga por vaga. Isso guiou a nossa solução.

## 3. As câmeras viram sensores de vaga  (0:40)
A solução: usar as câmeras como sensores. Um modelo de IA conta os carros parados em cada fileira e o site mostra o resultado. No meio, o mapa do campus: cada área pintada pela ocupação, com o número de vagas livres; verde tem vaga, laranja tem poucas, vermelho está quase lotado. À direita, o que o guarda vê: as sete câmeras no mesmo horário, cada uma com as fileiras pintadas e as vagas livres.

## 4. Da imagem da câmera à vaga livre  (1:00)
São três passos. Primeiro a câmera: basta uma imagem a cada três segundos, porque carro estacionado não se mexe. Segundo, o YOLO26 encontra cada veículo; cada caixa amarela é um carro, com a confiança do modelo. Terceiro, desenhamos as fileiras de vagas e contamos quantos carros parados há em cada uma; vagas livres é a capacidade menos esses carros. Embaixo, três detalhes: o rastreador ByteTrack segue cada carro, só conta quem está parado há 10 segundos, e a contagem é suavizada em 2 minutos para não aparecer vaga que não existe.

## 5. O mesmo YOLO do professor, usado de outro jeito  (1:00)
Partimos do código do professor. O intelpark1 usa o YOLO26 versão L e conta os carros dentro de uma área única da imagem. O intelpark2 conta quem cruza uma linha. Usamos o mesmo modelo, o YOLO26 pré-treinado no COCO, mas na versão S, menor, porque ela roda no notebook, sem placa de vídeo, a uma imagem a cada três segundos por câmera. Não retreinamos o modelo: o que mudamos foi tudo em volta dele. Em vez de uma área única, 17 fileiras com capacidade; em vez de contar carros, contar vagas livres; e só conta carro parado. A ideia da linha do professor também está no sistema, no portão da área A/B.

## 6. Mesma imagem, duas respostas  (0:30)
Aqui fica clara a diferença. À esquerda, a abordagem de área única: o modelo acha 25 veículos, mas isso não responde a pergunta do motorista. À direita, a mesma imagem com as fileiras: 3 vagas livres de 28, e dá para saber onde, duas na fileira da direita e uma no fundo. As cores seguem o site: vermelho cheio, amarelo quase cheio, verde com vaga.

## 7. Cada ajuste veio de um problema visto nos testes  (1:00)
Este slide mostra a adaptação ao contexto. Cada linha é um problema que vimos nas gravações e o que mudamos por causa dele. Destaco dois. O primeiro: achamos que precisaríamos realçar a imagem à noite, mas o brilho das imagens noturnas é quase igual ao do dia, por causa dos postes. O realce não ajudou; o que funcionou foi decidir a noite pelo horário e baixar a confiança mínima. O segundo: um carro escondido atrás de outro some por alguns segundos e parecia abrir uma vaga. A suavização de dois minutos reduziu essas oscilações em cerca de quatro vezes.

## 8. Carro pequeno no fundo: recortar e ampliar  (0:30)
Um exemplo de adaptação que fez muita diferença. Na câmera C Escada, a fileira do fundo fica longe: os carros são pequenos e o modelo achava só três ou quatro. A solução foi recortar essa fileira, ampliar três vezes e rodar o modelo de novo só nesse pedaço. Passou para oito a onze carros, bem mais perto do que se vê na imagem. Testamos o mesmo na C Rampa e lá piorou, porque os carros já são grandes; então o zoom ficou só onde ajuda.

## 9. O mesmo sistema funciona nas 24 horas  (0:40)
O professor pediu dia e noite. Processamos as 24 horas da câmera H 3. À esquerda, a mesma câmera às 10 da manhã e às 8 da noite, com a mesma configuração. O gráfico mostra o dia inteiro: de madrugada quase vazio, enche às 8, cai no almoço e o pico é às 20 horas, com 75%. A curva bate com a rotina do SENAI, o que mostra que a detecção se comporta de forma coerente nas duas condições de luz.

## 10. 24 horas da H 3 em 40 segundos  (0:40)
Vídeo `slides/timelapse_h3.mp4` (toca sozinho no slide; refazer com `python gerar_timelapse.py`).
Este vídeo mostra a validação das vagas funcionando o dia inteiro, de madrugada até as 22 horas, na câmera H 3. Cada segundo é cerca de meia hora. Reparem: cada carro parado ganha uma caixa vermelha do YOLO, a fileira muda de cor conforme enche, o número de vagas livres à direita acompanha, e embaixo a curva do dia vai sendo desenhada. De manhã enche, no almoço esvazia, à noite enche de novo, e o sistema acompanha mesmo com a troca de luz do dia para a noite.

## 11. Quem entra e quem sai da Área A/B  (0:40)
A ideia da linha veio do código do professor e de uma sugestão do grupo. Marcamos uma linha na entrada da área A/B, ao lado da placa de lotado. Quando a base do carro cruza a linha, o lado de dentro diz se foi entrada ou saída. Entre 18 e 19 horas o vídeo mostra seis passagens, e o sistema contou as seis. Achamos um caso em que o rastreador trocou o número do carro bem em cima da linha e contou uma saída e uma entrada; corrigimos com uma regra simples.

## 12. A linha conta quem passa, as câmeras conferem  (0:40)
Gráfico: `python gerar_grafico_portao.py` → `slides/controle_portao.png`.
Por que usar as duas contagens? A linha do portão conta cada carro que entra ou sai, mas se um carro entra por outro caminho, o número fica errado e não volta sozinho. As câmeras olham as fileiras e sabem quantos carros estão parados. No gráfico: em laranja o portão, em azul as câmeras. Primeiro, as duas se afastam, porque carros entram pelo fundo da área, onde não há linha. Às 18:16 a diferença passa de três carros por três minutos e as câmeras corrigem o portão. Depois disso as duas andam juntas. O guarda vê isso no painel.

## 13. Por que a Área H não tem linha  (0:40)
Imagem `slides/h1_acesso.jpg` (caminho de cada carro na H 1, 18h00–18h30).
Por que não colocamos a linha também na Área H? Olhamos o caminho de cada carro na câmera H 1. A Área H tem um único acesso para fora, e ele fica bem na borda de cima da imagem: a rua de onde os carros vêm já está fora do quadro. O carro aparece entrando pelo canto e logo vira para as fileiras do fundo, então não há um lugar na imagem onde todo carro passe por uma linha. Com o sistema ao vivo seria igual, porque o problema é onde a câmera está apontada, não o modelo nem a gravação. A passagem da esquerda só liga os pátios da própria Área H, então não precisa de linha. Na A/B funciona porque o portão fica no meio da imagem e dá para ver o carro chegando, cruzando e seguindo. Na Área C acontece algo parecido: a entrada fica atrás de bandeiras e postes. A solução é simples: uma câmera apontada para o portão de cada área; aí a mesma linha da A/B vale para as três.

## 14. Uma tela para o aluno, outra para o guarda  (0:30)
O resultado é um site com cara de produto. À esquerda, a tela do aluno, que poderia ficar num totem na entrada ou no celular. À direita, o painel do guarda: em cima os números gerais, depois "direcionar para", com as fileiras que têm vaga, e a tabela de todas as câmeras. Há também uma aba com as imagens das sete câmeras no mesmo horário e outra com o histórico. Agora vamos mostrar funcionando.

## 15. O que o sistema já processou  (0:40)
Em números: sete câmeras calibradas, dezessete fileiras e 170 vagas, quase doze horas de vídeo analisadas, mais de treze mil imagens. Guardamos nove situações que conferimos olhando a imagem, e a cada mudança rodamos de novo para garantir que continuam certas. O portão contou as seis passagens. [Preencher: erro médio por fileira e percentual de fileiras exatas, da planilha de contagem do grupo. Dizer quem contou.]

## 16. O que ainda falta para usar de verdade  (0:40)
Somos honestos sobre os limites. Em fileiras muito distantes ou encobertas o erro é de um ou dois carros. Algumas vagas não aparecem em nenhuma câmera e são estimadas pela taxa das que aparecem. Para virar um produto de verdade: ligar nas câmeras ao vivo, colocar uma câmera de frente para os portões da H e da C e treinar o modelo com imagens do próprio SENAI. O dia inteiro foi processado na H 3; nas outras câmeras testamos uma hora. O sistema é o mesmo, falta só rodar com as gravações completas.

## 17. Quem fez o quê  (0:40)
Mateus: fomos nós dois; a Leticia apresentou o problema, como o sistema funciona e o que mudamos no modelo; eu apresentei dia e noite, a linha do portão, o produto e os resultados. Os dois: obrigado, ficamos à disposição para perguntas.

## Demonstração no site (sem slide; só se der tempo)  (4:00)
Troque para o site. Siga a ordem: 1) Vagas agora: total, melhor opção, mapa; explique o "~" das vagas estimadas. 2) Painel do guarda: Direcionar para, bloco Portão da Área A/B, aba Câmeras com a linha azul na A/B 1, aba Histórico. 3) Configurar câmeras, Relógio do site: começar às 18:00 em 30× e voltar ao painel; os números mudam sozinhos. No fim, Voltar ao tempo real. 4) Detecção dos carros: Estac. H 2 ou C Esc., Iniciar; se estiver lento, modo Vídeo já anotado. Cerca de 4 minutos.

## Antes de entrar na sala
- Deixe o site aberto (`iniciar_site.bat`) e passe por todas as páginas uma vez.
- No projetor, use o **tema claro** do site (três pontinhos → Settings → Theme).
- Deixe a pasta `videos` no computador: o painel tira as imagens das câmeras dela.
- Plano B: grave a tela fazendo a demonstração uma vez (Windows: **Win + Alt + R**).
- Depois de ensaiar com 30× ou congelado, volte o relógio para o tempo real.

## Perguntas que o professor pode fazer
- **Por que a linha só na A/B?** Na H, o único acesso fica na borda da imagem da H 1: o carro entra pelo canto e vira para as fileiras, sem lugar para uma linha que todos cruzem; ao vivo seria igual, depende da posição da câmera (slide 13). Na C, a entrada da C Esc fica atrás de bandeiras e postes e quase não passou carro na hora gravada. Com uma câmera de frente para cada portão, a mesma linha vale nas três áreas.
- **Vocês usaram o mesmo YOLO?** Sim, YOLO26 pré-treinado no COCO, como o do professor; versão S em vez da L para rodar no notebook sem GPU. Não retreinamos: a adaptação está nas regras (fileiras, ponto de contato, filtro de parados, noite, suavização, zoom, linha).
- **Por que não vaga a vaga?** O piso de paver quase não tem vaga pintada e os carros se encobrem; por fileira com capacidade é mais estável.
- **Como sabem que está certo?** 9 situações conferidas na imagem que rodam a cada mudança (`python verificar.py`), as 6 passagens do portão conferidas no vídeo e a contagem manual do grupo (acerto).
- **Por que o dia inteiro só na H 3?** Por tempo: processar 24 h leva horas por câmera, e nas outras o horário da gravação precisa ser marcado à mão. O sistema é o mesmo.
- **Funciona ao vivo?** O sistema lê vídeo; trocar a gravação pelo endereço da câmera (RTSP) é o próximo passo. Uma imagem a cada 3 s por câmera cabe num computador comum.
