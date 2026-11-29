"""A versão e o Python que a extensão diz que tem são os que ela tem.

O manifesto é o dono da versão: o ``pyproject.toml`` e o «Estado» do README a repetem e têm de
bater. O processo roda com o ``python3`` do sistema e o código pede o 3.10: com um Python menor ele
sai com o código 2 e uma linha no diário, antes de importar o que quebraria, e o arquivo continua
legível para um 3.9. O formato da receita só documenta o que o motor lê ou o que marca como
reservado, e o que não tem ação no manifesto não deixa código atrás.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from apoio import RAIZ

import opcoes as ajustes
import servidor
from motor import laco

MANIFESTO = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
VERSAO = MANIFESTO["versao"]  # (noqa-acento)


def _versao_do(texto: str, padrao: str) -> str:
    achado = re.search(padrao, texto, re.MULTILINE)
    assert achado is not None, padrao
    return achado.group(1)


def test_a_versao_do_pyproject_e_a_do_readme_sao_a_do_manifesto() -> None:
    pyproject = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert _versao_do(pyproject, r'^version = "([^"]+)"') == VERSAO
    assert _versao_do(readme, r"\*\*Estado \(([0-9.]+),") == VERSAO


def test_a_versao_que_o_changelog_fecha_por_ultimo_nao_passa_da_do_manifesto() -> None:
    changelog = (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")
    fechadas = re.findall(r"^## ([0-9]+\.[0-9]+\.[0-9]+) \(", changelog, re.MULTILINE)
    assert fechadas[0] == VERSAO


def test_o_readme_diz_o_python_que_a_extensao_pede() -> None:
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    pyproject = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
    minimo = ".".join(str(n) for n in servidor.PYTHON_MINIMO)
    assert f"Python {minimo} ou mais novo" in readme
    assert f'requires-python = ">={minimo}"' in pyproject


def test_o_readme_nao_promete_o_que_nao_existe_nem_manda_para_o_que_saiu() -> None:
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "A extensão ainda não toca o controle" not in readme
    assert "quando a porta os tiver" not in " ".join(readme.split())
    assert "Estúdio" not in readme and "(0.4.0," not in readme
    assert "`janela`" in readme and "reservado" in readme
    assert "`escolha`" in readme


def _forjar_o_python(versao: tuple[int, int, int]) -> subprocess.CompletedProcess[str]:
    """O ``servidor.py`` corrido inteiro, como ``__main__``, com ``sys.version_info`` forjado
    depois de a biblioteca padrão que ele importa já estar carregada."""
    roteiro = (
        "import asyncio, contextlib, json, os, signal, sys, threading, time, traceback\n"
        "import collections.abc, dataclasses, pathlib, typing, runpy\n"
        f"sys.version_info = {versao + ('final', 0)!r}\n"
        f"runpy.run_path({str(RAIZ / 'servidor.py')!r}, run_name='__main__')\n")
    return subprocess.run([sys.executable, "-B", "-I", "-c", roteiro], cwd=RAIZ,
                          capture_output=True, text=True, timeout=60, check=False)


@pytest.mark.parametrize("versao", [(3, 9, 18), (3, 8, 0)])  # (noqa-acento)
def test_com_um_python_menor_o_processo_sai_com_2_e_a_frase_sem_traceback(
        versao: tuple[int, int, int]) -> None:
    feito = _forjar_o_python(versao)
    assert feito.returncode == 2, feito.stderr
    assert f"o Modo imersão pede Python 3.10 ou mais novo; este é {versao[0]}.{versao[1]}" in (
        feito.stderr)
    assert "Traceback" not in feito.stderr


def test_com_o_python_de_agora_a_conferencia_deixa_passar() -> None:
    feito = _forjar_o_python(sys.version_info[:3])
    assert "pede Python" not in feito.stderr
    assert feito.returncode == 2 and "quem abre esta extensão é o Hefesto" in feito.stderr


def test_o_servidor_e_a_receita_se_leem_pela_gramatica_do_3_9_para_a_frase_sair() -> None:
    codigo = (RAIZ / "servidor.py").read_text(encoding="utf-8")
    ast.parse(codigo, feature_version=(3, 9))


def test_nao_ha_mais_a_busca_com_agora_nem_o_golpe_para_todos_que_devolve_sempre_falso() -> None:
    assert not hasattr(ajustes, "para_todos")
    for metodo in (servidor.Extensao.procurar, servidor.Extensao.procurar_em_fundo):
        assert "agora" not in metodo.__code__.co_varnames[:metodo.__code__.co_argcount]
    assert "para_todos" not in Path(laco.__file__).read_text(encoding="utf-8")
