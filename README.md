# hefesto-mod-imersao

O **Modo imersão** do Hefesto, numa extensão: um motor de receitas que lê a cena do jogo pela porta
das modificações e a leva ao controle, pela vibração, pelos gatilhos adaptativos, pela luz, pela háptica e
pelo alto-falante. Licença GPL-3.0-or-later (`LICENSE`).

> **Aviso.** Extensão independente: não é afiliada à Sony nem endossada por ela. Nesta versão a
> extensão não vai à internet: o manifesto declara `rede:nenhuma` (veja «As receitas da comunidade»).

**Estado (0.6.1, 05/12/2026):** em uso desde 16/11. O formato da receita, o validador, o motor, o
universal que vale em todo jogo e as receitas por jogo tocam o controle pela porta do Hefesto, de um
a quatro controles, no cabo e no rádio; a janela tem as abas Sentir, Efeitos e Controles, e as provas
rodam contra uma porta de mentira. A 0.6.0 traz o Som baixinho do universal no alto-falante de cada
controle, a receita importada de um arquivo e a conexão de
cada controle no cartão dele; a busca das receitas da comunidade fica desligada até o repositório
delas abrir. A 0.6.1 escolhe o L2 e o R2 do impacto nos gatilhos por estilo de jogo, e cada
controle liga ou desliga o impacto no cartão dele. Pede o Hefesto 0.9.5.6 ou mais novo (o campo `hefesto` do manifesto: o 0.9.5.4 recusa o
`escrever:corpo`, o `escrever:alto_falante` e o `json` do «Importar») e o Python 3.10 ou mais novo
(com um menor, o processo sai com o código 2 e uma linha no diário).

## Como funciona

```
sentidos  →  derivados  →  estados  →  regras  →  efeitos  →  a porta
(eventos)    (contas)      (histerese)  (quando)   (o mais forte vence)
```

- O processo (`servidor.py`) roda com `python3 -I` e só a biblioteca padrão. A receita se escolhe
  pelo jogo aberto (`perfil.jogo`), pela `jogo.chave` do arquivo (`receita/biblioteca.py`): a sua
  (a importada pela linha «Receita» da janela, que o Hefesto guarda ao lado do `opcoes.json`, depois
  `$HEFESTO_MOD_DADOS/receitas/*.json`, e o `receita.json` de antes, que vale em todo jogo), a
  estudada (`receitas/estudadas/`), a da comunidade e, sem nenhuma, o **universal**
  (`receitas/universal.json`), ou a complementar no jogo nativo do DualSense. A recusada não vale, e o diário diz a linha do erro. A troca entra
  no tique seguinte e devolve ao jogo o canal da receita velha; a faixa do alto da janela diz qual
  vale.
- As `entradas` da receita são as opções da janela «Configurar»: o motor lê o `opcoes.json` salvo
  e o arrasto ao vivo. O «Ajuste» em «Sempre o universal» ignora a receita do jogo, e a faixa diz
  que o jogo aberto a tem na linha «Ajuste do jogo» (a sua, pelo nome do arquivo; a estudada e a
  da comunidade, pela origem); em «Automático», vale a do
  jogo aberto, e o universal quando ele não tem; em «Sua receita», a importada vale em todo jogo. A escolha da «Receita» de
  antes da 0.5.6 vira a do «Ajuste» de mesmo sentido, e o «O golpe vai para» sai: o golpe vai a
  quem levou.
- No alto da janela, no lugar da coluna «Agora», a faixa diz se a extensão está tocando (com o nome
  do jogo), calada (com o motivo: a Intensidade em zero, nenhum controle que sente, ou a porta que
  recusa cada um deles, na frase dela) ou esperando um jogo, e, nas linhas, o estilo, o ajuste que
  vale (e o do jogo, quando o universal o deixa de fora), quem sente, quem não recebe nada, a tensão da cena em palavras (Calma, Atenta, Tensa,
  Pânico, só no Terror), a memória que espera a chave e a tela; o Hefesto põe ao lado os últimos
  efeitos que chegaram ao controle, com o canal e há quanto tempo (o `situacao` e as `linhas` do
  estado).
