"""Com ``HEFESTO_IMERSAO_SEM_PULO=1`` todo pulo vira falha.

O CI liga a variável: a prova que depende do Hefesto (ou do ruff, ou do mypy) e pularia calada
porque ele não está importável reprova, em vez de passar vazia.
"""
from __future__ import annotations

import os
from typing import Any

import pytest

SEM_PULO = "HEFESTO_IMERSAO_SEM_PULO"


def _pulo_proibido() -> bool:
    return os.environ.get(SEM_PULO) == "1"


def _frase_do_pulo(longrepr: Any) -> str:
    if isinstance(longrepr, tuple) and len(longrepr) == 3:
        return str(longrepr[2])
    return str(longrepr)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Any:
    resultado = yield
    relatorio = resultado.get_result()
    if _pulo_proibido() and relatorio.skipped and not hasattr(relatorio, "wasxfail"):
        relatorio.outcome = "failed"
        relatorio.longrepr = f"pulo proibido ({SEM_PULO}=1): {_frase_do_pulo(relatorio.longrepr)}"


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector: pytest.Collector) -> Any:
    resultado = yield
    relatorio = resultado.get_result()
    if _pulo_proibido() and relatorio.skipped:
        relatorio.outcome = "failed"
        relatorio.longrepr = f"pulo proibido ({SEM_PULO}=1): {_frase_do_pulo(relatorio.longrepr)}"
