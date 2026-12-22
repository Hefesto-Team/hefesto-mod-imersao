# A ponte UE4SS do Modo imersão

O HefestoPonte é um mod Lua do UE4SS. Dentro de um jogo em Unreal que roda pelo Proton, ele lê o
personagem e escreve a caixa postal HP1 no `%TEMP%` do prefixo. O leitor do estado do Hefesto, pai
do jogo com a «Memória neste jogo» ligada, lê a caixa e entrega os valores no `jogo.memoria`. Nada do
Hefesto entra no processo do jogo, e nenhum soquete abre dentro do Wine.

| arquivo | o que faz |
| --- | --- |
| `HefestoPonte/Scripts/main.lua` | monta a ponte pelo `SteamAppId`, lê o mapa do jogo a 30 Hz e escreve a caixa |
| `HefestoPonte/Scripts/caixa.lua` | o registro HP1: uma linha, número nas duas pontas, batida a cada 250 ms |
| `HefestoPonte/Scripts/leitura.lua` | os campos do personagem por caminho de nomes e os ganchos de função |
| `HefestoPonte/Scripts/descoberta.lua` | o modo descoberta: classe, deslocamentos, estruturas e arranjos, cada mudança e a vida, em JSON por linha, em fatias de 1 ms |
| `HefestoPonte/Scripts/config.lua` | a volta de 33 ms, a descoberta (o `--descoberta` a liga), o `todos`, os pedaços de nome que fazem um campo candidato e o teto, o prazo e os sinais de dano da descoberta |
| `HefestoPonte/Scripts/jogos/<appid>.lua` | o mapa do jogo: `campos` e `ganchos`, preenchidos pela descoberta |
| `instalar-ponte.sh` | põe e tira o UE4SS v3.0.1 (pelo sha256) e o mod na pasta do jogo |
| `ue4ss_leve.py` | monta o UE4SS leve: o ini sem console, sem despejo e sem os ganchos que a ponte não usa, e o `mods.txt` só com o HefestoPonte |
| `cacar_cadeias.py` | acha o GWorld pelo caçador do leitor e monta as linhas de memória (sem a ponte) |
| `receita-de-prova.json` | a receita que pede a memória e pinta a barra de verde com a ponte viva |
| `testes/rodar.lua` | as provas em Lua puro, com dublês do UE4SS (`lua5.4 testes/rodar.lua`) |

## Pôr no Kena

1. Baixe do Nexus o script do GUObjectArray do Kena (mod 29). O UE4SS não acha o motor do Kena sem
   ele.
2. Com o jogo fechado: `./instalar-ponte.sh --descoberta --assinatura ~/Downloads/GUObjectArray.lua`.
   Sem `--ue4ss <zip>`, o script baixa o release e confere o sha256.
3. Na janela do Modo imersão, importe `receita-de-prova.json` na linha «Receita»: ela lê a memória,
   e por isso a chave «Memória neste jogo» aparece. Abra o jogo e ligue a chave. Ela vale na abertura
   seguinte: feche e abra o jogo de novo. Agora o Hefesto põe o leitor na frente do jogo e o
   `WINEDLLOVERRIDES=dwmapi=n,b`, que carrega o UE4SS.
4. A barra de luz fica verde quando a ponte sobe: o UE4SS carregou, o mod escreve a caixa, o leitor
   lê e a porta entrega. Sem o verde, veja o `UE4SS.log` na pasta `Binaries/Win64` do jogo.

## Descobrir os nomes

Com a descoberta ligada, jogue cada gesto devagar: mire, puxe o arco até o fim, solte, levante o
escudo, apare um golpe. A ponte anota em
`compatdata/<appid>/pfx/drive_c/users/steamuser/AppData/Local/Temp/hefesto-ponte-descoberta-<appid>.jsonl`:

