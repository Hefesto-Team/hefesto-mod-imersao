# Mudanças

## Na próxima versão

- O universal liga o Som baixinho: só o som do jogo no alto-falante de cada controle que sente, no menor entre o
  nível próprio dele (25 %, o primeiro degrau) e o Volume do cartão, pelo `alto_falante.ligar` da porta (a permissão `escrever:alto_falante` é nova: a extensão pede o
  «sim» de novo ao atualizar). O Volume do cartão segue nascendo em 100 % e vale para os efeitos de som da
  extensão; o Som baixinho nunca passa dele, e o Volume em 0 % o cala. O controle calado, o canal «Alto-falante» desligado e a
  receita do jogo no lugar do universal soltam o pedido.
- A janela diz a conexão de cada controle e o efeito que tocou: o cartão de cada controle leva «· USB» ou «· BT»
  depois da cor (o transporte vem da `controles.lista` da porta, cabo e rádio na mesma mesa), e cada escrita leva o
  nome do efeito (`efeito`, o rótulo que a receita dá a ele ou à entrada que escolhe o tipo dele) para a faixa do
  alto dizer «Coração» ou «Golpe com lado» e não só «Vibração fina» ou «Motores». O Hefesto de antes ignora o
  campo: a janela segue dizendo o canal.
- A troca de receita solta o que a nova não lê: do universal para uma receita sem microfone nem movimento, a
  extensão desassina os dois, e a captura do microfone deixa de ficar aberta para nada; quando o universal volta,
  assina de novo. Antes só saía o tópico cuja chave a janela desligava. O que a receita lê, a conexão e o
  `perfil.jogo` ficam, e a tela que se pediu para ver segue assinada.
- O README diz o estado de hoje (em uso desde a 0.5.6, de um a quatro controles, o Python 3.10 que pede) e o
  `pyproject.toml` repete a versão do manifesto, com uma prova que reprova se uma das duas andar sozinha. A
  tabela do formato marca como reservado o que o motor não lê (`janela`, `confere`) e ganha a entrada `escolha`. O
  processo confere o Python antes de importar o resto: com um menor que o 3.10, sai com o código 2 e uma linha no
  diário, em vez de cair no import e a janela mostrar só «Caiu N vezes seguidas». Saem o `agora` da busca das
  receitas e o `para_todos`, que nada pedia.
- Com o «Ajuste» em «Sempre o universal», a faixa do alto da janela ganha a linha «Ajuste do jogo» com a
  receita que o jogo aberto tem: a de quem joga, pelo nome do arquivo; a estudada e a da comunidade, pela origem
  («Receita estudada», «Receita da comunidade»). Quem escolheu o universal vê o que deixou de fora, e trocar para
  «Automático» a faz valer. Sem receita do jogo, ou em «Automático», a linha não aparece.
- A receita escrita à mão com um item do tipo errado (uma lista onde vai um texto, um objeto onde vai uma
  chave) se recusa com a linha, como as outras, em vez de derrubar a extensão ao nascer; a chave do jogo, o id e
  a cor com uma quebra de linha no fim se recusam (antes, a receita entrava e nunca casava com o jogo), e o
  motivo que a porta devolve com quebra de linha no fim deixa de ir para o diário e a janela, e o
  gatilho «desliga» não aceita `tipo`. A resposta que a rede corta no meio conta como falha da busca das
  receitas, com a espera de sempre.
- O índice das receitas da comunidade traz a data em que foi assinado, e a extensão recusa o índice sem ela ou
  mais velho que o guardado: a assinatura velha, que segue boa, já não traz de volta a receita que o índice novo
  retirou. O campo `anticheat` sai do índice e da extensão: o aviso é um só, o do Hefesto na chave «Memória
  neste jogo». O CI do repositório das receitas passa a assinar só num job do ramo principal, com a extensão
  baixada num commit fixo, e o validador recusa todo arquivo fora de `steam/` e dos conhecidos.
- A busca das receitas da comunidade recua quando falha: depois de uma falha, no índice ou na receita do jogo,
  espera 1 h, depois 6 h e por fim um dia sem ir à rede, com uma linha no diário por espera, e a busca que dá
  certo zera a espera. Em «Sempre o universal» a extensão não busca nem diz à rede qual jogo está aberto. O jogo
  que abre durante a busca do anterior ganha a busca dele ao fim dela, e o índice guardado que não fecha a
  assinatura deixa de apagar a receita já baixada.
- A chave «Memória neste jogo» só aparece no cartão «O que ele escuta» quando a receita que vale lê a memória ou
  quando a chave já está ligada no jogo aberto, para o leitor que entra na frente do jogo não ficar sem onde desligar.
  Sem ajuste que leia a memória, quem abre um jogo online não vê a chave.
