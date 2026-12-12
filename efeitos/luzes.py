from __future__ import annotations

PRAZO_MAXIMO_MS = 600
MASCARAS = {"esquerdo": 0b00011, "direito": 0b11000, "ambos": 0b11011}


def mascara(lado: str) -> int:
    return MASCARAS[lado]


def prazo(dura_ms: float) -> int:
    return int(min(PRAZO_MAXIMO_MS, max(1, round(dura_ms))))
