"""Os ajustes que são da extensão, não da receita: o Ajuste, a Intensidade, os sentidos e os
canais, e os controles que sentem. A tela não tem chave: ela só se lê depois do clique «Ver a
tela», e o estado do clique entra nas opções por :func:`com_a_tela`. Valem para toda receita (a sua, a estudada, a da comunidade e o universal), no tique
seguinte, lidos do mesmo ``opcoes.json`` que a janela grava."""
from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

ARQUIVO_DAS_OPCOES = "opcoes.json"
ARQUIVO_DOS_CONTROLES = "controles.json"
ACAO_DE_LIGAR = "ligar"
ACAO_DE_VER_A_TELA = "ver_a_tela"
ACAO_DE_PARAR_DE_VER = "parar_de_ver"
SENTIDO_DA_TELA = "sentido_tela"
TESTES: dict[str, tuple[str, ...]] = {
    "testar_coracao": ("tipo_do_coracao",),
    "testar_alivio": ("tipo_do_alivio",),
    "testar_golpe": ("tipo_do_golpe",),
    "testar_susto": ("tipo_do_susto",),
    "testar_gatilhos": ("tipo_do_l2", "tipo_do_r2"),
}
TOPICO_DA_TELA = "jogo.tela"
ID_DO_CONTROLE = re.compile(r"(?:jogador|controle)-[1-9][0-9]?")
FORCA = "forca_geral"
FORCA_PADRAO = 100.0
AJUSTE = "receita"
AUTOMATICO = "Automático"
SEMPRE_O_UNIVERSAL = "Sempre o universal"
AJUSTES_DE_ANTES = {"Pelo jogo": AUTOMATICO, "Universal": SEMPRE_O_UNIVERSAL}
PARA_QUEM = "para_quem"
CONTROLE_DA_FORCA = "forca"
CONTROLE_DO_VOLUME = "volume"
NIVEIS_DO_CONTROLE = (0, 25, 50, 75, 100)
NIVEL_PADRAO = 100
NIVEL_PADRAO_DO_CONTROLE = {CONTROLE_DA_FORCA: NIVEL_PADRAO, CONTROLE_DO_VOLUME: NIVEIS_DO_CONTROLE[1]}
FONTE_DO_SOM_BAIXINHO = "jogo"
CONTROLES_DO_CARTAO = (
    (CONTROLE_DA_FORCA, "Força", "A força de tudo o que este controle sente, vezes a Força geral"),
    (CONTROLE_DO_VOLUME, "Volume", "O volume do alto-falante deste controle; não mexe na Força"),
)

SENTIDOS: dict[str, tuple[tuple[str, ...], bool]] = {
    "sentido_som": (("sentido.som", "jogo.som"), True),
    "sentido_vibracao": (("sentido.rumble",), True),
    "sentido_microfone": (("sentido.microfone", "microfone.nivel"), True),
    "sentido_parado": (("sentido.quietude",), True),
    "sentido_tela": (("sentido.tela", "jogo.tela"), False),
    "sentido_golpe": (("sentido.golpe",), True),
}

CANAIS: dict[str, str] = {
    "canal_haptica": "haptica",
    "canal_motor": "motor",
    "canal_gatilho": "gatilho",
    "canal_luz": "luz",
    "canal_leds": "leds",
    "canal_som": "som",
}

SOM_NO_CORPO = "som_no_corpo"
GATILHOS_QUE_VIBRAM = "gatilhos_que_vibram"
TIPO_DOS_GATILHOS = "tipo_dos_gatilhos"
PADRAO_DO_SOM_NO_CORPO = 70
PADRAO_DOS_GATILHOS = 70
TIPOS_DOS_GATILHOS: dict[str, str] = {
    "Tranco": "tranco",
    "Batida": "batida",
    "Onda": "onda",
    "Coice": "coice",
    "Pancada do lado": "pancada_do_lado",
    "Ressoar": "ressoar",
    "Ricochete": "ricochete",
}
TIPO_PADRAO_DOS_GATILHOS = "Tranco"
CANAL_DO_CORPO: dict[str, str] = {SOM_NO_CORPO: "haptica", GATILHOS_QUE_VIBRAM: "motor"}

