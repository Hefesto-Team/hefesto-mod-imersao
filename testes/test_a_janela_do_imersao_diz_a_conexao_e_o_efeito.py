"""A extensão diz à porta o nome do efeito que toca e o transporte de cada controle na janela.

D-2911-A-FAIXA-ESPERANDO-MOSTRA-O-TESTAR-PELO-NOME: a escrita leva o ``efeito`` com o rótulo que a
receita deu ao efeito (ou à entrada que escolhe o tipo dele), no luz, no motor, no gatilho, na
háptica, no som e nas luzes de jogador, e o zero que cala o efeito leva o nome que ele tinha; o
efeito sem rótulo vai sem nome (a janela diz o canal). O cartão de cada controle diz «· USB» ou
«· BT» depois do nome quando a ``controles.lista`` diz o transporte, de P1 a P4, cabo e rádio na
mesma mesa; a faixa «Sentem», o diário e o ``id`` do cartão não mudam.

MORDIDAS: a saída sem o nome, o zero sem o nome de antes, o rótulo que cai no canal, o efeito dos
motores sem o nome do tipo e o cartão sem o transporte reprovam cada um a sua régua.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from apoio import DOIS, QUATRO, QUATRO_CONTROLES, RAIZ, TRES, UM, EscritasDeMentira

import opcoes as ajustes
import servidor
from motor.arbitragem import Pedido
from motor.saida import Saida
from receita.biblioteca import Biblioteca

NOMES = {"coracao": "Coração", "golpe_com_lado": "Golpe com lado"}


def _pedido(uniq: str, canal: str, lado: str, efeito: str, **params: Any) -> dict[Any, Pedido]:
    pedido = Pedido(uniq, canal, lado, efeito, 1.0, 0, 0.0, 0, params)
    return {pedido.vaga: pedido}


def _correr(saida: Saida, porta: EscritasDeMentira, linha: list[dict[Any, Pedido]]) -> None:
    async def correr() -> None:
        for n, vencedores in enumerate(linha):
            porta.agora = n * 100.0
            await saida.aplicar(n * 100.0, vencedores)

    asyncio.run(correr())


def _saida(porta: EscritasDeMentira) -> Saida:
    saida = Saida(porta.pedir)
    saida.nome_do_efeito = NOMES.get
    return saida


@pytest.mark.parametrize("uniq", [UM, DOIS, TRES, QUATRO])
def test_a_escrita_do_motor_leva_o_nome_do_efeito_e_o_zero_leva_o_nome_de_antes(uniq: str) -> None:
    porta = EscritasDeMentira(com_haptica=True)
    _correr(_saida(porta), porta, [
        _pedido(uniq, "motor", "esquerdo", "coracao", forca=0.5), {}])
    escritas = porta.de("vibracao.set")
    assert [p["efeito"] for _, p in escritas] == ["Coração", "Coração"]
    assert [p["forte"] for _, p in escritas] == [128, 0], "o zero também foi, com o nome de antes"


def test_a_haptica_e_o_gatilho_levam_o_nome_e_o_efeito_sem_rotulo_vai_sem_nome() -> None:
    porta = EscritasDeMentira(com_haptica=True)
    saida = _saida(porta)
    _correr(saida, porta, [
        {**_pedido(UM, "haptica", "esquerdo", "coracao", padrao="estalo", forca=0.4, bpm=72.0,
                   inicio_ms=0.0),
         **_pedido(UM, "gatilho", "direito", "golpe_com_lado", trigger=("Rigid", [0, 120])),
         **_pedido(UM, "luz", "-", "sem_rotulo", rgb=[1, 2, 3], brilho=1.0)}])
    assert [p["efeito"] for _, p in porta.de("haptica.tocar")] == ["Coração"]
    assert [p["efeito"] for _, p in porta.de("gatilho.set")] == ["Golpe com lado"]
    assert [("efeito" in p) for _, p in porta.de("luz.set")] == [False]


def test_o_pedido_mais_novo_entre_os_que_fazem_a_escrita_da_o_nome() -> None:
    porta = EscritasDeMentira(com_haptica=True)
    antigo = Pedido(UM, "motor", "esquerdo", "coracao", 1.0, 0, 0.0, 0, {"forca": 0.3})
    novo = Pedido(UM, "motor", "direito", "golpe_com_lado", 1.0, 0, 50.0, 0, {"forca": 0.3})
    _correr(_saida(porta), porta, [{antigo.vaga: antigo, novo.vaga: novo}])
    assert [p["efeito"] for _, p in porta.de("vibracao.set")] == ["Golpe com lado"]


def test_sem_o_nome_do_servidor_a_escrita_sai_como_sempre() -> None:
    porta = EscritasDeMentira(com_haptica=True)
    _correr(Saida(porta.pedir), porta, [_pedido(UM, "motor", "esquerdo", "coracao", forca=0.5)])
    assert all("efeito" not in p for _, p in porta.de("vibracao.set"))


def test_o_rotulo_do_efeito_e_o_da_entrada_dele_e_o_efeito_sem_rotulo_nao_tem_nome() -> None:
    universal = servidor.carregar_o_universal()
    assert servidor.rotulo_do_efeito(universal, "coracao") == "Coração"
    assert servidor.rotulo_do_efeito(universal, "golpe_com_lado") == "Golpe com lado"
    assert servidor.rotulo_do_efeito(universal, "vermelho") is None
    assert servidor.rotulo_do_efeito(universal, "luzes_da_esquerda") is None
    assert servidor.rotulo_do_efeito(universal, "nao_existe") is None


@pytest.mark.parametrize("receita", ["universal", "minecraft-dungeons-ii"])
def test_cada_testar_da_aba_efeitos_aparece_na_faixa_pelo_nome_do_cartao(receita: str) -> None:
    """O desenho escolhido mostra o «Testar» pelo nome: o Golpe com lado toca nos motores, cujo
    efeito não tem entrada de mesmo nome, e se nomeia pela entrada que escolhe o tipo dele."""
    arquivo = (RAIZ / "receitas" / "universal.json" if receita == "universal"
               else RAIZ / "receitas" / "estudadas" / f"{receita}.json")
    lida = servidor.ler_receita(arquivo.read_bytes())
    efeitos = lida.secao("efeitos")
    for acao, tipos in ajustes.TESTES.items():
        citam = {f"${t}" for t in tipos}
        tocados = [n for n, e in efeitos.items() if e.get("tipo") in citam]
        for nome in tocados:
            assert servidor.rotulo_do_efeito(lida, nome), (acao, nome)
    assert servidor.rotulo_do_efeito(lida, "motor_esquerdo") == "Golpe com lado"
    assert servidor.rotulo_do_efeito(lida, "motor_direito") == "Golpe com lado"
    assert servidor.rotulo_do_efeito(lida, "impacto_no_r2") == "Impacto no R2"


class _Porta:
    def __init__(self, controles: list[dict[str, Any]]) -> None:
        self.controles = controles
        self.estados: list[dict[str, Any]] = []

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        if metodo == "controles.lista":
            return {"controles": self.controles}
        if metodo == "acessorios.estado":
            self.estados.append(params)
        return {"status": "ok"}


def _extensao(pasta: Path, controles: list[dict[str, Any]]) -> tuple[servidor.Extensao, _Porta]:
    dados = pasta / "dados"
    (dados / "receitas").mkdir(parents=True)
    (dados / ajustes.ARQUIVO_DAS_OPCOES).write_text(json.dumps({}), "utf-8")
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", dados, servidor.carregar_o_universal)
    porta = _Porta(controles)
    extensao = servidor.Extensao(porta, biblioteca.para(None),  # type: ignore[arg-type]
                                 biblioteca, dados)
    return extensao, porta


CORES = ("Starlight Blue", "Cosmic Red", "White", "Galactic Purple")


@pytest.mark.parametrize("vias", [("usb", "bt", "usb", "bt"), ("bt", "bt", "bt", "bt"),
                                  ("usb", "usb", "usb", "usb"), ("bt", "usb")])
def test_o_cartao_diz_usb_ou_bt_depois_da_cor_de_um_a_quatro_controles(
        tmp_path: Path, vias: tuple[str, ...]) -> None:
    lista = [{**c, "cor": CORES[n], "transporte": vias[n]}
             for n, c in enumerate(QUATRO_CONTROLES[:len(vias)])]
    extensao, porta = _extensao(tmp_path, lista)

    async def corpo() -> None:
        await extensao.atualizar_os_controles()
        await extensao.publicar_o_estado()

    asyncio.run(corpo())
    nomes = [a["nome"] for a in extensao.aparelhos()]
    assert nomes == [f"{CORES[n]} · {via.upper()}" for n, via in enumerate(vias)]
    assert [a["id"] for a in extensao.aparelhos()] == [f"jogador-{n}" for n in range(1, len(vias) + 1)]
    sentem = {x["rotulo"]: x["valor"] for x in extensao.linhas()}["Sentem"]
    assert "·" not in sentem and "USB" not in sentem and "BT" not in sentem
    assert [a["nome"] for a in porta.estados[-1]["aparelhos"]] == nomes


def test_o_cartao_sem_transporte_ou_com_um_que_nao_e_dos_dois_fica_so_com_o_nome(
        tmp_path: Path) -> None:
    lista = [{**QUATRO_CONTROLES[0], "cor": "White"},
             {**QUATRO_CONTROLES[1], "cor": "Cosmic Red", "transporte": "wifi"},
             {**QUATRO_CONTROLES[2]}]
    extensao, _ = _extensao(tmp_path, lista)
    asyncio.run(extensao.atualizar_os_controles())
    assert [a["nome"] for a in extensao.aparelhos()] == ["White", "Cosmic Red", "Jogador 3"]


def test_o_nome_com_o_transporte_cabe_no_teto_do_nome_do_aparelho() -> None:
    nome = ajustes.nome_na_janela({"cor": "x" * 90, "transporte": "bt"}, 1)
    assert len(nome) == ajustes.TETO_DO_NOME_NA_JANELA and nome.endswith(" · BT")


def test_a_extensao_da_a_saida_o_nome_dos_efeitos_da_receita_que_vale(tmp_path: Path) -> None:
    extensao, _ = _extensao(tmp_path, QUATRO_CONTROLES)
    assert extensao.saida.nome_do_efeito("coracao") == "Coração"
    assert extensao.saida.nome_do_efeito("motor_esquerdo") == "Golpe com lado"
    assert extensao.saida.nome_do_efeito("vermelho") is None
    estudada = Biblioteca(RAIZ / "receitas" / "estudadas", tmp_path / "dados",
                          servidor.carregar_o_universal).para(
        json.loads((RAIZ / "receitas" / "estudadas" / "minecraft-dungeons-ii.json"
                    ).read_text("utf-8"))["jogo"]["chave"])
    extensao.receita = estudada.receita
    assert extensao.saida.nome_do_efeito("coracao") == servidor.rotulo_do_efeito(
        estudada.receita, "coracao")
