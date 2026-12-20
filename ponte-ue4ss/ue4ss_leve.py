from __future__ import annotations

import argparse
import re
import shutil
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

DESCRICAO = "Monta a carga leve do UE4SS: o ini sem console nem ganchos à toa e o mods.txt só com a ponte."
DO_ZIP = ("dwmapi.dll", "UE4SS.dll")
MODS_DOS_LOGIC_MODS = ("BPModLoaderMod", "BPML_GenericFunctions")
PASTAS_DOS_LOGIC_MODS = (*MODS_DOS_LOGIC_MODS, "shared")
CHAVE = re.compile(r"^([ \t]*)([A-Za-z0-9_]+)([ \t]*=[ \t]*)([^\r\n]*)(\r?\n?)$")
SECAO = re.compile(r"^\ufeff?\s*\[([^\]]+)\]")
COMENTARIO_LUA = re.compile(r"--[^\n]*")
GANCHO_DE_FUNCAO = re.compile(r"\bfuncao\s*=")


class CargaRecusada(Exception):
    pass


def ajustes(*, ganchos_de_script: bool, logic_mods: bool, motor: str | None) -> dict[tuple[str, str], str]:
    script = "1" if ganchos_de_script or logic_mods else "0"
    jogo = "1" if logic_mods else "0"
    saida = {
        ("General", "EnableHotReloadSystem"): "0",
        ("Debug", "ConsoleEnabled"): "0",
        ("Debug", "GuiConsoleEnabled"): "0",
        ("Debug", "GuiConsoleVisible"): "0",
        ("CrashDump", "EnableDumping"): "0",
        ("Hooks", "HookProcessInternal"): script,
        ("Hooks", "HookProcessLocalScriptFunction"): script,
        ("Hooks", "HookInitGameState"): jogo,
        ("Hooks", "HookBeginPlay"): jogo,
        ("Hooks", "HookCallFunctionByNameWithArguments"): "0",
        ("Hooks", "HookLocalPlayerExec"): "0",
    }
    if motor:
        maior, _, menor = motor.partition(".")
        saida[("EngineVersionOverride", "MajorVersion")] = maior
        saida[("EngineVersionOverride", "MinorVersion")] = menor
    return saida


def ini_leve(texto: str, valores: Mapping[tuple[str, str], str]) -> str:
    secao = ""
    vistos: set[tuple[str, str]] = set()
    linhas = []
    for linha in texto.splitlines(keepends=True):
        achada = SECAO.match(linha)
        if achada:
            secao = achada.group(1).strip()
        chave = CHAVE.match(linha)
        if chave and (secao, chave.group(2)) in valores:
            alvo = (secao, chave.group(2))
            linha = f"{chave.group(1)}{chave.group(2)}{chave.group(3)}{valores[alvo]}{chave.group(5)}"
            vistos.add(alvo)
        linhas.append(linha)
    faltam = [f"[{s}] {c}" for s, c in valores if (s, c) not in vistos]
    if faltam:
        raise CargaRecusada(f"o UE4SS-settings.ini não tem {', '.join(faltam)}")
    return "".join(linhas)


def mapa_engancha(mapa: Path) -> bool:
    if not mapa.is_file():
        return False
    return bool(GANCHO_DE_FUNCAO.search(COMENTARIO_LUA.sub("", mapa.read_text(encoding="utf-8"))))


def tem_logic_mods(pasta: Path | None) -> bool:
    if pasta is None or not pasta.is_dir():
        return False
    return any(p.is_file() and p.suffix.lower() == ".pak" for p in pasta.rglob("*"))


def montar(extraido: Path, carga: Path, *, mapa: Path, logic_mods: Path | None,
           motor: str | None) -> list[str]:
    script = mapa_engancha(mapa)
    logic = tem_logic_mods(logic_mods)
    carga.mkdir(parents=True, exist_ok=True)
    for nome in DO_ZIP:
        shutil.copy2(extraido / nome, carga / nome)
    bruto = (extraido / "UE4SS-settings.ini").read_bytes().decode("utf-8")
    leve = ini_leve(bruto, ajustes(ganchos_de_script=script, logic_mods=logic, motor=motor))
    (carga / "UE4SS-settings.ini").write_bytes(leve.encode("utf-8"))
    ativos = [*(MODS_DOS_LOGIC_MODS if logic else ()), "HefestoPonte"]
    (carga / "Mods").mkdir(exist_ok=True)
    (carga / "Mods" / "mods.txt").write_bytes("".join(f"{m} : 1\r\n" for m in ativos).encode("utf-8"))
    if logic:
        for pasta in PASTAS_DOS_LOGIC_MODS:
            shutil.copytree(extraido / "Mods" / pasta, carga / "Mods" / pasta, dirs_exist_ok=True)
    return [
        "console gráfico, despejo de falha e recarga a quente: desligados",
        "ganchos de script: " + ("ligados (o mapa do jogo engancha função ou há LogicMods)"
                                 if script or logic else "desligados (o mapa do jogo não engancha função)"),
        "mods do UE4SS: " + ", ".join(ativos),
    ]


def principal(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=DESCRICAO)
    parser.add_argument("--de", required=True, type=Path)
    parser.add_argument("--para", required=True, type=Path)
    parser.add_argument("--mapa", required=True, type=Path)
    parser.add_argument("--logicmods", type=Path)
    parser.add_argument("--motor")
    args = parser.parse_args(argv)
    try:
        feito = montar(args.de, args.para, mapa=args.mapa, logic_mods=args.logicmods,
                       motor=args.motor)
    except (CargaRecusada, OSError, UnicodeDecodeError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    print("\n".join(feito))
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