TOPICOS_DA_PORTA_COM_CHAVE: dict[str, tuple[str, bool]] = {
    topico: (ident, padrao)
    for ident, (topicos, padrao) in SENTIDOS.items()
    for topico in topicos if not topico.startswith("sentido.")
}


def com_a_tela(opcoes: dict[str, Any], vendo: bool) -> dict[str, Any]:
    """As opções com o sentido da tela no estado do clique «Ver a tela»: o arquivo nunca o liga."""
    return {**{k: v for k, v in opcoes.items() if k != SENTIDO_DA_TELA}, SENTIDO_DA_TELA: vendo}


def migrar(dados: Path) -> bool:
    """O ``opcoes.json`` de antes: a chave da tela (até a 0.5.0) sai, e a tela fica desligada até
    o clique; o «O golpe vai para» (até a 0.5.5) sai, e o golpe vai a quem levou; a escolha da
    «Receita» vira a do «Ajuste» de mesmo sentido. ``True`` quando o arquivo mudou."""
    arquivo = dados / ARQUIVO_DAS_OPCOES
    valores = _ler(arquivo)
    novos = {k: v for k, v in valores.items() if k not in (SENTIDO_DA_TELA, PARA_QUEM)}
    if novos.get(AJUSTE) in AJUSTES_DE_ANTES:
        novos[AJUSTE] = AJUSTES_DE_ANTES[novos[AJUSTE]]
    if novos == valores:
        return False
    _gravar(dados, ARQUIVO_DAS_OPCOES, novos)
    return True


def sempre_o_universal(opcoes: dict[str, Any]) -> bool:
    """O «Ajuste» em «Sempre o universal» (ou o «Universal» de antes da migração)."""
    valor = opcoes.get(AJUSTE)
    return isinstance(valor, str) and AJUSTES_DE_ANTES.get(valor, valor) == SEMPRE_O_UNIVERSAL


def ligado(opcoes: dict[str, Any], ident: str, padrao: bool = True) -> bool:
    valor = opcoes.get(ident, padrao)
    return valor if isinstance(valor, bool) else padrao


def forca(opcoes: dict[str, Any]) -> float:
    """A Força, de 0 a 1: multiplica tudo o que a extensão escreve; em 0, nada sai."""
    valor = opcoes.get(FORCA, FORCA_PADRAO)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        valor = FORCA_PADRAO
    return min(1.0, max(0.0, float(valor) / 100.0))


def _porcento(opcoes: dict[str, Any], ident: str, padrao: int) -> float:
    valor = opcoes.get(ident, padrao)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        valor = padrao
    return min(1.0, max(0.0, float(valor) / 100.0))


def pedido_do_corpo(opcoes: dict[str, Any], forca_do_controle: float = 1.0,
                    sem: frozenset[str] = frozenset()) -> dict[str, Any]:
    """O ``corpo.ligar`` de um controle, sem o ``uniq`` e o prazo: o Som no corpo e os Gatilhos
    que vibram, cada um na força dele vezes a Força geral e a do controle. O efeito em ``sem``
    (o preset do estilo que o cala), em zero ou com o canal dele desligado não vai; vazio, nada."""
    escala = forca(opcoes) * min(1.0, max(0.0, forca_do_controle))
    calados = canais_calados(opcoes)
    pedido: dict[str, Any] = {}
    corpo = round(escala * _porcento(opcoes, SOM_NO_CORPO, PADRAO_DO_SOM_NO_CORPO), 3)
    if corpo > 0 and SOM_NO_CORPO not in sem and CANAL_DO_CORPO[SOM_NO_CORPO] not in calados:
        pedido["som_no_corpo"] = corpo
    motores = round(escala * _porcento(opcoes, GATILHOS_QUE_VIBRAM, PADRAO_DOS_GATILHOS), 3)
    if (motores > 0 and GATILHOS_QUE_VIBRAM not in sem
            and CANAL_DO_CORPO[GATILHOS_QUE_VIBRAM] not in calados):
        escolhido = opcoes.get(TIPO_DOS_GATILHOS)
        rotulo = (escolhido if isinstance(escolhido, str) and escolhido in TIPOS_DOS_GATILHOS
                  else TIPO_PADRAO_DOS_GATILHOS)
        pedido["gatilhos"] = {"tipo": TIPOS_DOS_GATILHOS[rotulo], "forca": motores}
    return pedido


