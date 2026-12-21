from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from apoio import DOIS, QUATRO, RAIZ, TRES, UM, EscritasDeMentira, manifesto_pelo_hefesto
from test_o_universal import TIQUE, entradas, rumble

import opcoes as ajustes
import servidor
from motor import efeitos as catalogo
from receita import estilos
from receita.formato import ler_receita

TABELA = {
    estilos.TERROR: ("Arco", "Galope"),
    estilos.TIRO: ("Disparo", "Metralhadora"),
    estilos.CORRIDA: ("Resistência", "Rampa de força"),
    estilos.LUTA: ("Galope", "Arco"),
    estilos.AVENTURA: ("Curva de força", "Disparo"),
    estilos.RITMO: ("Metralhadora", "Resistência"),
    estilos.GERAL: ("Rampa de força", "Curva de força"),
}
DO_JOGO = {estilos.TERROR: "terror", estilos.TIRO: "fps", estilos.CORRIDA: "corrida",
           estilos.LUTA: "luta", estilos.AVENTURA: "aventura", estilos.RITMO: "ritmo",
           estilos.GERAL: None}
MESA: list[dict[str, Any]] = [{"uniq": UM, "jogador": 1, "transporte": "usb"},
        {"uniq": DOIS, "jogador": 2, "transporte": "bt"},
        {"uniq": TRES, "jogador": 3, "transporte": "usb"},
        {"uniq": QUATRO, "jogador": 4, "transporte": "bt"}]
MANIFESTO = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))


def _com_a_tabela() -> dict[str, Any]:
    return {ajustes.gatilho_do_estilo(lado, estilo): escolha
            for estilo, par in TABELA.items()
            for lado, escolha in zip(ajustes.LADOS_DO_IMPACTO, par, strict=True)}


def _modo(rotulo: str) -> str:
    return catalogo.TIPOS_DO_GATILHO[rotulo](8)[0]


class PortaDaMesa(EscritasDeMentira):
    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        if metodo == "controles.lista":
            return {"controles": MESA}
        if metodo in ("acessorios.estado", "eventos.assinar", "eventos.desassinar",
                      "extensao.resposta"):
            return {"status": "ok"}
        return await super().pedir(metodo, params)


def _extensao(tmp_path: Path, opcoes: dict[str, Any], estilo_do_jogo: str | None,
              receita: Any = None) -> tuple[servidor.Extensao, PortaDaMesa]:
    (tmp_path / "opcoes.json").write_text(json.dumps(opcoes), encoding="utf-8")
    porta = PortaDaMesa()
    extensao = servidor.Extensao(porta, receita or servidor.carregar_o_universal(),  # type: ignore[arg-type]
                                 None, tmp_path)

    async def corpo() -> None:
        await extensao.atualizar_os_controles()
        await extensao.ao_evento({"method": "evento", "params": {
            "topico": "jogo.estilo", "nome": "jogo.estilo", "uniq": None,
            "dados": {"estilo": estilo_do_jogo}}})

    asyncio.run(corpo())
    return extensao, porta


def _golpes() -> list[tuple[float, Any]]:
    eventos: list[tuple[float, Any]] = []
    for n, controle in enumerate(MESA):
        uniq, transporte, t = str(controle["uniq"]), str(controle["transporte"]), 100 + n * 1200
        eventos += [(t, entradas(uniq, 0, 200, transporte=transporte)), (t + 100, rumble(uniq, 180)),
                    (t + 200, rumble(uniq, 0)), (t + 500, entradas(uniq, 200, 0, transporte)),
                    (t + 600, rumble(uniq, 180)), (t + 700, rumble(uniq, 0))]
    return eventos


def _correr(extensao: servidor.Extensao, porta: PortaDaMesa, ate_ms: float,
            eventos: list[tuple[float, Any]]) -> None:
    fila = sorted(eventos, key=lambda e: e[0])

    async def correr() -> None:
        k = 0
        while (t := k * TIQUE) <= ate_ms:
            while fila and fila[0][0] <= t + 1e-6:
                extensao.motor.evento(*fila.pop(0)[1])
            porta.agora = t
            await extensao.saida.aplicar(t, extensao.motor.passo(t))
            k += 1

    asyncio.run(correr())


