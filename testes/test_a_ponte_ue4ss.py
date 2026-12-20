from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import shutil
import socket
import subprocess
import threading
from pathlib import Path
from typing import Any

import pytest
from apoio import RAIZ

from receita.formato import ler_receita

PONTE = RAIZ / "ponte-ue4ss"


def _cacar() -> Any:
    molde = importlib.util.spec_from_file_location("cacar_cadeias", PONTE / "cacar_cadeias.py")
    assert molde is not None and molde.loader is not None
    modulo = importlib.util.module_from_spec(molde)
    molde.loader.exec_module(modulo)
    return modulo


cacar = _cacar()

DESCOBERTA = [
    {"tipo": "personagem", "classe": "BlueprintGeneratedClass /Game/BP_Kena.BP_Kena_C",
     "endereco": "0x1000"},
    {"tipo": "mundo", "endereco": "0xABC000"},
    {"tipo": "motor", "classe": "World", "campo": "OwningGameInstance", "desloc": "0x180"},
    {"tipo": "motor", "classe": "GameInstance", "campo": "LocalPlayers", "desloc": "0x38"},
    {"tipo": "motor", "classe": "Player", "campo": "PlayerController", "desloc": "0x30"},
    {"tipo": "motor", "classe": "PlayerController", "campo": "AcknowledgedPawn",
     "desloc": "0x2A0"},
    {"tipo": "campo", "dono": "pawn", "campo": "BowCharge", "tipo_valor": "f32",
     "desloc": "0x5F0", "valor": 0},
    {"tipo": "campo", "dono": "comp:ShieldComponent", "comp_desloc": "0x4A8",
     "campo": "ShieldHealth", "tipo_valor": "f32", "desloc": "0x1C4", "valor": 80},
    {"tipo": "campo", "dono": "comp:ShieldComponent", "comp_desloc": "0x4A8",
     "campo": "bShieldUp", "tipo_valor": "bool", "desloc": "0x1C0", "mascara": 4, "valor": 0},
    {"tipo": "campo", "dono": "pawn", "campo": "Ticks", "tipo_valor": "i64", "desloc": "0x600"},
    {"tipo": "mudou", "dono": "pawn", "campo": "BowCharge", "valor": 0.5},
]


def _descoberta() -> dict[str, Any]:
    return cacar.ler_descoberta(json.dumps(linha) for linha in DESCOBERTA)


@pytest.mark.skipif(shutil.which("lua5.4") is None, reason="sem o lua5.4")
def test_as_provas_em_lua_da_ponte_passam() -> None:
    feito = subprocess.run(["lua5.4", str(PONTE / "testes" / "rodar.lua")], capture_output=True,
                           text=True, timeout=60, check=False)
    assert feito.returncode == 0, feito.stderr
    assert "provas passaram" in feito.stdout


def test_a_cadeia_do_campo_segue_o_motor_e_o_componente() -> None:
    descoberta = _descoberta()
    assert descoberta["mundos"] == [0xABC000]
    cadeia, tipo, bit = cacar.cadeia_do_campo(descoberta, "pawn", "BowCharge", 0x5A3B2C0)
    assert (cadeia, tipo, bit) == ([0x5A3B2C0, 0x180, 0x38, 0, 0x30, 0x2A0, 0x5F0], "f32", None)
    cadeia, _, _ = cacar.cadeia_do_campo(descoberta, "comp:ShieldComponent", "ShieldHealth", 1)
    assert cadeia == [1, 0x180, 0x38, 0, 0x30, 0x2A0, 0x4A8, 0x1C4]
    assert len(cadeia) == cacar.TETO_DE_ELOS


@pytest.mark.parametrize(("dono", "campo", "frase"), [
    ("pawn", "Ticks", "que a receita não lê"),
    ("pawn", "Nada", "não anotou"),
    ("pawn", "bDoisBits", "não é um bit só"),
], ids=["inteiro-de-64", "campo-que-falta", "mascara-de-dois-bits"])
def test_o_campo_que_a_memoria_nao_le_recusa_com_a_frase(dono: str, campo: str,
                                                          frase: str) -> None:
    descoberta = cacar.ler_descoberta(json.dumps(linha) for linha in [*DESCOBERTA, {
        "tipo": "campo", "dono": "pawn", "campo": "bDoisBits", "tipo_valor": "bool",
        "desloc": "0x610", "mascara": 6}])
    with pytest.raises(cacar.CacaRecusada, match=frase):
        cacar.cadeia_do_campo(descoberta, dono, campo, 1)


@pytest.mark.parametrize(("mascara", "byte", "bit"), [(4, 0, 2), (1, 0, 0), (128, 0, 7),
                                                       (0x400, 1, 2)])
