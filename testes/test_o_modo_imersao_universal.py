"""O Modo imersão universal: em «Sempre o universal», a faixa do alto diz que o jogo aberto tem
ajuste próprio, para quem escolheu o universal saber o que deixou de fora.

Com o «Ajuste» em «Sempre o universal» e uma receita do jogo aberto em qualquer origem, a faixa
ganha a linha «Ajuste do jogo» com o nome dela; em «Automático», sem receita do jogo ou sem jogo
aberto, a linha não existe. Vale em todo controle: a receita se escolhe pelo jogo, não pelo
controle que o abre.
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
