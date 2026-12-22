from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from apoio import QUATRO_CONTROLES, RAIZ, manifesto_pelo_hefesto

import opcoes as ajustes
import servidor
from receita.biblioteca import PELO_JOGO, SUA_SEMPRE, UNIVERSAL_SEMPRE, Biblioteca

ESTUDADA = RAIZ / "receitas" / "estudadas" / "minecraft-dungeons-ii.json"
JOGO = json.loads(ESTUDADA.read_text(encoding="utf-8"))["jogo"]["chave"]
OUTRO = "steam_app_77"
NOME = "minha-receita.json"
TORTA = '{\n  "formato": 1,\n  "motor": ">=1,<2",\n  "efeitos": {"a": 1},\n  "regras": []\n}\n'
MANIFESTO = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))


def _receita(chave: str | None) -> dict[str, Any]:
    receita = json.loads(ESTUDADA.read_text(encoding="utf-8"))
    if chave is None:
        receita.pop("jogo")
    else:
        receita["jogo"] = {"chave": chave}
    return receita


class _Porta:
    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        if metodo == "controles.lista":
            return {"controles": QUATRO_CONTROLES}
        return {"status": "ok"}


def _opcoes(dados: Path, **valores: Any) -> None:
    (dados / ajustes.ARQUIVO_DAS_OPCOES).write_text(json.dumps(valores), encoding="utf-8")


def _importar(pessoa: Path, corpo: dict[str, Any] | str) -> None:
    pessoa.mkdir(parents=True, exist_ok=True)
    texto = corpo if isinstance(corpo, str) else json.dumps(corpo)
    ajustes.arquivo_da_importada(pessoa).write_text(texto, encoding="utf-8")  # type: ignore[union-attr]


def _extensao(pasta: Path, ajuste: str = ajustes.AUTOMATICO, importada: dict[str, Any] | str | None
              = None, diario: list[str] | None = None) -> tuple[servidor.Extensao, Biblioteca, Path]:
    dados, pessoa = pasta / "dados", pasta / "pessoa"
    dados.mkdir(parents=True)
    if importada is not None:
        _importar(pessoa, importada)
    _opcoes(dados, receita=ajuste, **({ajustes.RECEITA_IMPORTADA: NOME} if importada else {}))
    biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", dados, servidor.carregar_o_universal,
                            (diario.append if diario is not None else None),
                            ajustes.arquivo_da_importada(pessoa))
    biblioteca.nome_da_importada = ajustes.nome_da_importada(servidor.ler_as_opcoes(dados))
    escolha = servidor.escolha_da_receita(servidor.ler_as_opcoes(dados))
    extensao = servidor.Extensao(_Porta(), biblioteca.para(None, escolha),  # type: ignore[arg-type]
                                 biblioteca, dados)
    return extensao, biblioteca, dados


def _abrir(extensao: servidor.Extensao, jogo: str | None) -> None:
    async def corpo() -> None:
        await extensao.ao_evento({"method": "evento", "params": {
            "topico": "perfil.jogo", "nome": "perfil.trocou", "uniq": None,
            "dados": {"jogo": jogo}}})

    asyncio.run(corpo())


def test_no_automatico_a_importada_do_jogo_fica_de_fora_e_a_estudada_vale(tmp_path: Path) -> None:
    extensao, biblioteca, _ = _extensao(tmp_path, importada=_receita(JOGO))
    _abrir(extensao, JOGO)
    assert extensao.escolhida.origem == "estudada"
    assert extensao.escolhida.arquivo != biblioteca.importada
    assert {x["rotulo"]: x["valor"] for x in extensao.linhas()}["Ajuste"] == "Receita estudada"
    _abrir(extensao, OUTRO)
    assert extensao.escolhida.origem == "universal"


