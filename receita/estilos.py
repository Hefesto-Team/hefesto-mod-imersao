from __future__ import annotations

from typing import Any

PELO_JOGO = "Pelo jogo"
OPCAO = "estilo"
TERROR = "Terror"
TIRO = "Tiro"
CORRIDA = "Corrida"
LUTA = "Luta"
AVENTURA = "Aventura"
RITMO = "Ritmo"
GERAL = "Geral"
CORACAO = frozenset({"coracao", "alivio"})
SUSTO = frozenset({"susto_no_tato", "susto_no_alto_falante"})
IMPACTO = frozenset({"impacto_no_r2", "impacto_no_l2"})
MIRA = frozenset({"peso_da_mira"})
GOLPE = ("motor_esquerdo", "motor_direito")
CORPO = frozenset({"som_no_corpo", "gatilhos_que_vibram"})


def _golpe(forca: float) -> dict[str, float]:
    return dict.fromkeys(GOLPE, forca)


PRESETS: dict[str, tuple[frozenset[str], dict[str, float]]] = {
    TERROR: (frozenset(), {}),
    TIRO: (CORACAO | SUSTO | MIRA, {}),
    CORRIDA: (CORACAO | SUSTO | MIRA, _golpe(0.7)),
    LUTA: (CORACAO | SUSTO | MIRA, {}),
    AVENTURA: (CORACAO | SUSTO | MIRA, _golpe(0.5)),
    RITMO: (CORACAO | SUSTO | MIRA | IMPACTO, _golpe(0.6)),
    GERAL: (CORACAO | SUSTO | MIRA, _golpe(0.7)),
}
ESCOLHAS = (PELO_JOGO, *PRESETS)
DO_CATALOGO: dict[str, str] = {
    "terror": TERROR,
    "fps": TIRO,
    "corrida": CORRIDA,
    "simulacao": CORRIDA,
    "luta": LUTA,
    "acao": LUTA,
    "souls": LUTA,
    "esportes": LUTA,
    "aventura": AVENTURA,
    "plataforma": AVENTURA,
    "furtivo": AVENTURA,
    "retro": AVENTURA,
    "point_and_click": AVENTURA,
    "visual_novel": AVENTURA,
    "maratona": AVENTURA,
    "adulto": AVENTURA,
    "ritmo": RITMO,
}


def preset_do_jogo(estilo: Any) -> str:
    return DO_CATALOGO.get(estilo, GERAL) if isinstance(estilo, str) else GERAL


def preset(escolha: Any, estilo_do_jogo: Any) -> str:
    if isinstance(escolha, str) and escolha in PRESETS:
        return escolha
    return preset_do_jogo(estilo_do_jogo)


def do_preset(nome: str) -> tuple[frozenset[str], dict[str, float]]:
    sem, escalas = PRESETS.get(nome, PRESETS[GERAL])
    return sem, dict(escalas)
