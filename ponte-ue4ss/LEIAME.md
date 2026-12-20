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
| `HefestoPonte/Scripts/descoberta.lua` | o modo descoberta: classe, deslocamentos e cada mudança, em JSON por linha |
| `HefestoPonte/Scripts/config.lua` | a volta de 33 ms, a descoberta (o `--descoberta` a liga), o `todos` e os pedaços de nome que fazem um campo candidato |
| `HefestoPonte/Scripts/jogos/<appid>.lua` | o mapa do jogo: `campos` e `ganchos`, preenchidos pela descoberta |
| `instalar-ponte.sh` | põe e tira o UE4SS v3.0.1 (pelo sha256) e o mod na pasta do jogo |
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
- uma linha `campo` por candidato, com o `dono` (`pawn` ou `comp:<Componente>`), o `tipo_valor`, o
  `desloc` e, no booleano guardado num bit, a `mascara`;
- uma linha `mudou` a cada valor que anda. O campo que muda junto com o gesto é o sinal.

## Degrau B1: só memória

Para cada sinal numérico (sem `mascara`), o caçador monta a leitura da receita:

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

Para eventos, bits e campos fundos demais para 8 elos, preencha `jogos/<appid>.lua`:

```lua
campos = { { sinal = "escudo", caminho = { "<Componente>", "<Campo>" } } },
ganchos = { { sinal = "aparou", funcao = "/Script/<Modulo>.<Classe>:<Funcao>", pulso_ms = 150 } },
```

Na receita, cada sinal vira um sentido de `jogo.memoria` com `"ponte": {"valor": "<sinal>"}`. O
gancho vale 1 durante o pulso e 0 fora dele. O mapa do Kena (`jogos/1954200.lua`) nasce vazio: os
nomes saem da descoberta, nunca de suposição. O booleano guardado num bit (a linha `campo` com
`mascara`) vem por aqui, porque a expressão da receita não tem operação de bit e o `montar` o recusa.

## Tirar

`./instalar-ponte.sh --remover` apaga só o que a lista `.hefesto-ponte.sha256` diz que ele pôs, e
deixa o arquivo que você mudou depois. Desligue também a «Memória neste jogo».
