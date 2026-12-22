# Mudanças

## 0.6.3 (22/12/2026)

- A receita importada vale só com o Ajuste em «Sua receita», como a janela mostra: no «Automático» e no «Sempre o universal», ela fica de fora, e a receita estudada do jogo volta a valer.
- O resumo do minuto diz o canal de cada recusa («não tocou: corpo nativo 24»), e a recusa do corpo e a do alto-falante deixam a frase da porta no diário uma vez por motivo. A recusa da seção do controle se chama «secao», e não «nao_escreveu».
- As trilhas dizem o que age de fato: a do jogo age sempre que o Hefesto confirma o jogo nativo e a chave dele está ligada, com qualquer receita, e a universal age só quando o universal é a receita que vale. Com a receita do jogo, a estudada ou a sua, a universal fica em espera.

## 0.6.2 (21/12/2026)

- O Kena: Bridge of Spirits ganha receita: mirar com o L2 põe o arco no R2, a corda estica no fim do puxão e o disparo estala ao soltar.
- O cartão «Arco» traz o L2 ao mirar, a força e o tipo da corda esticada e o disparo.
- A receita lê a `ponte`: o valor que o HefestoPonte, dentro do jogo, escreve na caixa postal do prefixo.
- O HefestoPonte, o instalador dele e o caçador de cadeias moram em `ponte-ue4ss/`.
- O manifesto declara o carregador `ue4ss`, que entra só com a «Memória neste jogo» ligada.
- A expressão da receita ganha `bit(valor, n)`: o booleano guardado num bit sai da memória sem a ponte, e o caçador de cadeias o monta sozinho.
- No jogo que o Hefesto confirma nativo do DualSense e que não tem receita, o «Automático» usa a `receitas/complementar.json`: sem impacto nos gatilhos e sem Som no corpo por cima da háptica do jogo; a luz do dano fica em todo estilo, e o coração e o susto no alto-falante, só no Terror.
- A ponte UE4SS entra leve: sem o console gráfico do UE4SS (e os ouvintes dele em todo objeto criado), sem o despejo de falha, sem os ganchos que ela não usa e só com o HefestoPonte no `mods.txt`; os mods de desenvolvedor do pacote não entram. O `--remover` tira também a pasta `LogicMods` vazia.
- A descoberta da ponte não pesa o quadro: trabalha em fatias de 1 ms por volta, para sozinha em 10 minutos ou depois de achar a vida, e o laço normal procura o controle uma vez em vez de a cada volta.
- A descoberta abre as estruturas e os arranjos dos componentes do personagem (`comp:Resources.Vida.Atual`) e anota como vida o número que cai junto com o sinal de dano. O índice de arranjo é conferido com o tamanho antes de ler, porque o UE4SS v3.0.1 cresce o arranjo do jogo quando se lê além do fim.
- Nenhum erro da descoberta da ponte some: o campo que não se deixa ler vira uma linha `erro` com o lugar, a volta pula só ele e segue até os componentes, o erro que derruba o passo sai no `UE4SS.log`, e o personagem só conta como visto quando a volta inteira acaba. A cadeia do motor que não se deixa ler e o objeto que dá erro ao ser seguido também viram linha `erro` sem parar a volta, e o arquivo da descoberta ou da sonda que não abre sai no `UE4SS.log`.
- A descoberta da ponte não toma mais o sinal de dano por vida: a trilha de uma timeline, as curvas, os timers e o quadro do UberGraph ficam de fora, a queda de quem acabou de subir não conta, a que volta ao de antes na janela deixa de contar, e a vida só encerra a busca depois de ficar caída. O `HitPoints` segue candidato a vida.
- A descoberta da ponte segue os objetos do personagem de forma genérica, até dois saltos e uma vez por endereço: os componentes, o `PlayerState`, o `Controller` e os arranjos de objetos; o que não é do mundo do jogo fica de fora. A linha da vida traz o `caminho_do_mapa`, pronto para o mapa do jogo.
- A ponte ganha a sonda de bancada (`instalar-ponte.sh --sonda <Classe>:<Funcao>[:<Saida>]`): acha o objeto da classe que mora no personagem (e diz se teve de cair no primeiro do jogo), chama a função dele com os índices de 0 a 5 e anota no `Temp` do prefixo cada resultado que muda, para medir qual índice de um mapa é a vida; instalar sem `--sonda` a tira.
- A janela ganha os três selos no alto, Jogo, Memória e Universal: o selo Jogo é a chave do suporte próprio do jogo, a «Memória» sai da barra para o selo dela, e a Intensidade sobe para o lado dos selos. Pede o Hefesto 0.9.5.7.
- A receita importada mostra o nome do arquivo e «Fora de uso» enquanto o Ajuste não está em «Sua receita»; importar não muda o Ajuste.
- «Ver a tela» vira um cartão do que ele escuta, ligado pelo nome como os outros: os botões «Ver a tela» e «Parar de ver» saem, a leitura dele acende a figura enquanto a extensão vê, e trocar ou fechar o jogo o desliga.
- O cartão «Impacto nos gatilhos» perde o Estilo próprio: mostra o L2 e o R2 do estilo escolhido no alto da janela (ou o do jogo, em «Pelo jogo»), e o «Testar» toca esse mesmo par.
- No cartão de cada controle, a Força e o Volume viram deslizantes de 0 a 100 (passo 25) no lugar das fileiras de botões, e o cartão leva o jogador, que a janela usa para pintar a borda na cor do plástico; o nível que chega fora do passo vai ao mais perto.
- A luz do dano nasce na cor do jogador de cada controle, mais forte (o matiz dele na luz 0,65 e na saturação cheia), de P1 a P4, no lugar do vermelho fixo; o controle de quem escolheu uma cor segue nela. A entrada de cor aceita o padrão `jogador`, que a lista do Hefesto resolve pelo `luz_forte_do_jogador` de cada controle; sem ele, a luz sai branca. O aviso do limite no Don't Scream Together segue a mesma cor. Pede o Hefesto que entrega o `luz_forte_do_jogador`.