def pedido_do_alto_falante(opcoes: dict[str, Any], volume_do_controle: float) -> dict[str, Any]:
    """O ``alto_falante.ligar`` de um controle, sem o ``uniq`` e o prazo: o Som baixinho, a fonte
    «só o jogo» no volume do cartão dele. Em zero, ou com o canal do alto-falante desligado, nada."""
    volume = round(min(1.0, max(0.0, volume_do_controle)), 3)
    if volume <= 0 or CANAIS["canal_som"] in canais_calados(opcoes):
        return {}
    return {"fonte": FONTE_DO_SOM_BAIXINHO, "volume": volume}


def topicos_calados(opcoes: dict[str, Any]) -> frozenset[str]:
    """Os tópicos dos sentidos que a janela desligou: o que vem deles não chega à receita."""
    return frozenset(t for ident, (topicos, padrao) in SENTIDOS.items()
                     if not ligado(opcoes, ident, padrao) for t in topicos)


def canais_calados(opcoes: dict[str, Any]) -> frozenset[str]:
    return frozenset(canal for ident, canal in CANAIS.items() if not ligado(opcoes, ident))


def topico_ligado(topico: str, opcoes: dict[str, Any] | None = None) -> bool:
    """O tópico da porta que só se assina com o sentido dele ligado."""
    ident, padrao = TOPICOS_DA_PORTA_COM_CHAVE.get(topico, ("", True))
    return ligado(opcoes or {}, ident, padrao) if ident else True


def id_do_controle(jogador: Any, posicao: int) -> str:
    """O ``id`` do controle na janela: o número do jogador, ou a posição na lista sem ele. Nunca
    o ``uniq``, que diria qual controle é."""
    if isinstance(jogador, int) and not isinstance(jogador, bool) and jogador >= 1:
        return f"jogador-{jogador}"
    return f"controle-{posicao}"


def nome_do_controle(controle: dict[str, Any], posicao: int) -> str:
    """A cor do plástico quando a porta a diz; sem ela, o jogador."""
    cor = controle.get("cor")
    if isinstance(cor, str) and cor.strip():
        return cor.strip()[:60]
    jogador = controle.get("jogador")
    numero = jogador if isinstance(jogador, int) and not isinstance(jogador, bool) else posicao
    return f"Jogador {numero}"


TRANSPORTES = {"usb": "USB", "bt": "BT"}
TETO_DO_NOME_NA_JANELA = 60


def nome_na_janela(controle: dict[str, Any], posicao: int) -> str:
    """O nome do cartão do controle: o de sempre, mais «· USB» ou «· BT» quando a porta diz o
    transporte dele; sem ele, só o nome."""
    nome = nome_do_controle(controle, posicao)
    via = TRANSPORTES.get(str(controle.get("transporte")))
    if via is None:
        return nome
    sufixo = f" · {via}"
    return nome[:TETO_DO_NOME_NA_JANELA - len(sufixo)].rstrip() + sufixo


def controles_calados(dados: Path | None) -> frozenset[str]:
    """Os controles que a janela desmarcou, pelo ``id``; um controle nasce sentindo."""
    if dados is None:
        return frozenset()
    calados = _ler(dados / ARQUIVO_DOS_CONTROLES).get("calados")
    return frozenset(c for c in calados if isinstance(c, str) and ID_DO_CONTROLE.fullmatch(c)
                     ) if isinstance(calados, list) else frozenset()


