from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Any

import pytest
from apoio import QUATRO_CONTROLES, RAIZ, TRES, UM, EscritasDeMentira
from test_o_modo_imersao_universal import ESTUDADA, JOGO, _ajuste, _perfil, _Porta
from test_o_universal import _correr, entradas, microfone, na_mao, rumble, som

import opcoes as ajustes
import servidor
from motor.laco import Motor
from receita import estilos
from receita.biblioteca import UNIVERSAL_SEMPRE, Biblioteca

NATIVO = "steam_app_9912345"
OUTRO = "steam_app_9912346"
TENSO_E_SUSTO = ([(t, microfone(UM, 0.01)) for t in range(0, 20_000, 500)]
                 + na_mao(UM, 20_000) + [(18_000, som("direito", 0.45, 1234.5))])
RAJADA = [(t, rumble(TRES, 230)) for t in (1000, 1100, 1200, 1300, 1400)] + [(1500, rumble(TRES, 0))]


def _biblioteca(pasta: Path, complementar: Any = servidor.carregar_a_complementar) -> Biblioteca:
    (pasta / "receitas").mkdir(parents=True, exist_ok=True)
    return Biblioteca(RAIZ / "receitas" / "estudadas", pasta, servidor.carregar_o_universal,
                      complementar=complementar)


def test_a_biblioteca_da_a_complementar_so_ao_nativo_sem_receita_propria(tmp_path: Path) -> None:
    biblioteca = _biblioteca(tmp_path)
    assert biblioteca.para(NATIVO, nativo=True).origem == "complementar"
    assert biblioteca.para(NATIVO, nativo=True).rotulo == "Universal"
    assert biblioteca.para(NATIVO).origem == "universal"
    assert biblioteca.para(JOGO, nativo=True).origem == "estudada"
    assert biblioteca.para(NATIVO, UNIVERSAL_SEMPRE, nativo=True).origem == "universal"
    shutil.copy(RAIZ / "testes" / "receitas" / "vazia.json", tmp_path / "receitas" / "geral.json")
    assert biblioteca.para(NATIVO, nativo=True).origem == "sua"


def test_sem_a_complementar_legivel_o_nativo_fica_com_o_universal(tmp_path: Path) -> None:
    torta = tmp_path / "torta.json"
    torta.write_text("{", encoding="utf-8")
    assert servidor.carregar_a_complementar(torta) is None
    biblioteca = _biblioteca(tmp_path / "dados", lambda: servidor.carregar_a_complementar(torta))
    assert biblioteca.para(NATIVO, nativo=True).origem == "universal"


def test_a_complementar_nao_escreve_no_gatilho_nem_no_motor_nem_na_mira() -> None:
    receita = servidor.carregar_a_complementar()
    assert receita is not None and receita.universal
    canais = {e["canal"] for e in receita.secao("efeitos").values()}
    assert canais == {"haptica", "leds", "luz", "som"}
    assert "jogo.identidade" in servidor.topicos_assinados(receita)


def _tocou(preset: str, linha: list[Any], ate_ms: int) -> EscritasDeMentira:
    receita = servidor.carregar_a_complementar()
    assert receita is not None
    motor = Motor(receita)
    motor.controles(QUATRO_CONTROLES)
    motor.estilo(*estilos.do_preset(preset))
    porta = EscritasDeMentira(com_haptica=True, com_som=True)
    _correr(motor, porta, ate_ms, linha)
    return porta


@pytest.mark.parametrize("preset", list(estilos.PRESETS))
def test_o_coracao_e_o_susto_no_alto_falante_so_no_terror_e_a_luz_em_todo_estilo(
        preset: str) -> None:
    porta = _tocou(preset, TENSO_E_SUSTO + [(t + 20_000, e) for t, e in RAJADA], 22_000)
    haptica = {p["id"] for _, p in porta.de("haptica.tocar") if p["forca"] > 0}
    terror = preset == estilos.TERROR
    assert ("coracao" in haptica, bool(porta.de("som.tocar"))) == (terror, terror)
    assert "susto" not in haptica
    assert porta.de("luz.set")
    assert not [p for _, p in porta.de("gatilho.set") if p["modo"] != "Off"]
    assert not [p for _, p in porta.de("vibracao.set") if p["fraco"] or p["forte"]]


def test_o_golpe_dado_com_o_gatilho_nao_vira_impacto_na_complementar() -> None:
    golpes = [(100, entradas(UM, 200)), (200, rumble(UM, 180)), (300, rumble(UM, 0)),
              (600, entradas(UM, 0, l2=200)), (700, rumble(UM, 180)), (800, rumble(UM, 0))]
    porta = _tocou(estilos.TERROR, golpes, 1500)
    assert not [p for _, p in porta.de("gatilho.set") if p["modo"] != "Off"]


def _identidade(chave: str | None, nativo: str | None) -> dict[str, Any]:
    dados: dict[str, Any] = {"chave": chave, "executavel": None, "buildid": None,
                             "loja": "steam", "emulador": None}
    if nativo is not None:
        dados["dualsense_nativo"] = nativo
    return {"method": "evento", "params": {"topico": "jogo.identidade", "nome": "jogo.identidade",
                                           "uniq": None, "dados": dados}}


def _extensao(pasta: Path, ajuste: str = ajustes.AUTOMATICO) -> servidor.Extensao:
    dados = pasta / "dados"
    biblioteca = _biblioteca(dados)
    _ajuste(dados, ajuste)
    escolha = servidor.escolha_da_receita(servidor.ler_as_opcoes(dados))
    return servidor.Extensao(_Porta(), biblioteca.para(None, escolha),  # type: ignore[arg-type]
                             biblioteca, dados)