def _ligados(porta: PortaDaMesa) -> dict[str, set[tuple[str, str]]]:
    ligados: dict[str, set[tuple[str, str]]] = {c["uniq"]: set() for c in MESA}
    for _, p in porta.de("gatilho.set"):
        if p["modo"] != "Off":
            ligados[p["uniq"]].add((p["lado"], p["modo"]))
    return ligados


def _universal_como_receita_do_jogo() -> Any:
    return ler_receita((RAIZ / "receitas" / "universal.json").read_bytes())


@pytest.mark.parametrize("estilo", list(TABELA))
def test_o_jogo_de_cada_estilo_leva_o_par_do_estilo_aos_quatro_controles(
        tmp_path: Path, estilo: str) -> None:
    extensao, porta = _extensao(tmp_path, _com_a_tabela(), DO_JOGO[estilo],
                                _universal_como_receita_do_jogo())
    _correr(extensao, porta, 5200, _golpes())
    l2, r2 = TABELA[estilo]
    for uniq, ligados in _ligados(porta).items():
        assert ligados == {("esquerdo", _modo(l2)), ("direito", _modo(r2))}, uniq


PRESET_DA_CHAVE = {
    "terror": estilos.TERROR, "fps": estilos.TIRO, "corrida": estilos.CORRIDA,
    "simulacao": estilos.CORRIDA, "luta": estilos.LUTA, "acao": estilos.LUTA,  # (noqa-acento)
    "souls": estilos.LUTA, "esportes": estilos.LUTA, "aventura": estilos.AVENTURA,
    "plataforma": estilos.AVENTURA, "furtivo": estilos.AVENTURA, "retro": estilos.AVENTURA,
    "point_and_click": estilos.AVENTURA, "visual_novel": estilos.AVENTURA,
    "maratona": estilos.AVENTURA, "ritmo": estilos.RITMO,
    "nativo": estilos.GERAL, "personalizado": estilos.GERAL, "fora_do_catalogo": estilos.GERAL,
}


def test_a_lista_da_prova_tem_toda_chave_de_estilo_que_o_hefesto_diz() -> None:
    catalogo_do_hefesto = pytest.importorskip("hefesto_dualsense4unix.profiles.estilos_de_jogo")
    chaves = {e.chave for e in catalogo_do_hefesto.ESTILOS}
    assert chaves, "o Hefesto do PYTHONPATH não diz nenhuma chave de estilo"
    assert not chaves - set(PRESET_DA_CHAVE), sorted(chaves - set(PRESET_DA_CHAVE))


@pytest.mark.parametrize("chave", list(PRESET_DA_CHAVE))
def test_cada_chave_de_estilo_do_hefesto_leva_o_par_do_preset_dela_aos_quatro_controles(
        tmp_path: Path, chave: str) -> None:
    extensao, porta = _extensao(tmp_path, _com_a_tabela(), chave,
                                _universal_como_receita_do_jogo())
    _correr(extensao, porta, 5200, _golpes())
    l2, r2 = TABELA[PRESET_DA_CHAVE[chave]]
    for uniq, ligados in _ligados(porta).items():
        assert ligados == {("esquerdo", _modo(l2)), ("direito", _modo(r2))}, (chave, uniq)


@pytest.mark.parametrize("estilo", [e for e in TABELA if e != estilos.RITMO])
def test_o_estilo_escolhido_a_mao_vence_o_do_jogo_no_universal(tmp_path: Path, estilo: str) -> None:
    opcoes = {**_com_a_tabela(), estilos.OPCAO: estilo}
    extensao, porta = _extensao(tmp_path, opcoes, "ritmo")
    _correr(extensao, porta, 5200, _golpes())
    l2, r2 = TABELA[estilo]
    assert all(ligados == {("esquerdo", _modo(l2)), ("direito", _modo(r2))}
               for ligados in _ligados(porta).values())


