from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from apoio import DOIS, QUATRO, QUATRO_CONTROLES, RAIZ, TRES, UM, EscritasDeMentira
from test_o_universal import Evento, _correr, som

import servidor
from motor.laco import Motor
from receita.biblioteca import Biblioteca
from receita.formato import Receita, ler_receita

ARQUIVO = RAIZ / "receitas" / "estudadas" / "dont-scream-together.json"
CHAVE = "steam_app_2692990"
AZUL, LARANJA, VERMELHO = [0, 64, 255], [255, 128, 0], [255, 0, 0]


def _copia_dos_niveis(mesa: list[str], picos: dict[str, Any], mudos: dict[str, bool | None],
                      do_jogo: dict[str, bool | None], t: float) -> list[dict[str, Any]]:
    cargas = []
    for uniq in mesa:
        mudo = mudos.get(uniq)
        pico = picos.get(uniq)
        nivel = 0.0 if mudo or not isinstance(pico, (int, float)) else float(pico)
        cargas.append({"uniq": uniq, "nivel": nivel, "mudo": mudo, "do_jogo": do_jogo.get(uniq),
                       "t": t})
    return cargas


def _niveis_de_verdade() -> Any:
    try:
        from hefesto_dualsense4unix.daemon.subsystems.luz_do_mic import niveis_do_microfone
    except ImportError:
        return None
    return niveis_do_microfone


NIVEIS = _niveis_de_verdade() or _copia_dos_niveis


def _microfone(t: float, picos: dict[str, float], do_jogo: dict[str, bool | None],
               mudos: dict[str, bool | None] | None = None) -> list[tuple[float, Evento]]:
    mesa = sorted(picos)
    cargas = NIVEIS(mesa, picos, mudos or dict.fromkeys(mesa, False), do_jogo, t / 1000)
    return [(t, ("microfone.nivel", "microfone.nivel", c["uniq"], c)) for c in cargas]


def _receita() -> Receita:
    return ler_receita(ARQUIVO.read_bytes())


def _motor(controles: list[dict[str, Any]], opcoes: dict[str, Any] | None = None) -> Motor:
    motor = Motor(_receita(), opcoes)
    motor.controles(controles)
    return motor


RAMPA = [(0, 0.02), (1000, 0.2), (2500, 0.45), (4000, 0.8), (6000, 0.45), (7000, 0.2), (8000, 0.0)]


def _voz_em(t: int) -> float:
    return [nivel for desde, nivel in RAMPA if desde <= t][-1]


def _rampa(quem: str, mesa: list[str], grito_dos_outros: float = 0.0,
           ate_ms: int = 10_000) -> list[tuple[float, Evento]]:
    linha: list[tuple[float, Evento]] = []
    for t in range(0, ate_ms, 250):
        picos = {u: (_voz_em(t) if u == quem else grito_dos_outros) for u in mesa}
        linha += _microfone(t, picos, {u: u == quem for u in mesa})
    return linha


def _aviso(porta: EscritasDeMentira, uniq: str) -> tuple[list[Any], list[Any]]:
    luzes = [(round(t), p["rgb"], p["ate_ms"]) for t, p in porta.de("luz.set") if p["uniq"] == uniq]
    tatos = [(round(t), p["forca"], p["bpm"]) for t, p in porta.de("haptica.tocar")  # (noqa-acento)
             if p["uniq"] == uniq and p["lado"] == "esquerdo"]
    return luzes, tatos


def test_a_receita_e_do_jogo_sem_memoria_le_so_o_nivel_e_a_biblioteca_a_escolhe(
        tmp_path: Path) -> None:
    receita = _receita()
    assert receita.dados["jogo"] == {"chave": CHAVE, "leitura_de_memoria": "nao"}  # (noqa-acento)
    assert not [p for p in receita.secao("permissoes") if "memoria" in p]  # (noqa-acento)
    do_microfone = {i: s for i, s in receita.secao("sentidos").items()
                    if s["de"] == "microfone.nivel"}
    assert {s["campo"] for s in do_microfone.values()} == {"nivel", "do_jogo"}
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", tmp_path,
                            servidor.carregar_o_universal)
    escolhida = biblioteca.para(CHAVE)
    assert (escolhida.origem, escolhida.arquivo) == ("estudada", ARQUIVO)