def test_no_automatico_a_importada_sem_chave_fica_de_fora_em_todo_jogo(tmp_path: Path) -> None:
    extensao, biblioteca, _ = _extensao(tmp_path, importada=_receita(None))
    _abrir(extensao, OUTRO)
    assert extensao.escolhida.origem == "universal"
    _abrir(extensao, JOGO)
    assert extensao.escolhida.origem == "estudada"
    assert biblioteca.do_jogo(OUTRO) is None


def test_a_janela_diz_fora_de_uso_so_quando_a_importada_nao_vale(tmp_path: Path) -> None:
    hefesto = pytest.importorskip("hefesto_dualsense4unix.mods.manifesto")
    janela = pytest.importorskip("hefesto_dualsense4unix.mods.opcoes")
    manifesto = manifesto_pelo_hefesto(hefesto)
    por_id = {o.id: o for o in manifesto.opcoes}
    importar, ajuste = por_id[ajustes.RECEITA_IMPORTADA], por_id["receita"]
    valores = {o.id: janela.padrao_de(o) for o in manifesto.opcoes}
    vistas = []
    for chave in (JOGO, None, "steam_app_99"):
        _, biblioteca, _ = _extensao(tmp_path / str(chave), importada=_receita(chave))
        for escolha in ajuste.escolhas:
            agora = {**valores, "receita": escolha}
            vale = biblioteca.para(JOGO, servidor.escolha_da_receita(agora))
            fora = importar.fora_de_uso(agora)
            vistas.append(fora)
            assert fora is (vale.arquivo != biblioteca.importada), (
                f"no Ajuste «{escolha}», a janela diz fora de uso={fora} e vale {vale.rotulo}")
    assert False in vistas and True in vistas


def test_sua_receita_vale_em_todo_jogo_e_o_universal_sempre_a_deixa_de_fora(
        tmp_path: Path) -> None:
    extensao, biblioteca, _ = _extensao(tmp_path, ajustes.SUA_RECEITA, importada=_receita("steam_app_99"))
    assert servidor.escolha_da_receita({"receita": ajustes.SUA_RECEITA}) == SUA_SEMPRE
    for jogo in (JOGO, OUTRO, None):
        assert biblioteca.para(jogo, SUA_SEMPRE).arquivo == biblioteca.importada
        assert biblioteca.para(jogo, SUA_SEMPRE).nome == "minha-receita"
    assert biblioteca.para(JOGO, PELO_JOGO).origem == "estudada"
    assert biblioteca.para(JOGO, UNIVERSAL_SEMPRE).origem == "universal"
    _abrir(extensao, JOGO)
    assert extensao.escolhida.arquivo == biblioteca.importada


def test_sem_importada_que_sirva_sua_receita_vale_como_automatico(tmp_path: Path) -> None:
    extensao, biblioteca, _ = _extensao(tmp_path, ajustes.SUA_RECEITA)
    assert not biblioteca.importada.exists()  # type: ignore[union-attr]
    assert biblioteca.para(JOGO, SUA_SEMPRE).origem == "estudada"
    assert biblioteca.para(OUTRO, SUA_SEMPRE).origem == "universal"
    assert extensao._sem_busca() is False


def test_a_torta_se_recusa_com_a_linha_e_nao_entra(tmp_path: Path) -> None:
    diario: list[str] = []
    extensao, biblioteca, _ = _extensao(
        tmp_path, ajustes.SUA_RECEITA, importada=TORTA, diario=diario)
    assert biblioteca.da_importada() is None
    assert biblioteca.para(OUTRO, SUA_SEMPRE).origem == "universal"
    assert biblioteca.para(JOGO, SUA_SEMPRE).origem == "estudada"
    assert len(diario) == 1, "a recusa vai ao diário uma vez por versão do arquivo"
    assert "importada de minha-receita" in diario[0] and "linha 4" in diario[0]
    assert "foi recusada e não vale" in diario[0]
    assert extensao._sem_busca() is False