- `personagem`, `mundo` e as quatro linhas `motor` (os deslocamentos do World ao personagem);
- uma linha `componente` ou `objeto` por objeto que a descoberta segue a partir do personagem, com o
  `dono`, o `endereco` e os `saltos`: os componentes, o `PlayerState`, o `Controller` e os arranjos de
  objetos, até dois saltos (`saltos` no `config.lua`), cada endereço uma vez só e só o que é do mundo
  do jogo (o ator, o componente e o que diz morar no mesmo mundo; um recurso como a malha fica de fora);
- uma linha `campo` por candidato, com o `dono` (`pawn`, `comp:<Componente>` ou o caminho do objeto,
  como `pawn.PlayerState.Atributos[1]`), o `tipo_valor`, o `desloc` (só no `pawn` e no componente
  que ele guarda num campo próprio, os que o caçador sabe montar; o de um arranjo de componentes é
  `pawn.<Arranjo>[n]`, sem `desloc`) e, no booleano guardado num bit, a `mascara`;
- uma linha `mudou` a cada valor que anda. O campo que muda junto com o gesto é o sinal.
- uma linha `conteiner` por estrutura, arranjo ou mapa dos componentes; a descoberta abre a estrutura
  (dois níveis) e os primeiros 8 itens do arranjo, e o campo de dentro ganha o caminho
  (`Vida.Atual`, `Cargas[1].Atual`). O mapa só abre num UE4SS que o lê em Lua (o v3.0.1 não lê);
- uma linha `vida` quando um número cai junto com um sinal de dano (um campo com `hit`, `damage` ou
  `hurt` no nome ou no dono), com o `de`, o `para`, o `sinal`, as `vezes`, as quedas `sem_dano` e o
  `caminho_do_mapa`, pronto para o `caminho` de `jogos/<appid>.lua` (degrau B2). A vida
  é a que cai em todo dano e nunca fora dele. O sinal nunca é vida, nem a trilha de uma timeline
  (`<Timeline>_<Trilha>_<GUID>`); curvas, timers e o quadro do UberGraph ficam de fora; a queda de um
  valor que acabou de subir não conta, e a que volta ao de antes dentro da janela sai numa linha
  `voltou` e deixa de contar;
- uma linha `erro` com o `onde` (`pawn.<Campo>`, `comp:<Componente>.<Campo>`) quando um campo não se
  deixa ler (ou `motor`, quando a cadeia do motor não se deixa ler): a volta pula só aquele campo e
  segue; o erro que derruba o passo inteiro sai também no `UE4SS.log`, como
  `[HefestoPonte] descoberta: <erro>`, e a volta seguinte recomeça o personagem; o arquivo que não
  abre sai no `UE4SS.log` do mesmo jeito;
- uma linha `fim` quando a descoberta para sozinha: em 10 minutos (`prazo`) ou depois de a mesma vida
  cair em três danos seguidos e ficar caída por uma janela (`vida`).

A descoberta trabalha em fatias de 1 ms por volta do jogo e começa uma rodada a cada 250 ms. O campo
de uma estrutura entra no caçador como `comp:<Componente>:<Estrutura>.<Campo>`; o de um arranjo ou de
um mapa mora atrás de um ponteiro, e o caçador o recusa: leia-o pela ponte (degrau B2).
No UE4SS v3.0.1, ler `arranjo[i]` além do fim acrescenta itens zerados ao arranjo do jogo; a ponte
confere o `GetArrayNum` antes de todo índice e nunca lê fora dele.

## Degrau B1: só memória

Para cada sinal, o caçador monta a leitura da receita; o booleano com `mascara` vira o byte lido
(`<nome>_byte`) e o derivado `bit(<nome>_byte, n)` com o nome do sinal:

```bash
python3 cacar_cadeias.py mundo --endereco <o endereço da linha "mundo">
# troque de mapa: carregue um save ou volte ao menu e entre de novo
python3 cacar_cadeias.py refinar --token <token> --endereco <o endereço do mundo novo>
# repita o refinar até ele devolver o "gworld"
python3 cacar_cadeias.py montar --descoberta <arquivo.jsonl> --gworld <gworld> \
    --buildid <o buildid do appmanifest> --sinal arco_carga=pawn:<Campo>
```

