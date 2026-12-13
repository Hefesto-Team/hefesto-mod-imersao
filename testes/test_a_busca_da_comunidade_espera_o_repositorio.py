from __future__ import annotations

import asyncio
import json
import shutil
import socket
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from apoio import RAIZ

import comunidade
import servidor
from comunidade import Comunidade
from receita.biblioteca import PELO_JOGO, Biblioteca

ESTUDADA = RAIZ / "receitas" / "estudadas" / "minecraft-dungeons-ii.json"
JOGO = str(json.loads(ESTUDADA.read_text(encoding="utf-8"))["jogo"]["chave"])
SEM_RECEITA = "steam_app_900000009"


class _Porta:
    async def pedir(self, _metodo: str, _params: dict[str, Any]) -> dict[str, Any]:
        return {"status": "ok"}


def _evento(jogo: str) -> dict[str, Any]:
    return {"method": "evento", "params": {"topico": "perfil.jogo", "nome": "perfil.trocou",
                                           "uniq": None, "dados": {"jogo": jogo, "memoria": False}}}


@pytest.fixture
def pedidos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    feitos: list[str] = []

    def abrir(pedido: Any, *_a: Any, **_k: Any) -> Any:
        feitos.append(str(getattr(pedido, "full_url", pedido)))
        raise OSError("as provas não saem para a internet")

    def resolver(host: Any, *_a: Any, **_k: Any) -> Any:
        feitos.append(f"nome:{host}")
        raise OSError("as provas não resolvem nome")

    conectar_de_verdade = socket.socket.connect

    def conectar(sock: socket.socket, endereco: Any) -> Any:
        if sock.family == socket.AF_UNIX:
            return conectar_de_verdade(sock, endereco)
        feitos.append(f"socket:{endereco}")
        raise OSError("as provas não saem para a rede")

    monkeypatch.setattr(urllib.request, "urlopen", abrir)
    monkeypatch.setattr(socket, "getaddrinfo", resolver)
    monkeypatch.setattr(socket.socket, "connect", conectar)
    return feitos


def test_a_rede_negada_pega_o_pedido_que_sai(pedidos: list[str],
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(comunidade, "ABERTA", True)
    monkeypatch.setattr(urllib.request, "urlopen", urllib.request.build_opener().open)
    with pytest.raises(OSError):
        comunidade.baixar_da_internet(comunidade.ENDERECO + comunidade.ARQUIVO_DO_INDICE, 10)
    assert any(feito.startswith("nome:") for feito in pedidos), pedidos


def test_a_extensao_sai_com_a_busca_fechada() -> None:
    assert comunidade.ABERTA is False, (
        "o repositório hefesto-receitas-imersao não existe (03/12/2026): a busca só volta a sair "
        "ligada com ele no ar, e então esta régua e o README mudam junto")


def test_a_rede_do_manifesto_acompanha_a_busca() -> None:
    manifesto = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
    redes = [p for p in manifesto["permissoes"] if p.startswith("rede:")]
    assert redes == (["rede:internet"] if comunidade.ABERTA else ["rede:nenhuma"]), redes
    aviso = manifesto.get("aviso", "").lower()
    assert comunidade.ABERTA or not any(
        palavra in aviso for palavra in ("internet", "baixa", "índice")), aviso


def test_fechada_a_busca_nao_faz_pedido_nem_espera_nem_fala(
        tmp_path: Path, pedidos: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    pelo_baixador: list[str] = []

    def baixar(endereco: str, _teto: int) -> bytes:
        pelo_baixador.append(endereco)
        raise OSError("HTTP Error 404: Not Found")

    for aqui in (Comunidade(tmp_path / "a"), Comunidade(tmp_path / "b", baixar)):
        for agora in (False, True, False):
            assert aqui.procurar(JOGO, agora=agora) == {"tipo": "procurado", "achou": False}
        assert aqui._no_recuo() is False
    assert pedidos == [] and pelo_baixador == []
    with pytest.raises(OSError, match="ainda não abriu"):
        comunidade.baixar_da_internet(comunidade.ENDERECO + comunidade.ARQUIVO_DO_INDICE, 10)
    with pytest.raises(OSError, match="ainda não abriu"):
        Comunidade(tmp_path / "c").atualizar_o_indice()
    assert pedidos == []
    assert not list(tmp_path.rglob("*.json"))
    assert capsys.readouterr().err == ""


def test_o_jogo_que_abre_nao_vai_a_rede_e_as_receitas_que_vem_com_a_extensao_seguem(
        tmp_path: Path, pedidos: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    async def corpo() -> list[str]:
        biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", tmp_path,
                                servidor.carregar_o_universal)
        extensao = servidor.Extensao(_Porta(), servidor.carregar_o_universal(),  # type: ignore[arg-type]
                                     biblioteca, tmp_path, Comunidade(tmp_path))
        rotulos = []
        for jogo in (JOGO, SEM_RECEITA, JOGO):
            await extensao.ao_evento(_evento(jogo))
            if extensao.procurando is not None:
                await asyncio.wait_for(extensao.procurando, 5)
            rotulos.append(extensao.escolhida.rotulo)
        return rotulos

    rotulos = asyncio.run(corpo())
    assert pedidos == []
    assert "comunidade" not in capsys.readouterr().err
    assert rotulos[0] == rotulos[2] != rotulos[1], rotulos
    assert rotulos[1] == Biblioteca(tmp_path / "vazia", None,
                                    servidor.carregar_o_universal).para(None, PELO_JOGO).rotulo


def test_a_receita_da_comunidade_ja_guardada_segue_valendo(tmp_path: Path) -> None:
    (tmp_path / "comunidade").mkdir()
    shutil.copy(ESTUDADA, tmp_path / "comunidade" / f"{JOGO}.json")
    biblioteca = Biblioteca(tmp_path / "sem-estudadas", tmp_path, servidor.carregar_o_universal)
    assert Comunidade(tmp_path).procurar(JOGO) == {"tipo": "procurado", "achou": False}
    achada = biblioteca.do_jogo(JOGO)
    assert achada is not None and achada.nome == "Receita da comunidade"


def test_fechada_a_tela_nao_tem_botao_nem_opcao_da_comunidade_e_o_readme_diz() -> None:
    assert comunidade.ABERTA is False
    manifesto = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
    da_tela = [item for chave in ("acoes", "opcoes", "abas") for item in manifesto.get(chave, [])]
    falam = [item for item in da_tela
             if "comunidade" in json.dumps(item, ensure_ascii=False).lower()]
    assert not falam, f"a tela oferece a comunidade com a busca fechada: {falam}"
    leia = " ".join((RAIZ / "README.md").read_text(encoding="utf-8").split())
    secao = leia.split("## As receitas da comunidade", 1)[1].split("## ", 1)[0]
    assert "Desligada nesta versão" in secao and "comunidade.ABERTA" in secao
    citado = (RAIZ / "README.md").read_text(encoding="utf-8").splitlines()
    aviso = " ".join(" ".join(linha[1:] for linha in citado if linha.startswith(">")).split())
    assert "**Aviso.**" in aviso and "`rede:nenhuma`" in aviso, aviso
    assert "só baixa" not in aviso, aviso