def test_importar_sem_mexer_no_ajuste_nao_troca_e_sua_receita_troca_no_tique_seguinte(
        tmp_path: Path) -> None:
    extensao, _, dados = _extensao(tmp_path)
    _abrir(extensao, OUTRO)
    assert extensao.escolhida.origem == "universal"
    _importar(tmp_path / "pessoa", _receita(None))
    _opcoes(dados, receita=ajustes.AUTOMATICO, receita_importada=NOME)
    asyncio.run(extensao.reler_as_opcoes())
    assert extensao.escolhida.origem == "universal"
    _opcoes(dados, receita=ajustes.SUA_RECEITA, receita_importada=NOME)
    asyncio.run(extensao.reler_as_opcoes())
    assert extensao.escolhida.origem == "sua" and extensao.escolhida.nome == "minha-receita"
    ajustes.arquivo_da_importada(tmp_path / "pessoa").unlink()  # type: ignore[union-attr]
    _opcoes(dados, receita=ajustes.SUA_RECEITA, receita_importada="")
    asyncio.run(extensao.reler_as_opcoes())
    assert extensao.escolhida.origem == "universal"


def test_com_a_importada_valendo_o_jogo_aberto_nao_sai_atras_de_receita(tmp_path: Path) -> None:
    sua, _, _ = _extensao(tmp_path / "a", ajustes.SUA_RECEITA, importada=_receita(None))
    assert sua._sem_busca() is True
    automatico, _, _ = _extensao(tmp_path / "b", ajustes.AUTOMATICO, importada=_receita(None))
    assert automatico._sem_busca() is False
    universal, _, _ = _extensao(tmp_path / "c", ajustes.SEMPRE_O_UNIVERSAL)
    assert universal._sem_busca() is True


