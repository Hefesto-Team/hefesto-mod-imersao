"""O Modo imersão universal: em «Sempre o universal», a faixa do alto diz que o jogo aberto tem
ajuste próprio, para quem escolheu o universal saber o que deixou de fora; e o universal liga o Som
baixinho, só o som do jogo no alto-falante de cada controle, no menor entre o nível próprio dele e o Volume do cartão.

Com o «Ajuste» em «Sempre o universal» e uma receita do jogo aberto em qualquer origem, a faixa
ganha a linha «Ajuste do jogo» com o nome dela; em «Automático», sem receita do jogo ou sem jogo
aberto, a linha não existe. Vale em todo controle: a receita se escolhe pelo jogo, não pelo
controle que o abre.

D-2911-O-SOM-BAIXINHO-TEM-O-NIVEL-PROPRIO: o Som baixinho nasce em 25 % e o Volume do cartão em
100 %, e o universal pede ao Hefesto (``alto_falante.ligar``), por controle que sente, a fonte «só o
jogo» no nível próprio, renovado e solto como o corpo: o controle que sai do pedido, o canal do
alto-falante desligado, a receita do jogo no lugar do universal e a saída da extensão soltam o pedido.
Vale de P1 a P4, no cabo e no rádio: o pedido é de cada controle, pelo ``uniq``.
"""
from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from apoio import QUATRO_CONTROLES, RAIZ

import opcoes as ajustes
import servidor
from motor.saida import ATE_MS_DO_ALTO_FALANTE, RENOVA_MS, Saida
from receita.biblioteca import Biblioteca

ESTUDADA = RAIZ / "receitas" / "estudadas" / "minecraft-dungeons-ii.json"
JOGO = json.loads(ESTUDADA.read_text(encoding="utf-8"))["jogo"]["chave"]
OUTRO = "steam_app_77"
LINHA = "Ajuste do jogo"


class _Porta:
    def __init__(self) -> None:
        self.estados: list[dict[str, Any]] = []

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        if metodo == "controles.lista":
            return {"controles": QUATRO_CONTROLES}
        if metodo == "acessorios.estado":
            self.estados.append(params)
        return {"status": "ok"}


def _perfil(jogo: str | None) -> dict[str, Any]:
    return {"method": "evento", "params": {"topico": "perfil.jogo", "nome": "perfil.trocou",
                                           "uniq": None, "dados": {"jogo": jogo}}}


def _ajuste(dados: Path, valor: str) -> None:
    (dados / ajustes.ARQUIVO_DAS_OPCOES).write_text(json.dumps({ajustes.AJUSTE: valor}), "utf-8")


def _extensao(pasta: Path, ajuste: str, suas: tuple[str, ...] = ()) -> tuple[
        servidor.Extensao, _Porta, Biblioteca]:
    dados = pasta / "dados"
    (dados / "receitas").mkdir(parents=True)
    for nome in suas:
        shutil.copy(ESTUDADA, dados / "receitas" / nome)
    _ajuste(dados, ajuste)
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", dados, servidor.carregar_o_universal)
    porta = _Porta()
    escolha = servidor.escolha_da_receita(servidor.ler_as_opcoes(dados))
    extensao = servidor.Extensao(porta, biblioteca.para(None, escolha),  # type: ignore[arg-type]
                                 biblioteca, dados)
    return extensao, porta, biblioteca


def _linhas(extensao: servidor.Extensao) -> dict[str, str]:
    return {linha["rotulo"]: linha["valor"] for linha in extensao.linhas()}


def _abrir(extensao: servidor.Extensao, jogo: str | None) -> None:
    async def corpo() -> None:
        await extensao.atualizar_os_controles()
        await extensao.publicar_o_estado()
        await extensao.ao_evento(_perfil(jogo))

    asyncio.run(corpo())


def test_em_sempre_o_universal_o_jogo_com_receita_ganha_a_linha_com_o_nome_dela(
        tmp_path: Path) -> None:
    extensao, porta, _ = _extensao(tmp_path, ajustes.SEMPRE_O_UNIVERSAL)
    _abrir(extensao, JOGO)
    linhas = _linhas(extensao)
    assert linhas["Ajuste"] == "Universal"
    assert linhas[LINHA] == "Receita estudada"
    assert extensao.escolhida.origem == "universal"
    assert any(LINHA in {x["rotulo"] for x in e["linhas"]} for e in porta.estados[-1:])
    assert len(extensao.linhas()) <= servidor.TETO_DAS_LINHAS
    assert all(len(x["valor"]) <= servidor.TETO_DO_VALOR for x in extensao.linhas())


