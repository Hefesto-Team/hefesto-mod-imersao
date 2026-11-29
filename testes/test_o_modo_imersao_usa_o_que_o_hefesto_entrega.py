"""O Modo imersão usa a chave «Memória neste jogo», as linhas do «Agora» e o ``@presente``.

O ``jogo.memoria`` só chega ao motor com o ``memoria`` do ``perfil.trocou`` ligado, para qualquer
receita. O estado leva as linhas (os sentidos lendo, a memória que espera a chave e o último efeito,
com a hora) dentro do teto da porta, e os ``presentes`` da receita que vale, que mudam com ela e se
republicam. As opções de efeito da janela só aparecem com o nome que a receita publica.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from apoio import (
    COBERTO,
    DOIS,
    O_JOGO_ESCREVE,
    PERMISSOES_DO_MANIFESTO,
    QUATRO,
    RAIZ,
    SOLTO,
    TETO_CHEIO,
    TRES,
    UM,
    EscritasDeMentira,
    PortaDeMentira,
    Recusa,
    conferir_a_assinatura,
)

import opcoes as ajustes
import servidor
from motor.arbitragem import Pedido
from receita.biblioteca import Biblioteca
from receita.formato import Receita, ler_receita

DUNGEONS = "steam_app_1912410"
QUALQUER = "steam_app_900000004"
EFEITOS_DO_UNIVERSAL = {
    "coracao", "alivio", "golpe_com_lado", "lado_na_luz",  # (noqa-acento)
    "luz_do_dano", "cor_do_dano",
    "susto_no_alto_falante", "susto_no_tato", "intervalo_do_susto", "impacto_nos_gatilhos",
    "clima", "peso_da_mira"}


class _Porta:
    def __init__(self) -> None:
        self.pedidos: list[tuple[str, dict[str, Any]]] = []

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        self.pedidos.append((metodo, params))
        return {"controles": []} if metodo == "controles.lista" else {}

    def estados(self) -> list[dict[str, Any]]:
        return [p for m, p in self.pedidos if m == "acessorios.estado"]


def _evento(topico: str, dados: dict[str, Any], nome: str | None = None) -> dict[str, Any]:
    return {"method": "evento", "params": {"topico": topico, "nome": nome or topico, "uniq": None,
                                           "dados": dados}}


def _trocou(jogo: str | None, memoria: bool) -> dict[str, Any]:
    return _evento("perfil.jogo", {"perfil": "Padrão", "jogo": jogo, "estilo": None,
                                   "controles": [], "memoria": memoria, "t": 1.0},
                   "perfil.trocou")


def _que_le_a_memoria() -> Receita:
    return ler_receita(json.dumps({
        "formato": 1, "motor": ">=1,<2", "jogo": {"chave": QUALQUER, "leitura_de_memoria": "pede"},
        "permissoes": ["ler:jogo.vibracao", "ler:jogo.memoria"],  # (noqa-acento)
        "entradas": {"tranco": {"rotulo": "Tranco", "tipo": "ligado", "padrao": True}},  # (noqa-acento)
        "sentidos": {
            "rumble": {"de": "jogo.vibracao", "especie": "nivel", "campo": "pedido.1",
                       "escala": [0, 255]},
            "vida_lida": {"de": "jogo.memoria", "especie": "nivel", "escala": [0, 100],
                          "leitura": {"tipo": "i32", "modulo": "jogo",  # (noqa-acento)
                                      "base": "0x40000"}}},
        "estados": {"vida_baixa": {"quando": "vida_lida < 0.3"}},
        "efeitos": {"tranco": {"canal": "motor", "forca": 1.0, "lado": "esquerdo"}},
        "regras": [{"quando": "rumble > 0.5", "entao": "tranco"},
                   {"quando": "vida_baixa", "entao": "tranco"}]}))


def _manifesto() -> dict[str, Any]:
    dado: dict[str, Any] = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
    return dado


def _linha(estado: dict[str, Any], rotulo: str) -> str | None:
    return next((linha["valor"] for linha in estado["linhas"] if linha["rotulo"] == rotulo), None)


def _aceito(estado: dict[str, Any]) -> dict[str, Any]:
    porta_do_hefesto = pytest.importorskip("hefesto_dualsense4unix.mods.porta")
    aceito: dict[str, Any] = porta_do_hefesto.estado_dos_acessorios(
        "imersao", estado, acoes_dos_aparelhos=frozenset({"ligar"}))
    return aceito


def test_a_memoria_chega_ao_motor_so_com_a_chave_do_hefesto_ligada() -> None:
    porta = _Porta()
    extensao = servidor.Extensao(porta, _que_le_a_memoria())  # type: ignore[arg-type]
    vistos: list[Any] = []
    extensao.motor.evento = lambda *a: vistos.append(a)  # type: ignore[method-assign]

    async def corpo() -> None:
        await extensao.ao_evento(_evento("jogo.memoria", {"vida_lida": 1}))
        await extensao.ao_evento(_trocou(QUALQUER, True))
        await extensao.ao_evento(_evento("jogo.memoria", {"vida_lida": 2}))
        await extensao.ao_evento(_trocou(QUALQUER, False))
        await extensao.ao_evento(_evento("jogo.memoria", {"vida_lida": 3}))
        await extensao.ao_evento(_evento("perfil.jogo", {"jogo": QUALQUER}))
        await extensao.ao_evento(_evento("jogo.memoria", {"vida_lida": 4}))

    asyncio.run(corpo())
    assert [v[3] for v in vistos if v[0] == "jogo.memoria"] == [{"vida_lida": 2}]


def test_o_estado_leva_as_linhas_no_teto_da_porta_e_os_presentes_da_receita() -> None:
    """A faixa do alto (16/11/2026): as linhas dizem o ajuste que vale, e o que cada sentido lê
    vai nas leituras, não numa linha «Lendo»; o último efeito é o que a porta viu chegar."""
    porta = _Porta()
    extensao = servidor.Extensao(porta, servidor.carregar_o_universal())  # type: ignore[arg-type]
    extensao.relogio = lambda: time.mktime((2026, 11, 2, 21, 4, 5, 0, 0, -1))

    async def corpo() -> None:
        await extensao.assinar()
        await extensao.publicar_o_estado()

    asyncio.run(corpo())
    [depois] = porta.estados()
    assert _linha(depois, "Ajuste") == "Universal"
    assert _linha(depois, "Lendo") is None and _linha(depois, "Último efeito") is None
    assert [(x["opcao"], x.get("nivel"), x.get("cego", False)) for x in depois["leituras"]] == [
        (i, None if i == "sentido_parado" else 0, False)
        for i in ajustes.SENTIDOS if i != ajustes.SENTIDO_DA_TELA]
    for estado in (depois,):
        assert len(estado["linhas"]) <= servidor.TETO_DAS_LINHAS
        assert all(len(linha["rotulo"]) <= servidor.TETO_DO_ROTULO
                   and 0 < len(linha["valor"]) <= servidor.TETO_DO_VALOR
                   for linha in estado["linhas"])
        aceito = _aceito(estado)
        assert aceito["linhas"] == estado["linhas"]
        assert aceito["presentes"] == estado["presentes"]
        assert aceito["situacao"] == estado["situacao"] == {"estado": "esperando", "frase": None}
        assert [x["opcao"] for x in aceito["leituras"]] == [x["opcao"] for x in estado["leituras"]]
    entradas = list(servidor.carregar_o_universal().secao("entradas"))
    assert depois["presentes"] == ["som_no_corpo", "gatilhos_que_vibram", *entradas,
                                   "canal.haptica", "canal.motor", "canal.gatilho", "canal.luz",
                                   "canal.som", "canal.leds", "canal.mira"]


def test_o_ultimo_efeito_sem_entrada_leva_o_nome_do_canal_e_o_antigo_nao_volta() -> None:
    extensao = servidor.Extensao(_Porta(), servidor.carregar_o_universal())  # type: ignore[arg-type]
    horas = iter((10.0, 20.0, 30.0))
    extensao.relogio = lambda: next(horas)
    extensao.anotar({(UM, "motor", "esquerdo"): Pedido(UM, "motor", "esquerdo", "motor_esquerdo",
                                                       0.5, 0, 500.0, 2)})
    assert extensao.ultimo_efeito == ("Motores", 10.0)
    extensao.anotar({(UM, "motor", "esquerdo"): Pedido(UM, "motor", "esquerdo", "motor_esquerdo",
                                                       0.5, 0, 500.0, 2)})
    assert extensao.ultimo_efeito == ("Motores", 10.0)
    extensao.anotar({(UM, "som", "-"): Pedido(UM, "som", "-", "susto_no_alto_falante", 1.0, 0,
                                              900.0, 3)})
    assert extensao.ultimo_efeito == ("Susto no alto-falante", 20.0)


def test_o_ultimo_efeito_vale_para_qualquer_controle_de_p1_a_p4() -> None:
    extensao = servidor.Extensao(_Porta(), servidor.carregar_o_universal())  # type: ignore[arg-type]
    extensao.relogio = lambda: 40.0
    controles = [UM, DOIS, TRES, QUATRO]
    pedidos = [Pedido(uniq, "haptica", "-", "coracao", 0.6, 0, 100.0 * n, 0)  # (noqa-acento)
               for n, uniq in enumerate(controles[:3], 1)]
    pedidos.append(Pedido(controles[3], "gatilho", "direito", "impacto_nos_gatilhos", 0.7, 0,
                          900.0, 4))
    extensao.anotar({p.vaga: p for p in pedidos})
    assert extensao.ultimo_efeito == ("Impacto nos gatilhos", 40.0)


def test_a_linha_dos_sentidos_cabe_no_valor_e_a_chave_desligada_sai_dela() -> None:
    assert servidor.lista_curta(["som", "vibração", "microfone", "parado", "tela", "golpe"]) == (
        "Som, vibração, microfone, parado, +2")
    for nomes in ([], ["som"], [n for _, n in servidor.NOMES_DOS_SENTIDOS]):
        assert len(servidor.lista_curta(nomes)) <= servidor.TETO_DO_VALOR
    extensao = servidor.Extensao(_Porta(), servidor.carregar_o_universal())  # type: ignore[arg-type]
    asyncio.run(extensao.assinar())
    assert "som" in extensao.sentidos_lendo()
    extensao.opcoes["sentido_som"] = False
    assert "som" not in extensao.sentidos_lendo()


def test_a_receita_que_le_a_memoria_diz_no_agora_que_espera_a_chave() -> None:
    porta = _Porta()
    extensao = servidor.Extensao(porta, _que_le_a_memoria())  # type: ignore[arg-type]

    async def corpo() -> None:
        await extensao.assinar()
        await extensao.publicar_o_estado()
        await extensao.ao_evento(_trocou(QUALQUER, False))
        await extensao.ao_evento(_trocou(QUALQUER, True))

    asyncio.run(corpo())
    fora, sem_chave, com_chave = porta.estados()
    assert _linha(fora, "Memória") is None
    assert _linha(sem_chave, "Memória") == servidor.ESPERA_A_MEMORIA == "Desligada"
    leituras = {x["opcao"]: x for x in sem_chave["leituras"]}
    assert not leituras["sentido_vibracao"].get("cego")
    assert leituras["sentido_som"]["frase"] == servidor.LEITURA_NAO_USA
    assert _linha(com_chave, "Memória") is None
    for estado in (fora, sem_chave, com_chave):
        assert _aceito(estado)["linhas"] == estado["linhas"]


def test_trocar_de_receita_muda_os_presentes_e_republica(tmp_path: Path) -> None:
    porta = _Porta()
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", tmp_path,
                            servidor.carregar_o_universal)
    extensao = servidor.Extensao(porta, servidor.carregar_o_universal(),  # type: ignore[arg-type]
                                 biblioteca, tmp_path)

    async def corpo() -> None:
        await extensao.publicar_o_estado()
        await extensao.ao_evento(_trocou(DUNGEONS, False))
        await extensao.ao_evento(_trocou(None, False))

    asyncio.run(corpo())
    presentes = [e["presentes"] for e in porta.estados()]
    assert len(presentes) == 3
    assert "alivio" in presentes[0] and "alivio" not in presentes[1]
    assert presentes[2] == presentes[0]
    assert [e["perfil"] for e in porta.estados()][1] != porta.estados()[0]["perfil"]


def test_a_janela_mostra_so_o_efeito_que_a_receita_tem_e_a_chave_da_memoria() -> None:
    manifesto_do_hefesto = pytest.importorskip("hefesto_dualsense4unix.mods.manifesto")
    opcoes_do_hefesto = pytest.importorskip("hefesto_dualsense4unix.mods.opcoes")
    lido = manifesto_do_hefesto.ler_manifesto(RAIZ)
    memoria = [o for o in lido.opcoes if o.tipo == "memoria"]
    assert [(o.id, o.grupo, o.padrao) for o in memoria] == [("memoria", "Sentir", None)]
    assert "linhas" in _manifesto()["agora"]
    padroes = {o["id"]: o["padrao"] for o in _manifesto()["opcoes"] if "padrao" in o}  # (noqa-acento)

    def efeitos(presentes: list[str], valores: dict[str, Any] = padroes) -> set[str]:
        return set(opcoes_do_hefesto.aparecem(lido, valores, presentes)) & EFEITOS_DO_UNIVERSAL

    universal = servidor.presentes_da_receita(servidor.carregar_o_universal())
    dungeons = servidor.presentes_da_receita(ler_receita(
        (RAIZ / "receitas" / "estudadas" / "minecraft-dungeons-ii.json").read_bytes()))
    assert efeitos(universal) == EFEITOS_DO_UNIVERSAL
    assert efeitos(dungeons) == EFEITOS_DO_UNIVERSAL - {"alivio"}
    assert efeitos([]) == set()
    assert efeitos([p for p in universal if p != "canal.mira"]) == EFEITOS_DO_UNIVERSAL - {
        "peso_da_mira"}
    for efeito in EFEITOS_DO_UNIVERSAL - {"peso_da_mira"}:
        assert efeito not in efeitos([p for p in universal if p != efeito]), efeito
    assert "cor_do_dano" not in efeitos(universal, {**padroes, "luz_do_dano": False})
    assert "memoria" not in opcoes_do_hefesto.aparecem(lido, padroes, universal)
    assert "memoria" in opcoes_do_hefesto.aparecem(lido, padroes, [servidor.PRESENTE_DA_MEMORIA])


def test_o_nome_de_cada_canal_no_agora_e_o_rotulo_da_chave_dele() -> None:
    rotulos = {o["id"]: o["rotulo"] for o in _manifesto()["opcoes"]}  # (noqa-acento)
    for canal, rotulo in servidor.ROTULOS_DOS_CANAIS.items():
        assert rotulos.get(f"canal_{canal}", rotulos["peso_da_mira"]) == rotulo


MEMORIA = {"entradas": [{"nome": "vida", "modulo": "Jogo-Win64-Shipping.exe", "tipo": "f32",
                         "cadeia_de_ponteiros": [0x04A1C2D0, 0x30, 0x2A8], "hz": 10}],
           "faixa": {"min": 1000, "max": 2000}}


def _porta_ou_pular() -> Any:
    return pytest.importorskip("hefesto_dualsense4unix.mods.porta")


def _assinar(topicos: list[str], permissoes: Any = None, **extra: Any) -> Recusa | None:
    params = {"topicos": topicos, **extra}
    try:
        if permissoes is None:
            conferir_a_assinatura(params)
        else:
            conferir_a_assinatura(params, permissoes)
    except Recusa as recusa:
        return recusa
    return None


def test_a_porta_de_mentira_recusa_a_assinatura_que_a_do_hefesto_recusa() -> None:
    porta = _porta_ou_pular()
    sem_memoria = _assinar(["jogo.memoria"])
    assert sem_memoria is not None and sem_memoria.codigo == porta.CODE_INVALID_PARAMS
    desconhecido = _assinar(["jogo.inventado"], {"ler:jogo.inventado"})
    assert desconhecido is not None and desconhecido.codigo == porta.CODE_INVALID_PARAMS
    sem_permissao = _assinar(["jogo.memoria"], set(), memoria=MEMORIA)
    assert sem_permissao is not None and sem_permissao.codigo == porta.CODE_SEM_PERMISSAO
    vazia = _assinar([])
    assert vazia is not None and vazia.codigo == porta.CODE_INVALID_PARAMS


PEDIDOS_QUE_A_PORTA_RECUSA: list[tuple[dict[str, Any], frozenset[str] | None]] = [
    ({"topicos": []}, None),
    ({"topicos": "jogo.vibracao"}, None),
    ({"topicos": ["jogo.inventado"]}, frozenset({"ler:jogo.inventado"})),
    ({"topicos": ["jogo.memoria"], "memoria": MEMORIA}, frozenset()),
    ({"topicos": ["jogo.memoria"]}, None),
    ({"topicos": ["jogo.memoria"], "memoria": {"entradas": "vida"}}, None),
    ({"topicos": ["jogo.memoria"], "memoria": {**MEMORIA, "faixa": [1, 2]}}, None),
    ({"topicos": ["jogo.tela"], "tela": {"regioes": "toda"}}, None),
    ({"topicos": ["jogo.vibracao"], "dedos": True}, None),
    ({"topicos": ["jogo.vibracao"], "dedos": "sim"}, None),
]


@pytest.mark.parametrize(("params", "permissoes"), PEDIDOS_QUE_A_PORTA_RECUSA)
def test_a_porta_de_mentira_recusa_com_o_codigo_e_a_frase_do_assinar_de_verdade(
        params: dict[str, Any], permissoes: frozenset[str] | None) -> None:
    """O ``Porta._assinar`` do Hefesto e a porta de mentira, lado a lado, no mesmo pedido."""
    porta = _porta_ou_pular()
    vale = PERMISSOES_DO_MANIFESTO | {"ler:jogo.tela"} if permissoes is None else permissoes
    con = SimpleNamespace(sessao=SimpleNamespace(permissoes=vale), quer_os_dedos=False)
    with pytest.raises(porta.RecusaError) as verdade:
        porta.Porta._assinar(SimpleNamespace(), con, None, params)
    mentira = _assinar(params["topicos"], vale, **{k: v for k, v in params.items()
                                                  if k != "topicos"})
    assert mentira is not None, f"a porta de mentira aceitou o que a de verdade recusa: {params}"
    assert (mentira.codigo, str(mentira)) == (verdade.value.codigo, verdade.value.frase)


def test_a_porta_de_mentira_aceita_a_assinatura_que_a_do_hefesto_aceita() -> None:
    _porta_ou_pular()
    assert _assinar(["jogo.vibracao", "botoes"]) is None
    assert _assinar(["jogo.memoria"], memoria=MEMORIA) is None


def test_as_respostas_da_porta_de_mentira_tem_o_codigo_da_porta_de_verdade() -> None:
    porta = _porta_ou_pular()
    assert TETO_CHEIO.codigo == porta.CODE_TETO_CHEIO == -32014
    assert O_JOGO_ESCREVE.codigo == porta.CODE_O_JOGO_ESCREVE == -32011
    assert COBERTO["status"] == "coberto" and "vence" in COBERTO
    assert SOLTO == {"status": "solto"}


def test_a_escrita_de_mentira_responde_coberto_solto_teto_e_jogo_sem_escrever() -> None:
    porta = EscritasDeMentira().responder({
        "luz.set": COBERTO, "gatilho.set": SOLTO, "motor.set": TETO_CHEIO,
        "vibracao.set": O_JOGO_ESCREVE})

    async def corpo() -> list[Any]:
        achados: list[Any] = [await porta.pedir("luz.set", {"uniq": UM}),
                              await porta.pedir("gatilho.set", {"uniq": UM})]
        for metodo in ("motor.set", "vibracao.set"):
            with pytest.raises(Recusa) as recusa:
                await porta.pedir(metodo, {"uniq": UM})
            achados.append(recusa.value.codigo)
        achados.append(await porta.pedir("luz.clear", {"uniq": UM}))
        return achados

    achados = asyncio.run(corpo())

    assert achados == [COBERTO, SOLTO, -32014, -32011, {"status": "ok"}]
    assert [m for _t, m, _p in porta.escritas] == ["luz.clear"]


def _curto() -> Path:
    return Path(tempfile.mkdtemp(prefix="im", dir="/tmp"))


def test_a_extensao_assina_no_socket_na_lingua_que_a_porta_confere() -> None:
    """A ``Extensao`` de verdade fala com a porta de mentira por socket: o que a porta do Hefesto
    recusaria, a de mentira recusa; a receita que lê memória e tela passa."""
    from test_a_receita_assina_na_lingua_da_porta import RECEITA

    porta_do_hefesto = _porta_ou_pular()
    pasta = _curto()
    mentira = PortaDeMentira()
    receita = ler_receita(json.dumps(RECEITA))

    async def corpo() -> tuple[int | None, int | None]:
        unix = await asyncio.start_unix_server(mentira.atender, str(pasta / "p.sock"))
        porta = await servidor.Porta.abrir(str(pasta / "p.sock"))
        try:
            extensao = servidor.Extensao(porta, receita)
            await extensao.assinar()
            await extensao.ver_a_tela()
            with pytest.raises(servidor.RecusaDaPorta) as sem_memoria:
                await porta.pedir("eventos.assinar", {"topicos": ["jogo.memoria"]})
            with pytest.raises(servidor.RecusaDaPorta) as tela_torta:
                await porta.pedir("tela.ver", {"tela": {"regioes": "torta"}})
            return sem_memoria.value.codigo, tela_torta.value.codigo
        finally:
            porta.fechar()
            unix.close()

    codigos = asyncio.run(corpo())

    assert codigos == (porta_do_hefesto.CODE_INVALID_PARAMS,) * 2
    assert {"jogo.memoria", "jogo.tela", "botoes"} <= mentira.assinados


def test_a_resposta_ligada_na_porta_de_mentira_chega_a_extensao_como_recusa() -> None:
    pasta = _curto()
    mentira = PortaDeMentira(respostas={"luz.set": TETO_CHEIO, "gatilho.set": COBERTO})

    async def corpo() -> tuple[int | None, dict[str, Any]]:
        unix = await asyncio.start_unix_server(mentira.atender, str(pasta / "p.sock"))
        porta = await servidor.Porta.abrir(str(pasta / "p.sock"))
        try:
            with pytest.raises(servidor.RecusaDaPorta) as recusa:
                await porta.pedir("luz.set", {})
            return recusa.value.codigo, await porta.pedir("gatilho.set", {})
        finally:
            porta.fechar()
            unix.close()

    assert asyncio.run(corpo()) == (-32014, COBERTO)


_PULO = textwrap.dedent('''
    import pytest

    def test_pula_pelo_marcador():
        pytest.skip("sem a ferramenta")

    def test_pula_pelo_import():
        pytest.importorskip("modulo_que_nao_existe_aqui")

    @pytest.mark.skipif(True, reason="marcado")
    def test_pula_pela_marca():
        pass
''')


def _rodar_a_pasta_de_pulos(sem_pulo: bool) -> subprocess.CompletedProcess[str]:
    pasta = _curto()
    (pasta / "conftest.py").write_text(
        (RAIZ / "testes" / "conftest.py").read_text(encoding="utf-8"), encoding="utf-8")
    (pasta / "test_pulos.py").write_text(_PULO, encoding="utf-8")
    ambiente = {k: v for k, v in os.environ.items() if k != "HEFESTO_IMERSAO_SEM_PULO"}
    if sem_pulo:
        ambiente["HEFESTO_IMERSAO_SEM_PULO"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(pasta),
         str(pasta)],
        cwd=pasta, env=ambiente, capture_output=True, text=True, timeout=120, check=False)


def test_com_a_chave_ligada_todo_pulo_vira_falha() -> None:
    feito = _rodar_a_pasta_de_pulos(sem_pulo=True)

    assert feito.returncode != 0, feito.stdout
    assert "skipped" not in feito.stdout, feito.stdout
    assert feito.stdout.count("pulo proibido (HEFESTO_IMERSAO_SEM_PULO=1)") >= 3, feito.stdout


def test_sem_a_chave_o_pulo_segue_sendo_pulo() -> None:
    feito = _rodar_a_pasta_de_pulos(sem_pulo=False)

    assert feito.returncode == 0, feito.stdout
    assert "3 skipped" in feito.stdout, feito.stdout