- A receita que lê a memória do jogo ou uma região da tela passa a assinar na língua do Hefesto: a leitura
  vai com o endereço e a faixa do `buildid`, a região com a cor, e uma recusa da assinatura vai ao diário uma vez
  por receita, sem derrubar os outros tópicos nem a extensão ao nascer. O formato pede a `cor` da região e
  aceita o `hz` da leitura; a leitura tem até 7 `saltos`. O tópico `bateria`, que nenhuma receita lê e a extensão
  não assina, sai do formato: a receita que o pede é recusada com a linha.
- No Minecraft Dungeons II o R2 passa a ter a resistência de arco ao puxar enquanto o jogo está aberto, em
  cada controle: o impacto do golpe toca por cima e, ao acabar, o arco volta. A opção «R2 ao puxar», no
  cartão «Impacto nos gatilhos», escolhe o efeito (a lista dos gatilhos e «Solto», que deixa o gatilho
  livre); nasce em «Arco». A chave do cartão desligada solta o arco junto com o impacto.
- O gatilho de um efeito que vale enquanto a regra vale se renova a cada 2,5 s e sai com prazo, para a
  porta não o soltar; ao acabar, o gatilho volta ao que o perfil diz na hora.
- O efeito que vale enquanto a regra vale alcança também o controle que liga, volta ou troca de número
  depois do início.
- O impacto, o susto e a luz que caem no teto de efeitos do controle não se perdem: saem logo que há
  vaga, em cada controle. O que a porta recusa por outro motivo se tenta de novo só a cada 2,5 s, e
  o diário diz a recusa uma vez por efeito, com o motivo «teto» quando foi o teto.
- A luz do dano volta à cor de antes quando o efeito acaba, e o dano seguinte, com a mesma cor, pisca
  de novo: a luz e o impacto no gatilho saem com o prazo do efeito, e o Hefesto que devolve o que
  havia o faz sozinho. O impacto já não apaga o gatilho do perfil ao terminar quando o Hefesto o
  devolve.
- Sem jogo aberto, a extensão deixa o processador em paz: o laço dorme até acontecer algo (um evento, uma
  mudança na janela ou a renovação do som no corpo) e volta aos 60 por segundo com um jogo em cena, em
  qualquer controle. A escolha da receita não relê as receitas que não mudaram no disco.
- A extensão que perde uma tarefa interna (as seis do processo, a busca das receitas e a resposta do «Testar») não
  fica de pé sem tocar: ela sai com o erro no diário, e o Hefesto a sobe de novo. Uma linha enorme da porta ou um estilo torto no arquivo de opções não a
  derrubam.
- O sentido que a receita lê guarda a leitura de cada controle. Com dois a quatro controles, o nível
  de um não apaga o do outro (a regra vale pelo maior), o evento com limiar dispara uma borda só, a de
  quem cruzou, e dois golpes no mesmo tique, um de cada controle, chegam aos dois. O controle que sai
  leva a leitura dele.
- A regra «para quem levou» sobre um nível de cada controle (o R2, por exemplo) vai a quem cumpre a
  condição: com dois a quatro controles, o efeito sai só em quem segura o R2, e o controle que solta,
  ou sai, perde o dele sem tirar o dos outros. Sobre um nível sem controle (o som do jogo, a cena), o
  «para quem levou» segue recusado com a linha.

## 0.5.6 (16/11/2026)

- A janela perde a coluna «Agora»: no alto, uma faixa diz se a extensão está tocando, com o nome do
  jogo, calada, com o motivo (a Intensidade em zero, nenhum controle que sente, ou a frase da porta
  que recusa cada um), ou esperando um jogo, e as linhas dizem o estilo, o ajuste que vale, quem
  sente, quem não recebe nada e, só no Terror, a tensão da cena em palavras (Calma, Atenta, Tensa,
  Pânico). Saem o nível de 0 a 10 e a curva do clima.
- Três abas: Sentir (o Ajuste, o Estilo e a Intensidade; cada sentido com o medidor do que ele lê
  agora; os canais do controle), Efeitos (um cartão por efeito, com o «Testar» no pé; os do Terror
  marcados) e Controles (um cartão por controle, pela cor do plástico).
- A «Receita» vira o «Ajuste», em «Automático» ou «Sempre o universal»; a escolha de antes vira a
  de mesmo sentido. Saem «O golpe vai para» (o golpe vai a quem levou) e «Procurar receitas» (o
  índice da comunidade segue baixando sozinho a cada jogo que abre).
- A resposta do «Testar» leva o nome do plástico de cada controle.
- Pede o Hefesto que conhece o `cartao` das ações, a `marca` das opções e a `situacao` e as
  `leituras` do estado.

As versões anteriores estão no histórico do git.