def _origens(extensao: servidor.Extensao, eventos: list[dict[str, Any]]) -> list[str]:
    async def corpo() -> list[str]:
        await extensao.atualizar_os_controles()
        vistas = []
        for evento in eventos:
            await extensao.ao_evento(evento)
            vistas.append(extensao.escolhida.origem)
        return vistas

    return asyncio.run(corpo())


def _som_no_corpo(extensao: servidor.Extensao) -> tuple[bool, bool]:
    pedidos = extensao.pedidos_do_corpo()
    return (any(ajustes.SOM_NO_CORPO in p for p in pedidos.values()),
            ajustes.SOM_NO_CORPO in extensao.presentes())


def test_o_jogo_nativo_confirmado_troca_o_universal_pela_complementar_e_volta(
        tmp_path: Path) -> None:
    extensao = _extensao(tmp_path)
    assert _origens(extensao, [_perfil(NATIVO)]) == ["universal"]
    assert _som_no_corpo(extensao) == (True, True)
    assert _origens(extensao, [_identidade(NATIVO, "confirmado")]) == ["complementar"]
    assert _som_no_corpo(extensao) == (False, False)
    assert {x["rotulo"]: x["valor"] for x in extensao.linhas()}["Ajuste"] == "Universal"
    assert _origens(extensao, [_identidade(NATIVO, "procurando"), _identidade(NATIVO, "confirmado"),
                               _identidade(NATIVO, None)]) == ["universal", "complementar",
                                                               "universal"]
    assert _som_no_corpo(extensao) == (True, True)


def test_a_identidade_que_chega_antes_do_perfil_vale_quando_o_jogo_e_o_mesmo(
        tmp_path: Path) -> None:
    extensao = _extensao(tmp_path)
    assert _origens(extensao, [_identidade(NATIVO, "confirmado"), _perfil(NATIVO), _perfil(OUTRO),
                               _perfil(None)]) == ["universal", "complementar", "universal",
                                                   "universal"]


def test_o_nativo_de_outro_jogo_o_sempre_universal_e_a_receita_do_jogo_vencem(
        tmp_path: Path) -> None:
    extensao = _extensao(tmp_path / "a")
    assert _origens(extensao, [_perfil(OUTRO), _identidade(NATIVO, "confirmado")]) == [
        "universal", "universal"]
    sempre = _extensao(tmp_path / "b", ajustes.SEMPRE_O_UNIVERSAL)
    assert _origens(sempre, [_perfil(NATIVO), _identidade(NATIVO, "confirmado")]) == [
        "universal", "universal"]
    estudado = _extensao(tmp_path / "c")
    assert _origens(estudado, [_perfil(JOGO), _identidade(JOGO, "confirmado")]) == [
        "estudada", "estudada"]
    assert ESTUDADA.is_file()


def test_as_trilhas_dizem_qual_parte_age_no_jogo(tmp_path: Path) -> None:
    extensao = _extensao(tmp_path)
    _origens(extensao, [_perfil(NATIVO), _identidade(NATIVO, "confirmado")])
    assert extensao._estado()["trilhas"] == {
        "jogo": "agindo", "memoria": "desligada", "universal": "em_espera"}
    _origens(extensao, [_identidade(NATIVO, "procurando")])
    assert extensao._estado()["trilhas"] == {
        "jogo": "em_espera", "memoria": "desligada", "universal": "agindo"}
    for dito in ("desligado", "sem_rota", None):
        _origens(extensao, [_identidade(NATIVO, dito)])
        assert extensao._estado()["trilhas"] == {
            "jogo": "desligada", "memoria": "desligada", "universal": "agindo"}, dito
    _origens(extensao, [_identidade(OUTRO, "confirmado")])
    assert extensao._estado()["trilhas"]["jogo"] == "desligada", "o nativo de outro jogo agiu"


def test_a_trilha_diz_o_que_age_com_a_receita_do_jogo_e_com_o_sempre_universal(
        tmp_path: Path) -> None:
    estudado = _extensao(tmp_path / "a")
    _origens(estudado, [_perfil(JOGO), _identidade(JOGO, "confirmado")])
    assert estudado.escolhida.origem == "estudada"
    assert estudado._estado()["trilhas"] == {
        "jogo": "agindo", "memoria": "desligada", "universal": "em_espera"}, (
        "com a receita do jogo valendo, a trilha disse que o universal age")
    _origens(estudado, [_identidade(JOGO, "desligado")])
    assert estudado._estado()["trilhas"] == {
        "jogo": "desligada", "memoria": "desligada", "universal": "em_espera"}
    _origens(estudado, [_identidade(JOGO, "confirmado")])
    assert estudado._estado()["trilhas"]["jogo"] == "agindo", "a chave religada não voltou"
    sempre = _extensao(tmp_path / "b", ajustes.SEMPRE_O_UNIVERSAL)
    _origens(sempre, [_perfil(NATIVO), _identidade(NATIVO, "confirmado")])
    assert sempre.escolhida.origem == "universal"
    assert sempre._estado()["trilhas"] == {
        "jogo": "agindo", "memoria": "desligada", "universal": "agindo"}


def test_a_trilha_da_memoria_espera_a_chave_e_age_com_ela(tmp_path: Path,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    extensao = _extensao(tmp_path)
    monkeypatch.setattr(extensao, "_le_a_memoria", lambda: True)
    _origens(extensao, [_perfil(NATIVO)])
    assert extensao._estado()["trilhas"]["memoria"] == "em_espera"
    extensao.memoria_vale = True
    assert extensao._estado()["trilhas"] == {
        "jogo": "desligada", "memoria": "agindo", "universal": "em_espera"}
