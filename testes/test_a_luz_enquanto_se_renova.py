from __future__ import annotations

import asyncio
import json
from itertools import pairwise
from typing import Any

import pytest
from apoio import DOIS, QUATRO, QUATRO_CONTROLES, TRES, UM, EscritasDeMentira
from test_a_receita_dont_scream_together import ARQUIVO, NO_LIMITE, _microfone, _rampa
from test_o_universal import TIQUE, Evento, _correr

from motor.arbitragem import Pedido
from motor.laco import Motor
from motor.saida import ATE_MS_DO_CONTINUO, RENOVA_MS, TETO_POR_CONTROLE, Saida
from receita.formato import ler_receita

LUZES_DA_VOZ = ("luz_da_voz", "luz_perto_do_limite", "luz_no_limite")
GRITO_MS = (1000, 9000)


def _motor_enquanto(controles: list[dict[str, Any]] = QUATRO_CONTROLES) -> Motor:
    bruto = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    for nome in LUZES_DA_VOZ:
        bruto["efeitos"][nome].pop("dura_ms")
    motor = Motor(ler_receita(json.dumps(bruto).encode()))
    motor.controles(list(controles))
    return motor


def _grito(quem: str, ate_ms: int = 12_000) -> list[tuple[float, Evento]]:
    mesa = [UM, DOIS, TRES, QUATRO]
    linha: list[tuple[float, Evento]] = []
    for t in range(0, ate_ms, 250):
        alto = GRITO_MS[0] <= t < GRITO_MS[1]
        linha += _microfone(t, {u: 0.8 if alto and u == quem else 0.0 for u in mesa},
                            {u: u == quem for u in mesa})
    return linha


def _luzes(porta: EscritasDeMentira, uniq: str) -> list[tuple[float, list[int], Any]]:
    return [(t, p["rgb"], p.get("ate_ms")) for t, p in porta.de("luz.set") if p["uniq"] == uniq]


@pytest.mark.parametrize("quem", [UM, DOIS, TRES, QUATRO])
def test_a_luz_enquanto_se_renova_no_prazo_ate_a_regra_acabar_de_p1_a_p4(quem: str) -> None:
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    _correr(_motor_enquanto(), porta, 12_000, _grito(quem))
    assert {p["uniq"] for _, p in porta.de("luz.set")} == {quem}
    luzes = _luzes(porta, quem)
    renovadas = [(t, ate) for t, rgb, ate in luzes if ate == ATE_MS_DO_CONTINUO]
    assert len(renovadas) >= 4, luzes
    assert round(renovadas[0][0]) == GRITO_MS[0]
    assert all(rgb == NO_LIMITE[quem] for _, rgb, _ in luzes)
    instantes = [t for t, _ in renovadas]
    assert max(b - a for a, b in pairwise(instantes)) <= RENOVA_MS + TIQUE
    assert instantes[-1] + ATE_MS_DO_CONTINUO >= GRITO_MS[1]


@pytest.mark.parametrize("quem", [UM, DOIS, TRES, QUATRO])
@pytest.mark.parametrize("devolve", [False, True])
def test_a_regra_que_acaba_solta_a_luz_no_mesmo_tique_com_ate_ms_de_um(devolve: bool,
                                                                       quem: str) -> None:
    porta = EscritasDeMentira(com_haptica=True, com_som=True, devolve=devolve)
    _correr(_motor_enquanto(), porta, 12_000, _grito(quem))
    assert {p["uniq"] for _, p in porta.de("luz.set")} == {quem}
    luzes = _luzes(porta, quem)
    t_fim, rgb, ate = luzes[-1]
    assert (round(t_fim), rgb, ate) == (GRITO_MS[1], NO_LIMITE[quem], 1)
    assert [ate for _, _, ate in luzes].count(1) == 1
    assert not [t for t, _, _ in luzes if t > t_fim]


def test_a_extensao_que_sai_solta_a_luz_enquanto_na_hora() -> None:
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    saida, _ = _correr(_motor_enquanto(), porta, 5000, _grito(UM))
    assert _luzes(porta, UM)[-1][2] == ATE_MS_DO_CONTINUO
    porta.agora = 5001.0
    asyncio.run(saida.soltar_tudo(5001.0))
    assert _luzes(porta, UM)[-1] == (5001.0, NO_LIMITE[UM], 1)


def test_a_luz_com_dura_ms_segue_com_as_tres_escritas_de_hoje() -> None:
    from test_a_receita_dont_scream_together import _motor

    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    _correr(_motor(QUATRO_CONTROLES[:1]), porta, 10_000, _rampa(UM, [UM]))
    assert [(round(t), ate) for t, _, ate in _luzes(porta, UM)] == [
        (1000, 1500), (2500, 1500), (4000, 1500)]


def _luz_viva() -> dict[tuple[str, str, str], Pedido]:
    pedido = Pedido(UM, "luz", "-", "luz_no_limite", 1.0, 0, 0.0, 0,
                    {"rgb": NO_LIMITE[UM], "brilho": 1.0})
    return {pedido.vaga: pedido}


def test_a_renovacao_da_luz_conta_no_teto_e_espera_a_vaga() -> None:
    porta = EscritasDeMentira()
    saida = Saida(porta.pedir)

    async def correr() -> None:
        await saida.aplicar(0.0, _luz_viva())
        renova = RENOVA_MS
        for k in range(TETO_POR_CONTROLE):
            saida.janela.append((renova - 500.0 + k, UM))
        porta.agora = renova
        await saida.aplicar(renova, _luz_viva())
        assert saida.tirar_os_desfechos()[2] == [(UM, "luz")]
        assert len(porta.de("luz.set")) == 1
        porta.agora = renova + 500.0
        await saida.aplicar(renova + 500.0, _luz_viva())

    asyncio.run(correr())
    assert [(t, p["ate_ms"]) for t, p in porta.de("luz.set")] == [
        (0.0, ATE_MS_DO_CONTINUO), (RENOVA_MS + 500.0, ATE_MS_DO_CONTINUO)]
    assert sum(1 for _, u in saida.janela if u == UM) <= TETO_POR_CONTROLE


def test_a_soltura_da_luz_passa_o_teto_cheio_no_mesmo_tique() -> None:
    porta = EscritasDeMentira()
    saida = Saida(porta.pedir)
    fim = 1000.0

    async def correr() -> None:
        await saida.aplicar(0.0, _luz_viva())
        saida.tirar_os_desfechos()
        for k in range(TETO_POR_CONTROLE):
            saida.janela.append((fim - 500.0 + k, UM))
        porta.agora = fim
        await saida.aplicar(fim, {})
        assert saida.tirar_os_desfechos() == ([], [], [])
        porta.agora = fim + TIQUE
        await saida.aplicar(fim + TIQUE, {})

    asyncio.run(correr())
    assert [(t, p["ate_ms"]) for t, p in porta.de("luz.set")] == [
        (0.0, ATE_MS_DO_CONTINUO), (fim, 1)]
    assert saida.escrito == {}
