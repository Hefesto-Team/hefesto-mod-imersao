from __future__ import annotations

from typing import Any

OPCAO = "peso_da_mira"
PADRAO = True
GANHO_MINIMO = 0.3
DEGRAU = 0.05
PRAZO_MS = 800
RENOVA_MS = 500
TENTA_DE_NOVO_MS = 5000


def ganho(bruto: float, forca: float) -> float:
    peso = (1.0 - min(1.0, max(GANHO_MINIMO, bruto))) * min(1.0, max(0.0, forca))
    return round(1.0 - round(peso / DEGRAU) * DEGRAU, 2)


def pesa(valor: float) -> bool:
    return valor < 1.0


def pedido(uniq: str, valor: float) -> dict[str, Any]:
    return {"uniq": uniq, "ganho": valor, "ate_ms": PRAZO_MS}