@pytest.mark.parametrize(("escolha", "do_jogo", "par"), [
    (estilos.TERROR, "fps", TABELA[estilos.TERROR]),
    (estilos.PELO_JOGO, "fps", TABELA[estilos.TIRO]),
])
def test_o_cartao_publica_o_par_do_estilo_da_janela_e_nao_um_estilo_proprio(
        tmp_path: Path, escolha: str, do_jogo: str, par: tuple[str, str]) -> None:
    extensao, porta = _extensao(tmp_path, {**_com_a_tabela(), estilos.OPCAO: escolha}, do_jogo)
    estilo = extensao.estilo_do_gatilho()
    presentes = extensao.presentes()
    assert {ajustes.gatilho_do_estilo(lado, estilo) for lado in ajustes.LADOS_DO_IMPACTO} <= set(
        presentes), (escolha, presentes)
    assert not set(ajustes.LADOS_DO_IMPACTO) & set(presentes)
    assert tuple(extensao.opcoes[ajustes.gatilho_do_estilo(lado, estilo)]
                 for lado in ajustes.LADOS_DO_IMPACTO) == par
    _correr(extensao, porta, 5200, _golpes())
    assert all(ligados == {("esquerdo", _modo(par[0])), ("direito", _modo(par[1]))}
               for ligados in _ligados(porta).values())


def test_o_jogo_que_troca_de_estilo_troca_o_par_no_tique_seguinte(tmp_path: Path) -> None:
    extensao, porta = _extensao(tmp_path, _com_a_tabela(), "fps")
    asyncio.run(extensao.ao_evento({"method": "evento", "params": {
        "topico": "jogo.estilo", "nome": "jogo.estilo", "uniq": None,
        "dados": {"estilo": "corrida"}}}))
    _correr(extensao, porta, 5200, _golpes())
    assert all(ligados == {("esquerdo", _modo("Resistência")), ("direito", _modo("Rampa de força"))}
               for ligados in _ligados(porta).values())


@pytest.mark.parametrize(("escolha", "par"), [(estilos.LUTA, TABELA[estilos.LUTA]),
                                             (estilos.PELO_JOGO, TABELA[estilos.TIRO])])
def test_o_testar_toca_o_par_que_o_cartao_mostra(tmp_path: Path, escolha: str,
                                                 par: tuple[str, str]) -> None:
    opcoes = {**_com_a_tabela(), estilos.OPCAO: escolha}
    extensao, porta = _extensao(tmp_path, opcoes, "fps")
    asyncio.run(extensao.ao_evento({"method": "evento", "params": {
        "topico": "extensao.acao", "nome": "extensao.acao", "uniq": None,
        "dados": {"mod": "imersao", "acao": "testar_gatilhos", "alvo": None}}}))  # (noqa-acento)
    _correr(extensao, porta, 1500, [])
    assert all(ligados == {("esquerdo", _modo(par[0])), ("direito", _modo(par[1]))}
               for ligados in _ligados(porta).values())


def test_quem_tinha_o_par_de_um_so_o_ve_copiado_nos_sete_estilos(tmp_path: Path) -> None:
    antes = {"tipo_do_l2": "Arco", "tipo_do_r2": "Galope", "tipo_do_l2_terror": "Disparo",
             "forca_geral": 80}
    (tmp_path / "opcoes.json").write_text(json.dumps(antes), encoding="utf-8")
    assert ajustes.migrar(tmp_path)
    depois = json.loads((tmp_path / "opcoes.json").read_text(encoding="utf-8"))
    assert "tipo_do_l2" not in depois and "tipo_do_r2" not in depois
    assert depois["forca_geral"] == 80
    for estilo in TABELA:
        assert depois[ajustes.gatilho_do_estilo("tipo_do_r2", estilo)] == "Galope"
        assert depois[ajustes.gatilho_do_estilo("tipo_do_l2", estilo)] == (
            "Disparo" if estilo == estilos.TERROR else "Arco")
    assert not ajustes.migrar(tmp_path)


