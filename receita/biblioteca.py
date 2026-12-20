from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from receita.formato import CHAVE_DE_JOGO, Receita, ReceitaRecusada, ler_receita

PASTA_DE_QUEM_JOGA = "receitas"
PASTA_DA_COMUNIDADE = "comunidade"
ARQUIVO_DE_ANTES = "receita.json"
ORIGENS = ("sua", "estudada", "comunidade")
ROTULOS = {
    "sua": "Sua receita",
    "estudada": "Receita estudada",
    "comunidade": "Receita da comunidade",
    "universal": "Universal",
    "complementar": "Universal",
}
PELO_JOGO = "Pelo jogo"
UNIVERSAL_SEMPRE = "Universal"
SUA_SEMPRE = "Sua"
ESCOLHAS_DA_RECEITA = (PELO_JOGO, UNIVERSAL_SEMPRE, SUA_SEMPRE)


@dataclass(frozen=True)
class Escolhida:
    receita: Receita
    origem: str
    arquivo: Path | None = None
    nome_dado: str = ""

    @property
    def rotulo(self) -> str:
        return ROTULOS[self.origem]

    @property
    def nome(self) -> str:
        if self.nome_dado:
            return self.nome_dado
        if (self.origem != "sua" or self.arquivo is None
                or CHAVE_DE_JOGO.fullmatch(self.arquivo.stem)):
            return self.rotulo
        return self.arquivo.stem

    @property
    def marca(self) -> tuple[str, str | None]:
        return (self.origem, str(self.arquivo) if self.arquivo else None)


class Biblioteca:
    def __init__(self, estudadas: Path, dados: Path | None, universal: Callable[[], Receita],
                 diario: Callable[[str], None] | None = None,
                 importada: Path | None = None,
                 complementar: Callable[[], Receita | None] | None = None) -> None:
        self.estudadas = estudadas
        self.dados = dados
        self.importada = importada
        self.nome_da_importada = ""
        self._universal = universal
        self._complementar = complementar or (lambda: None)
        self._diario = diario or (lambda _frase: None)
        self._guardadas: dict[Path, tuple[tuple[int, int], Receita | None]] = {}

    def pastas(self) -> dict[str, list[Path]]:
        sua: list[Path] = [self.importada] if self.importada and self.importada.is_file() else []
        comunidade: list[Path] = []
        if self.dados is not None:
            antes = self.dados / ARQUIVO_DE_ANTES
            sua += _jsons(self.dados / PASTA_DE_QUEM_JOGA) + ([antes] if antes.is_file() else [])
            comunidade = _jsons(self.dados / PASTA_DA_COMUNIDADE)
        return {"sua": sua, "estudada": _jsons(self.estudadas), "comunidade": comunidade}

    def _lidas(self, origem: str, arquivos: list[Path]) -> Iterator[tuple[Path, Receita]]:
        for arquivo in arquivos:
            try:
                estado = arquivo.stat()
                marca = (estado.st_mtime_ns, estado.st_size)
                guardada = self._guardadas.get(arquivo)
                if guardada is not None and guardada[0] == marca:
                    receita = guardada[1]
                else:
                    receita = None
                    try:
                        receita = ler_receita(arquivo.read_bytes())
                    except ReceitaRecusada as exc:
                        self._diario(
                            f"a receita {self._de_onde(arquivo)} foi recusada e não vale:\n{exc}")
                    self._guardadas[arquivo] = (marca, receita)
            except OSError:
                continue
            if receita is not None:
                yield arquivo, receita

    def _de_onde(self, arquivo: Path) -> str:
        if arquivo != self.importada:
            return str(arquivo)
        return f"importada de {self.nome_da_importada or 'um arquivo'} ({arquivo})"

    def _escolhida(self, receita: Receita, origem: str, arquivo: Path) -> Escolhida:
        nome = self.nome_da_importada if arquivo == self.importada else ""
        return Escolhida(receita, origem, arquivo, nome)

    def marca_da_importada(self) -> tuple[int, int, int] | None:
        if self.importada is None:
            return None
        try:
            estado = self.importada.stat()
        except OSError:
            return None
        return (estado.st_mtime_ns, estado.st_size, estado.st_ino)

    def da_importada(self) -> Escolhida | None:
        if self.importada is None:
            return None
        for arquivo, receita in self._lidas("sua", [self.importada]):
            return self._escolhida(receita, "sua", arquivo)
        return None

    def _achar(self, chave: str | None) -> tuple[Escolhida | None, Escolhida | None]:
        pastas = self.pastas()
        vivos = {arquivo for arquivos in pastas.values() for arquivo in arquivos}
        self._guardadas = {k: v for k, v in self._guardadas.items() if k in vivos}
        geral: Escolhida | None = None
        for origem in ORIGENS:
            for arquivo, receita in self._lidas(origem, pastas[origem]):
                dela = receita.dados.get("jogo", {}).get("chave")
                if chave is not None and dela == chave:
                    return self._escolhida(receita, origem, arquivo), geral
                if dela is None and origem == "sua" and geral is None:
                    geral = self._escolhida(receita, origem, arquivo)
        return None, geral

    def do_jogo(self, chave: str | None) -> Escolhida | None:
        return self._achar(chave)[0]

    def para(self, chave: str | None, escolha: str = PELO_JOGO,
             nativo: bool = False) -> Escolhida:
        if escolha == SUA_SEMPRE and (importada := self.da_importada()) is not None:
            return importada
        if escolha != UNIVERSAL_SEMPRE:
            do_jogo, geral = self._achar(chave)
            if do_jogo is not None:
                return do_jogo
            if geral is not None:
                return geral
            if nativo and (complementar := self._complementar()) is not None:
                return Escolhida(complementar, "complementar")
        return Escolhida(self._universal(), "universal")


def _jsons(pasta: Path) -> list[Path]:
    try:
        with os.scandir(pasta) as itens:
            return sorted(Path(i.path) for i in itens if i.name.endswith(".json") and i.is_file())
    except OSError:
        return []
