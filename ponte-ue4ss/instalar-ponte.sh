#!/usr/bin/env bash
set -euo pipefail

readonly UE4SS_VERSAO="v3.0.1"
readonly UE4SS_URL="https://github.com/UE4SS-RE/RE-UE4SS/releases/download/v3.0.1/UE4SS_v3.0.1.zip"
readonly UE4SS_SHA256="4b47d4bceddd2f561a4e395bfa00924ccfc945af576a2d0c613e6537846c57ec"
readonly LISTA=".hefesto-ponte.sha256"
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly AQUI
readonly MOD_DE_ORIGEM="${AQUI}/HefestoPonte"

appid="1954200"
motor=""
assinatura=""
sem_assinatura=0
descoberta=0
sonda=""
remover=0
seco=0
forcar=0
zip_dado=""
pasta_dada=""

falar() { printf '%s\n' "$*"; }
morrer() { printf 'erro: %s\n' "$*" >&2; exit 1; }
fazer() {
    if [ "$seco" = 1 ]; then
        printf '[dry-run] %s\n' "$*"
    else
        "$@"
    fi
}

uso() {
    cat <<'FIM'
Põe (ou tira) o UE4SS v3.0.1 e o HefestoPonte na pasta de um jogo da Steam que roda pelo Proton.

  ./instalar-ponte.sh --assinatura ~/Downloads/GUObjectArray.lua            # Kena, app 1954200
  ./instalar-ponte.sh --descoberta --assinatura ~/Downloads/GUObjectArray.lua
  ./instalar-ponte.sh --sonda <Classe>:<Funcao>[:<Saida>] --assinatura ~/Downloads/GUObjectArray.lua
  ./instalar-ponte.sh --remover
  ./instalar-ponte.sh --appid <N> --motor 4.27 --sem-assinatura --dry-run

O UE4SS sai do release oficial e só entra com o sha256 fixado; a 3.0.1 traz o dwmapi.dll e o
UE4SS.dll na mesma pasta, o arranjo que funciona no Wine. O Kena só abre para o UE4SS com o script
do GUObjectArray (Nexus, mod 29), que se baixa à mão. Cada arquivo posto entra numa lista com o
sha256, e o --remover tira só o que bate com ela.

O UE4SS entra leve (ue4ss_leve.py): sem console gráfico, sem despejo de falha, sem os ganchos que
a ponte não usa e só com o HefestoPonte no mods.txt; os mods de desenvolvedor do pacote não entram,
e o BPModLoader entra só se houver .pak em Content/Paks/LogicMods.

Opções:
  --appid N            o jogo da Steam (padrão 1954200, o Kena)
  --motor M.m          a versão do Unreal para o UE4SS (padrão 4.27 no Kena)
  --assinatura ARQ     o script do GUObjectArray (o Kena pede; vai para UE4SS_Signatures/)
  --sem-assinatura     segue sem o script (jogo cujo UE4SS acha o motor sozinho)
  --descoberta         liga o modo descoberta do HefestoPonte
  --sonda C:F[:S]      liga a sonda de bancada: acha o objeto da classe C e chama a função F
                       com os índices de 0 a 5, anotando o retorno (e o parâmetro de saída S)
                       a cada mudança; instalar de novo sem --sonda a tira
  --ue4ss ZIP          usa este UE4SS_v3.0.1.zip em vez de baixar
  --pasta-do-jogo DIR  a pasta Binaries/Win64 do jogo, sem procurar na Steam
  --forcar             substitui um dwmapi.dll que não foi este script que pôs
  --remover            tira o que este script pôs
  --dry-run            mostra o que faria e não muda nada
FIM
}

while [ $# -gt 0 ]; do
    case "$1" in
        --appid) appid="${2:?}"; shift 2 ;;
        --motor) motor="${2:?}"; shift 2 ;;
        --assinatura) assinatura="${2:?}"; shift 2 ;;
        --sem-assinatura) sem_assinatura=1; shift ;;
        --descoberta) descoberta=1; shift ;;
        --sonda) sonda="${2:?}"; shift 2 ;;
        --ue4ss) zip_dado="${2:?}"; shift 2 ;;
        --pasta-do-jogo) pasta_dada="${2:?}"; shift 2 ;;
        --forcar) forcar=1; shift ;;
        --remover) remover=1; shift ;;
        --dry-run) seco=1; shift ;;
        -h|--help) uso; exit 0 ;;
        *) morrer "opção desconhecida: $1 (veja --help)" ;;
    esac
done

[ "$(id -u)" != 0 ] || morrer "não rode com sudo: a pasta do jogo é da sua conta"
case "$appid" in ''|*[!0-9]*) morrer "--appid pede um número" ;; esac
if [ "$appid" = 1954200 ] && [ -z "$motor" ]; then
    motor="4.27"
