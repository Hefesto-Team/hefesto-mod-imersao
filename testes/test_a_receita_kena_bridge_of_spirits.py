from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from apoio import DOIS, RAIZ, UM, EscritasDeMentira
from test_o_universal import Evento, TatoVivoDeMentira, _correr, entradas, rumble

import servidor
from motor.laco import Motor
from receita.biblioteca import Biblioteca
from receita.formato import Receita, ler_receita

ARQUIVO = RAIZ / "receitas" / "estudadas" / "kena-bridge-of-spirits.json"
CHAVE = "steam_app_1954200"
MIRA = 200
SEM_MIRA = 0


def _receita() -> Receita:
    return ler_receita(ARQUIVO.read_bytes())


def _motor(opcoes: dict[str, Any] | None = None,
           controles: list[dict[str, Any]] | None = None) -> Motor:
    motor = Motor(_receita(), opcoes)
    motor.controles(controles or [{"uniq": UM, "jogador": 1}])
    return motor


def _gatilhos(porta: EscritasDeMentira, uniq: str = UM,
              lado: str = "direito") -> list[tuple[int, str, Any]]:
    return [(round(t), p["modo"], p.get("params")) for t, p in porta.de("gatilho.set")
            if p["uniq"] == uniq and p["lado"] == lado]


def _golpe_no_r2(t: float, l2: int = SEM_MIRA) -> list[tuple[float, Evento]]:
    return [(t, entradas(UM, 200, l2=l2)), (t + 80, rumble(UM, 180)), (t + 200, rumble(UM, 0)),
            (t + 300, entradas(UM, 0, l2=l2))]


def test_a_receita_e_do_kena_nao_le_a_memoria_e_a_biblioteca_a_escolhe(tmp_path: Path) -> None:
    receita = _receita()
    assert receita.dados["jogo"] == {"chave": CHAVE, "leitura_de_memoria": "nao"}
    assert not [p for p in receita.dados["permissoes"] if "memoria" in p]
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", tmp_path,
                            servidor.carregar_o_universal)
    escolhida = biblioteca.para(CHAVE)
    assert (escolhida.origem, escolhida.arquivo) == ("estudada", ARQUIVO)


def test_mirar_com_o_l2_poe_o_arco_no_r2_e_soltar_o_l2_solta_o_r2() -> None:
    porta = TatoVivoDeMentira()
    _correr(_motor(), porta, 3000, [(500, entradas(UM, 0, l2=MIRA)),
                                    (2000, entradas(UM, 0, l2=SEM_MIRA))])
    r2 = _gatilhos(porta)
    arcos = [g for g in r2 if g[1] == "Bow"]
    assert arcos and 500 <= arcos[0][0] < 600
    assert arcos[0][2] == [1, 7, 6, 6]
    assert r2[-1][1] == "Off" and 2000 <= r2[-1][0] < 2100
    assert not [g for g in _gatilhos(porta, lado="esquerdo") if g[1] != "Off"]
    assert not porta.recusas


def test_o_arco_vale_so_no_controle_que_mira() -> None:
    controles = [{"uniq": UM, "jogador": 1}, {"uniq": DOIS, "jogador": 2}]
    porta = TatoVivoDeMentira()
    _correr(_motor(controles=controles), porta, 1500, [(500, entradas(DOIS, 0, l2=220))])
    assert [g for g in _gatilhos(porta, DOIS) if g[1] == "Bow"]
    assert not [g for g in _gatilhos(porta, UM) if g[1] != "Off"]


def test_puxar_o_r2_inteiro_estica_a_corda_e_soltar_toca_o_estalo_do_disparo() -> None:
    porta = EscritasDeMentira(com_haptica=True)
    _correr(_motor(), porta, 3000, [(300, entradas(UM, 0, l2=MIRA)),
                                    (800, entradas(UM, 240, l2=MIRA)),
                                    (2000, entradas(UM, 0, l2=MIRA))])
    toques = [(round(t), p["id"], p["lado"], p["forca"]) for t, p in porta.de("haptica.tocar")
              if p["forca"] > 0]
    assert [x for x in toques if x[1:] == ("tremor_ritmo", "direito", 0.3) and 800 <= x[0] < 2000]
    assert [x for x in toques if x[1:] == ("estalo", "direito", 0.7) and 2000 <= x[0] < 2200]
    assert not [x for x in toques if x[0] < 800]


