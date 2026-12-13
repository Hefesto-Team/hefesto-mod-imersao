from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from apoio import DOIS, QUATRO, RAIZ, TRES, UM, EscritasDeMentira, manifesto_pelo_hefesto
from test_o_universal import TIQUE, entradas, rumble

import opcoes as ajustes
import servidor
from receita.formato import ler_receita

MESA: list[dict[str, Any]] = [
    {"uniq": UM, "jogador": 1, "cor": "Cosmic Red", "transporte": "usb"},
    {"uniq": DOIS, "jogador": 2, "cor": "Starlight Blue", "transporte": "bt"},
    {"uniq": TRES, "jogador": 3, "cor": "White", "transporte": "usb"},
    {"uniq": QUATRO, "jogador": 4, "cor": "Galactic Purple", "transporte": "bt"},
]
EM_CENA = ("perfil.jogo", "perfil.trocou", None, {
    "perfil": "Jogo", "jogo": "steam_app_1912410", "em_cena": True, "estilo": None,
    "controles": [], "t": 1.0})


class PortaDaMesa(EscritasDeMentira):
    def __init__(self, controles: list[dict[str, Any]]) -> None:
        super().__init__(com_haptica=True, com_som=True)
        self.controles = controles
        self.estados: list[dict[str, Any]] = []

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        if metodo == "controles.lista":
            return {"controles": self.controles}
        if metodo == "acessorios.estado":
            self.estados.append(params)
            return {"status": "ok"}
        if metodo in ("eventos.assinar", "eventos.desassinar", "extensao.resposta"):
            return {"status": "ok"}
        return await super().pedir(metodo, params)


def _impacto(alvo: str, valor: bool) -> dict[str, Any]:
    return {"method": "evento", "params": {
        "topico": "extensao.acao", "nome": "extensao.acao", "uniq": None,
        "dados": {"mod": "imersao", "acao": ajustes.CONTROLE_DO_IMPACTO, "alvo": alvo,
                  "valor": valor}}}


def _extensao(porta: PortaDaMesa, dados: Path, desligados: tuple[str, ...] = (),
              receita: Any = None) -> servidor.Extensao:
    async def montar() -> servidor.Extensao:
        extensao = servidor.Extensao(porta, receita or servidor.carregar_o_universal(),  # type: ignore[arg-type]
                                     None, dados)
        await extensao.atualizar_os_controles()
        await extensao.publicar_o_estado()
        for alvo in desligados:
            await extensao.ao_evento(_impacto(alvo, False))
        return extensao
    return asyncio.run(montar())


def _correr(extensao: servidor.Extensao, porta: PortaDaMesa, de_ms: float, ate_ms: float,
            eventos: list[tuple[float, Any]] | None = None) -> None:
    fila = sorted(eventos or [], key=lambda e: e[0])

    async def correr() -> None:
        k = 0
        while (t := de_ms + k * TIQUE) <= ate_ms:
            while fila and fila[0][0] <= t + 1e-6:
                extensao.motor.evento(*fila.pop(0)[1])
            porta.agora = t
            await extensao.saida.aplicar(t, extensao.motor.passo(t))
            k += 1

    asyncio.run(correr())


def _golpes(controles: list[dict[str, Any]]) -> list[tuple[float, Any]]:
    eventos: list[tuple[float, Any]] = []
    for n, controle in enumerate(controles):
        uniq, transporte, t = str(controle["uniq"]), str(controle["transporte"]), 100 + n * 1200
        eventos += [(t, entradas(uniq, 0, 200, transporte)), (t + 100, rumble(uniq, 180)),
                    (t + 200, rumble(uniq, 0)), (t + 500, entradas(uniq, 200, 0, transporte)),
                    (t + 600, rumble(uniq, 180)), (t + 700, rumble(uniq, 0))]
    return eventos


def _gatilhos(porta: PortaDaMesa, uniq: str) -> list[dict[str, Any]]:
    return [p for _, p in porta.de("gatilho.set") if p["uniq"] == uniq]


def test_o_controle_que_desliga_o_impacto_nao_recebe_o_gatilho_e_os_outros_recebem(
        tmp_path: Path) -> None:
    porta = PortaDaMesa(MESA)
    extensao = _extensao(porta, tmp_path, ("jogador-2", "jogador-3"))
    _correr(extensao, porta, 0, 5200, _golpes(MESA))
    for uniq in (UM, QUATRO):
        assert {p["lado"] for p in _gatilhos(porta, uniq) if p["modo"] != "Off"} == {
            "esquerdo", "direito"}, uniq
    for uniq in (DOIS, TRES):
        assert _gatilhos(porta, uniq) == [], uniq
        assert any("gatilhos" in p for _, p in porta.de("corpo.ligar") if p["uniq"] == uniq)


