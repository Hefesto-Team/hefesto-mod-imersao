"""O motor de receitas: sentidos → estado da cena → regras → efeitos, num laço de 60 Hz.

O :meth:`Motor.passo` é puro no tempo: recebe o instante e devolve o vencedor de cada vaga
(controle, canal e lado). Quem o chama a 60 Hz é :func:`rodar`, que entrega os vencedores à
:class:`~motor.saida.Saida`. Um evento vale um tique; um efeito sem ``dura_ms`` vale enquanto a
regra vale, e nunca menos que :data:`DURACAO_MINIMA_MS`. O efeito de gatilho com o tipo «Solto» não
pede nada. Os sentidos universais que a receita lê
recebem cada evento da porta e o tique, e o que eles derivam entra no mesmo tique. O
:class:`~motor.caminho.Caminho` mede em que canal o jogo escreve, e o vencedor de um canal ocupado
só sai quando é mais forte que o jogo; quando a porta não toca háptica, a saída o diz por
:meth:`Motor.pelo_motor`, e a háptica passa a disputar com o motor do jogo.

Sem jogo em cena (o ``perfil.jogo`` diz, no todo e em cada controle), sem efeito vivo e com todo
derivado em zero, :func:`rodar` repousa (:meth:`Motor.repousa`): dorme até o primeiro evento, a mudança
que o motor sinaliza com :meth:`Motor.acordar` ou o prazo da saída. Antes do primeiro
``perfil.jogo`` o laço não repousa.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Any

import opcoes as ajustes
import sentidos as universais
from efeitos import luzes, peso_da_mira
from motor import efeitos as catalogo
from motor.arbitragem import Pedido, Vaga, decidir
from motor.caminho import Caminho
from motor.estados import Acumulador, Estado, continua_com_histerese
from motor.saida import Saida
from receita import expressao
from receita import impressao as impressoes
from receita.formato import COR, DURA_DO_RECORTE_MS, TOPICOS_POR_CONTROLE, Receita

HZ = 60
QUASE_ZERO = 1e-3
DURACAO_MINIMA_MS = 250.0
REGRA_DO_TESTE = -1
PRIORIDADE_DO_TESTE = 100
DERIVADO_DO_CLIMA = "tensao"  # (noqa-acento)
ENTRADA_DO_CLIMA = "clima"
_LADOS = {"esquerdo": -1.0, "direito": 1.0}


@dataclass
class Leitura:
    """O que um sentido leu. As leituras de cada controle ficam em :attr:`por_controle` (a chave
    ``None`` é a do evento sem controle, o dos sentidos universais da cena); os campos da própria
    leitura são o que a receita enxerga: o maior nível, se algum controle disparou, a maior força
    de quem disparou e o lado, o jogador e o instante do último evento lido."""

    valor: float = 0.0
    lado: float = 0.0
    forca: float = 0.0
    jogador: float = 0.0
    uniq: str | None = None
    disparou: bool = False
    anterior: float = 0.0
    t: float | None = None
    por_controle: dict[str | None, Leitura] = field(default_factory=dict)
    ultima: Leitura | None = None

    def consolidar(self) -> None:
        """Junta as leituras dos controles: o maior nível, o disparo de qualquer um e a maior
        força entre os que dispararam; o resto é o do último evento."""
        subs = list(self.por_controle.values())
        self.valor = max((s.valor for s in subs), default=0.0)
        self.disparou = any(s.disparou for s in subs)
        if self.disparou:
            self.forca = max(s.forca for s in subs if s.disparou)
        if self.ultima is not None:
            self.lado, self.jogador = self.ultima.lado, self.ultima.jogador
            self.uniq, self.t = self.ultima.uniq, self.ultima.t

    def esquecer(self, vivos: AbstractSet[str]) -> None:
        """O controle que saiu da mesa leva a leitura dele."""
        for uniq in [u for u in self.por_controle if u is not None and u not in vivos]:
            if self.ultima is self.por_controle[uniq]:
                self.ultima = None
            del self.por_controle[uniq]
        self.consolidar()


@dataclass
class Ativacao:
    regra: int
    efeito: str
    alvos: tuple[str, ...]
    inicio_ms: float
    fim_ms: float | None
    t_do_jogo: float | None = None


@dataclass
class _Regra:
    valia: bool = False
    disparou_em: float | None = None
    aceita: bool = False


@dataclass
class _Evento:
    topico: str
    nome: str
    uniq: str | None
    dados: dict[str, Any] = field(default_factory=dict)


def _campo(dados: Any, caminho: str) -> Any:
    for parte in caminho.split("."):
        if isinstance(dados, dict) and parte in dados:
            dados = dados[parte]
        elif isinstance(dados, list) and parte.isdigit() and int(parte) < len(dados):
            dados = dados[int(parte)]
        else:
            return None
    return dados


def _campo_do_sentido(ident: str, sentido: dict[str, Any]) -> str | None:
    """O campo que o sentido lê: o dele, o nome dele na memória lida ou a região dele na tela."""
    if "campo" in sentido:
        return str(sentido["campo"])
    if "leitura" in sentido:
        return ident
    if "regiao" in sentido:
        return f"regioes.{ident}"
    return None


class Motor:
    """Uma receita viva: o que ela leu, os estados e os efeitos ativos."""

    def __init__(self, receita: Receita, opcoes: dict[str, Any] | None = None) -> None:
        self.opcoes = dict(opcoes or {})
        self.sem_do_estilo: frozenset[str] = frozenset()
        self.escala_do_estilo: dict[str, float] = {}
        self.jogadores: dict[str, int] = {}
        self.calados: frozenset[str] = frozenset()
        self.niveis: dict[str, tuple[float, float]] = {}
        self.jogo: str | None = None
        self.em_cena = False
        self.despertador: asyncio.Event | None = None
        self._soube_do_jogo = False
        self.mira_recusada: dict[str, float] = {}
        self._fila: list[_Evento] = []
        self.caminho = Caminho()
        self.vencedores: dict[Vaga, Pedido] = {}
        self.cedidos: dict[Vaga, Pedido] = {}
        self.agora_ms = 0.0
        self.haptica_pelo_motor = False
        self._proxima: Receita | None = None
        self._montar(receita)

    def _montar(self, receita: Receita) -> None:
        self.receita = receita
        self.sentidos: dict[str, Any] = receita.secao("sentidos")
        self.leituras = {ident: Leitura() for ident in self.sentidos}
        self.valores: dict[str, float] = {}
        self.estados = {ident: Estado(float(e.get("minimo_ms", 0)))
                        for ident, e in receita.secao("estados").items()}
        self.acumuladores = {
            ident: Acumulador(float(d["acumula"]["passo"]), float(d["acumula"]["meia_vida_ms"]))
            for ident, d in receita.secao("derivados").items() if "acumula" in d}
        self.regras = [_Regra() for _ in receita.regras]
        self.regras_dos_controles: dict[tuple[int, str], _Regra] = {}
        self.regras_de_nivel = frozenset(
            i for i, r in enumerate(receita.regras)
            if r.get("para", "todos") == "quem_levou" and self._de_nivel_por_controle(
                expressao.nomes(receita.expressoes[("regras", i, "quando")])))
        self.ativas: list[Ativacao] = []
        self.universais = universais.criar(s["de"] for s in self.sentidos.values())

    def trocar(self, receita: Receita) -> None:
        """A receita nova vale no tique seguinte; o que a velha escrevia a saída devolve ao jogo."""
        self._proxima = receita
        self.acordar()

    def acordar(self) -> None:
        """Tira o laço do repouso: algo mudou que o próximo tique tem de ver."""
        if self.despertador is not None:
            self.despertador.set()

    def ajustar(self, opcoes: dict[str, Any]) -> None:
        """Os valores das opções da janela; a entrada sem valor volta ao padrão da receita."""
        self.opcoes = dict(opcoes)
        self.acordar()

    def estilo(self, sem: frozenset[str] = frozenset(),
               escalas: dict[str, float] | None = None) -> None:
        """O preset do estilo no universal (``receita/estilos``): os efeitos que não tocam e a
        escala da força de outros. O efeito que sai do preset para já; a receita de um jogo
        não muda."""
        self.sem_do_estilo = frozenset(sem)
        self.escala_do_estilo = dict(escalas or {})
        self.acordar()
        for ativa in self.ativas:
            if self._fora_do_estilo(ativa.efeito) and ativa.regra != REGRA_DO_TESTE:
                ativa.fim_ms = self.agora_ms

    def _fora_do_estilo(self, efeito: str) -> bool:
        return self.receita.universal and efeito in self.sem_do_estilo

    def controles(self, lista: list[dict[str, Any]]) -> None:
        """Os controles conectados agora, ``[{uniq, jogador}]``."""
        self.jogadores = {c["uniq"]: int(c.get("jogador") or 0) for c in lista
                          if isinstance(c.get("uniq"), str)}
        for leitura in self.leituras.values():
            leitura.esquecer(self.jogadores.keys())
        self.acordar()

    def calar(self, uniqs: set[str] | frozenset[str]) -> None:
        """Os controles que a janela desmarcou: nenhum efeito chega a eles."""
        self.calados = frozenset(uniqs)
        self.acordar()

    def nivelar(self, niveis: dict[str, tuple[float, float]]) -> None:
        """A Força e o volume de cada controle, de 0 a 1, pelo ``uniq``; sem ele, os dois em 1."""
        self.niveis = dict(niveis)
        self.acordar()

    def evento(self, topico: str, nome: str, uniq: str | None, dados: dict[str, Any]) -> None:
        self._fila.append(_Evento(topico, nome, uniq, dados if isinstance(dados, dict) else {}))
        self.acordar()

    def recusado(self, chave: Vaga, params: dict[str, Any], dados: Any) -> None:
        """A porta recusou a escrita da :class:`~motor.saida.Saida` em ``chave``: com ``-32011``,
        mais fraca que o jogo; no ``mira.peso``, com ``-32013``, e a mira desse controle se cala até
        o jogo mudar ou por :data:`~efeitos.peso_da_mira.TENTA_DE_NOVO_MS`, o que vier antes."""
        uniq, canal, _ = chave
        if canal == "mira":
            self.mira_recusada[uniq] = self.agora_ms
            return
        if canal == "vibracao":
            for lado_do_motor, nome in (("esquerdo", "forte"), ("direito", "fraco")):
                forca = params.get(nome, 0) / 255
                if forca > 0:
                    self.caminho.recusou((uniq, "motor", lado_do_motor), forca, dados,
                                         self.agora_ms)
            return
        pedido = self.vencedores.get(chave)
        if pedido is not None:
            self.caminho.recusou(chave, pedido.forca, dados, self.agora_ms)

    def pelo_motor(self, vencedores: dict[Vaga, Pedido]) -> dict[Vaga, Pedido]:
        """Os vencedores medidos de novo com a háptica no motor: a porta não toca háptica."""
        self.haptica_pelo_motor = True
        self.vencedores = self.caminho.filtrar(vencedores, self.agora_ms, True)
        self.cedidos.update({v: p for v, p in vencedores.items() if v not in self.vencedores})
        return self.vencedores

    def _ler_evento(self, evento: _Evento) -> None:
        for ident, sentido in self.sentidos.items():
            if sentido["de"] != evento.topico:
                continue
            if "nome" in sentido and sentido["nome"] != evento.nome:
                continue
            impressao = sentido.get("impressao")  # (noqa-acento)
            if impressao is not None and not impressoes.reconhece(impressao,
                                                                 evento.dados.get("bandas")):
                continue
            geral = self.leituras[ident]
            valor = 1.0
            campo = _campo_do_sentido(ident, sentido)
            if campo is not None:
                bruto = _campo(evento.dados, campo)
                if bruto is None:
                    continue
                if "igual" in sentido:
                    valor = float(str(bruto) == sentido["igual"])
                    if sentido["especie"] == "evento" and not valor:
                        continue
                elif isinstance(bruto, (int, float)):
                    valor = float(bruto)
                else:
                    continue
                escala = sentido.get("escala")
                if escala:
                    valor = min(1.0, max(0.0, (valor - escala[0]) / (escala[1] - escala[0])))
            leitura = geral.por_controle.setdefault(evento.uniq, Leitura())
            marca = evento.dados.get("t")
            if isinstance(marca, (int, float)) and not isinstance(marca, bool):
                leitura.t = float(marca)
            if evento.uniq is not None:
                leitura.uniq = evento.uniq
                leitura.jogador = float(self.jogadores.get(evento.uniq, 0))
            lado = evento.dados.get("lado")
            if lado in _LADOS:
                leitura.lado = _LADOS[lado]
            geral.ultima = leitura
            if sentido["especie"] != "evento":
                leitura.valor = valor
                continue
            limiar = sentido.get("limiar")
            if limiar is not None:
                cruzou = valor >= limiar > leitura.anterior
                leitura.anterior = valor
                if not cruzou:
                    continue
            leitura.disparou = True
            leitura.forca = valor

    def _ler_nome(self, ident: str, campo: str | None) -> float:
        leitura = self.leituras.get(ident)
        if leitura is None:
            return self.valores.get(ident, 0.0)
        if campo in ("lado", "forca", "jogador"):
            return float(getattr(leitura, campo))
        if self.sentidos[ident]["especie"] == "evento":
            return 1.0 if leitura.disparou else 0.0
        return leitura.valor

    def _de_nivel_por_controle(self, nomes: AbstractSet[str]) -> bool:
        """Se a regra lê nível por controle e nenhum evento: o ``quem_levou`` da regra é de quem
        cumpre a condição, não de quem disparou."""
        lidos = [self.sentidos[n] for n in nomes if n in self.sentidos]
        return (any(s["de"] in TOPICOS_POR_CONTROLE + universais.POR_CONTROLE for s in lidos)
                and all(s["especie"] != "evento" for s in lidos))

    def _ler_nome_de(self, uniq: str) -> Callable[[str, str | None], float]:
        """O ``_ler_nome`` com a leitura do controle ``uniq`` nos sentidos por controle."""
        def ler(ident: str, campo: str | None) -> float:
            leitura = self.leituras.get(ident)
            if leitura is None or self.sentidos[ident]["de"] not in (
                    TOPICOS_POR_CONTROLE + universais.POR_CONTROLE):
                return self._ler_nome(ident, campo)
            sub = leitura.por_controle.get(uniq)
            if sub is None:
                return 0.0
            if campo in ("lado", "forca", "jogador"):
                return float(getattr(sub, campo))
            return sub.valor
        return ler

    def _ler_entrada(self, ident: str) -> float:
        entrada = self.receita.secao("entradas").get(ident, {})
        padrao = entrada.get("padrao", 0.0)  # (noqa-acento)
        valor = self.opcoes.get(ident, padrao)
        if entrada.get("tipo") == "ligado":
            return float(valor if isinstance(valor, bool) else bool(padrao))
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            valor = padrao
        minimo, maximo = entrada.get("minimo"), entrada.get("maximo")  # (noqa-acento)
        if minimo is not None and maximo is not None:
            valor = min(float(maximo), max(float(minimo), float(valor)))
        return float(valor) if isinstance(valor, (int, float)) else 0.0

    def _avaliar(self, caminho: tuple[str | int, ...]) -> float:
        return expressao.avaliar(self.receita.expressoes[caminho], self._ler_nome,
                                 self._ler_entrada)

    def _calcular(self, t_ms: float) -> None:
        derivados = self.receita.secao("derivados")
        estados = self.receita.secao("estados")
        for ident in self.receita.ordem:
            if ident in self.acumuladores:
                quantos = sum(1 for e in derivados[ident]["acumula"]["sobe_com"]
                              if self.leituras[e].disparou)
                self.valores[ident] = self.acumuladores[ident].atualizar(t_ms, quantos)
            elif ident in derivados:
                self.valores[ident] = self._avaliar(("derivados", ident, "expr"))
            else:
                caminho = ("estados", ident, "quando")
                liga = self._avaliar(caminho) != 0.0
                continua = liga
                histerese = float(estados[ident].get("histerese", 0))
                topo = expressao.comparacao_do_topo(self.receita.expressoes[caminho])
                if histerese > 0 and topo is not None:
                    esquerda = expressao.avaliar(topo.esquerda, self._ler_nome, self._ler_entrada)
                    direita = expressao.avaliar(topo.direita, self._ler_nome, self._ler_entrada)
                    continua = continua_com_histerese(topo.op, esquerda, direita, histerese)
                ligado = self.estados[ident].atualizar(t_ms, liga, continua)
                self.valores[ident] = 1.0 if ligado else 0.0

    def _alvos(self, regra: dict[str, Any], indice: int) -> tuple[str, ...]:
        para = regra.get("para", "todos")
        if para == "todos" or (para == "quem_levou" and ajustes.para_todos(self.opcoes)):
            return tuple(sorted(self.jogadores))
        if para == "quem_levou":
            no = self.receita.expressoes[("regras", indice, "quando")]
            quem: set[str] = set()
            for nome in expressao.nomes(no):
                leitura = self.leituras.get(nome)
                if leitura is not None:
                    quem |= {u for u, sub in leitura.por_controle.items()
                             if sub.disparou and u is not None}
            return tuple(sorted(quem & self.jogadores.keys()))
        numeros = {int(p[1:]) for p in para}
        return tuple(sorted(u for u, j in self.jogadores.items() if j in numeros))

    def _alvos_de_agora(self, ativa: Ativacao) -> tuple[str, ...]:
        """Os controles que o efeito alcança no tique: o efeito que vale enquanto a regra vale
        segue a mesa (o controle que liga, sai, volta ou troca de número depois do início entra e
        sai com ele); o evento e o efeito com prazo ficam com quem era alvo no disparo, e o
        ``quem_levou`` é de quem levou."""
        if ativa.regra == REGRA_DO_TESTE or ativa.fim_ms is not None:
            return ativa.alvos
        regra = self.receita.regras[ativa.regra]
        if regra.get("para", "todos") == "quem_levou" and not ajustes.para_todos(self.opcoes):
            return ativa.alvos
        return self._alvos(regra, ativa.regra)

    def _dura(self, nome: str, efeito: dict[str, Any]) -> float | None:
        """O ``dura_ms`` do efeito, número ou expressão das entradas; ``None`` sem ele."""
        if "dura_ms" not in efeito:
            return None
        return self._numero(efeito["dura_ms"], ("efeitos", nome, "dura_ms"), 1.0, 600_000.0,
                            DURACAO_MINIMA_MS)

    def _fim(self, nome: str, efeito: dict[str, Any], t_ms: float, de_borda: bool
             ) -> float | None:
        dura = self._dura(nome, efeito)
        if efeito["canal"] == "haptica":
            escolhido = self._padrao_do_efeito(efeito)
            if not catalogo.PADROES[escolhido].repete:
                return t_ms + catalogo.padrao(escolhido, dura).dura_ms
        if dura is not None:
            return t_ms + dura
        if efeito["canal"] == "leds":
            return t_ms + luzes.PRAZO_MAXIMO_MS
        return t_ms + DURACAO_MINIMA_MS if de_borda else None

    def _ativar(self, indice: int, nomes: Any, t_ms: float, de_borda: bool,
                de: str | None = None) -> None:
        regra = self.receita.regras[indice]
        alvos = self._alvos(regra, indice) if de is None else (de,)
        no = self.receita.expressoes[("regras", indice, "quando")]
        marcas = [self.leituras[n].t for n in sorted(expressao.nomes(no))
                  if n in self.leituras and self.leituras[n].disparou]
        t_do_jogo = next((m for m in marcas if m is not None), None)
        for nome in [nomes] if isinstance(nomes, str) else nomes:
            if self._fora_do_estilo(nome):
                continue
            efeito = self.receita.secao("efeitos")[nome]
            self.ativas.append(Ativacao(indice, nome, alvos, t_ms,
                                        self._fim(nome, efeito, t_ms, de_borda), t_do_jogo))

    def _tipo(self, efeito: dict[str, Any]) -> str | None:
        """O tipo do efeito: o texto da receita ou, com ``$entrada``, a escolha da janela, que fora
        das escolhas da entrada vale o padrão dela."""
        valor = efeito.get("tipo")
        if not isinstance(valor, str) or not valor.startswith("$"):
            return valor if isinstance(valor, str) else None
        entrada = self.receita.secao("entradas").get(valor[1:], {})
        escolhido = self.opcoes.get(valor[1:])
        if isinstance(escolhido, str) and escolhido in entrada.get("escolhas", ()):
            return escolhido
        padrao = entrada.get("padrao")  # (noqa-acento)
        return padrao if isinstance(padrao, str) else None  # (noqa-acento)

    def _padrao_do_efeito(self, efeito: dict[str, Any]) -> str:
        return catalogo.padrao_do_tipo(self._tipo(efeito), efeito["padrao"])

    def testar(self, entradas: tuple[str, ...], t_ms: float | None = None) -> list[str]:
        """O botão de testar: cada efeito cujo tipo é uma das ``entradas`` toca uma vez em todo
        controle que sente, como se a regra dele disparasse agora. Devolve os efeitos tocados."""
        quando = self.agora_ms if t_ms is None else t_ms
        citam = {f"${e}" for e in entradas}
        tocados = []
        for nome, efeito in self.receita.secao("efeitos").items():
            if efeito.get("tipo") not in citam:
                continue
            fim = self._fim(nome, efeito, quando, de_borda=True)
            if efeito["canal"] == "haptica" and catalogo.PADROES[
                    self._padrao_do_efeito(efeito)].repete:
                fim = quando + catalogo.PADROES[
                    catalogo.uma_vez(self._padrao_do_efeito(efeito))].dura_ms
            self.ativas.append(Ativacao(REGRA_DO_TESTE, nome, tuple(sorted(self.jogadores)),
                                        quando, fim))
            tocados.append(nome)
        self.acordar()
        return tocados

    def _rodar_as_regras(self, t_ms: float) -> None:
        for indice, regra in enumerate(self.receita.regras):
            if indice in self.regras_de_nivel and not ajustes.para_todos(self.opcoes):
                self._rodar_a_regra_de_cada_controle(indice, regra, t_ms)
                continue
            vale = self._avaliar(("regras", indice, "quando")) != 0.0
            self._passo_da_regra(indice, regra, self.regras[indice], vale, t_ms, None)

    def _rodar_a_regra_de_cada_controle(self, indice: int, regra: dict[str, Any],
                                        t_ms: float) -> None:
        """A regra de nível com ``quem_levou``: o ``quando`` se avalia com a leitura de cada
        controle, e a borda, a espera e o efeito são de quem cumpre a condição."""
        no = self.receita.expressoes[("regras", indice, "quando")]
        vivos = {u for (i, u) in self.regras_dos_controles if i == indice} | set(self.jogadores)
        for uniq in sorted(vivos):
            viva = self.regras_dos_controles.setdefault((indice, uniq), _Regra())
            vale = uniq in self.jogadores and expressao.avaliar(
                no, self._ler_nome_de(uniq), self._ler_entrada) != 0.0
            self._passo_da_regra(indice, regra, viva, vale, t_ms, uniq)
            if uniq not in self.jogadores:
                del self.regras_dos_controles[(indice, uniq)]

    def _passo_da_regra(self, indice: int, regra: dict[str, Any], viva: _Regra, vale: bool,
                        t_ms: float, de: str | None) -> None:
        if vale and not viva.valia:
            espera = self._numero(regra.get("espera_ms", 0), ("regras", indice, "espera_ms"),
                                  0.0, 600_000.0, 0.0)
            viva.aceita = viva.disparou_em is None or t_ms - viva.disparou_em >= espera
            if viva.aceita:
                viva.disparou_em = t_ms
                self._ativar(indice, regra["entao"], t_ms, de_borda=False, de=de)
        elif not vale and viva.valia and viva.aceita:
            for ativa in self.ativas:
                if (ativa.regra == indice and ativa.fim_ms is None
                        and (de is None or ativa.alvos == (de,))):
                    ativa.fim_ms = max(t_ms, ativa.inicio_ms + DURACAO_MINIMA_MS)
            if "senao" in regra:
                self._ativar(indice, regra["senao"], t_ms, de_borda=True, de=de)
        viva.valia = vale

    def _numero(self, valor: Any, caminho: tuple[str | int, ...], minimo: float,
                maximo: float, padrao: float) -> float:
        if isinstance(valor, str):
            valor = self._avaliar(caminho)
        elif not isinstance(valor, (int, float)):
            valor = padrao
        return min(maximo, max(minimo, float(valor)))

    def _cor(self, cor: str) -> str:
        if not cor.startswith("$"):
            return cor
        padrao = str(self.receita.secao("entradas").get(cor[1:], {}).get("padrao", "#000000"))  # (noqa-acento)
        valor = self.opcoes.get(cor[1:])
        return valor if isinstance(valor, str) and COR.match(valor) else padrao

    def _pedidos(self, ativa: Ativacao) -> list[Pedido]:
        """Os pedidos do efeito para cada controle que o sente: a Força geral vezes a Força do
        controle, ou, no som, vezes o volume dele; uma não mexe na outra."""
        efeito = self.receita.secao("efeitos")[ativa.efeito]
        canal = efeito["canal"]
        geral = ajustes.forca(self.opcoes)
        if geral <= 0 or canal in ajustes.canais_calados(self.opcoes):
            return []
        prioridade = (PRIORIDADE_DO_TESTE if ativa.regra == REGRA_DO_TESTE
                      else int(self.receita.regras[ativa.regra].get("prioridade", 0)))
        montados: dict[float, tuple[float, dict[str, Any], list[str]] | None] = {}
        pedidos: list[Pedido] = []
        for uniq in self._alvos_de_agora(ativa):
            if not self._sente(uniq, canal):
                continue
            forca_do_controle, volume_do_controle = self.niveis.get(uniq, (1.0, 1.0))
            escala = geral * (volume_do_controle if canal == "som" else forca_do_controle)
            if self.receita.universal:
                escala *= self.escala_do_estilo.get(ativa.efeito, 1.0)
            if escala not in montados:
                montados[escala] = self._montar_o_pedido(ativa, efeito, canal, escala)
            montado = montados[escala]
            if montado is None:
                continue
            forca, params, lados = montado
            pedidos += [Pedido(uniq, canal, lado, ativa.efeito, forca, prioridade,
                               ativa.inicio_ms, ativa.regra, params) for lado in lados]
        return pedidos

    def _montar_o_pedido(self, ativa: Ativacao, efeito: dict[str, Any], canal: str,
                         escala: float) -> tuple[float, dict[str, Any], list[str]] | None:
        """A força, os parâmetros e os lados do efeito na ``escala``; ``None`` quando nada sai."""
        if escala <= 0:
            return None
        caminho = ("efeitos", ativa.efeito)
        params: dict[str, Any] = {"inicio_ms": ativa.inicio_ms}
        if canal in ("motor", "haptica"):
            forca = self._numero(efeito.get("forca", 1.0), (*caminho, "forca"), 0.0, 1.0,
                                 1.0) * escala
            if forca <= 0:
                return None
            params["forca"] = forca
            if canal == "haptica":
                escolhido = self._padrao_do_efeito(efeito)
                dura = self._dura(ativa.efeito, efeito)
                if ativa.regra == REGRA_DO_TESTE and catalogo.PADROES[escolhido].repete:
                    escolhido, dura = catalogo.uma_vez(escolhido), None
                params["padrao"] = escolhido  # (noqa-acento)
                params["bpm"] = self._numero(efeito.get("bpm", catalogo.BPM_PADRAO),
                                             (*caminho, "bpm"), 30.0, 220.0, catalogo.BPM_PADRAO)
                if dura is not None and not catalogo.PADROES[escolhido].repete:
                    params["escala_ms"] = catalogo.padrao(escolhido, dura).dura_ms
            elif (desenho := catalogo.padrao_do_golpe(self._tipo(efeito))) is not None:
                params["padrao"] = desenho  # (noqa-acento)
                params["bpm"] = catalogo.BPM_PADRAO
                dura = self._dura(ativa.efeito, efeito)
                if dura is not None:
                    params["escala_ms"] = catalogo.padrao(desenho, dura).dura_ms
            lado = efeito.get("lado", "ambos")
            lados = ["esquerdo", "direito"] if lado == "ambos" else [lado]
        elif canal == "gatilho":
            if self._tipo(efeito) == catalogo.SOLTO:
                return None
            efeito = catalogo.gatilho_na_escala(efeito, escala)
            forca = catalogo.forca_do_gatilho(efeito)
            params["trigger"] = (catalogo.trigger_do_tipo(self._tipo(efeito), efeito)
                                 or catalogo.para_o_trigger_set(efeito))
            lados = ["esquerdo", "direito"] if efeito["lado"] == "ambos" else [
                "esquerdo" if efeito["lado"] == "l2" else "direito"]
            self._com_prazo(params, ativa, efeito)
        elif canal == "luz":
            brilho = float(efeito.get("brilho", 1.0)) * escala
            cor = self._cor(efeito["cor"])
            forca = catalogo.forca_da_luz(cor, brilho)
            params.update(rgb=catalogo.rgb(cor), brilho=brilho)
            self._com_prazo(params, ativa, efeito)
            lados = ["-"]
        elif canal == "mira":
            if not ajustes.ligado(self.opcoes, peso_da_mira.OPCAO, peso_da_mira.PADRAO):
                return None
            ganho = peso_da_mira.ganho(self._numero(
                efeito["ganho"], (*caminho, "ganho"), peso_da_mira.GANHO_MINIMO, 1.0, 1.0), escala)
            if not peso_da_mira.pesa(ganho):
                return None
            forca = 1.0 - ganho
            params["ganho"] = ganho
            lados = ["-"]
        elif canal == "leds":
            forca = 1.0
            fim = ativa.fim_ms if ativa.fim_ms is not None else ativa.inicio_ms
            params.update(mascara=luzes.mascara(efeito["lado"]),
                          ate_ms=luzes.prazo(fim - ativa.inicio_ms))
            lados = ["-"]
        else:
            forca = self._numero(efeito.get("volume", 1.0), (*caminho, "volume"), 0.0, 1.0,
                                 1.0) * escala
            if forca <= 0:
                return None
            params.update(som=efeito["som"], volume=round(forca, 3))
            if efeito["som"] == "recorte":
                if ativa.t_do_jogo is None:
                    return None
                params["t"] = ativa.t_do_jogo
                dura = self._dura(ativa.efeito, efeito)
                if dura is not None:
                    minimo, maximo = DURA_DO_RECORTE_MS
                    params["dura_s"] = round(min(maximo, max(minimo, dura)) / 1000, 3)
            lados = ["-"]
        return forca, params, lados

    def _com_prazo(self, params: dict[str, Any], ativa: Ativacao, efeito: dict[str, Any]) -> None:
        """O ``fim_ms`` do efeito com ``dura_ms``: a saída o leva à porta como o prazo que resta."""
        if "dura_ms" in efeito and ativa.fim_ms is not None:
            params["fim_ms"] = ativa.fim_ms

    def _sente(self, uniq: str, canal: str) -> bool:
        """O controle conectado, que a janela não calou e, na mira, que a porta não recusou agora."""
        recusou = self.mira_recusada.get(uniq) if canal == "mira" else None
        return (uniq in self.jogadores and uniq not in self.calados
                and (recusou is None or self.agora_ms - recusou >= peso_da_mira.TENTA_DE_NOVO_MS))

    def clima(self) -> int:
        """A tensão da cena agora, de 0 a 10: o derivado do clima da receita, ou 0 sem ele."""
        return round(10 * min(1.0, max(0.0, self.valores.get(DERIVADO_DO_CLIMA, 0.0))))

    def limiar_do_clima(self) -> int | None:
        """Onde a cena fica tensa, de 0 a 10, na escala do :meth:`clima`: a entrada «clima» da
        receita, já com a escolha da janela; ``None`` quando a receita não a tem."""
        if ENTRADA_DO_CLIMA not in self.receita.secao("entradas"):
            return None
        return round(min(100.0, max(0.0, self._ler_entrada(ENTRADA_DO_CLIMA))) / 10)

    def passo(self, t_ms: float) -> dict[Vaga, Pedido]:
        """Um tique: lê os eventos, calcula a cena, roda as regras e decide cada vaga."""
        self.agora_ms = t_ms
        if self._proxima is not None:
            self._montar(self._proxima)
            self._proxima = None
        for leitura in self.leituras.values():
            leitura.disparou = False
            for sub in leitura.por_controle.values():
                sub.disparou = False
        fila, self._fila = self._fila, []
        for evento in fila:
            if evento.topico == "perfil.jogo":
                self._ler_o_jogo(evento.dados)
            jogo = evento.dados.get("jogo") if evento.topico == "perfil.jogo" else self.jogo
            if jogo != self.jogo:
                self.jogo = jogo if isinstance(jogo, str) else None
                self.mira_recusada = {}
        calados = ajustes.topicos_calados(self.opcoes)
        fila = [e for e in fila if e.topico not in calados]
        for ident, sentido in self.sentidos.items():
            if sentido["de"] in calados:
                self.leituras[ident].valor = 0.0
                for sub in self.leituras[ident].por_controle.values():
                    sub.valor = 0.0
        derivados: list[universais.Derivado] = []
        for sentido in self.universais:
            derivados += sentido.tique(t_ms, self.jogadores, self.vibrando(t_ms))
        for evento in fila:
            self.caminho.ler(evento.topico, evento.nome, evento.uniq, evento.dados, t_ms)
            for sentido in self.universais:
                if evento.topico in sentido.origens:
                    derivados += sentido.ler(evento.topico, evento.nome, evento.uniq,
                                             evento.dados, t_ms)
        fila += [_Evento(d.topico, d.nome, d.uniq, d.dados) for d in derivados
                 if d.topico not in calados]
        for evento in fila:
            self._ler_evento(evento)
        for leitura in self.leituras.values():
            leitura.consolidar()
        self._calcular(t_ms)
        self._rodar_as_regras(t_ms)
        self.ativas = [a for a in self.ativas if a.fim_ms is None or t_ms < a.fim_ms]
        decididos = decidir(p for a in self.ativas for p in self._pedidos(a))
        vencedores = self.caminho.filtrar(decididos, t_ms, self.haptica_pelo_motor)
        self.cedidos = {v: p for v, p in decididos.items() if v not in vencedores}
        self.vencedores = vencedores
        return vencedores

    def _ler_o_jogo(self, dados: dict[str, Any]) -> None:
        """Há jogo em cena quando o ``perfil.jogo`` diz, no todo ou em qualquer controle da mesa."""
        self._soube_do_jogo = True
        jogo, em_cena = dados.get("jogo"), dados.get("em_cena")
        cena = em_cena if isinstance(em_cena, bool) else isinstance(jogo, str) and bool(jogo)
        controles = dados.get("controles")
        no_controle = isinstance(controles, list) and any(
            isinstance(c, dict) and (c.get("em_cena") is True or (
                isinstance(c.get("jogo"), str) and bool(c["jogo"]))) for c in controles)
        self.em_cena = bool(cena) or no_controle

    def repousa(self) -> bool:
        """Sem jogo em cena (dito pelo Hefesto), sem efeito vivo, sem evento por ler e com todo
        derivado e todo estado em zero, o tique seguinte não tem o que mudar."""
        return (self._soube_do_jogo and not self.em_cena and not self.jogo and not self.ativas
                and not self._fila and self._proxima is None
                and all(abs(v) < QUASE_ZERO for v in self.valores.values())
                and not any(e.ligado for e in self.estados.values()))

    def vibrando(self, t_ms: float) -> frozenset[str]:
        """Os controles que a extensão faz vibrar no instante: o padrão só vibra nos golpes dele."""
        return frozenset(p.uniq for p in self.vencedores.values() if p.forca > 0 and (
            p.canal == "motor" or (p.canal == "haptica" and catalogo.envelope(
                p.params["padrao"], t_ms - p.params["inicio_ms"], p.params["bpm"],  # (noqa-acento)
                p.params.get("escala_ms")) > 0)))


async def _dormir(parar: asyncio.Event, acordar: asyncio.Event, ate_s: float | None) -> None:
    esperas = {asyncio.ensure_future(parar.wait()), asyncio.ensure_future(acordar.wait())}
    try:
        await asyncio.wait(esperas, timeout=ate_s, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for espera in esperas:
            espera.cancel()
        await asyncio.gather(*esperas, return_exceptions=True)


async def rodar(motor: Motor, saida: Saida, parar: asyncio.Event,
                relogio: Callable[[], float] = time.monotonic, hz: int = HZ,
                pode_repousar: Callable[[], bool] | None = None) -> None:
    """O laço: um passo do motor e a saída a cada ``1/hz`` segundo, até ``parar``.

    Em repouso (:meth:`Motor.repousa`, nada pendente na saída e ``pode_repousar``) o laço dorme até
    o primeiro evento, a próxima mudança que o motor sinaliza (:meth:`Motor.acordar`) ou o prazo da
    saída (:meth:`~motor.saida.Saida.prazo_ms`, a renovação do ``corpo.ligar``).
    """
    intervalo = 1.0 / hz
    acordar = asyncio.Event()
    motor.despertador = acordar
    proximo = relogio()
    while not parar.is_set():
        acordar.clear()
        t_ms = relogio() * 1000.0
        await saida.aplicar(t_ms, motor.passo(t_ms))
        if motor.repousa() and (pode_repousar is None or pode_repousar()):
            prazo = saida.prazo_ms(t_ms)
            if prazo is None or prazo > 0:
                if not acordar.is_set():
                    await _dormir(parar, acordar, None if prazo is None else prazo / 1000.0)
                proximo = relogio()
                continue
        proximo += intervalo
        espera = proximo - relogio()
        if espera < 0:
            proximo = relogio()
            espera = 0.0
        try:
            await asyncio.wait_for(parar.wait(), espera)
        except asyncio.TimeoutError:
            pass
    motor.despertador = None
    await saida.soltar_tudo(relogio() * 1000.0)