- A janela tem três abas, nesta ordem (o `abas` do manifesto). Sentir: o cartão «Este jogo» (o
  Ajuste, o Estilo e a Intensidade, que multiplica tudo o que sai; em 0, nada); o cartão «O que
  ele escuta», com cada sentido, a chave dele (o desligado desassina o tópico) e o medidor do que
  ele lê agora, de 0 a 100 (o `leituras` do estado: o estalo do som, o nível do microfone, a
  vibração e a háptica que o jogo pede e o gatilho apertado, caindo pela metade a cada 0,6 s; o
  sentido que o ajuste de agora não usa diz isso), a «Memória neste jogo» do Hefesto com um jogo em
  cena e os botões «Ver a tela» e «Parar de ver»; e os seis canais do controle numa fileira de
  chaves, cada um com a trilha do que chegou a ele. A tela não tem chave: só se lê no clique «Ver
  a tela» (`tela.ver` e o `jogo.tela`), até «Parar de ver», o segundo clique, o jogo que fecha ou a
  saída da extensão; o Hefesto que não conhece o `tela.ver` vira a linha «Tela» da faixa. Efeitos:
  um cartão por efeito (o `cartao` de cada opção), com a força, o tipo e o que mais o efeito tem, e
  o «Testar» no pé do cartão que tem teste (cada um responde à janela, controle a controle e pela
  cor do plástico, se tocou ou por que não); os do Terror levam a marca. O Susto leva as duas
  chaves, o intervalo, a duração (100 a 1500 ms), o volume, a força e o tipo. O «Impacto nos
  gatilhos» leva a escolha «Estilo» (Terror, Tiro, Corrida, Luta, Aventura, Ritmo e Geral; nasce em
  Geral) e, abaixo dela, o L2 e o R2 daquele estilo, com o padrão do universal: a escolha só diz qual
  par se edita, e o motor toca o par do estilo que vale no jogo (o do cartão «Este jogo», ou o do
  jogo aberto, ou o geral), em toda receita que cita o `$tipo_do_l2`/`$tipo_do_r2`; o «Testar» toca
  o par que o cartão mostra. O L2 e o R2 de um só, de antes da 0.6.1, vão para os sete estilos pelo
  `herda` de cada par, que a janela mostra. Cada cartão só
  aparece quando a receita que vale tem o efeito dele (o `@presente` pelos `presentes` do estado).
  Controles: um cartão por controle conectado, pela cor do plástico e a conexão dele («· USB» ou
  «· BT», cabo e rádio na mesma lista), com a chave «Sente os efeitos»
  (o desligado não recebe nada da extensão), a Força e o Volume dele (0 a 100 %, de 25 em 25; os
  dois nascem em 100 %: valem juntos, vezes a Intensidade, a Força em tudo menos o
  alto-falante e o Volume só nele) e a chave «Impacto nos gatilhos», que nasce ligada: desligada,
  nada da receita chega aos gatilhos daquele controle (o impacto do golpe e a resistência ao
  puxar), o jogo fica com eles e o resto segue; o tipo vem do estilo. A
  escolha fica em `controles.json`, pelo número do jogador, e segue o controle que volta por outra
  porta. Os ajustes da aba Sentir moram em
  `opcoes.py` e valem em toda receita, como o Som no corpo e os Gatilhos que vibram, que aparecem
  sempre.
- A cada minuto em que houve jogo, uma linha do diário conta, por controle e pela cor, o que tocou
  em cada canal e por que algo não tocou (o motivo que a porta devolve, ou o jogo mais forte no
  canal).
- O `jogo.memoria` só chega ao motor com a «Memória neste jogo» ligada (o `memoria` do
  `perfil.trocou`), em toda receita; no jogo com anticheat, o aviso é o do Hefesto. A chave só aparece quando a
  receita que vale lê a memória ou quando já está ligada no jogo aberto (o `presente` `le_a_memoria`).
- Assina os tópicos que a receita lê, o que o jogo escreve nos canais em que ela escreve
  (`jogo.vibracao`, `jogo.haptica`, `jogo.gatilho`), a `conexao` e o `perfil.jogo`; o tópico que a receita lê e a
  porta ainda não entrega vai ao diário, e o sentido dele fica parado. Os tópicos sem parâmetro se assinam num
  pedido só; o `jogo.memoria` leva o `memoria` (as leituras e a faixa do `buildid`) e o `jogo.tela` leva o `tela`
  (as regiões), cada um no seu pedido: a recusa de um vai ao diário uma vez por receita e não derruba os outros.