O `varrer` com `modulo` pede o Hefesto que conhece a varredura só na imagem do executável. Cole o
pedaço na receita, com `leitura_de_memoria` em `pede`, e reinstale a ponte sem `--descoberta`, ou
tire-a com `--remover`: o leitor lê a memória sozinho.

## Degrau B2: a ponte ao vivo

Para eventos e campos fundos demais para 8 elos, preencha `jogos/<appid>.lua`:

```lua
campos = { { sinal = "escudo", caminho = { "<Componente>", "<Campo>" } } },
ganchos = { { sinal = "aparou", funcao = "/Script/<Modulo>.<Classe>:<Funcao>", pulso_ms = 150 } },
```

Na receita, cada sinal vira um sentido de `jogo.memoria` com `"ponte": {"valor": "<sinal>"}`. O
gancho vale 1 durante o pulso e 0 fora dele. O mapa do Kena (`jogos/1954200.lua`) nasce vazio: os
nomes saem da descoberta, nunca de suposição.

## A sonda de bancada: a vida que mora num mapa

Quando a vida mora num `TMap` (que o UE4SS v3.0.1 não lê em Lua) e o componente a expõe por função,
a sonda mede qual índice é a vida antes de o mapa do jogo ganhar a chamada:

```bash
./instalar-ponte.sh --sonda <Classe>:<Funcao>[:<Saida>] --assinatura <arquivo.lua>
```

Com o jogo aberto, ela acha a cada 500 ms o objeto da `<Classe>` que mora no personagem (o
`FindAllOf` pelo dono; só sem ele, o `FindFirstOf("<Classe>")`, que pode ser o de um inimigo) e o diz
na linha `sonda_achou`, com o `dono` e o `do_personagem`; então chama `<Funcao>` com os
índices de 0 a 5, de dois jeitos (só o índice, e o índice mais uma tabela para o parâmetro de saída
`<Saida>`), e anota em `Temp/hefesto-ponte-sonda-<appid>.jsonl` uma linha `sonda` por índice e jeito
só quando o resultado muda (o `retorno`, a `saida`, os `fora_<nome>` da tabela ou o `erro`). Ela para
sozinha em 10 minutos. Leve golpes e cure: o índice que cai em todo golpe e sobe na cura é a vida.
Instalar de novo sem `--sonda` a tira.

## O UE4SS leve

O instalador põe do pacote só o `dwmapi.dll`, o `UE4SS.dll` e o `UE4SS-settings.ini`, e desliga no ini
o console gráfico (`GuiConsoleEnabled`, que com o `bUseUObjectArrayCache` põe ouvintes em todo objeto
criado e destruído e abre a janela OpenGL no Ctrl+O), o despejo de falha e os ganchos de
`ProcessInternal`, `ProcessLocalScriptFunction`, `CallFunctionByNameWithArguments`, `InitGameState`,
`BeginPlay` e `LocalPlayerExec`. A ponte usa o `LoopAsync`, o `ExecuteInGameThread` (que pendura no
`ProcessEvent`, sempre ligado) e o `FindFirstOf`, nenhum deles atrás desses ganchos. O gancho de
script volta quando o mapa do jogo engancha função (`ganchos` com `funcao`), e o BPModLoader, com os
ganchos dele, só quando há `.pak` em `Content/Paks/LogicMods`.

## Tirar

`./instalar-ponte.sh --remover` apaga só o que a lista `.hefesto-ponte.sha256` diz que ele pôs, e
deixa o arquivo que você mudou depois; a pasta `Content/Paks/LogicMods` sai se estiver vazia.
Reinstalar por cima tira o que a lista velha tinha e a nova não tem. Desligue também a «Memória neste jogo».