fi
case "$motor" in ''|[0-9].[0-9]|[0-9].[0-9][0-9]) ;; *) morrer "--motor pede M.m, como 4.27" ;; esac
nome_da_sonda() {
    case "$1" in ''|[!A-Za-z_]*|*[!A-Za-z0-9_]*) morrer "--sonda pede Classe:Funcao[:Saida], só letras, números e _" ;; esac
}
if [ -n "$sonda" ]; then
    IFS=: read -r sonda_classe sonda_funcao sonda_saida sonda_resto <<<"$sonda"
    nome_da_sonda "$sonda_classe"
    nome_da_sonda "$sonda_funcao"
    [ -z "$sonda_saida" ] || nome_da_sonda "$sonda_saida"
    [ -z "$sonda_resto" ] || morrer "--sonda pede Classe:Funcao[:Saida], só letras, números e _"
fi
command -v python3 >/dev/null 2>&1 || morrer "falta o python3"
command -v sha256sum >/dev/null 2>&1 || morrer "falta o sha256sum"

raizes_da_steam() {
    local raiz
    for raiz in "${HOME}/.steam/steam" "${HOME}/.local/share/Steam" \
                "${HOME}/.var/app/com.valvesoftware.Steam/.local/share/Steam"; do
        [ -d "${raiz}/steamapps" ] && realpath "$raiz"
    done | sort -u
}

bibliotecas() {
    local raiz vdf
    while IFS= read -r raiz; do
        printf '%s\n' "$raiz"
        vdf="${raiz}/steamapps/libraryfolders.vdf"
        [ -f "$vdf" ] || continue
        sed -n 's/^[[:space:]]*"path"[[:space:]]*"\(.*\)"[[:space:]]*$/\1/p' "$vdf" | sed 's/\\\\/\\/g'
    done < <(raizes_da_steam) | sort -u
}

pasta_do_jogo() {
    local biblioteca manifesto instalada
    while IFS= read -r biblioteca; do
        manifesto="${biblioteca}/steamapps/appmanifest_${appid}.acf"
        [ -f "$manifesto" ] || continue
        instalada="$(sed -n 's/^[[:space:]]*"installdir"[[:space:]]*"\(.*\)"[[:space:]]*$/\1/p' "$manifesto" | head -n 1)"
        [ -n "$instalada" ] || continue
        printf '%s\n' "${biblioteca}/steamapps/common/${instalada}"
        return 0
    done < <(bibliotecas)
    return 1
}

if [ -n "$pasta_dada" ]; then
    win64="$(realpath "$pasta_dada")"
else
    jogo="$(pasta_do_jogo)" || morrer "o app ${appid} não está instalado em nenhuma biblioteca da Steam"
    exe="$(find "$jogo" -maxdepth 4 -path '*/Binaries/Win64/*-Shipping.exe' -print -quit)"
    [ -n "$exe" ] || morrer "não achei o *-Shipping.exe do Unreal em ${jogo}"
    win64="$(dirname "$exe")"
fi
[ -d "$win64" ] || morrer "a pasta ${win64} não existe"
falar "pasta do jogo: ${win64}"

jogo_aberto() {
    local exe_nome alvo linha primeiro
    for exe_nome in "$win64"/*-Shipping.exe; do
        [ -e "$exe_nome" ] || continue
        alvo="$(basename "$exe_nome")"
        for linha in /proc/[0-9]*/cmdline; do
            primeiro="$(tr '\0' '\n' 2>/dev/null < "$linha" | head -n 1)" || continue
            case "$primeiro" in *"$alvo") return 0 ;; esac
        done
    done
    return 1
}
jogo_aberto && morrer "feche o jogo antes de mexer na pasta dele"

logic_mods="$(dirname "$(dirname "$win64")")/Content/Paks/LogicMods"

tirar_da_lista() {
    local lista="$1" fica="${2:-}" soma relativo
    while read -r soma relativo; do
        [ -n "$relativo" ] || continue
        if [ -n "$fica" ] && cut -d' ' -f3- "$fica" | grep -qxF -- "$relativo"; then
            continue
        fi
        if [ -f "${win64}/${relativo}" ] && [ "$(sha256sum "${win64}/${relativo}" | cut -d' ' -f1)" = "$soma" ]; then
            fazer rm -f -- "${win64}/${relativo}"
        else
            falar "fica (mudou depois da instalação ou já saiu): ${relativo}"
        fi
    done < "$lista"
    if [ "$seco" = 0 ]; then
        find "${win64}/Mods" "${win64}/UE4SS_Signatures" -depth -type d -empty -delete 2>/dev/null || true
    fi
}

remover_tudo() {
    local lista="${win64}/${LISTA}"
    [ -f "$lista" ] || morrer "não há ${LISTA} em ${win64}: nada que este script pôs"
    tirar_da_lista "$lista"
    if [ -d "$logic_mods" ] && [ -z "$(ls -A -- "$logic_mods")" ]; then
        fazer rmdir -- "$logic_mods"
    fi
    fazer rm -f -- "$lista"
    falar "pronto: a ponte saiu de ${win64}"
}

if [ "$remover" = 1 ]; then
    remover_tudo
    exit 0
fi

if [ "$appid" = 1954200 ] && [ -z "$assinatura" ] && [ "$sem_assinatura" = 0 ]; then
    morrer "o Kena pede o script do GUObjectArray: baixe o mod 29 do Nexus e passe --assinatura <arquivo.lua>"