def test_sem_a_escolha_do_estilo_vale_o_padrao_da_receita(tmp_path: Path) -> None:
    extensao, porta = _extensao(tmp_path, {}, "fps")
    assert "tipo_do_l2" not in extensao.motor.opcoes and "tipo_do_r2" not in extensao.motor.opcoes
    _correr(extensao, porta, 5200, _golpes())
    assert all(ligados == {("esquerdo", "Vibration"), ("direito", "Vibration")}
               for ligados in _ligados(porta).values())


def test_o_cartao_tem_um_par_por_estilo_com_o_padrao_do_universal_e_sem_estilo_proprio() -> None:
    universal = servidor.carregar_o_universal().secao("entradas")
    opcoes = {o["id"]: o for o in MANIFESTO["opcoes"]}  # (noqa-acento)
    assert "estilo_do_gatilho" not in opcoes
    assert not set(ajustes.LADOS_DO_IMPACTO) & set(opcoes)
    for estilo in estilos.PRESETS:
        for lado in ajustes.LADOS_DO_IMPACTO:
            ident = ajustes.gatilho_do_estilo(lado, estilo)
            opcao = opcoes[ident]
            assert opcao["aparece_com"] == {estilos.OPCAO: [estilo, estilos.PELO_JOGO],
                                            "@presente": ident}
            assert opcao["escolhas"] == universal[lado]["escolhas"]
            assert opcao["padrao"] == universal[lado]["padrao"]  # (noqa-acento)
            assert opcao["cartao"] == "Impacto nos gatilhos"
            assert opcao["herda"] == {lado: {json.dumps(e, ensure_ascii=False): e
                                             for e in opcao["escolhas"]}}


def test_a_janela_mostra_so_o_par_do_estilo_da_janela() -> None:
    hefesto = pytest.importorskip("hefesto_dualsense4unix.mods.manifesto")
    janela = pytest.importorskip("hefesto_dualsense4unix.mods.opcoes")
    manifesto = manifesto_pelo_hefesto(hefesto)
    valores = {o.id: janela.padrao_de(o) for o in manifesto.opcoes}

    def par(estilo: str) -> set[str]:
        return {ajustes.gatilho_do_estilo(lado, estilo) for lado in ajustes.LADOS_DO_IMPACTO}

    for estilo in estilos.PRESETS:
        for escolha in (estilo, estilos.PELO_JOGO):
            aparecem = janela.aparecem(manifesto, {**valores, estilos.OPCAO: escolha},
                                       [*par(estilo), "impacto_nos_gatilhos"])
            assert {o for o in aparecem if o.startswith(ajustes.LADOS_DO_IMPACTO)} == par(estilo)
    outro = janela.aparecem(manifesto, {**valores, estilos.OPCAO: estilos.TERROR},
                            [*par(estilos.TIRO), "impacto_nos_gatilhos"])
    assert not {o for o in outro if o.startswith(ajustes.LADOS_DO_IMPACTO)}
    escondidos = janela.aparecem(manifesto, valores, ["impacto_nos_gatilhos"])
    assert not {o for o in escondidos if o.startswith("tipo_do_l2")}


def _arvore_da_extensao(destino: Path, manifesto: dict[str, Any]) -> Path:
    shutil.copytree(RAIZ, destino, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "testes", ".mypy_cache", ".ruff_cache"))
    (destino / "hefesto-mod.json").write_text(json.dumps(manifesto, ensure_ascii=False),
                                              encoding="utf-8")
    return destino