def test_o_booleano_em_bit_le_o_byte_dele_e_guarda_a_posicao(mascara: int, byte: int,
                                                              bit: int) -> None:
    descoberta = cacar.ler_descoberta(json.dumps(linha) for linha in [*DESCOBERTA, {
        "tipo": "campo", "dono": "pawn", "campo": "bMirando", "tipo_valor": "bool",
        "desloc": "0x620", "mascara": mascara}])
    cadeia, tipo, achado = cacar.cadeia_do_campo(descoberta, "pawn", "bMirando", 1)
    assert (cadeia[-1], tipo, achado) == (0x620 + byte, "u8", bit)


def test_o_booleano_em_bit_vira_o_byte_lido_e_o_derivado_que_tira_o_bit() -> None:
    pedaco = cacar.montar(_descoberta(), ["escudo=comp:ShieldComponent:bShieldUp"],
                          gworld=0x5A3B2C0, buildid="9876543")
    assert pedaco["derivados"] == {"escudo": {"expr": "bit(escudo_byte, 2)"}}
    assert pedaco["sentidos"]["escudo_byte"]["leitura"]["tipo"] == "u8"
    receita = {
        "formato": 1, "motor": ">=1,<2", **pedaco,
        "efeitos": {"verde": {"canal": "luz", "cor": "#00ff66", "brilho": 1.0}},
        "regras": [{"quando": "escudo", "entao": "verde"}],
    }
    lida = ler_receita(json.dumps(receita, ensure_ascii=False))
    assert lida.ordem.index("escudo") >= 0
    with pytest.raises(cacar.CacaRecusada, match="passa de 32 letras"):
        cacar.montar(_descoberta(), ["e" * 28 + "=comp:ShieldComponent:bShieldUp"],
                     gworld=1, buildid="1")


def test_a_descoberta_sem_o_motor_recusa() -> None:
    sem_motor = cacar.ler_descoberta(json.dumps(linha) for linha in DESCOBERTA
                                     if linha["tipo"] != "motor")
    with pytest.raises(cacar.CacaRecusada, match="não anotou o motor"):
        cacar.cadeia_do_campo(sem_motor, "pawn", "BowCharge", 1)


def test_o_pedaco_montado_entra_numa_receita_que_o_validador_aceita() -> None:
    pedaco = cacar.montar(_descoberta(), ["arco_carga=pawn:BowCharge",
                                          "escudo=comp:ShieldComponent:ShieldHealth"],
                          gworld=0x5A3B2C0, buildid="9876543")
    receita = {
        "formato": 1, "motor": ">=1,<2", **pedaco,
        "estados": {"puxado": {"quando": "arco_carga > 0.5"}},
        "efeitos": {"arco": {"canal": "gatilho", "modo": "rampa", "lado": "r2", "inicio": 1,
                             "fim": 8, "forca_inicio": 1, "forca_fim": 6}},
        "regras": [{"quando": "puxado", "entao": "arco"}],
    }
    lida = ler_receita(json.dumps(receita, ensure_ascii=False))
    memoria = lida.pedido_do_topico("jogo.memoria")["memoria"]
    assert memoria["faixa"] == {"min": 9876543, "max": 9876543}
    arco = next(e for e in memoria["entradas"] if e["nome"] == "arco_carga")
    assert arco["cadeia_de_ponteiros"] == [0x5A3B2C0, 0x180, 0x38, 0, 0x30, 0x2A0, 0x5F0]
    assert arco["modulo"] == "Kena-Win64-Shipping.exe"


@pytest.mark.parametrize("sinal", ["arco_carga", "arco_carga=", "arco_carga=pawn",
                                   "arco_carga=comp:ShieldComponent"])
def test_o_sinal_fora_da_forma_recusa(sinal: str) -> None:
    with pytest.raises(cacar.CacaRecusada):
        cacar.montar(_descoberta(), [sinal], gworld=1, buildid="1")


def test_o_pedido_ao_leitor_vai_numa_linha_e_a_recusa_vira_excecao(tmp_path: Path) -> None:
    caminho = tmp_path / "leitor.sock"
    servidor = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    servidor.bind(str(caminho))
    servidor.listen(2)
    vistos: list[dict[str, Any]] = []

    def atender() -> None:
        for resposta in ({"token": "abc", "contagem": 3}, {"recusa": "A chave está desligada."}):
            conexao, _ = servidor.accept()
            with conexao:
                vistos.append(json.loads(conexao.makefile("rb").readline()))
                conexao.sendall(json.dumps(resposta).encode() + b"\n")

    fio = threading.Thread(target=atender, daemon=True)
    fio.start()
    pedido = {"verbo": "varrer", "tipo": "u64", "valor": 0xABC000,
              "modulo": "Kena-Win64-Shipping.exe"}
    assert cacar.pedir(pedido, caminho, prazo=5) == {"token": "abc", "contagem": 3}
    with pytest.raises(cacar.CacaRecusada, match="desligada"):
        cacar.pedir({"verbo": "refinar", "token": "abc"}, caminho, prazo=5)
    fio.join(5)
    servidor.close()
    assert vistos[0] == pedido


