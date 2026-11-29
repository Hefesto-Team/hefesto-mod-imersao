"""A extensão solta o tópico que a receita de agora não lê.

Ao trocar da universal (que lê o microfone e o movimento) para uma receita que não os lê, a
extensão desassina os dois e volta a assiná-los quando a universal volta; o que a receita nova lê
fica, e a conexão e o ``perfil.jogo`` ficam sempre. O que a chave da janela desliga continua
saindo. Vale com um a quatro controles na porta: a assinatura é da extensão, e a troca da receita
não muda o que chega a nenhum jogador.
"""
from __future__ import annotations

import asyncio
import json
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
SOLTOS = {"microfone.nivel", "movimento"}


class _Porta:
    def __init__(self, controles: int = 4) -> None:
        self.controles = QUATRO_CONTROLES[:controles]
        self.assinados: set[str] = set()
        self.pedidos: list[tuple[str, dict[str, Any]]] = []

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        self.pedidos.append((metodo, params))
        if metodo == "controles.lista":
            return {"controles": self.controles}
        if metodo == "eventos.assinar":
            self.assinados |= set(params["topicos"])
        if metodo == "eventos.desassinar":
            self.assinados -= set(params["topicos"])
        return {"status": "ok"}


def _perfil(jogo: str | None) -> dict[str, Any]:
    return {"method": "evento", "params": {"topico": "perfil.jogo", "nome": "perfil.trocou",
                                           "uniq": None, "dados": {"jogo": jogo}}}


def _extensao(pasta: Path, controles: int = 4, opcoes: dict[str, Any] | None = None) -> tuple[
        servidor.Extensao, _Porta]:
    dados = pasta / "dados"
    (dados / "receitas").mkdir(parents=True)
    (dados / ajustes.ARQUIVO_DAS_OPCOES).write_text(json.dumps(opcoes or {}), "utf-8")
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", dados, servidor.carregar_o_universal)
    porta = _Porta(controles)
    extensao = servidor.Extensao(porta, biblioteca.para(None, ajustes.AUTOMATICO),  # type: ignore[arg-type]
                                 biblioteca, dados)
    return extensao, porta


async def _nascer(extensao: servidor.Extensao) -> None:
    await extensao.atualizar_os_controles()
    await extensao.assinar()


def test_a_troca_para_a_receita_sem_microfone_e_movimento_solta_os_dois_e_voltar_assina(
        tmp_path: Path) -> None:
    extensao, porta = _extensao(tmp_path)

    async def corpo() -> None:
        await _nascer(extensao)
        assert SOLTOS <= porta.assinados
        await extensao.ao_evento(_perfil(JOGO))
        assert extensao.escolhida.origem == "estudada"
        assert not SOLTOS & porta.assinados
        assert not SOLTOS & extensao.assinados
        assert {"conexao", "perfil.jogo", "jogo.estilo", "jogo.vibracao", "entradas"} <= porta.assinados
        await extensao.ao_evento(_perfil(OUTRO))
        assert extensao.escolhida.origem == "universal"
        assert SOLTOS <= porta.assinados

    asyncio.run(corpo())


@pytest.mark.parametrize("controles", [1, 2, 3, 4])
def test_a_troca_da_receita_nao_muda_o_que_chega_a_nenhum_dos_quatro(
        tmp_path: Path, controles: int) -> None:
    extensao, porta = _extensao(tmp_path, controles)

    async def corpo() -> None:
        await _nascer(extensao)
        await extensao.ao_evento(_perfil(JOGO))
        assert len(extensao.controles) == controles
        querem = set(servidor.topicos_assinados(extensao.receita, extensao.opcoes))
        assert porta.assinados == querem
        for _ in range(2):
            await extensao.assinar()
        assert [m for m, _ in porta.pedidos].count("eventos.desassinar") == 1

    asyncio.run(corpo())


def test_a_chave_da_janela_continua_soltando_o_topico_e_a_receita_nova_nao_o_devolve(
        tmp_path: Path) -> None:
    extensao, porta = _extensao(tmp_path)

    async def corpo() -> None:
        await _nascer(extensao)
        assert "jogo.som" in porta.assinados
        (tmp_path / "dados" / ajustes.ARQUIVO_DAS_OPCOES).write_text(
            json.dumps({"sentido_som": False}), "utf-8")
        await extensao.reler_as_opcoes()
        assert "jogo.som" not in porta.assinados
        await extensao.ao_evento(_perfil(JOGO))
        assert "jogo.som" not in porta.assinados

    asyncio.run(corpo())


def test_a_tela_que_ela_pediu_para_ver_fica_assinada_na_troca_da_receita(tmp_path: Path) -> None:
    extensao, porta = _extensao(tmp_path)

    async def corpo() -> None:
        await _nascer(extensao)
        await extensao.ver_a_tela()
        assert extensao.vendo and "jogo.tela" in porta.assinados
        await extensao.ao_evento(_perfil(JOGO))
        assert "jogo.tela" in porta.assinados

    asyncio.run(corpo())


def test_a_receita_de_quem_joga_que_le_o_microfone_o_mantem(tmp_path: Path) -> None:
    extensao, porta = _extensao(tmp_path)
    minha = json.loads(ESTUDADA.read_text(encoding="utf-8"))
    minha["permissoes"].append("ler:microfone.nivel")
    minha["sentidos"]["voz"] = {"de": "sentido.microfone", "especie": "nivel", "nome": "nivel",
                                "campo": "silencio"}
    (tmp_path / "dados" / "receitas" / "minha.json").write_text(json.dumps(minha), "utf-8")

    async def corpo() -> None:
        await _nascer(extensao)
        await extensao.ao_evento(_perfil(JOGO))
        assert extensao.escolhida.origem == "sua"
        assert "microfone.nivel" in porta.assinados and "movimento" not in porta.assinados

    asyncio.run(corpo())