- Os sentidos universais (`sentidos/`) leem a porta e o tempo e publicam no próprio tópico, que a
  receita lê como lê a porta: `sentido.som` (o estalo do jogo, com o lado), `sentido.rumble`
  (pulso, rajada e batimento do motor e da háptica do jogo, pelo mais forte dos dois; os níveis
  `tensao` e `dano_recente`), `sentido.microfone` (o
  `silencio` longo e o `sobressalto`), `sentido.tela` (o `dano_recente`), `sentido.golpe` (o ataque
  seguido do pulso do jogo, pelo motor ou pela háptica, em até 150 ms) e `sentido.quietude` (o controle parado, sem contar o
  giro que o próprio motor causa, e o controle largado na mesa). Ler um sentido pede a permissão
  de cada origem dele.
- O laço roda a 60 Hz. Um estado sobe pela condição, desce com histerese e fica de pé um tempo
  mínimo. A regra dispara na subida da condição, com `espera_ms`, e o `senao` vale na descida.
- Duas regras no mesmo canal do mesmo controle não somam: vence a mais forte, a `prioridade`
  desempata, e depois a mais recente.
- O caminho do controle do jogo se mede ao vivo (`motor/caminho.py`): o canal em que o jogo
  escreveu nos últimos 3 s está ocupado (o gatilho, até o jogo trocar o efeito), e nele a receita
  só sai quando é mais forte que o jogo; no canal livre, ela sai inteira. A luz do jogo se aprende pela recusa `-32011` da porta, e a máscara
  Xbox ou Nintendo (`jogo.identidade`, quando a porta o entregar) deixa a luz e o gatilho livres.
  A receita nunca declara o caminho.
- A saída escreve só o que mudou, sob o teto do tato vivo (12 escritas por segundo por controle,
  40 no total); o zero que solta passa sempre.
- O peso da mira sai pelo `mira.peso`, fora do teto do tato vivo: o pedido vale 800 ms e se
  renova a cada 500 ms enquanto o efeito vale; com o ganho em 1, nada se pede, e o Hefesto
  devolve a mira no prazo. O «Peso da mira» da aba Efeitos (nasce ligado), a Intensidade e o
  controle calado valem para ele como para os outros canais. A recusa `-32013` (o jogo
  com anticheat, ou o controle fora do modo da extensão) cala a mira daquele controle por 5 s, ou
  até o jogo trocar, sem linha no diário: a chave ligada com o jogo aberto vale no pedido seguinte.
  A porta sem o método cala o canal, com uma linha no diário.

## A receita (formato 1)

JSON de até 64 KB, validado sem perdão: campo desconhecido, chave repetida e expressão fora da
gramática recusam, sempre com a linha.

| campo | o que é |
| --- | --- |
| `formato`, `motor` | `1` e a faixa do motor (`">=1,<2"`); obrigatórios |
| `jogo` | `chave`, `builds{steam_buildid}` (a faixa de `buildid` em que o endereço da leitura de memória vale), `leitura_de_memoria` (`nao`, `nunca` ou `pede`); a `janela` (títulos da janela do jogo) é reservada: o formato a aceita e nada a lê |
| `permissoes` | o que a receita lê (`ler:<tópico>`); o sentido que lê sem declarar recusa |
| `entradas` | `deslizante`, `ligado`, `cor` ou `escolha` da pessoa (`$nome` nas expressões; a cor só na `cor` da luz; a escolha, no `tipo` de um efeito) |
| `sentidos` | o que chega da porta: `nivel`, `estado` ou `evento`, com `campo` (o caminho no evento, com o índice da lista: `pedido.1` é o forte do `jogo.vibracao`), `igual`, `escala`, `limiar`; o de `jogo.memoria` traz a `leitura` (`tipo`, `modulo`, `base`, até 7 `saltos`, `hz` de 0,1 a 30) ou a `ponte` (`valor`, o nome que o HefestoPonte escreve na caixa postal do jogo, e `hz`) e o nível de `jogo.tela` traz a `regiao` (`x`, `y`, `w`, `h` em fração da tela, `cor` `[r, g, b]` obrigatória e `tolerancia` de 0 a 255); até 64 leituras e 8 regiões |
| `derivados` | uma expressão, ou um acumulador (`sobe_com`, `passo`, `meia_vida_ms`) |
| `estados` | `quando`, `histerese`, `minimo_ms` |
| `efeitos` | `motor`, `gatilho`, `luz`, `haptica` (`coracao`, `susto`, `estalo`; o padrão que não se repete, com `dura_ms`, se estica até ela com a mesma forma), `som` (`susto`, `estalo` ou o `recorte` do estalo do jogo, com `dura_ms` de 50 a 5000 no recorte), `leds` (as luzes de jogador do lado, até 600 ms), `mira` (o `ganho` do giroscópio, de 0,3 a 1, pelo `mira.peso`); `forca`, `volume`, `bpm`, `ganho` e o `dura_ms` da háptica e do som aceitam expressão |
| `regras` | `quando`, `entao`, `senao`, `prioridade`, `espera_ms` (número ou expressão), `para` (`todos`, `quem_levou` ou `p1`..`p4`) |
| `confere` | reservado: a faixa esperada de um sentido, ou a concordância entre dois; o validador confere a forma e o motor ainda não o roda |