def test_a_linha_nao_aparece_em_automatico_sem_receita_do_jogo_ou_sem_jogo(tmp_path: Path) -> None:
    automatico, _, _ = _extensao(tmp_path / "a", ajustes.AUTOMATICO)
    _abrir(automatico, JOGO)
    assert LINHA not in _linhas(automatico)
    assert _linhas(automatico)["Ajuste"] == "Receita estudada"
    sem_receita, _, _ = _extensao(tmp_path / "b", ajustes.SEMPRE_O_UNIVERSAL)
    _abrir(sem_receita, OUTRO)
    assert LINHA not in _linhas(sem_receita)
    sem_jogo, _, _ = _extensao(tmp_path / "c", ajustes.SEMPRE_O_UNIVERSAL)
    _abrir(sem_jogo, None)
    assert LINHA not in _linhas(sem_jogo)


def test_a_receita_de_quem_joga_tambem_aparece_e_trocar_para_automatico_a_faz_valer(
        tmp_path: Path) -> None:
    extensao, _, _ = _extensao(tmp_path, ajustes.SEMPRE_O_UNIVERSAL, suas=("minha.json",))
    _abrir(extensao, JOGO)
    assert _linhas(extensao)[LINHA] == "minha"

    async def trocar() -> None:
        _ajuste(tmp_path / "dados", ajustes.AUTOMATICO)
        await extensao.reler_as_opcoes()

    asyncio.run(trocar())
    linhas = _linhas(extensao)
    assert LINHA not in linhas and linhas["Ajuste"] == "Sua receita"
    assert extensao.escolhida.origem == "sua"


def test_o_do_jogo_da_biblioteca_nao_olha_a_escolha_e_a_geral_nao_conta(tmp_path: Path) -> None:
    _, _, biblioteca = _extensao(tmp_path, ajustes.SEMPRE_O_UNIVERSAL)
    assert biblioteca.do_jogo(JOGO) is not None and biblioteca.do_jogo(OUTRO) is None
    assert biblioteca.do_jogo(None) is None
    assert biblioteca.para(JOGO, "Universal").origem == "universal"
    assert biblioteca.para(JOGO).origem == "estudada"


def test_a_receita_geral_de_quem_joga_nao_e_a_do_jogo_e_nao_ganha_a_linha(tmp_path: Path) -> None:
    extensao, _, biblioteca = _extensao(tmp_path, ajustes.SEMPRE_O_UNIVERSAL)
    shutil.copy(RAIZ / "testes" / "receitas" / "vazia.json", tmp_path / "dados" / "receitas" / "geral.json")
    assert biblioteca.para(OUTRO).origem == "sua" and biblioteca.do_jogo(OUTRO) is None
    _abrir(extensao, OUTRO)
    assert LINHA not in _linhas(extensao)


@pytest.mark.parametrize("controles", [1, 2, 3, 4])
def test_a_linha_vale_com_um_a_quatro_controles(tmp_path: Path, controles: int) -> None:
    extensao, _, _ = _extensao(tmp_path, ajustes.SEMPRE_O_UNIVERSAL)

    async def corpo() -> None:
        await extensao.atualizar_os_controles()
        extensao.controles = extensao.controles[:controles]
        await extensao.ao_evento(_perfil(JOGO))

    asyncio.run(corpo())
    assert len(extensao.controles) == controles
    assert _linhas(extensao)[LINHA] == "Receita estudada"


def test_a_linha_diz_a_origem_na_lingua_da_janela_e_o_nome_so_da_receita_de_quem_joga(
        tmp_path: Path) -> None:
    """A estudada e a da comunidade se dizem pelo rótulo da origem (o nome do arquivo delas é do
    repositório, não de quem joga); a de quem joga, pelo nome que ela deu ao arquivo, menos o que
    se chama pela chave do jogo."""
    dados = tmp_path / "dados"
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", dados, servidor.carregar_o_universal)
    assert biblioteca.do_jogo(JOGO).nome == "Receita estudada"  # type: ignore[union-attr]
    (dados / "comunidade").mkdir(parents=True)
    shutil.copy(ESTUDADA, dados / "comunidade" / "minecraft-dungeons-ii.json")
    da_comunidade = Biblioteca(tmp_path / "sem-estudadas", dados, servidor.carregar_o_universal)
    assert da_comunidade.do_jogo(JOGO).nome == "Receita da comunidade"  # type: ignore[union-attr]
    (dados / "receitas").mkdir()
    shutil.copy(ESTUDADA, dados / "receitas" / f"{JOGO}.json")
    assert biblioteca.do_jogo(JOGO).nome == "Sua receita"  # type: ignore[union-attr]
    (dados / "receitas" / f"{JOGO}.json").rename(dados / "receitas" / "arco-forte.json")
    assert biblioteca.do_jogo(JOGO).nome == "arco-forte"  # type: ignore[union-attr]


