from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

SOQUETE = "hefesto-dualsense4unix/leitor-do-estado.sock"
MODULO_PADRAO = "Kena-Win64-Shipping.exe"
ELOS_DO_MOTOR = (("World", "OwningGameInstance"), ("GameInstance", "LocalPlayers"),
                 ("Player", "PlayerController"), ("PlayerController", "AcknowledgedPawn"))
TIPOS_DA_RECEITA = {"f32": "f32", "f64": "f64", "i32": "i32", "u32": "u32", "i16": "i16",
                    "u16": "u16", "i8": "i8", "u8": "u8", "bool": "u8"}
TETO_DE_ELOS = 8
TETO_DO_NOME = 32
SUFIXO_DO_BYTE = "_byte"
DESCRICAO = "Monta as linhas de memória (degrau B1) a partir da descoberta do HefestoPonte."


class CacaRecusada(Exception):
    pass


def numero(texto: str | int) -> int:
    if isinstance(texto, int):
        return texto
    return int(str(texto), 0)


def hexa(valor: int) -> str:
    return f"0x{valor:X}"


def ler_descoberta(linhas: Iterable[str]) -> dict[str, Any]:
    motor: dict[str, int] = {}
    mundos: list[int] = []
    campos: dict[tuple[str, str], dict[str, Any]] = {}
    classe = None
    for bruta in linhas:
        if not bruta.strip():
            continue
        linha = json.loads(bruta)
        tipo = linha.get("tipo")
        if tipo == "motor" and linha.get("desloc"):
            motor[f"{linha['classe']}.{linha['campo']}"] = numero(linha["desloc"])
        elif tipo == "mundo":
            endereco = numero(linha["endereco"])
            if endereco not in mundos:
                mundos.append(endereco)
        elif tipo == "personagem":
            classe = linha.get("classe")
        elif tipo == "campo":
            campos[(linha["dono"], linha["campo"])] = linha
    return {"motor": motor, "mundos": mundos, "campos": campos, "classe": classe}


def bit_da_mascara(campo: str, mascara: Any) -> tuple[int, int]:
    valor = numero(mascara)
    if valor <= 0 or valor & (valor - 1):
        raise CacaRecusada(f"{campo} tem a máscara {mascara}, que não é um bit só")
    posicao = valor.bit_length() - 1
    return posicao // 8, posicao % 8


def cadeia_do_campo(descoberta: Mapping[str, Any], dono: str, campo: str,
                    gworld: int) -> tuple[list[int], str, int | None]:
    linha = descoberta["campos"].get((dono, campo))
    if linha is None:
        raise CacaRecusada(f"a descoberta não anotou {dono}:{campo}")
    if linha.get("por_ponteiro") or "desloc" not in linha:
        raise CacaRecusada(f"{campo} mora num arranjo ou num mapa: leia pela ponte (degrau B2)")
    byte, bit = bit_da_mascara(campo, linha["mascara"]) if "mascara" in linha else (0, None)
    tipo = TIPOS_DA_RECEITA.get(str(linha.get("tipo_valor")))
    if tipo is None:
        raise CacaRecusada(f"{campo} é {linha.get('tipo_valor')}, que a receita não lê")
    motor = descoberta["motor"]
    faltam = [f"{c}.{n}" for c, n in ELOS_DO_MOTOR if f"{c}.{n}" not in motor]
    if faltam:
        raise CacaRecusada(f"a descoberta não anotou o motor: {', '.join(faltam)}")
    cadeia = [gworld, motor["World.OwningGameInstance"], motor["GameInstance.LocalPlayers"], 0,
              motor["Player.PlayerController"], motor["PlayerController.AcknowledgedPawn"]]
    if dono.startswith("comp:"):
        cadeia.append(numero(linha["comp_desloc"]))
    elif dono != "pawn":
        raise CacaRecusada(f"dono {dono} desconhecido")
    cadeia.append(numero(linha["desloc"]) + byte)
    if len(cadeia) > TETO_DE_ELOS:
        raise CacaRecusada(f"{campo} pede {len(cadeia)} elos, e o leitor lê até {TETO_DE_ELOS}")
    return cadeia, tipo, bit


def montar(descoberta: Mapping[str, Any], sinais: Sequence[str], *, gworld: int, buildid: str,
           modulo: str = MODULO_PADRAO, chave: str = "steam_app_1954200",
           hz: float = 30.0) -> dict[str, Any]:
    sentidos: dict[str, Any] = {}
    derivados: dict[str, Any] = {}
    for pedido in sinais:
        nome, igual, alvo = pedido.partition("=")
        if not igual or not nome:
            raise CacaRecusada(f"o sinal «{pedido}» pede nome=dono:campo")
        partes = alvo.split(":")
        forma = 3 if partes[0] == "comp" else 2
        if len(partes) != forma or not all(partes):
            raise CacaRecusada(f"o sinal «{pedido}» pede nome=pawn:Campo ou nome=comp:Comp:Campo")
        dono, campo = ":".join(partes[:-1]), partes[-1]
        cadeia, tipo, bit = cadeia_do_campo(descoberta, dono, campo, gworld)
        lido = nome if bit is None else f"{nome}{SUFIXO_DO_BYTE}"
        if bit is not None:
            if len(lido) > TETO_DO_NOME:
                raise CacaRecusada(f"o nome «{nome}» passa de {TETO_DO_NOME} letras com o "
                                   f"«{SUFIXO_DO_BYTE}» do byte")
            derivados[nome] = {"expr": f"bit({lido}, {bit})"}
        sentidos[lido] = {"de": "jogo.memoria", "especie": "nivel", "leitura": {
            "tipo": tipo, "modulo": modulo, "base": hexa(cadeia[0]),
            "saltos": [hexa(s) for s in cadeia[1:]], "hz": hz}}
    pedaco: dict[str, Any] = {
        "jogo": {"chave": chave, "builds": {"steam_buildid": [buildid, buildid]},
                 "leitura_de_memoria": "pede"},
        "permissoes": ["ler:jogo.memoria"], "sentidos": sentidos}
    if derivados:
        pedaco["derivados"] = derivados
    return pedaco