As expressões têm números, nomes, `$entrada`, `+ - * /`, comparações, `e`, `ou`, `nao` e as
funções `min`, `max`, `abs`, `limita`, `mapeia` e `bit(valor, n)` (1 se o bit `n`, de 0 a 63 e
escrito como número, está ligado). Não há `eval`: a gramática é fechada, com teto de
512 caracteres, 64 nós e 32 níveis um dentro do outro, e dependência circular recusa com o caminho
do ciclo.

O gatilho fala os sete modos de um jogo de PS5, nas faixas que o console aceita (a arma começa de 2
a 7 e termina de 3 a 8, a força vai de 1 a 8, a frequência de 1 a 255; a frequência 0 desliga, e
o gatilho sem força é o modo `desliga`). O coração, o susto e o estalo são padrões PCM a 48 kHz (`motor/efeitos.py`); sem a háptica
na porta, o envelope do padrão sai pelo motor.

Exemplos em `testes/receitas/`.

## O universal

`receitas/universal.json` vale em todo jogo sem receita: o estalo forte de um lado vibra o motor
daquele lado (e as luzes de jogador do lado, com «Lado na luz», que nasce desligado); a rajada de
rumble pinta a barra de vermelho no controle que levou; o golpe dado pede o impacto no gatilho que
atacou, no L2 e no R2 do estilo que vale; a tensão (o batimento do rumble, o dano recente, o silêncio longo e o controle parado na
mão, juntos) toca o coração de 60 a 140 bpm, e o barulho súbito no microfone o acalma; o estalo
forte com a cena tensa toca o susto, o recorte do próprio estalo do jogo no alto-falante. O perigo
(a tensão e o dano recente) pesa a mira de 1 a 0,6, e o alívio a devolve.

Em todo estilo, e com toda receita, a extensão liga em cada controle que sente o **Som no corpo**
(o grave do som do jogo na vibração fina, junto com a TV) e os **Gatilhos que vibram** (apertar o
L2 vibra o motor esquerdo, e o R2 o direito, no tipo escolhido), pelo `corpo.ligar` da porta
(permissão `escrever:corpo`), na força de cada um vezes a Força geral e a do controle; o pedido
vale 5 s e se renova a cada 2,5 s, e o controle calado ou que sai recebe o vazio, que o solta. O
canal «Vibração fina» desligado cala o Som no corpo, e «Motores», os Gatilhos que vibram. O
coração, o alívio, o susto e o peso da mira seguem só no Terror (`receita/estilos.py`). No Modo
Nativo e no Steam Input a porta recusa, e a linha do minuto conta a recusa.

Com o universal valendo (o «Ajuste» em «Sempre o universal», ou em «Automático» no jogo que não tem
receita), a extensão liga também o **Som baixinho**: só o som do jogo no alto-falante de cada controle
que sente, no menor entre o nível próprio dele (25 %, o primeiro degrau) e o Volume do cartão, pelo `alto_falante.ligar` da porta (permissão
`escrever:alto_falante`), com o mesmo prazo de 5 s e a mesma renovação. O Volume em 0 %, o controle
calado, o canal «Alto-falante» desligado e a receita do jogo no lugar do universal soltam o pedido. A
porta que cede (o controle sem endpoint de som, o Modo Nativo) diz o motivo, e a linha do minuto o conta.

## A complementar