fi
[ -z "$assinatura" ] || [ -f "$assinatura" ] || morrer "não achei ${assinatura}"
[ -d "$MOD_DE_ORIGEM/Scripts" ] || morrer "não achei o HefestoPonte em ${MOD_DE_ORIGEM}"

if [ -f "${win64}/dwmapi.dll" ] && [ ! -f "${win64}/${LISTA}" ] && [ "$forcar" = 0 ]; then
    morrer "já há um dwmapi.dll em ${win64} que não foi este script que pôs (use --forcar para trocar)"
fi

trabalho="$(mktemp -d)"
trap 'rm -rf -- "$trabalho"' EXIT

zip="${trabalho}/UE4SS_${UE4SS_VERSAO}.zip"
if [ -n "$zip_dado" ]; then
    cp -- "$zip_dado" "$zip"
else
    command -v curl >/dev/null 2>&1 || morrer "falta o curl (ou passe --ue4ss <zip>)"
    falar "baixando o UE4SS ${UE4SS_VERSAO}"
    curl -fsSL --retry 3 -o "$zip" "$UE4SS_URL"
fi
[ "$(sha256sum "$zip" | cut -d' ' -f1)" = "$UE4SS_SHA256" ] \
    || morrer "o sha256 do UE4SS não bate com o ${UE4SS_VERSAO} fixado"
mkdir -p "${trabalho}/ue4ss"
python3 -I -m zipfile -e "$zip" "${trabalho}/ue4ss"
for parte in dwmapi.dll UE4SS.dll UE4SS-settings.ini Mods/mods.txt; do
    [ -e "${trabalho}/ue4ss/${parte}" ] || morrer "o zip do UE4SS não tem ${parte}"
done

carga="${trabalho}/carga"
python3 -I "${AQUI}/ue4ss_leve.py" --de "${trabalho}/ue4ss" --para "$carga" \
    --mapa "${MOD_DE_ORIGEM}/Scripts/jogos/${appid}.lua" --logicmods "$logic_mods" \
    ${motor:+--motor "$motor"} || morrer "não consegui montar o UE4SS leve"

mkdir -p "${carga}/Mods/HefestoPonte"
cp -r -- "${MOD_DE_ORIGEM}/." "${carga}/Mods/HefestoPonte/"
: > "${carga}/Mods/HefestoPonte/enabled.txt"
if [ "$descoberta" = 1 ]; then
    sed -i 's/^    descoberta = false,/    descoberta = true,/' "${carga}/Mods/HefestoPonte/Scripts/config.lua"
    grep -q '^    descoberta = true,' "${carga}/Mods/HefestoPonte/Scripts/config.lua" \
        || morrer "não consegui ligar a descoberta no config.lua"
fi
if [ -n "$sonda" ]; then
    pedido="{classe = \"${sonda_classe}\", funcao = \"${sonda_funcao}\"${sonda_saida:+, saida = \"${sonda_saida}\"}}"
    sed -i "s/^    sonda = nil,/    sonda = ${pedido},/" "${carga}/Mods/HefestoPonte/Scripts/config.lua"
    grep -qF "    sonda = ${pedido}," "${carga}/Mods/HefestoPonte/Scripts/config.lua" \
        || morrer "não consegui ligar a sonda no config.lua"
else
    rm -f -- "${carga}/Mods/HefestoPonte/Scripts/sonda.lua"
fi
if [ -n "$assinatura" ]; then
    mkdir -p "${carga}/UE4SS_Signatures"
    cp -- "$assinatura" "${carga}/UE4SS_Signatures/GUObjectArray.lua"
fi

lista_nova="${trabalho}/lista"
(cd "$carga" && find . -type f -print | sed 's|^\./||' | sort | while IFS= read -r relativo; do
    sha256sum -- "$relativo"
done) > "$lista_nova"

if [ -f "${win64}/${LISTA}" ]; then
    tirar_da_lista "${win64}/${LISTA}" "$lista_nova"
fi
falar "pondo $(wc -l < "$lista_nova") arquivos em ${win64}"
while read -r _ relativo; do
    fazer install -D -m 0644 -- "${carga}/${relativo}" "${win64}/${relativo}"
done < "$lista_nova"
fazer install -m 0644 -- "$lista_nova" "${win64}/${LISTA}"

falar "pronto. Falta ligar «Memória neste jogo» na janela do Modo imersão com o jogo aberto:"
falar "é ela que faz o Hefesto pôr WINEDLLOVERRIDES=dwmapi=n,b na abertura seguinte."
if [ "$descoberta" = 1 ]; then
    falar "a descoberta anota em compatdata/${appid}/pfx/drive_c/users/steamuser/AppData/Local/Temp/hefesto-ponte-descoberta-${appid}.jsonl"
fi
if [ -n "$sonda" ]; then
    falar "a sonda anota em compatdata/${appid}/pfx/drive_c/users/steamuser/AppData/Local/Temp/hefesto-ponte-sonda-${appid}.jsonl"
fi