def test_a_voz_que_sobe_esquenta_a_luz_e_aperta_o_tato_antes_do_limite_e_volta_ao_calmo() -> None:
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    _correr(_motor([{"uniq": UM, "jogador": 1}]), porta, 10_000, _rampa(UM, [UM]))
    luzes, tatos = _aviso(porta, UM)
    assert luzes == [(1000, AZUL, 1500), (2500, LARANJA, 1500), (4000, VERMELHO, 1500)]
    assert [(t, f, b) for t, f, b in tatos if f > 0][:2] == [(2500, 0.5, 100), (4000, 0.8, 150)]
    assert (6000, 0.5, 100) in tatos
    assert tatos[-1] == (7000, 0.0, 100)
    assert not [e for e in porta.escritas if e[0] > 7001]


def test_com_dois_controles_so_o_que_o_jogo_escuta_sente_o_aviso_e_o_que_grita_fora_nao() -> None:
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    controles = [{"uniq": UM, "jogador": 1}, {"uniq": DOIS, "jogador": 2}]
    _correr(_motor(controles), porta, 10_000, _rampa(DOIS, [UM, DOIS], grito_dos_outros=0.9))
    assert _aviso(porta, UM) == ([], [])
    luzes, tatos = _aviso(porta, DOIS)
    assert [rgb for _, rgb, _ in luzes] == [AZUL, LARANJA, VERMELHO]
    assert max(f for _, f, _ in tatos) == 0.8


@pytest.mark.parametrize("quem", [UM, DOIS, TRES, QUATRO])
def test_de_p1_a_p4_o_aviso_vai_so_ao_controle_escolhido_no_jogo(quem: str) -> None:
    linha = _rampa(quem, [UM, DOIS, TRES, QUATRO], grito_dos_outros=0.9, ate_ms=6000)
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    _correr(_motor(QUATRO_CONTROLES), porta, 6000, linha)
    assert {p["uniq"] for _, p in porta.de("luz.set")} == {quem}
    assert {p["uniq"] for _, p in porta.de("haptica.tocar")} == {quem}


def test_o_grito_de_repente_acende_a_luz_do_limite_e_o_coracao_rapido_de_uma_vez() -> None:
    linha: list[tuple[float, Evento]] = []
    for t in range(0, 4000, 250):
        linha += _microfone(t, {UM: 0.8 if 1000 <= t < 3000 else 0.0}, {UM: True})
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    _correr(_motor([{"uniq": UM, "jogador": 1}]), porta, 4000, linha)
    assert _aviso(porta, UM) == ([(1000, VERMELHO, 1500)], [(1000, 0.8, 150), (3000, 0.0, 150)])


def test_a_troca_do_microfone_na_lista_do_jogo_leva_o_aviso_ao_controle_novo() -> None:
    linha: list[tuple[float, Evento]] = []
    for t in range(0, 6000, 250):
        linha += _microfone(t, {UM: 0.5, DOIS: 0.5}, {UM: t < 3000, DOIS: t >= 3000})
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    controles = [{"uniq": UM, "jogador": 1}, {"uniq": DOIS, "jogador": 2}]
    _correr(_motor(controles), porta, 6000, linha)
    luzes_um, tatos_um = _aviso(porta, UM)
    luzes_dois, tatos_dois = _aviso(porta, DOIS)
    assert [t for t, _, _ in luzes_um] == [0] and tatos_um[-1] == (3000, 0.0, 100)
    assert not [t for t, f, _ in tatos_um if f > 0 and t >= 3000]
    assert luzes_dois == [(3000, LARANJA, 1500)] and tatos_dois[0] == (3000, 0.5, 100)