def test_o_jogo_se_acha_pelo_primeiro_argumento_e_a_base_pelo_mapa(tmp_path: Path) -> None:
    for pid, linha in ((10, b"bash\0-c\0echo Kena-Win64-Shipping.exe\0"),
                       (20, b"Z:\\jogos\\Kena\\Binaries\\Win64\\Kena-Win64-Shipping.exe\0")):
        pasta = tmp_path / str(pid)
        pasta.mkdir()
        (pasta / "cmdline").write_bytes(linha)
    (tmp_path / "20" / "maps").write_text(
        "140000000-140001000 r--p 00000000 08:01 42 /jogos/Kena-Win64-Shipping.exe\n"
        "140001000-145000000 r-xp 00001000 08:01 42 /jogos/Kena-Win64-Shipping.exe\n")
    assert cacar.pid_do_jogo("Kena-Win64-Shipping.exe", proc=tmp_path) == 20
    assert cacar.base_do_modulo(20, "Kena-Win64-Shipping.exe", proc=tmp_path) == 0x140000000
    with pytest.raises(cacar.CacaRecusada, match="não está aberto"):
        cacar.pid_do_jogo("Outro.exe", proc=tmp_path)


def test_a_receita_de_prova_pede_a_memoria_e_pinta_de_verde_quando_a_ponte_sobe() -> None:
    from apoio import UM
    from test_o_universal import TatoVivoDeMentira, _correr

    from motor.laco import Motor

    receita = ler_receita((PONTE / "receita-de-prova.json").read_bytes())
    assert receita.dados["jogo"]["leitura_de_memoria"] == "pede"
    assert receita.pedido_do_topico("jogo.memoria")["memoria"]["entradas"] == [
        {"nome": "ponte_viva", "ponte": "ponte_viva"}]
    motor = Motor(receita)
    motor.controles([{"uniq": UM, "jogador": 1}])
    porta = TatoVivoDeMentira()
    viva = [(t, ("jogo.memoria", "jogo.memoria", None, {"ponte_viva": 1.0, "t": t / 1000}))
            for t in (500, 1000, 1500)]
    _correr(motor, porta, 2500, viva)
    assert [p["rgb"] for _, p in porta.de("luz.set")][:1] == [[0, 255, 102]]


APPID = "9912345"
EXE = f"Prova{APPID}-Win64-Shipping.exe"


def _biblioteca(casa: Path) -> Path:
    steamapps = casa / "home" / ".local" / "share" / "Steam" / "steamapps"
    win64 = steamapps / "common" / "Prova" / "Prova" / "Binaries" / "Win64"
    win64.mkdir(parents=True)
    (steamapps / f"appmanifest_{APPID}.acf").write_text(
        f'"AppState"\n{{\n\t"appid"\t\t"{APPID}"\n\t"installdir"\t\t"Prova"\n}}\n',
        encoding="utf-8")
    (win64 / EXE).write_bytes(b"")
    return win64


def _instalar(casa: Path, *args: str) -> subprocess.CompletedProcess[str]:
    (casa / "tmp").mkdir(exist_ok=True)
    ambiente = {"PATH": "/usr/bin:/bin", "HOME": str(casa / "home"), "TMPDIR": str(casa / "tmp")}
    return subprocess.run(["bash", str(PONTE / "instalar-ponte.sh"), "--appid", APPID,
                           "--sem-assinatura", *args], env=ambiente, capture_output=True,
                          text=True, timeout=60, check=False)


def _pasta(win64: Path) -> dict[str, bytes]:
    return {str(p.relative_to(win64)): p.read_bytes() for p in win64.rglob("*") if p.is_file()}


def test_o_instalador_nao_troca_o_dwmapi_que_nao_pos(tmp_path: Path) -> None:
    win64 = _biblioteca(tmp_path)
    (win64 / "dwmapi.dll").write_bytes(b"de outro mod")
    antes = _pasta(win64)
    feito = _instalar(tmp_path, "--ue4ss", str(tmp_path / "nem-chega-a-abrir.zip"))
    assert feito.returncode == 1
    assert "que não foi este script que pôs" in feito.stderr
    assert _pasta(win64) == antes