BAIXINHO = {"fonte": "jogo", "volume": 0.25}
UNIQS = [str(c["uniq"]) for c in QUATRO_CONTROLES]


def _com_o_universal(pasta: Path, opcoes: dict[str, Any] | None = None,
                     controles: int = 4) -> servidor.Extensao:
    extensao, _, _ = _extensao(pasta, ajustes.SEMPRE_O_UNIVERSAL)
    extensao.controles = QUATRO_CONTROLES[:controles]
    extensao.opcoes = {**extensao.opcoes, **(opcoes or {})}
    extensao.motor.ajustar(extensao.opcoes)
    return extensao


@pytest.mark.parametrize("controles", [1, 2, 3, 4])
def test_o_universal_pede_o_som_baixinho_de_cada_controle_no_menor_entre_o_nivel_e_o_volume(
        tmp_path: Path, controles: int) -> None:
    extensao = _com_o_universal(tmp_path, controles=controles)
    assert extensao.receita.universal
    assert extensao.pedidos_do_alto_falante() == {
        u: BAIXINHO for u in UNIQS[:controles]}
    extensao.niveis = ajustes.ajustar_o_nivel(extensao.niveis, "volume", "jogador-1", "75")
    extensao.niveis = ajustes.ajustar_o_nivel(extensao.niveis, "volume", "jogador-2", "0")
    pedidos = extensao.pedidos_do_alto_falante()
    assert pedidos[UNIQS[0]] == BAIXINHO
    assert UNIQS[1] not in pedidos, "Volume em zero cala o baixinho"


def test_o_baixinho_toca_no_menor_entre_o_nivel_proprio_e_o_volume_do_cartao(
        tmp_path: Path) -> None:
    extensao = _com_o_universal(tmp_path, controles=1)
    for volume, esperado in ("100", 0.25), ("50", 0.25), ("25", 0.25), ("0", None):
        extensao.niveis = ajustes.ajustar_o_nivel(extensao.niveis, "volume", "jogador-1", volume)
        pedido = extensao.pedidos_do_alto_falante().get(UNIQS[0])
        assert (pedido or {}).get("volume") == esperado
    assert ajustes.pedido_do_alto_falante({}, 0.1)["volume"] == 0.1


def test_o_volume_do_cartao_nasce_em_cem_como_a_forca() -> None:
    cartao = {c["id"]: c["valor"] for c in ajustes.controles_do_cartao({}, "jogador-1")}
    assert cartao == {"forca": "100", "volume": "100"}
    assert ajustes.NIVEL_DO_SOM_BAIXINHO == 25


def test_o_controle_que_nao_sente_o_canal_calado_e_a_receita_do_jogo_nao_pedem(
        tmp_path: Path) -> None:
    calado = _com_o_universal(tmp_path / "a")
    calado.calados = frozenset({"jogador-2"})
    assert UNIQS[1] not in calado.pedidos_do_alto_falante()
    assert len(calado.pedidos_do_alto_falante()) == 3
    sem_canal = _com_o_universal(tmp_path / "b", {"canal_som": False})
    assert sem_canal.pedidos_do_alto_falante() == {}
    do_jogo, _, _ = _extensao(tmp_path / "c", ajustes.AUTOMATICO)
    do_jogo.controles = QUATRO_CONTROLES

    async def abrir() -> None:
        await do_jogo.ao_evento(_perfil(JOGO))

    asyncio.run(abrir())
    assert not do_jogo.receita.universal
    assert do_jogo.pedidos_do_alto_falante() == {}


class _PortaDoAlto:
    def __init__(self) -> None:
        self.pedidos: list[tuple[str, dict[str, Any]]] = []
        self.respostas: dict[str, Any] = {}

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        self.pedidos.append((metodo, dict(params)))
        resposta = self.respostas.get(metodo)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta or {"status": "ok", "alto_falante": "valendo"}

    def do_alto(self) -> list[dict[str, Any]]:
        return [p for m, p in self.pedidos if m == "alto_falante.ligar"]


def _saida(porta: _PortaDoAlto, querem: dict[str, dict[str, Any]]) -> tuple[Saida, dict[str, Any]]:
    saida = Saida(porta.pedir)
    vivos = dict(querem)
    saida.pedidos_do_alto_falante = lambda: vivos
    return saida, vivos