def niveis_dos_controles(dados: Path | None) -> dict[str, dict[str, int]]:
    """A Força e o volume de cada controle, ``{controle: {id: nível}}``, pelo ``id`` do cartão;
    o que falta ou está fora dos níveis vale o padrão (a Força em 100, o volume no primeiro degrau)."""
    if dados is None:
        return {}
    lidos = _ler(dados / ARQUIVO_DOS_CONTROLES)
    niveis: dict[str, dict[str, int]] = {}
    for controle, _rotulo, _dica in CONTROLES_DO_CARTAO:
        bruto = lidos.get(controle)
        niveis[controle] = {ident: valor for ident, valor in (
            bruto.items() if isinstance(bruto, dict) else ())
            if isinstance(ident, str) and ID_DO_CONTROLE.fullmatch(ident)
            and valor in NIVEIS_DO_CONTROLE and not isinstance(valor, bool)}
    return niveis


def nivel(niveis: dict[str, dict[str, int]], controle: str, ident: str) -> int:
    return niveis.get(controle, {}).get(ident, NIVEL_PADRAO_DO_CONTROLE.get(controle, NIVEL_PADRAO))


def ajustar_o_nivel(niveis: dict[str, dict[str, int]], controle: str, ident: str,
                    valor: Any) -> dict[str, dict[str, int]]:
    """O clique num nível do cartão: ``valor`` é o ``id`` do botão (``"0"`` a ``"100"``); fora
    dos níveis ou de um controle conhecido, nada muda."""
    if (controle not in dict.fromkeys(c for c, _, _ in CONTROLES_DO_CARTAO)
            or not ID_DO_CONTROLE.fullmatch(ident) or not isinstance(valor, str)
            or not valor.isdigit() or int(valor) not in NIVEIS_DO_CONTROLE):
        return niveis
    novos = {c: dict(v) for c, v in niveis.items()}
    novos.setdefault(controle, {})[ident] = int(valor)
    return novos


def controles_do_cartao(niveis: dict[str, dict[str, int]], ident: str) -> list[dict[str, Any]]:
    """Os dois controles do cartão, lado a lado: a Força e o volume, em níveis de 25 %."""
    return [{"id": controle, "tipo": "escolha", "rotulo": rotulo, "dica": dica,
             "valor": str(nivel(niveis, controle, ident)),
             "opcoes": [{"id": str(n), "rotulo": f"{n}%"} for n in NIVEIS_DO_CONTROLE]}
            for controle, rotulo, dica in CONTROLES_DO_CARTAO]


def sentir(calados: frozenset[str], ident: str, sente: bool) -> frozenset[str]:
    """A chave do controle na janela: ``sente`` falso o cala, verdadeiro o devolve."""
    if not ID_DO_CONTROLE.fullmatch(ident):
        return calados
    return calados - {ident} if sente else calados | {ident}


def guardar_os_controles(dados: Path, calados: frozenset[str],
                         niveis: dict[str, dict[str, int]] | None = None) -> None:
    """No ``controles.json``, à parte do ``opcoes.json``, que o Hefesto reescreve só com as
    opções declaradas: os calados e, por controle, a Força e o volume."""
    valores: dict[str, Any] = {"calados": sorted(calados)}
    for controle, por_controle in sorted((niveis or {}).items()):
        if por_controle:
            valores[controle] = dict(sorted(por_controle.items()))
    _gravar(dados, ARQUIVO_DOS_CONTROLES, valores)


def _ler(arquivo: Path) -> dict[str, Any]:
    try:
        lidas = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return lidas if isinstance(lidas, dict) else {}


def _gravar(dados: Path, nome_do_arquivo: str, valores: dict[str, Any]) -> None:
    """Arquivo novo e ``rename``, em ``0600``."""
    arquivo = dados / nome_do_arquivo
    dados.mkdir(parents=True, exist_ok=True)
    fd, nome = tempfile.mkstemp(prefix=f".{arquivo.stem}-", suffix=".json", dir=dados)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as saida:
            json.dump(valores, saida, ensure_ascii=False, indent=2)
            saida.write("\n")
        os.chmod(nome, 0o600)
        os.replace(nome, arquivo)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(nome)
        raise