def test_o_instalador_recusa_o_ue4ss_de_outro_sha256(tmp_path: Path) -> None:
    win64 = _biblioteca(tmp_path)
    falso = tmp_path / "UE4SS_v3.0.1.zip"
    falso.write_bytes(b"PK\x05\x06" + bytes(18))
    feito = _instalar(tmp_path, "--ue4ss", str(falso))
    assert feito.returncode == 1
    assert "o sha256 do UE4SS não bate" in feito.stderr
    assert set(_pasta(win64)) == {EXE}


def test_o_instalador_espera_o_jogo_fechar(tmp_path: Path) -> None:
    win64 = _biblioteca(tmp_path)
    sono = shutil.which("sleep")
    assert sono is not None
    jogo = subprocess.Popen([f"Z:\\jogos\\Prova\\Binaries\\Win64\\{EXE}", "30"], executable=sono)
    try:
        feito = _instalar(tmp_path, "--remover")
    finally:
        jogo.kill()
        jogo.wait()
    assert feito.returncode == 1
    assert "feche o jogo" in feito.stderr
    assert set(_pasta(win64)) == {EXE}


def test_o_remover_tira_so_o_que_bate_com_a_lista_e_deixa_o_que_mudou(tmp_path: Path) -> None:
    win64 = _biblioteca(tmp_path)
    scripts = win64 / "Mods" / "HefestoPonte" / "Scripts"
    scripts.mkdir(parents=True)
    (win64 / "dwmapi.dll").write_bytes(b"posto")
    (scripts / "config.lua").write_bytes(b"mudado depois")
    lista = "".join(f"{hashlib.sha256(conteudo).hexdigest()}  {nome}\n" for nome, conteudo in (
        ("dwmapi.dll", b"posto"), ("Mods/HefestoPonte/Scripts/config.lua", b"como foi posto")))
    (win64 / ".hefesto-ponte.sha256").write_text(lista, encoding="utf-8")
    feito = _instalar(tmp_path, "--remover")
    assert feito.returncode == 0, feito.stderr
    assert "fica (mudou depois da instalação ou já saiu): Mods/HefestoPonte/Scripts/config.lua" in (
        feito.stdout)
    assert set(_pasta(win64)) == {EXE, "Mods/HefestoPonte/Scripts/config.lua"}


CAIXA_PELA_PONTE = """
package.path = arg[1] .. "/?.lua;" .. package.path
local Ponte = require("main")
local ambiente = {SteamAppId = arg[2], TEMP = arg[3]}
local passo = Ponte.montar({
    getenv = function(nome) return ambiente[nome] end,
    separador = "/",
    relogio = function() return 1000 end,
    abrir = io.open,
    achar = function() return nil end,
    registrar = function() end,
})
passo()
"""


@pytest.mark.skipif(shutil.which("lua5.4") is None, reason="sem o lua5.4")
def test_a_caixa_que_a_ponte_escreve_no_prefixo_e_a_que_o_leitor_le(tmp_path: Path) -> None:
    prefixo = tmp_path / "compatdata" / APPID
    temp = prefixo.joinpath("pfx", "drive_c", "users", "steamuser", "AppData", "Local", "Temp")
    temp.mkdir(parents=True)
    leitor = importlib.import_module("hefesto_dualsense4unix.integrations.leitor_do_estado")
    caminho_da_caixa = getattr(leitor, "caminho_da_caixa", None)
    if caminho_da_caixa is not None:
        assert caminho_da_caixa({"STEAM_COMPAT_DATA_PATH": str(prefixo),
                                 "SteamAppId": APPID}) == temp / f"hefesto-ponte-{APPID}.txt"
        caixa = leitor.CaixaPostal(temp / f"hefesto-ponte-{APPID}.txt")
    roteiro = tmp_path / "caixa.lua"
    roteiro.write_text(CAIXA_PELA_PONTE, encoding="utf-8")
    feito = subprocess.run(["lua5.4", str(roteiro), str(PONTE / "HefestoPonte" / "Scripts"),
                            APPID, str(temp)], capture_output=True, text=True, timeout=30,
                           check=False)
    assert feito.returncode == 0, feito.stderr
    bruto = (temp / f"hefesto-ponte-{APPID}.txt").read_bytes()
    assert len(bruto) == 1024
    assert bruto.split(b"\n", 1)[0] == b"HP1|1|1000|ponte_viva=1|1"
    if caminho_da_caixa is not None:
        assert leitor.ler_registro_da_ponte(bruto) == (1, {"ponte_viva": 1.0})
        assert caixa.ler() == {"ponte_viva": 1.0}