def test_o_pedido_vai_por_controle_renova_no_prazo_e_solta_pelo_vazio() -> None:
    porta = _PortaDoAlto()
    quatro = {u: dict(BAIXINHO) for u in UNIQS}
    saida, vivos = _saida(porta, quatro)

    async def corpo() -> None:
        await saida.aplicar(0.0, {})
        assert len(porta.do_alto()) == 4
        assert {p["uniq"] for p in porta.do_alto()} == set(quatro)
        assert all(p["fonte"] == "jogo" and p["volume"] == 0.25
                   and p["ate_ms"] == ATE_MS_DO_ALTO_FALANTE for p in porta.do_alto())
        await saida.aplicar(100.0, {})
        assert len(porta.do_alto()) == 4, "o pedido igual não repete antes do prazo"
        await saida.aplicar(RENOVA_MS + 1.0, {})
        assert len(porta.do_alto()) == 8, "renova no prazo"
        saiu = UNIQS[2]
        del vivos[saiu]
        await saida.aplicar(RENOVA_MS + 2.0, {})
        solta = porta.do_alto()[-1]
        assert solta == {"uniq": saiu, "ate_ms": ATE_MS_DO_ALTO_FALANTE}, "o vazio solta"
        await saida.soltar_tudo(RENOVA_MS + 3.0)
        soltos = {p["uniq"] for p in porta.do_alto()[-3:] if "fonte" not in p}
        assert soltos == set(UNIQS) - {saiu}

    asyncio.run(corpo())


def test_o_prazo_da_saida_acorda_o_laco_para_renovar_o_som_baixinho() -> None:
    porta = _PortaDoAlto()
    saida, _ = _saida(porta, {UNIQS[0]: dict(BAIXINHO)})

    async def corpo() -> None:
        assert saida.prazo_ms(0.0) == 0.0, "pedido por fazer"
        await saida.aplicar(0.0, {})
        assert saida.prazo_ms(1000.0) == RENOVA_MS - 1000.0

    asyncio.run(corpo())


@pytest.mark.parametrize("codigo", [-32601, -32010])
def test_a_porta_que_nao_conhece_o_pedido_ou_nao_deu_a_permissao_cala_o_som_baixinho(
        codigo: int) -> None:
    porta = _PortaDoAlto()
    diario: list[str] = []
    saida = Saida(porta.pedir, diario.append)
    saida.pedidos_do_alto_falante = lambda: {UNIQS[0]: dict(BAIXINHO)}

    class Recusa(RuntimeError):
        codigo = 0

    erro = Recusa("recusa")
    erro.codigo = codigo
    porta.respostas["alto_falante.ligar"] = erro

    async def corpo() -> None:
        await saida.aplicar(0.0, {})
        await saida.aplicar(RENOVA_MS + 1.0, {})

    asyncio.run(corpo())
    assert len(porta.do_alto()) == 1 and saida.sem_alto_falante
    assert any("Som baixinho fica calado" in linha for linha in diario)


def test_a_porta_que_cede_diz_o_motivo_e_o_pedido_se_tenta_na_renovacao() -> None:
    porta = _PortaDoAlto()
    porta.respostas["alto_falante.ligar"] = {
        "status": "ok", "alto_falante": "cedeu", "motivo": "sem_endpoint"}
    saida, _ = _saida(porta, {UNIQS[1]: dict(BAIXINHO)})

    async def corpo() -> None:
        await saida.aplicar(0.0, {})
        await saida.aplicar(RENOVA_MS + 1.0, {})

    asyncio.run(corpo())
    assert len(porta.do_alto()) == 2
    assert saida.tirar_as_recusas() == [
        (UNIQS[1], "alto_falante", "sem_endpoint")] * 2


def test_o_manifesto_pede_a_permissao_do_alto_falante() -> None:
    manifesto = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
    assert "escrever:alto_falante" in manifesto["permissoes"]


def test_a_extensao_liga_o_pedido_do_alto_falante_a_saida(tmp_path: Path) -> None:
    extensao = _com_o_universal(tmp_path)
    assert extensao.saida.pedidos_do_alto_falante == extensao.pedidos_do_alto_falante
    porta = _PortaDoAlto()
    extensao.saida._pedir = porta.pedir  # type: ignore[assignment]

    async def corpo() -> None:
        await extensao.saida.aplicar(0.0, {})

    asyncio.run(corpo())
    assert {p["uniq"] for p in porta.do_alto()} == set(UNIQS)