def test_na_porta_sem_haptica_o_coracao_do_aviso_bate_no_motor_so_do_controle_do_jogo() -> None:
    porta = EscritasDeMentira(com_haptica=False, com_som=True)
    controles = [{"uniq": UM, "jogador": 1}, {"uniq": DOIS, "jogador": 2}]
    _correr(_motor(controles), porta, 10_000, _rampa(DOIS, [UM, DOIS], grito_dos_outros=0.9))
    assert {p["uniq"] for _, p in porta.de("vibracao.set")} == {DOIS}
    batidas = [(round(t), p["forte"]) for t, p in porta.de("vibracao.set") if p["forte"] > 0]
    assert batidas and batidas[0][0] == 2500 and batidas[-1][0] < 7000
    assert porta.de("vibracao.set")[-1][1]["forte"] == 0
    assert {p["uniq"] for _, p in porta.de("luz.set")} == {DOIS}

def test_o_microfone_mudo_e_o_jogo_que_nao_se_sabe_nao_avisam() -> None:
    for do_jogo, mudo in ((True, True), (None, False), (False, False)):
        linha: list[tuple[float, Evento]] = []
        for t in range(0, 4000, 250):
            linha += _microfone(t, {UM: 0.9}, {UM: do_jogo}, {UM: mudo})
        porta = EscritasDeMentira(com_haptica=True, com_som=True)
        _correr(_motor([{"uniq": UM, "jogador": 1}]), porta, 4000, linha)
        assert not porta.escritas, (do_jogo, mudo)


def test_a_janela_muda_o_aviso_a_luz_desligada_o_coracao_em_zero_e_o_clima_mais_alto() -> None:
    def correr(opcoes: dict[str, Any]) -> tuple[list[Any], list[Any]]:
        porta = EscritasDeMentira(com_haptica=True, com_som=True)
        _correr(_motor([{"uniq": UM, "jogador": 1}], opcoes), porta, 10_000, _rampa(UM, [UM]))
        return _aviso(porta, UM)

    assert correr({"luz_do_dano": False})[0] == []
    assert not [f for _, f, _ in correr({"coracao": 0})[1] if f > 0]  # (noqa-acento)
    luzes, tatos = correr({"clima": 60})
    assert [rgb for _, rgb, _ in luzes] == [AZUL, LARANJA]
    assert [(t, f) for t, f, _ in tatos if f > 0][:1] == [(4000, 0.5)]
    assert correr({"cor_do_dano": "#ff00ff"})[0][-1][1] == [255, 0, 255]


def test_o_estalo_forte_do_jogo_da_o_susto_no_alto_falante_de_todos_com_o_intervalo() -> None:
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    controles = [{"uniq": UM, "jogador": 1}, {"uniq": DOIS, "jogador": 2}]
    linha = [(1000, som("direito", 0.45, 1.0)), (3000, som("esquerdo", 0.45, 3.0)),
             (7000, som("esquerdo", 0.45, 7.0))]
    _correr(_motor(controles), porta, 8000, linha)
    assert [(round(t), p["uniq"], p["som"], p["t"]) for t, p in porta.de("som.tocar")] == [
        (1000, UM, "recorte", 1.0), (1000, DOIS, "recorte", 1.0),
        (7000, UM, "recorte", 7.0), (7000, DOIS, "recorte", 7.0)]
    assert not porta.de("luz.set")


def test_a_copia_dos_niveis_publica_o_que_o_hefesto_publica() -> None:
    de_verdade = _niveis_de_verdade()
    if de_verdade is None:
        pytest.skip("sem o Hefesto no PYTHONPATH não há com que comparar")
    mesa = [UM, DOIS, "aa:bb:cc:00:00:03"]
    picos = {UM: 0.7, DOIS: 0.3}
    mudos: dict[str, bool | None] = {UM: False, DOIS: True}
    do_jogo: dict[str, bool | None] = {UM: True, DOIS: None}
    assert _copia_dos_niveis(mesa, picos, mudos, do_jogo, 1.5) == de_verdade(
        mesa, picos, mudos, do_jogo, 1.5)