`receitas/complementar.json` vale no lugar do universal, em «Automático», no jogo que o Hefesto
confirmou nativo do DualSense (o `dualsense_nativo` em `confirmado` no `jogo.identidade`) e que não
tem receita: o jogo já escreve nos gatilhos e na vibração fina, e a extensão só completa. Ela não tem
impacto nos gatilhos, golpe com lado, susto no tato nem peso da mira, e o Som no corpo não liga por
cima da háptica do jogo. Ficam a luz do dano e o lado na luz, em todo estilo, e o coração, o alívio e
o susto no alto-falante, só no Terror. A faixa do alto diz «Universal». O Hefesto que não manda o
campo, ou um valor diferente de `confirmado`, deixa tudo como antes; a sua receita sem chave vence a
complementar, como vence o universal.

## As receitas estudadas

Em `receitas/estudadas/`, uma por jogo, valem quando o jogo abre e quem joga não tem a própria:

- `minecraft-dungeons-ii.json` (Steam 1912410): o jogo manda nos gatilhos; a receita soma o coração
  pelo batimento do rumble, o susto, o lado pelo som, a barra vermelha na rajada e o impacto do
  golpe, que só troca o gatilho do jogo quando é mais forte, pesa a mira de 1 a 0,6 no perigo e dá ao R2
  a resistência de arco ao puxar (opção «R2 ao puxar», com «Solto» para deixar o gatilho livre). Sem memória.

- `kena-bridge-of-spirits.json` (Steam 1954200): o arco no R2 enquanto o L2 mira, no tipo de «R2 ao
  puxar» (nasce em Arco, o Bow do DualSense), a corda esticada na háptica direita com o R2 no fim (a
  força no cartão «Arco», que nasce em 30%) e o estalo do disparo ao soltar; o L2 ao mirar nasce
  Solto. O golpe pesado fora da mira pede o impacto no R2, e o coração, o susto, o lado pelo som e a
  barra vermelha seguem os do Dungeons. Sem memória.

## A ponte UE4SS

Em `ponte-ue4ss/` mora o HefestoPonte, um mod Lua do UE4SS que lê o personagem do jogo e escreve a
caixa postal HP1 no `%TEMP%` do prefixo do Proton; o leitor do estado do Hefesto a lê e entrega os
valores no `jogo.memoria`, para a receita que declara `"ponte": {"valor": "<nome>"}`. O manifesto
declara o `carregador` `ue4ss`: com a «Memória neste jogo» ligada, o jogo abre com
`WINEDLLOVERRIDES=dwmapi=n,b`. O `instalar-ponte.sh` põe e tira o UE4SS v3.0.1 (pelo sha256) e o mod
na pasta do jogo, e o modo descoberta mais o `cacar_cadeias.py` montam as linhas de memória sem a
ponte. O passo a passo está em [`ponte-ue4ss/LEIAME.md`](ponte-ue4ss/LEIAME.md).

## As receitas da comunidade

**Desligada nesta versão.** O repositório `hefesto-receitas-imersao` ainda não existe, e desde a
0.6.0 a extensão não o procura: nenhum pedido sai, e o jogo aberto não é dito a ninguém
(`comunidade.ABERTA`); o manifesto pede `rede:nenhuma`, e a caixa do Hefesto (o `bwrap`, onde
há) corta a rede do processo. O universal, a estudada, a sua e a importada seguem valendo. O que segue descreve a busca
como ela volta quando o repositório abrir, junto com o `rede:internet` e o aviso do manifesto.

Moram no repositório `hefesto-receitas-imersao` (as receitas são CC0). A extensão baixa o índice
uma vez por dia (depois de uma falha espera 1 h, 6 h e um dia, e em «Sempre o universal» não busca), e só o aceita com a assinatura que fecha com a chave
pública dela; depois baixa só a receita do jogo aberto, que tem de bater com a soma do índice e
passar no validador. Vale a sua, depois a estudada, depois a da comunidade. A receita que lê a
memória diz isso na faixa do alto, e espera a «Memória neste jogo» da aba Sentir.

## Instalar

```bash
./install.sh --yes     # entrega a pasta ao Hefesto: hefesto-dualsense4unix mod instalar <pasta> --sim
./uninstall.sh         # hefesto-dualsense4unix mod remover imersao
```

Os dois recusam `sudo`. `HEFESTO_CLI` aponta para outra CLI do Hefesto.

## Provas

```bash
python -m pytest -q testes/
```

Rodam sem controle, sem daemon e sem rede: a porta é de mentira, num socket próprio.

## Licença

GPL-3.0-or-later, em [LICENSE](LICENSE).