PUXAO_INTEIRO = [(300, entradas(UM, 0, l2=MIRA)), (800, entradas(UM, 240, l2=MIRA)),
                 (2000, entradas(UM, 0, l2=MIRA))]


def _cordas(opcoes: dict[str, Any]) -> set[float]:
    porta = EscritasDeMentira(com_haptica=True)
    _correr(_motor(opcoes), porta, 3000, PUXAO_INTEIRO)
    return {round(p["forca"], 2) for t, p in porta.de("haptica.tocar")
            if p["id"] == "tremor_ritmo" and p["forca"] > 0 and 800 <= t < 2000}


def test_a_forca_da_corda_segue_o_deslizante_e_o_zero_a_cala() -> None:
    assert (_cordas({}), _cordas({"forca_da_corda": 30})) == ({0.3}, {0.3})
    assert _cordas({"forca_da_corda": 80}) == {0.8}
    assert _cordas({"forca_da_corda": 0}) == set()


def test_o_tipo_da_corda_e_do_disparo_trocam_o_padrao_tocado() -> None:
    porta = EscritasDeMentira(com_haptica=True)
    _correr(_motor({"tipo_da_corda": "Pulso", "tipo_do_disparo": "Pancada"}), porta, 3000,
            [(300, entradas(UM, 0, l2=MIRA)), (800, entradas(UM, 240, l2=MIRA)),
             (2000, entradas(UM, 0, l2=MIRA))])
    toques = {p["id"] for _, p in porta.de("haptica.tocar") if p["forca"] > 0}
    assert toques and "tremor_ritmo" not in toques and "estalo" not in toques


@pytest.mark.parametrize("opcoes", [{"tipo_do_r2_ao_puxar": "Solto"},
                                    {"impacto_nos_gatilhos": False}], ids=["solto", "sem-impacto"])
def test_o_r2_solto_ou_o_impacto_desligado_deixa_o_r2_com_o_jogo(opcoes: dict[str, Any]) -> None:
    porta = TatoVivoDeMentira()
    _correr(_motor(opcoes), porta, 1500, [(500, entradas(UM, 0, l2=MIRA))])
    assert not [g for g in _gatilhos(porta) if g[1] != "Off"]


def test_o_l2_ao_mirar_nasce_solto_e_a_resistencia_so_entra_quando_escolhida() -> None:
    sem = TatoVivoDeMentira()
    _correr(_motor(), sem, 1500, [(500, entradas(UM, 0, l2=MIRA))])
    assert not [g for g in _gatilhos(sem, lado="esquerdo") if g[1] != "Off"]
    com = TatoVivoDeMentira()
    _correr(_motor({"tipo_do_l2_ao_mirar": "Resistência"}), com, 1500,
            [(500, entradas(UM, 0, l2=MIRA))])
    assert [g for g in _gatilhos(com, lado="esquerdo") if g[1:] == ("Resistance", [2, 2])]


def test_o_golpe_pesado_sem_mira_pede_o_impacto_e_com_a_mira_o_arco_fica() -> None:
    sem_mira = TatoVivoDeMentira()
    _correr(_motor(), sem_mira, 2000, _golpe_no_r2(500))
    assert [g for g in _gatilhos(sem_mira) if g[1] == "Vibration"]
    mirando = TatoVivoDeMentira()
    _correr(_motor(), mirando, 2500, [(200, entradas(UM, 0, l2=MIRA)), *_golpe_no_r2(800, MIRA)])
    assert not [g for g in _gatilhos(mirando) if g[1] == "Vibration"]
    assert [g for g in _gatilhos(mirando) if g[1] == "Bow"]