def test_a_pasta_da_pessoa_e_a_do_opcoes_que_o_hefesto_diz(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HEFESTO_MOD_OPCOES", raising=False)
    assert servidor.pasta_da_pessoa(tmp_path / "dados") == tmp_path / "dados"
    assert servidor.pasta_da_pessoa(None) is None
    monkeypatch.setenv("HEFESTO_MOD_OPCOES", str(tmp_path / "caixa" / "opcoes.json"))
    assert servidor.pasta_da_pessoa(tmp_path / "dados") == tmp_path / "caixa"
    assert ajustes.arquivo_da_importada(tmp_path / "caixa") == (
        tmp_path / "caixa" / "receita_importada.importado")
    assert ajustes.arquivo_da_importada(None) is None


def test_o_manifesto_declara_a_receita_importada_e_a_escolha_sua_receita() -> None:
    declaradas = [o["id"] for o in MANIFESTO["opcoes"]]  # (noqa-acento)
    por_id = {o["id"]: o for o in MANIFESTO["opcoes"]}  # (noqa-acento)
    importar = por_id[ajustes.RECEITA_IMPORTADA]
    assert (importar["tipo"], importar["formato"]) == ("importar", "json")
    assert (importar["rotulo"], importar["cartao"], importar["grupo"]) == (
        "Receita", "Este jogo", "Sentir")
    assert "dica" not in importar
    assert importar["em_uso_com"] == {"receita": ajustes.SUA_RECEITA}, (
        "a linha da receita não diz «Fora de uso» fora de «Sua receita»")
    assert declaradas.index("receita") + 1 == declaradas.index(ajustes.RECEITA_IMPORTADA)
    assert declaradas.index(ajustes.RECEITA_IMPORTADA) + 1 == declaradas.index("estilo")
    assert por_id["receita"]["escolhas"] == [
        ajustes.AUTOMATICO, ajustes.SEMPRE_O_UNIVERSAL, ajustes.SUA_RECEITA]
    assert por_id["receita"]["padrao"] == ajustes.AUTOMATICO  # (noqa-acento)


def test_importar_de_novo_com_o_mesmo_nome_troca_a_receita_no_tique_seguinte(
        tmp_path: Path) -> None:
    extensao, _, dados = _extensao(tmp_path, ajustes.SUA_RECEITA, importada=TORTA)
    _abrir(extensao, OUTRO)
    assert extensao.escolhida.origem == "universal"
    _importar(tmp_path / "pessoa", _receita(None))
    _opcoes(dados, receita=ajustes.SUA_RECEITA, receita_importada=NOME)
    asyncio.run(extensao.reler_as_opcoes())
    assert extensao.escolhida.origem == "sua" and extensao.escolhida.nome == "minha-receita"
    outra = _receita(None)
    outra["efeitos"] = dict(list(outra["efeitos"].items())[:1])
    outra["regras"] = [r for r in outra["regras"]
                       if not isinstance(r, dict) or r.get("efeito") in outra["efeitos"]]
    _importar(tmp_path / "pessoa", outra)
    _opcoes(dados, receita=ajustes.SUA_RECEITA, receita_importada=NOME)
    asyncio.run(extensao.reler_as_opcoes())
    assert extensao.receita.dados == outra


def test_sua_receita_escolhida_no_jogo_vale_volta_com_ele_e_sobrevive_ao_reinicio(
        tmp_path: Path) -> None:
    do_manifesto = pytest.importorskip("hefesto_dualsense4unix.mods.manifesto")
    instalador = pytest.importorskip("hefesto_dualsense4unix.mods.instalador")
    janela = pytest.importorskip("hefesto_dualsense4unix.mods.opcoes")
    manifesto = manifesto_pelo_hefesto(do_manifesto)
    lugares = instalador.Lugares(codigo=tmp_path / "codigo",  # (noqa-acento)
                                 dados=tmp_path / "dados",
                                 registro=tmp_path / "mods.json", estado=tmp_path / "estado.json")
    pessoa = instalador.pasta_da_pessoa(manifesto.id, lugares)
    dados = lugares.dados / manifesto.id
    dados.mkdir(parents=True)
    _importar(pessoa, _receita(JOGO))
    janela.guardar(manifesto, ajustes.RECEITA_IMPORTADA, NOME, lugares)

    def nascer() -> servidor.Extensao:
        opcoes = servidor.ler_as_opcoes(dados)
        biblioteca = Biblioteca(RAIZ / "receitas" / "estudadas", dados,
                                servidor.carregar_o_universal,
                                importada=ajustes.arquivo_da_importada(pessoa))
        biblioteca.nome_da_importada = ajustes.nome_da_importada(opcoes)
        return servidor.Extensao(_Porta(), biblioteca.para(  # type: ignore[arg-type]
            None, servidor.escolha_da_receita(opcoes)), biblioteca, dados)

    def em_cena(extensao: servidor.Extensao, jogo: str | None) -> None:
        janela.deixar_o_em_cena(manifesto.id, lugares, jogo, manifesto)
        _abrir(extensao, jogo)
        asyncio.run(extensao.reler_as_opcoes())

    extensao = nascer()
    em_cena(extensao, JOGO)
    assert extensao.escolhida.origem == "estudada"
    janela.guardar(manifesto, "receita", ajustes.SUA_RECEITA, lugares, jogo=JOGO)
    asyncio.run(extensao.reler_as_opcoes())
    vistas = [(extensao.escolhida.arquivo, extensao._estado()["trilhas"]["universal"])]
    em_cena(extensao, None)
    assert extensao.escolhida.origem == "universal", "sem o jogo, vale o Ajuste de todo jogo"
    em_cena(extensao, JOGO)
    vistas.append((extensao.escolhida.arquivo, extensao._estado()["trilhas"]["universal"]))
    de_novo = nascer()
    _abrir(de_novo, JOGO)
    vistas.append((de_novo.escolhida.arquivo, de_novo._estado()["trilhas"]["universal"]))
    assert vistas == [(ajustes.arquivo_da_importada(pessoa), "em_espera")] * 3, (
        "«Sua receita» escolhida no jogo não valeu, não voltou com ele ou não sobreviveu")
    assert janela.ler(manifesto, lugares, JOGO)["receita"] == ajustes.SUA_RECEITA
    assert janela.ler(manifesto, lugares)["receita"] == ajustes.AUTOMATICO
