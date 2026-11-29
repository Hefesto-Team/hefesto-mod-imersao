"""O motivo que a porta devolve não aceita a quebra de linha: ``MOTIVO_DA_PORTA`` fecha em ``\\Z``.

Com o ``$``, o motivo ``"sem_ponte\\n"`` passava pela forma e ia, com a quebra, para a linha do diário
e para a janela. Agora a forma recusa, e a recusa cai na palavra do código, como a de um motivo torto.

MORDIDA: devolver o ``$`` à ``MOTIVO_DA_PORTA`` reprova a forma e a recusa com quebra de linha.
"""
from __future__ import annotations

import pytest
from apoio import RAIZ  # noqa: F401

from motor import saida

SUJOS = ("sem_ponte\n", "sem_ponte\r\n", "sem_ponte\r", "sem\nponte", "\nsem_ponte")


def test_a_forma_aceita_o_motivo_limpo_e_recusa_a_quebra_de_linha() -> None:
    for limpo in ("cedeu", "sem_ponte", "a", "a" + "b" * 23):
        assert saida.MOTIVO_DA_PORTA.match(limpo), limpo
    for nome in (*SUJOS, "a" + "b" * 24, "Cedeu", "1a", ""):
        assert not saida.MOTIVO_DA_PORTA.match(nome), repr(nome)


@pytest.mark.parametrize("motivo", SUJOS)
def test_o_motivo_com_quebra_de_linha_cai_na_palavra_do_codigo(motivo: str) -> None:
    assert saida.motivo_da_recusa(-32014, {"motivo": "teto"}) == "teto"
    assert saida.motivo_da_recusa(saida.SEM_PONTE, {"motivo": motivo}) == "sem_ponte"
    assert saida.motivo_da_recusa(None, {"motivo": motivo}) == "recusa"