def test_a_chave_do_cartao_nasce_ligada_e_volta_desligada_do_controles_json(
        tmp_path: Path) -> None:
    porta = PortaDaMesa(MESA)
    _extensao(porta, tmp_path, ("jogador-4",))
    guardado = json.loads((tmp_path / ajustes.ARQUIVO_DOS_CONTROLES).read_text(encoding="utf-8"))
    assert guardado == {"calados": [], ajustes.SEM_IMPACTO: ["jogador-4"]}
    de_novo = PortaDaMesa(MESA)
    _extensao(de_novo, tmp_path)
    chaves = {a["id"]: next(c for c in a["controles"] if c["id"] == ajustes.CONTROLE_DO_IMPACTO)
              for a in de_novo.estados[-1]["aparelhos"]}
    assert {i: c["valor"] for i, c in chaves.items()} == {
        "jogador-1": True, "jogador-2": True, "jogador-3": True, "jogador-4": False}
    assert all((c["tipo"], c["rotulo"]) == ("chave", "Impacto nos gatilhos")
               for c in chaves.values())


def test_a_porta_do_hefesto_aceita_o_cartao_com_a_chave(tmp_path: Path) -> None:
    do_hefesto = pytest.importorskip("hefesto_dualsense4unix.mods.porta")
    manifesto = manifesto_pelo_hefesto(
        pytest.importorskip("hefesto_dualsense4unix.mods.manifesto"))
    porta = PortaDaMesa(MESA)
    _extensao(porta, tmp_path, ("jogador-1",))
    acoes = frozenset(a.id for a in manifesto.aparelhos_acoes.acoes)
    validado = do_hefesto.estado_dos_acessorios("imersao", porta.estados[-1],
                                                acoes_dos_aparelhos=acoes)
    assert [[c["id"] for c in a["controles"]] for a in validado["aparelhos"]] == [
        ["forca", "volume", ajustes.CONTROLE_DO_IMPACTO]] * 4
    assert validado["aparelhos"][0]["controles"][2]["valor"] is False


def test_desligar_no_meio_solta_o_gatilho_que_estava_preso(tmp_path: Path) -> None:
    receita = ler_receita((RAIZ / "receitas" / "estudadas" / "minecraft-dungeons-ii.json")
                          .read_bytes())
    porta = PortaDaMesa(MESA)
    extensao = _extensao(porta, tmp_path, receita=receita)
    extensao.motor.evento(*EM_CENA)
    _correr(extensao, porta, 0, 1000)
    assert all(_gatilhos(porta, c["uniq"])[-1]["modo"] == "Bow" for c in MESA)
    asyncio.run(extensao.ao_evento(_impacto("jogador-3", False)))
    _correr(extensao, porta, 1000 + TIQUE, 2000)
    assert _gatilhos(porta, TRES)[-1]["modo"] == "Off"
    assert all(_gatilhos(porta, u)[-1]["modo"] == "Bow" for u in (UM, DOIS, QUATRO))
    asyncio.run(extensao.ao_evento(_impacto("jogador-3", True)))
    _correr(extensao, porta, 2000 + TIQUE, 3000)
    assert _gatilhos(porta, TRES)[-1]["modo"] == "Bow"


def test_o_controle_que_volta_por_outra_porta_segue_sem_o_impacto(tmp_path: Path) -> None:
    porta = PortaDaMesa(MESA)
    extensao = _extensao(porta, tmp_path, ("jogador-2",))
    novo = "aa:bb:cc:00:00:22"
    porta.controles = [MESA[0], {**MESA[1], "uniq": novo, "transporte": "usb"}]
    asyncio.run(extensao.atualizar_os_controles())
    _correr(extensao, porta, 0, 2600, _golpes(porta.controles))
    assert _gatilhos(porta, novo) == []
    assert _gatilhos(porta, UM)


def test_o_testar_diz_que_o_impacto_esta_desligado_naquele_controle(tmp_path: Path) -> None:
    porta = PortaDaMesa(MESA)
    extensao = _extensao(porta, tmp_path, ("jogador-4",))
    teste = extensao.testar("testar_gatilhos")
    assert teste.veredito[QUATRO] == (False, servidor.MOTIVO_SEM_IMPACTO)
    assert all(u not in teste.veredito for u in (UM, DOIS, TRES))
    golpe = extensao.testar("testar_golpe")
    assert QUATRO not in golpe.veredito
