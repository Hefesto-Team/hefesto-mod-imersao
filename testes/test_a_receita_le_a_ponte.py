from __future__ import annotations

import json
from typing import Any

import pytest
from apoio import UM, EscritasDeMentira
from test_o_universal import TatoVivoDeMentira, _correr

from motor.laco import Motor
from receita.formato import ReceitaRecusada, ler_receita


def _receita(sentido: dict[str, Any], memoria: str = "pede") -> dict[str, Any]:
    return {
        "formato": 1,
        "motor": ">=1,<2",
        "jogo": {"chave": "steam_app_1954200", "builds": {"steam_buildid": ["1", "99999999"]},
                 "leitura_de_memoria": memoria},
        "permissoes": ["ler:jogo.memoria"],
        "sentidos": {"arco_carga": sentido},
        "estados": {"puxado": {"quando": "arco_carga > 0.5", "histerese": 0.05}},
        "efeitos": {"arco": {"canal": "gatilho", "modo": "rampa", "lado": "r2", "inicio": 1,
                             "fim": 8, "forca_inicio": 1, "forca_fim": 6}},
        "regras": [{"quando": "puxado", "entao": "arco"}],
    }


def _recusa(dados: dict[str, Any]) -> str:
    with pytest.raises(ReceitaRecusada) as recusa:
        ler_receita(json.dumps(dados, indent=1))
    return str(recusa.value)


PONTE = {"de": "jogo.memoria", "especie": "nivel", "ponte": {"valor": "arco_carga", "hz": 30}}
LEITURA = {"tipo": "f32", "modulo": "Kena-Win64-Shipping.exe", "base": "0x1", "saltos": ["0x2"]}


def test_a_ponte_vai_a_porta_no_pedido_da_memoria_sem_cadeia() -> None:
    receita = ler_receita(json.dumps(_receita(PONTE)))
    assert receita.pedido_do_topico("jogo.memoria") == {"memoria": {
        "entradas": [{"nome": "arco_carga", "ponte": "arco_carga", "hz": 30}],
        "faixa": {"min": 1, "max": 99999999}}}


def test_a_ponte_e_a_leitura_juntas_recusam() -> None:
    assert "lê a «leitura» ou a «ponte», não as duas" in _recusa(
        _receita({**PONTE, "leitura": LEITURA}))


def test_o_sentido_da_memoria_sem_leitura_nem_ponte_recusa() -> None:
    assert "pede a «leitura» ou a «ponte»" in _recusa(
        _receita({"de": "jogo.memoria", "especie": "nivel"}))


def test_a_ponte_fora_do_jogo_memoria_recusa() -> None:
    dados = _receita({"de": "entradas", "especie": "nivel", "campo": "r2",
                      "ponte": {"valor": "arco_carga"}})
    dados["permissoes"] = ["ler:entradas"]
    assert "só o sentido de jogo.memoria tem «ponte»" in _recusa(dados)


def test_a_ponte_com_a_memoria_desligada_na_receita_recusa() -> None:
    assert "só «pede» lê" in _recusa(_receita(PONTE, memoria="nao"))


def test_o_nome_da_ponte_segue_o_nome_do_leitor() -> None:
    assert "valor" in _recusa(_receita({**PONTE, "ponte": {"valor": "Arco-Carga"}}))


def test_o_valor_da_ponte_chega_ao_motor_pelo_nome_do_sentido() -> None:
    motor = Motor(ler_receita(json.dumps(_receita(PONTE))))
    motor.controles([{"uniq": UM, "jogador": 1}])
    porta: EscritasDeMentira = TatoVivoDeMentira()
    memoria = [(t, ("jogo.memoria", "jogo.memoria", None, {"arco_carga": valor, "t": t / 1000}))
               for t, valor in ((300, 0.1), (800, 0.9), (2000, 0.0))]
    _correr(motor, porta, 3000, memoria)
    r2 = [(round(t), p["modo"]) for t, p in porta.de("gatilho.set") if p["lado"] == "direito"]
    assert r2[0][1] == "SlopeFeedback" and 800 <= r2[0][0] < 900
    assert r2[-1][1] == "Off" and r2[-1][0] >= 2000


def test_o_booleano_guardado_num_bit_chega_ao_motor_pelo_bit_do_byte() -> None:
    dados = _receita({"de": "jogo.memoria", "especie": "nivel",
                      "leitura": {**LEITURA, "tipo": "u8"}})
    dados["sentidos"] = {"mira_byte": dados["sentidos"]["arco_carga"]}
    dados["derivados"] = {"arco_carga": {"expr": "bit(mira_byte, 2)"}}
    motor = Motor(ler_receita(json.dumps(dados)))
    motor.controles([{"uniq": UM, "jogador": 1}])
    porta: EscritasDeMentira = TatoVivoDeMentira()
    memoria = [(t, ("jogo.memoria", "jogo.memoria", None, {"mira_byte": byte, "t": t / 1000}))
               for t, byte in ((300, 0b1011), (800, 0b0100), (2000, 0b1000))]
    _correr(motor, porta, 3000, memoria)
    r2 = [(round(t), p["modo"]) for t, p in porta.de("gatilho.set") if p["lado"] == "direito"]
    assert r2[0][1] == "SlopeFeedback" and 800 <= r2[0][0] < 900
    assert r2[-1][1] == "Off" and r2[-1][0] >= 2000