### Decidido por delegação em 20/12/2026, a validar

- A complementar aparece na faixa do alto como «Universal»: um rótulo próprio é texto novo na tela e espera o desenho.
- A sua receita sem chave de jogo vence a complementar, como vence o universal.
- Na complementar, a luz do dano e o lado na luz valem em todo estilo, e os Gatilhos que vibram (o motor, não o gatilho) seguem ligados.
- O par do gatilho segue o Estilo da janela pelos presentes: a extensão publica só o par do estilo que vale, e a janela mostra esse par (D-2112-O-PAR-DO-GATILHO-SEGUE-O-ESTILO-DA-JANELA-PELOS-PRESENTES).

## 0.6.1 (13/12/2026)

- Cada estilo de jogo tem o próprio efeito no L2 e no R2. A escolha de antes vale para todos até você mudar.
- Cada controle liga ou desliga o impacto nos gatilhos, do P1 ao P4.
- A receita do DON'T SCREAM TOGETHER avisa na luz e no tato quando a voz chega perto do limite, só no controle que o jogo escuta. Ela lê o nível do microfone e não grava nada.
- Você importa uma receita de um arquivo, e o «Ajuste» ganha «Sua receita».
- A luz que vale enquanto a regra vale se apaga na hora em que a regra acaba.
- O universal põe o som do jogo, baixinho, no alto-falante de cada controle, no volume do cartão dele.
- O cartão de cada controle diz se ele está no cabo ou no Bluetooth, e a faixa do alto diz o nome do efeito que tocou.
- O microfone deixa de ficar aberto quando a receita em uso não o lê.
- A extensão não usa a internet: a busca de receitas da comunidade volta quando o repositório delas abrir.
- Pede o Hefesto 0.9.5.6 ou mais novo, e a atualização pede de novo o «sim» para o alto-falante.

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