def caminho_do_soquete(ambiente: Mapping[str, str] | None = None) -> Path:
    env = os.environ if ambiente is None else ambiente
    base = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / SOQUETE


def pedir(pedido: Mapping[str, Any], caminho: Path, prazo: float = 60.0) -> dict[str, Any]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conexao:
        conexao.settimeout(prazo)
        conexao.connect(str(caminho))
        conexao.sendall(json.dumps(pedido).encode("utf-8") + b"\n")
        resposta = b""
        while not resposta.endswith(b"\n"):
            pedaco = conexao.recv(65536)
            if not pedaco:
                break
            resposta += pedaco
    dados = json.loads(resposta.decode("utf-8") or "null")
    if not isinstance(dados, dict):
        raise CacaRecusada("o leitor respondeu fora da forma")
    if "recusa" in dados:
        raise CacaRecusada(str(dados["recusa"]))
    return dados


def pid_do_jogo(modulo: str, proc: Path = Path("/proc")) -> int:
    for linha in sorted(proc.glob("[0-9]*/cmdline")):
        try:
            primeiro = linha.read_bytes().split(b"\0", 1)[0].decode("utf-8", "replace")
        except OSError:
            continue
        if primeiro.replace("\\", "/").rsplit("/", 1)[-1] == modulo:
            return int(linha.parent.name)
    raise CacaRecusada(f"o {modulo} não está aberto")


def base_do_modulo(pid: int, modulo: str, proc: Path = Path("/proc")) -> int:
    for linha in (proc / str(pid) / "maps").read_text(encoding="utf-8", errors="replace").splitlines():
        partes = linha.split(maxsplit=5)
        if len(partes) == 6 and Path(partes[5]).name == modulo and int(partes[2], 16) == 0:
            return int(partes[0].split("-")[0], 16)
    raise CacaRecusada(f"o {modulo} não aparece na memória do processo {pid}")


def principal(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=DESCRICAO)
    sub = parser.add_subparsers(dest="ordem", required=True)
    mundo = sub.add_parser("mundo", help="começa a caça do GWorld pelo endereço do mundo")
    mundo.add_argument("--endereco", required=True)
    mundo.add_argument("--modulo", default=MODULO_PADRAO)
    refinar = sub.add_parser("refinar", help="fica com quem aponta para o mundo novo")
    refinar.add_argument("--token", required=True)
    refinar.add_argument("--endereco", required=True)
    refinar.add_argument("--modulo", default=MODULO_PADRAO)
    base = sub.add_parser("base", help="converte o endereço achado em deslocamento no módulo")
    base.add_argument("--endereco", required=True)
    base.add_argument("--modulo", default=MODULO_PADRAO)
    monta = sub.add_parser("montar", help="escreve o pedaço da receita")
    monta.add_argument("--descoberta", required=True, type=Path)
    monta.add_argument("--gworld", required=True)
    monta.add_argument("--buildid", required=True)
    monta.add_argument("--sinal", action="append", required=True)
    monta.add_argument("--modulo", default=MODULO_PADRAO)
    monta.add_argument("--chave", default="steam_app_1954200")
    args = parser.parse_args(argv)
    try:
        if args.ordem == "mundo":
            resposta = pedir({"verbo": "varrer", "tipo": "u64", "valor": numero(args.endereco),
                              "modulo": args.modulo}, caminho_do_soquete())
        elif args.ordem == "refinar":
            resposta = pedir({"verbo": "refinar", "token": args.token, "comparacao": "igual",
                              "valor": numero(args.endereco)}, caminho_do_soquete())
            if isinstance(resposta.get("endereco"), int):
                inicio = base_do_modulo(pid_do_jogo(args.modulo), args.modulo)
                resposta["gworld"] = hexa(resposta["endereco"] - inicio)
        elif args.ordem == "base":
            pid = pid_do_jogo(args.modulo)
            inicio = base_do_modulo(pid, args.modulo)
            resposta = {"pid": pid, "base": hexa(inicio),
                        "gworld": hexa(numero(args.endereco) - inicio)}
        else:
            linhas = args.descoberta.read_text(encoding="utf-8").splitlines()
            resposta = montar(ler_descoberta(linhas), args.sinal, gworld=numero(args.gworld),
                              buildid=str(args.buildid), modulo=args.modulo, chave=args.chave)
    except (CacaRecusada, OSError, ValueError) as exc:
        print(f"recusado: {exc}", file=sys.stderr)
        return 1
    if "endereco" in resposta and isinstance(resposta["endereco"], int):
        resposta["endereco"] = hexa(resposta["endereco"])
    print(json.dumps(resposta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
