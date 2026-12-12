from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

Vaga = tuple[str, str, str]


@dataclass(frozen=True)
class Pedido:
    uniq: str
    canal: str
    lado: str
    efeito: str
    forca: float
    prioridade: int
    inicio_ms: float
    regra: int
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def vaga(self) -> Vaga:
        return (self.uniq, self.canal, self.lado)


def _peso(pedido: Pedido) -> tuple[float, int, float, int]:
    return (pedido.forca, pedido.prioridade, pedido.inicio_ms, pedido.regra)


def decidir(pedidos: Iterable[Pedido]) -> dict[Vaga, Pedido]:
    vencedores: dict[Vaga, Pedido] = {}
    for pedido in pedidos:
        atual = vencedores.get(pedido.vaga)
        if atual is None or _peso(pedido) > _peso(atual):
            vencedores[pedido.vaga] = pedido
    return vencedores