def _a_de_antes() -> dict[str, Any]:
    universal = servidor.carregar_o_universal().secao("entradas")
    novas = {ajustes.gatilho_do_estilo(lado, estilo) for estilo in estilos.PRESETS
             for lado in ajustes.LADOS_DO_IMPACTO}
    de_antes = [o for o in MANIFESTO["opcoes"] if o["id"] not in novas]  # (noqa-acento)
    de_antes += [{"id": lado, "rotulo": lado[-2:].upper(), "tipo": "escolha",
                  "escolhas": universal[lado]["escolhas"],
                  "padrao": universal[lado]["padrao"],  # (noqa-acento)
                  "cartao": "Impacto nos gatilhos"} for lado in ajustes.LADOS_DO_IMPACTO]
    return {**MANIFESTO, "versao": "0.6.0", "opcoes": de_antes}  # (noqa-acento)


def test_o_nucleo_do_hefesto_herda_o_par_de_antes_nos_sete_estilos(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    do_manifesto = pytest.importorskip("hefesto_dualsense4unix.mods.manifesto")
    instalador = pytest.importorskip("hefesto_dualsense4unix.mods.instalador")
    janela = pytest.importorskip("hefesto_dualsense4unix.mods.opcoes")
    if not hasattr(janela, "deixar_a_copia"):
        pytest.skip("o Hefesto do PYTHONPATH é de antes do herda")
    monkeypatch.setattr(do_manifesto, "versao_do_hefesto",
                        lambda: str(MANIFESTO.get("hefesto", "0.9.5.6")))
    lugares = instalador.Lugares(codigo=tmp_path / "codigo",  # (noqa-acento)
                                 dados=tmp_path / "dados",
                                 registro=tmp_path / "mods.json", estado=tmp_path / "estado.json")
    fonte = _arvore_da_extensao(tmp_path / "fonte", _a_de_antes())
    antiga = instalador.instalar(str(fonte), lugares=lugares).manifesto
    instalador.ligar(antiga.id, permissoes_vistas=antiga.permissoes, aviso_visto=antiga.aviso,
                     lugares=lugares)
    jogo = "steam_app_1912410"
    janela.guardar(antiga, "tipo_do_l2", "Arco", lugares)
    janela.guardar(antiga, "tipo_do_r2", "Rampa de força", lugares)
    janela.guardar(antiga, "tipo_do_l2", "Galope", lugares, jogo=jogo)
    shutil.rmtree(fonte)
    nova = instalador.instalar(str(_arvore_da_extensao(fonte, MANIFESTO)),
                               lugares=lugares).manifesto
    assert nova.versao == MANIFESTO["versao"]  # (noqa-acento)
    lidas = janela.ler(nova, lugares)
    do_jogo = janela.do_jogo(nova, jogo, lugares)
    janela.deixar_a_copia(nova.id, lugares, jogo="", manifesto=nova)
    copia = json.loads(janela.copia_da_extensao(nova.id, lugares).read_text(encoding="utf-8"))
    for estilo in estilos.PRESETS:
        l2, r2 = (ajustes.gatilho_do_estilo(lado, estilo) for lado in ajustes.LADOS_DO_IMPACTO)
        assert (lidas[l2], lidas[r2]) == ("Arco", "Rampa de força"), estilo
        assert do_jogo.get(l2) == "Galope", estilo
        assert (copia.get(l2), copia.get(r2)) == ("Arco", "Rampa de força"), estilo
    assert not set(ajustes.LADOS_DO_IMPACTO) & set(copia)
    janela.deixar_a_copia(nova.id, lugares, jogo=jogo, manifesto=nova)
    com_o_jogo = json.loads(
        janela.copia_da_extensao(nova.id, lugares).read_text(encoding="utf-8"))
    for estilo in estilos.PRESETS:
        l2, r2 = (ajustes.gatilho_do_estilo(lado, estilo) for lado in ajustes.LADOS_DO_IMPACTO)
        assert (com_o_jogo.get(l2), com_o_jogo.get(r2)) == ("Galope", "Rampa de força"), estilo
    assert not set(ajustes.LADOS_DO_IMPACTO) & set(com_o_jogo)
