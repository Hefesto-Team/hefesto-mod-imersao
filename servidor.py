from __future__ import annotations

import asyncio
import contextlib
import json
import os
import signal
import sys
import threading
import time
import traceback
from collections.abc import Callable, Coroutine
from dataclasses import replace
from pathlib import Path
from typing import Any

PYTHON_MINIMO = (3, 10)
if sys.version_info < PYTHON_MINIMO:
    sys.stderr.write("o Modo imersão pede Python 3.10 ou mais novo; este é "
                     f"{sys.version_info[0]}.{sys.version_info[1]}\n")
    raise SystemExit(2)

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))

import opcoes as ajustes  # noqa: E402
import sentidos as universais  # noqa: E402
from comunidade import Comunidade  # noqa: E402
from motor.arbitragem import Pedido, Vaga  # noqa: E402
from motor.caminho import CANAIS as CANAIS_DO_JOGO  # noqa: E402
from motor.conta import ContaDoMinuto  # noqa: E402
from motor.laco import REGRA_DO_TESTE, Motor  # noqa: E402
from motor.laco import rodar as rodar_o_laco  # noqa: E402
from motor.saida import Saida  # noqa: E402
from receita import estilos  # noqa: E402
from receita.biblioteca import (  # noqa: E402
    ARQUIVO_DE_ANTES,
    PELO_JOGO,
    SUA_SEMPRE,
    UNIVERSAL_SEMPRE,
    Biblioteca,
    Escolhida,
)
from receita.formato import CANAIS as CANAIS_DA_RECEITA  # noqa: E402
from receita.formato import Receita, ReceitaRecusada, ler_receita, receita_vazia  # noqa: E402

ARQUIVO_DA_RECEITA = ARQUIVO_DE_ANTES
ARQUIVO_DO_UNIVERSAL = AQUI / "receitas" / "universal.json"
ARQUIVO_DA_COMPLEMENTAR = AQUI / "receitas" / "complementar.json"
NATIVO_CONFIRMADO = "confirmado"
NATIVO_PROCURANDO = "procurando"
AGINDO, DESLIGADA, EM_ESPERA = "agindo", "desligada", "em_espera"
PASTA_DAS_ESTUDADAS = AQUI / "receitas" / "estudadas"
ARQUIVO_DAS_OPCOES = ajustes.ARQUIVO_DAS_OPCOES
OPCAO_DA_RECEITA = "receita"
RELE_AS_OPCOES_S = 0.5
RESUMO_A_CADA_S = 60.0
RELE_OS_CONTROLES_S = 5.0
PUBLICA_O_CLIMA_S = 0.5
PRAZO_DO_PEDIDO_S = 10.0
TOPICOS_DA_PORTA = (
    "conexao", "perfil.jogo", "jogo.vibracao", "jogo.gatilho", "jogo.haptica", "entradas",  # (noqa-acento)
    "botoes", "movimento", "jogo.som", "microfone.nivel", "jogo.tela", "jogo.identidade",
    "jogo.memoria", "jogo.estilo",
)
TETO_DAS_LINHAS = 6
TETO_DO_ROTULO = 20
TETO_DO_EFEITO = 30
TETO_DO_VALOR = 40
TETO_DOS_PRESENTES = 32
PRESENTE_DA_MEMORIA = "le_a_memoria"
PREFIXO_DO_CANAL = "canal."
NOMES_DOS_SENTIDOS = (
    (("sentido.som", "jogo.som"), "som"),
    (("sentido.rumble", "jogo.vibracao"), "vibração"),
    (("jogo.haptica",), "vibração fina"),
    (("sentido.microfone", "microfone.nivel"), "microfone"),
    (("sentido.quietude",), "parado"),
    (("movimento",), "movimento"),
    (("sentido.tela", "jogo.tela"), "tela"),
    (("sentido.golpe",), "golpe"),
    (("entradas", "botoes"), "botões"),
    (("jogo.gatilho",), "gatilhos"),
    (("jogo.memoria",), "memória"),
)
ROTULOS_DOS_CANAIS = {
    "haptica": "Vibração fina", "motor": "Motores", "gatilho": "Gatilhos", "luz": "Barra de luz",
    "leds": "Luzes de jogador", "som": "Alto-falante", "mira": "Peso da mira",
}
ESPERA_A_MEMORIA = "Desligada"
TELA_VENDO = "Vendo"
TELA_SEM_O_PEDIDO = "Este Hefesto não lê"
TELA_RECUSADA = "Recusada"
METODO_DESCONHECIDO = -32601
ESPERA_O_FIM_DA_TELA_S = 1.0
ESPERA_O_TESTE_S = 0.7
TETO_DO_MOTIVO = 120
ESCRITAS_DO_CANAL = {
    "motor": frozenset({"vibracao"}), "haptica": frozenset({"haptica", "vibracao"}),
    "gatilho": frozenset({"gatilho"}), "som": frozenset({"som"}), "luz": frozenset({"luz"}),
    "leds": frozenset({"leds"}), "mira": frozenset({"mira"}),
}
RECUSA_RECENTE_S = 5.0
CALADO_SEM_INTENSIDADE = "A intensidade está em zero"
CALADO_SEM_QUEM_SINTA = "Nenhum controle sente os efeitos"
CALADO_SEM_CONTROLE = "Nenhum controle conectado"
TETO_DA_FRASE = 120
LEITURA_NAO_USA = "Este ajuste não usa"
LEITURA_FORA = "Este Hefesto não entrega"
PASSO_DO_MEDIDOR = 5
MEIA_VIDA_DA_LEITURA_S = 0.6
FONTES_DA_LEITURA: dict[str, tuple[str, ...]] = {
    "sentido_som": ("jogo.som",), "sentido_vibracao": ("jogo.vibracao", "jogo.haptica"),
    "sentido_microfone": ("microfone.nivel",), "sentido_golpe": ("entradas",),
    "sentido_parado": (),
}
OPCAO_DO_SENTIDO = {"som": "sentido_som", "vibração": "sentido_vibracao",
                    "vibração fina": "sentido_vibracao", "microfone": "sentido_microfone",
                    "parado": "sentido_parado", "golpe": "sentido_golpe"}
TENSOES = ("Calma", "Atenta", "Tensa", "Pânico")
MOTIVO_CALADO = "o controle está desligado na extensão"
MOTIVO_SEM_O_EFEITO = "a receita de agora não tem este efeito"
MOTIVO_DESLIGADO = "o efeito está desligado na janela"
MOTIVO_SEM_FORCA = "a força deste controle está em zero"
MOTIVO_SEM_IMPACTO = "o impacto nos gatilhos está desligado neste controle"
MOTIVO_CEDEU = "o jogo vibra mais forte neste controle agora"
MOTIVO_NAO_CHEGOU = "o efeito não chegou a este controle"
MOTIVO_TETO = "o teto de efeitos deste controle está cheio"
CAMINHO_POR_CANAL = (
    ("motor", "jogo.vibracao"), ("haptica", "jogo.vibracao"), ("haptica", "jogo.haptica"),
    ("gatilho", "jogo.gatilho"),
)


def diario(frase: str) -> None:
    print(frase, file=sys.stderr, flush=True)


class RecusaDaPorta(RuntimeError):

    def __init__(self, mensagem: str, codigo: int | None = None, dados: Any = None) -> None:
        super().__init__(mensagem)
        self.codigo = codigo
        self.dados = dados


class Porta:

    def __init__(self, leitor: asyncio.StreamReader, escritor: asyncio.StreamWriter) -> None:
        self._leitor = leitor
        self._escritor = escritor
        self._proximo = 0
        self._esperando: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self.eventos: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.fechada = False
        self._lendo = asyncio.create_task(self._ler())

    @classmethod
    async def abrir(cls, caminho: str) -> Porta:
        leitor, escritor = await asyncio.open_unix_connection(caminho, limit=1 << 20)
        return cls(leitor, escritor)

    async def _ler(self) -> None:
        try:
            while True:
                try:
                    linha = await self._leitor.readline()
                except ValueError:
                    continue
                if not linha:
                    break
                try:
                    mensagem = json.loads(linha)
                except ValueError:
                    continue
                if not isinstance(mensagem, dict):
                    continue
                ident = mensagem.get("id")
                espera = self._esperando.pop(ident, None) if isinstance(ident, int) else None
                if espera is not None and not espera.done():
                    espera.set_result(mensagem)
                elif "method" in mensagem:
                    await self.eventos.put(mensagem)
        except ConnectionError:
            pass
        finally:
            self.fechada = True
            for espera in self._esperando.values():
                if not espera.done():
                    espera.set_exception(ConnectionError("a porta fechou"))
            self.eventos.put_nowait({"method": "porta.fechou"})

    async def pedir(self, metodo: str, params: dict[str, Any]) -> dict[str, Any]:
        if self.fechada:
            raise ConnectionError("a porta fechou")
        self._proximo += 1
        ident = self._proximo
        espera: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._esperando[ident] = espera
        linha = {"jsonrpc": "2.0", "id": ident, "method": metodo, "params": params}
        try:
            self._escritor.write(json.dumps(linha).encode() + b"\n")
            await self._escritor.drain()
            resposta = await asyncio.wait_for(espera, PRAZO_DO_PEDIDO_S)
        finally:
            self._esperando.pop(ident, None)
        if "error" in resposta:
            erro = resposta["error"] if isinstance(resposta["error"], dict) else {}
            codigo = erro.get("code")
            raise RecusaDaPorta(str(erro.get("message", "recusado")),
                                codigo if isinstance(codigo, int) else None, erro.get("data"))
        resultado: dict[str, Any] = resposta.get("result") or {}
        return resultado

    def fechar(self) -> None:
        self._lendo.cancel()
        self._escritor.close()


def tarefa_de_fundo(nome: str, corpo: Coroutine[Any, Any, Any],
                    ao_cair: Callable[[str, BaseException], None]) -> asyncio.Task[Any]:
    tarefa = asyncio.create_task(corpo, name=nome)

    def terminou(feita: asyncio.Task[Any]) -> None:
        erro = None if feita.cancelled() else feita.exception()
        if erro is not None:
            ao_cair(nome, erro)

    tarefa.add_done_callback(terminou)
    return tarefa


def _cair_no_diario(nome: str, erro: BaseException) -> None:
    diario(f"a tarefa {nome} caiu:\n" + "".join(
        traceback.format_exception(type(erro), erro, erro.__traceback__)))


def carregar_o_universal(arquivo: Path = ARQUIVO_DO_UNIVERSAL) -> Receita:
    try:
        return replace(ler_receita(arquivo.read_bytes()), universal=True)
    except (OSError, ReceitaRecusada) as exc:
        diario(f"o universal {arquivo} não se leu; nada toca:\n{exc}")
        return receita_vazia()


def carregar_a_complementar(arquivo: Path = ARQUIVO_DA_COMPLEMENTAR) -> Receita | None:
    try:
        return replace(ler_receita(arquivo.read_bytes()), universal=True)
    except (OSError, ReceitaRecusada) as exc:
        diario(f"a complementar {arquivo} não se leu; o jogo nativo fica com o universal:\n{exc}")
        return None


def _lidos(receita: Receita) -> set[str]:
    return universais.origens(s["de"] for s in receita.secao("sentidos").values())


def topicos_do_caminho(receita: Receita) -> set[str]:
    canais = {e["canal"] for e in receita.secao("efeitos").values()}
    topicos = {t for canal, t in CAMINHO_POR_CANAL if canal in canais}
    return topicos | ({"jogo.identidade"} if canais & set(CANAIS_DO_JOGO) else set())


def topicos_da_receita(receita: Receita) -> list[str]:
    pedidos = _lidos(receita) | topicos_do_caminho(receita) | {"conexao"}  # (noqa-acento)
    return [t for t in TOPICOS_DA_PORTA if t in pedidos]


def topicos_assinados(receita: Receita, opcoes: dict[str, Any] | None = None) -> list[str]:
    pedidos = set(topicos_da_receita(receita)) | {"perfil.jogo", "jogo.estilo"}
    return [t for t in TOPICOS_DA_PORTA if t in pedidos and ajustes.topico_ligado(t, opcoes)]


def presentes_da_receita(receita: Receita) -> list[str]:
    canais = {e["canal"] for e in receita.secao("efeitos").values()}
    nomes = [*receita.secao("entradas"),
             *(f"{PREFIXO_DO_CANAL}{c}" for c in CANAIS_DA_RECEITA if c in canais)]
    return [n for n in dict.fromkeys(nomes) if n.strip() and len(n) <= 40][:TETO_DOS_PRESENTES]


def nome_do_sentido(de: str) -> str | None:
    return next((nome for topicos, nome in NOMES_DOS_SENTIDOS if de in topicos), None)


def lista_curta(nomes: list[str], teto: int = TETO_DO_VALOR) -> str:
    for cabem in range(len(nomes), -1, -1):
        resto = len(nomes) - cabem
        texto = ", ".join([*nomes[:cabem], *([f"+{resto}"] if resto else [])])
        if len(texto) <= teto:
            return texto[:1].upper() + texto[1:]
    return f"+{len(nomes)}"


def escolha_da_receita(opcoes: dict[str, Any]) -> str:
    if ajustes.sempre_o_universal(opcoes):
        return UNIVERSAL_SEMPRE
    return SUA_SEMPRE if ajustes.sua_receita(opcoes) else PELO_JOGO


def pasta_da_pessoa(dados: Path | None) -> Path | None:
    opcoes = os.environ.get("HEFESTO_MOD_OPCOES")
    return Path(opcoes).parent if opcoes else dados


def tensao_da_cena(clima: int, limiar: int) -> str:
    if clima < limiar / 2:
        return TENSOES[0]
    if clima < limiar:
        return TENSOES[1]
    return TENSOES[3] if clima >= max(limiar + 3, 9) else TENSOES[2]


def _fracao(valor: Any, escala: float = 1.0) -> float | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return min(1.0, max(0.0, float(valor) / escala))


def intensidade_do_evento(topico: str, dados: dict[str, Any]) -> float | None:
    if topico == "jogo.som":
        return _fracao(dados.get("energia"))
    if topico == "microfone.nivel":
        return 0.0 if dados.get("mudo") is True else _fracao(dados.get("nivel"))
    if topico == "jogo.vibracao":
        pares = [_fracao(v, 255) for v in dados.get("pedido") or ()]
        return max((v for v in pares if v is not None), default=None)
    if topico == "jogo.haptica":
        lados = [_fracao(v) for v in dados.get("intensidade") or ()]
        return max((v for v in lados if v is not None), default=None)
    if topico == "entradas":
        gatilhos = [_fracao(dados.get(g), 255) for g in ("l2", "r2")]
        return max((v for v in gatilhos if v is not None), default=None)
    return None


def com_maiuscula(frase: str) -> str:
    return frase[:1].upper() + frase[1:]


def nome_do_efeito(receita: Receita, efeito: str) -> str:
    entrada = receita.secao("entradas").get(efeito, {})
    rotulo = entrada.get("rotulo") if isinstance(entrada, dict) else None
    if isinstance(rotulo, str) and rotulo.strip():
        return rotulo.strip()
    canal = receita.secao("efeitos").get(efeito, {}).get("canal")
    return ROTULOS_DOS_CANAIS.get(str(canal), efeito)


def rotulo_do_efeito(receita: Receita, efeito: str) -> str | None:
    entradas = receita.secao("entradas")
    tipo = receita.secao("efeitos").get(efeito, {}).get("tipo")
    de_tipo = tipo[1:] if isinstance(tipo, str) and tipo.startswith("$") else None
    for nome in (efeito, de_tipo):
        entrada = entradas.get(nome, {}) if nome else {}
        rotulo = entrada.get("rotulo") if isinstance(entrada, dict) else None
        if isinstance(rotulo, str) and rotulo.strip() and rotulo.strip().isprintable():
            return rotulo.strip()[:TETO_DO_EFEITO]
    return None


class Teste:

    def __init__(self, efeitos: set[str], canais: set[str], alvos: list[str],
                 nomes: dict[str, str] | None = None) -> None:
        self.nomes = dict(nomes or {})
        self.efeitos = frozenset(efeitos)
        self.escritas = frozenset().union(*(ESCRITAS_DO_CANAL.get(c, frozenset({c}))
                                            for c in canais))
        self.alvos = list(dict.fromkeys(alvos))
        self.veredito: dict[str, tuple[bool, str | None]] = {}
        self.vistos: set[str] = set()
        self.adiados: set[str] = set()
        self.com_pedido: set[str] = set()
        self.tiques = 0
        self.pronto = asyncio.Event()

    def decidir(self, uniq: str, tocou: bool, motivo: str | None = None) -> None:
        if uniq in self.alvos and uniq not in self.veredito:
            self.veredito[uniq] = (tocou, None if tocou else (motivo or "")[:TETO_DO_MOTIVO])
        if all(u in self.veredito for u in self.alvos):
            self.pronto.set()

    def _do_teste(self, pedidos: dict[Vaga, Pedido], uniq: str) -> bool:
        return any(p.uniq == uniq and p.regra == REGRA_DO_TESTE and p.efeito in self.efeitos
                   and p.forca > 0 for p in pedidos.values())

    def ver(self, vencedores: dict[Vaga, Pedido], cedidos: dict[Vaga, Pedido],
            aceitas: list[tuple[str, str]], frases: list[tuple[str, str, str]],
            adiadas: list[tuple[str, str]]) -> None:
        self.tiques += 1
        for uniq in [u for u in self.alvos if u not in self.veredito]:
            if self._do_teste(cedidos, uniq) or self._do_teste(vencedores, uniq):
                self.com_pedido.add(uniq)
            if self._do_teste(cedidos, uniq) and not self._do_teste(vencedores, uniq):
                self.decidir(uniq, False, MOTIVO_CEDEU)
                continue
            if not self._do_teste(vencedores, uniq):
                continue
            frase = next((f for u, c, f in frases if u == uniq and c in self.escritas), None)
            if frase is not None:
                self.decidir(uniq, False, frase)
            elif any(u == uniq and c in self.escritas for u, c in aceitas):
                self.decidir(uniq, True)
            elif any(u == uniq and c in self.escritas for u, c in adiadas):
                self.adiados.add(uniq)
            else:
                self.vistos.add(uniq)

    def fechar(self) -> list[dict[str, Any]]:
        for uniq in self.alvos:
            motivo = (MOTIVO_TETO if uniq in self.adiados
                      else MOTIVO_DESLIGADO if self.tiques and uniq not in self.com_pedido
                      else MOTIVO_NAO_CHEGOU)
            self.decidir(uniq, uniq in self.vistos and uniq not in self.adiados, motivo)
        return [{"uniq": u, **({"nome": self.nomes[u]} if u in self.nomes else {}),
                 "tocou": self.veredito[u][0], "motivo": self.veredito[u][1]}
                for u in self.alvos]


class SaidaQueAnota(Saida):

    def __init__(self, *args: Any, anotar: Callable[[dict[Vaga, Pedido]], None],
                 contar: Callable[[dict[Vaga, Pedido]], None] | None = None,
                 **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._anotar = anotar
        self._contar = contar or (lambda _vencedores: None)

    async def aplicar(self, t_ms: float, vencedores: dict[Vaga, Pedido]) -> None:
        self._anotar(vencedores)
        await super().aplicar(t_ms, vencedores)
        self._contar(vencedores)


def ler_as_opcoes(dados: Path | None) -> dict[str, Any]:
    if dados is None:
        return {}
    try:
        lidas = json.loads((dados / ARQUIVO_DAS_OPCOES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return lidas if isinstance(lidas, dict) else {}


def topicos_fora_da_porta(receita: Receita) -> list[str]:
       # (noqa-acento)
    return sorted(_lidos(receita) - set(TOPICOS_DA_PORTA))


async def em_fio_solto(trabalho: Callable[..., Any], *args: Any) -> Any:
    laco = asyncio.get_running_loop()
    feito: asyncio.Future[Any] = laco.create_future()

    def entregar(resultado: Any, erro: BaseException | None) -> None:
        if feito.done():
            return
        if erro is None:
            feito.set_result(resultado)
        else:
            feito.set_exception(erro)

    def correr() -> None:
        resultado: Any = None
        erro: BaseException | None = RuntimeError(f"{trabalho!r} caiu")
        try:
            resultado, erro = trabalho(*args), None
        finally:
            with contextlib.suppress(RuntimeError):
                laco.call_soon_threadsafe(entregar, resultado, erro)

    threading.Thread(target=correr, name="imersao-rede", daemon=True).start()
    return await feito


class Extensao:

    def __init__(self, porta: Porta, receita: Receita | Escolhida,
                 biblioteca: Biblioteca | None = None, dados: Path | None = None,
                 comunidade: Comunidade | None = None) -> None:
        self.porta = porta
        self.escolhida = receita if isinstance(receita, Escolhida) else Escolhida(
            receita, "universal" if receita.universal else "sua")
        self.receita = self.escolhida.receita
        self.biblioteca = biblioteca
        self.importada_vista = biblioteca.marca_da_importada() if biblioteca else None
        self.dados = dados
        self.jogo: str | None = None
        self.nativo_de: str | None = None
        self.nativo_dito: tuple[str | None, str | None] = (None, None)
        self.vendo = False
        self.tela: str | None = None
        self.opcoes = ajustes.com_a_tela(ler_as_opcoes(dados), self.vendo)
        self.motor = Motor(self.receita, self.opcoes)
        self.saida = SaidaQueAnota(porta.pedir, diario, self.motor.recusado,
                                   self.motor.pelo_motor, anotar=self.anotar,
                                   contar=self.contar)
        self.conta = ContaDoMinuto()
        self.assinados: set[str] = set()
        self._assinado_com: dict[str, dict[str, Any]] = {}
        self._recusas_ditas: set[tuple[tuple[str, ...], str]] = set()
        self.comunidade = comunidade
        self.procurando: asyncio.Task[dict[str, Any]] | None = None
        self.memoria_vale = False
        self.relogio: Callable[[], float] = time.time
        self.ultimo_efeito: tuple[str, float] | None = None
        self._inicio_do_ultimo = float("-inf")
        self.controles: list[dict[str, Any]] = []
        self.calados = ajustes.controles_calados(dados)
        self.sem_impacto = ajustes.controles_calados(dados, ajustes.SEM_IMPACTO)
        self.niveis = ajustes.niveis_dos_controles(dados)
        self.ultimo_estado: dict[str, Any] | None = None
        self.estilo_do_jogo: str | None = None
        self.estilo_dito = False
        self.preset: str | None = None
        self.aplicar_o_estilo()
        self.saida.pedidos_do_corpo = self.pedidos_do_corpo
        self.saida.pedidos_do_alto_falante = self.pedidos_do_alto_falante
        self.saida.nome_do_efeito = lambda efeito: rotulo_do_efeito(self.receita, efeito)
        self.testes: list[Teste] = []
        self.respondendo: set[asyncio.Task[None]] = set()
        self.ao_cair: Callable[[str, BaseException], None] = _cair_no_diario
        self.em_cena = False
        self.do_jogo: Escolhida | None = None
        self.nome_do_jogo: str | None = None
        self.recusado_em: dict[str, tuple[str, float]] = {}
        self.tocou_em: dict[str, float] = {}
        self.ouvido: dict[str, tuple[float, float]] = {}

    @property
    def escolha(self) -> str:
        return escolha_da_receita(self.opcoes)

    async def assinar(self) -> None:
        querem = topicos_assinados(self.receita, self.opcoes)
        if self.vendo and ajustes.TOPICO_DA_TELA not in querem:
            querem.append(ajustes.TOPICO_DA_TELA)
        pedidos = {t: self.receita.pedido_do_topico(t) for t in querem}
        sobram = sorted({t for t in self.assinados if t not in pedidos}
                        | {t for t in querem if t in self.assinados
                           and self._assinado_com.get(t) != pedidos[t]})
        if sobram:
            await self.porta.pedir("eventos.desassinar", {"topicos": sobram})
            self.assinados -= set(sobram)
            for topico in sobram:
                self._assinado_com.pop(topico, None)
        faltam = [t for t in querem if t not in self.assinados]
        await self._assinar([t for t in faltam if not pedidos[t]], {})
        for topico in (t for t in faltam if pedidos[t]):
            await self._assinar([topico], pedidos[topico])

    async def _assinar(self, topicos: list[str], extra: dict[str, Any]) -> None:
        if not topicos:
            return
        try:
            await self.porta.pedir("eventos.assinar", {"topicos": topicos, **extra})
        except RecusaDaPorta as exc:
            marca = (tuple(topicos), str(exc))
            if marca not in self._recusas_ditas:
                self._recusas_ditas.add(marca)
                diario(f"a porta recusou a assinatura de {', '.join(topicos)}: {exc}")
            return
        self.assinados |= set(topicos)
        self._assinado_com.update(dict.fromkeys(topicos, extra))

    async def procurar(self) -> dict[str, Any]:
        if self.comunidade is None:
            return {"tipo": "erro", "frase": "sem a pasta de dados da extensão"}
        resultado = await em_fio_solto(self.comunidade.procurar, self.jogo)
        if resultado.get("tipo") != "procurado":
            diario(f"as receitas da comunidade não vieram: "
                   f"{resultado.get('detalhe') or resultado.get('frase')}")
        await self.escolher()
        resultado.pop("detalhe", None)
        if resultado.get("memoria"):
            resultado["memoria_ligada"] = self.memoria_vale
        return {**resultado, "origem": self.escolhida.rotulo}

    def _importada_mudou(self) -> bool:
        return (self.biblioteca is not None
                and self.biblioteca.marca_da_importada() != self.importada_vista)

    def _sem_busca(self) -> bool:
        if self.escolha == UNIVERSAL_SEMPRE:
            return True
        return (self.escolha == SUA_SEMPRE and self.biblioteca is not None
                and self.biblioteca.da_importada() is not None)

    def procurar_em_fundo(self) -> None:
        if self.comunidade is None or self._sem_busca():
            return
        if self.procurando is None or self.procurando.done():
            self.procurando = tarefa_de_fundo(
                "procurando", self._procurar_ate_o_jogo_de_agora(), self.ao_cair)

    async def _procurar_ate_o_jogo_de_agora(self) -> dict[str, Any]:
        while True:
            buscado = self.jogo
            resultado = await self.procurar()
            if self.jogo is None or self.jogo == buscado or self._sem_busca():
                return resultado

    def anotar(self, vencedores: dict[Vaga, Pedido]) -> None:
        tocando = [p for p in vencedores.values() if p.forca > 0]
        if not tocando:
            return
        novo = max(tocando, key=lambda p: p.inicio_ms)
        if novo.inicio_ms > self._inicio_do_ultimo:
            self._inicio_do_ultimo = novo.inicio_ms
            self.ultimo_efeito = (nome_do_efeito(self.receita, novo.efeito), self.relogio())

    def contar(self, vencedores: dict[Vaga, Pedido]) -> None:
        aceitas, frases, adiadas = self.saida.tirar_os_desfechos()
        agora = self.relogio()
        for uniq, _canal in aceitas:
            self.tocou_em[uniq] = agora
        for uniq, _canal, frase in frases:
            self.recusado_em[uniq] = (frase, agora)
        for teste in self.testes:
            teste.ver(vencedores, self.motor.cedidos, aceitas, frases, adiadas)
        self.conta.tique(vencedores, self.motor.cedidos, self.saida.tirar_as_recusas(),
                         self.jogo is not None)
        for uniq, parte in self.saida.tirar_os_corpos():
            self.conta.tocados[(uniq, parte)] += 1
            self.tocou_em[uniq] = agora

    def pedidos_do_corpo(self) -> dict[str, dict[str, Any]]:
        pedidos: dict[str, dict[str, Any]] = {}
        for ident, controle in self._por_id():
            if ident in self.calados:
                continue
            forca = ajustes.nivel(self.niveis, ajustes.CONTROLE_DA_FORCA, ident) / 100
            if pedido := ajustes.pedido_do_corpo(self.motor.opcoes, forca, self._sem_no_corpo()):
                pedidos[controle["uniq"]] = pedido
        return pedidos

    def pedidos_do_alto_falante(self) -> dict[str, dict[str, Any]]:
        if not self.receita.universal:
            return {}
        pedidos: dict[str, dict[str, Any]] = {}
        for ident, controle in self._por_id():
            if ident in self.calados:
                continue
            volume = ajustes.nivel(self.niveis, ajustes.CONTROLE_DO_VOLUME, ident) / 100
            if pedido := ajustes.pedido_do_alto_falante(self.motor.opcoes, volume):
                pedidos[controle["uniq"]] = pedido
        return pedidos

    def _sem_no_corpo(self) -> frozenset[str]:
        if self.escolhida.origem == "complementar":
            return self.motor.sem_do_estilo | {ajustes.SOM_NO_CORPO}
        return self.motor.sem_do_estilo

    def presentes(self) -> list[str]:
        sem = self._sem_no_corpo()
        corpo = [n for n in (ajustes.SOM_NO_CORPO, ajustes.GATILHOS_QUE_VIBRAM) if n not in sem]
        memoria = [PRESENTE_DA_MEMORIA] if self._le_a_memoria() or self.memoria_vale else []
        estilo = self.estilo_do_gatilho()
        nomes = [*memoria, *corpo, *(ajustes.gatilho_do_estilo(n, estilo)
                                     if n in ajustes.LADOS_DO_IMPACTO else n
                                     for n in presentes_da_receita(self.receita))]
        return list(dict.fromkeys(nomes))[:TETO_DOS_PRESENTES]

    def fechar_o_minuto(self) -> None:
        nomes = {c["uniq"]: ajustes.nome_do_controle(c, n)
                 for n, c in enumerate(self.controles, 1)}
        hora = time.strftime("%H:%M", time.localtime(self.relogio()))
        if (linha := self.conta.fechar(hora, nomes)) is not None:
            diario(linha)

    def _le_a_memoria(self) -> bool:
        return any(s["de"] == "jogo.memoria" for s in self.receita.secao("sentidos").values())

    def sentidos_lendo(self) -> list[str]:
        calados = ajustes.topicos_calados(self.opcoes)
        lendo: set[str] = set()
        for sentido in self.receita.secao("sentidos").values():
            de = sentido["de"]
            nome = nome_do_sentido(de)
            if (nome is None or de in calados
                    or not universais.origens([de]) & self.assinados
                    or (de == "jogo.memoria" and not self.memoria_vale)):
                continue
            lendo.add(nome)
        return [nome for _, nome in NOMES_DOS_SENTIDOS if nome in lendo]

    def _sentem(self) -> list[tuple[str, str]]:
        return [(ajustes.nome_do_controle(c, n), c["uniq"])
                for n, (ident, c) in enumerate(self._por_id(), 1) if ident not in self.calados]

    def _recusa_de_agora(self, uniq: str) -> str | None:
        recusa = self.recusado_em.get(uniq)
        if recusa is None:
            return None
        frase, quando = recusa
        recente = self.relogio() - quando <= RECUSA_RECENTE_S
        return frase if recente and self.tocou_em.get(uniq, float("-inf")) < quando else None

    def situacao(self) -> dict[str, Any]:
        if not self.em_cena and self.jogo is None:
            return {"estado": "esperando", "frase": None}
        calado = None
        sentem = self._sentem()
        recusas = [(nome, frase) for nome, uniq in sentem
                   if (frase := self._recusa_de_agora(uniq)) is not None]
        if ajustes.forca(self.motor.opcoes) <= 0:
            calado = CALADO_SEM_INTENSIDADE
        elif not self.controles:
            calado = CALADO_SEM_CONTROLE
        elif not sentem:
            calado = CALADO_SEM_QUEM_SINTA
        elif len(recusas) == len(sentem):
            frases = list(dict.fromkeys(f for _n, f in recusas))
            calado = (com_maiuscula(frases[0]) if len(frases) == 1
                      else f"{recusas[0][0]}: {recusas[0][1]}")
        if calado is not None:
            return {"estado": "calado", "frase": calado[:TETO_DA_FRASE]}
        nome = (self.nome_do_jogo or "")[:TETO_DA_FRASE]
        return {"estado": "tocando", "frase": nome or None}

    def leituras(self) -> list[dict[str, Any]]:
        sentidos = self.receita.secao("sentidos")
        lendo = set(self.sentidos_lendo())
        saida: list[dict[str, Any]] = []
        for ident, (_topicos, padrao) in ajustes.SENTIDOS.items():
            if ident == ajustes.SENTIDO_DA_TELA:
                saida.append(self._leitura_da_tela())
                continue
            nomes = {nome for nome, opcao in OPCAO_DO_SENTIDO.items() if opcao == ident}
            lidos = [n for n, s in sentidos.items() if nome_do_sentido(s["de"]) in nomes]
            if not ajustes.ligado(self.opcoes, ident, padrao):
                saida.append({"opcao": ident, "nivel": 0})
            elif not lidos:
                saida.append({"opcao": ident, "nivel": 0, "frase": LEITURA_NAO_USA, "cego": True})
            elif not nomes & lendo:
                saida.append({"opcao": ident, "nivel": 0, "frase": LEITURA_FORA, "cego": True})
            elif not FONTES_DA_LEITURA.get(ident):
                saida.append({"opcao": ident})
            else:
                saida.append({"opcao": ident, "nivel": self._ouvido_agora(FONTES_DA_LEITURA[ident])})
        return saida

    def _leitura_da_tela(self) -> dict[str, Any]:
        if self.tela in (TELA_SEM_O_PEDIDO, TELA_RECUSADA):
            return {"opcao": ajustes.SENTIDO_DA_TELA, "nivel": 0, "frase": self.tela, "cego": True}
        return {"opcao": ajustes.SENTIDO_DA_TELA, "nivel": 100 if self.vendo else 0}

    def _ouvido_agora(self, topicos: tuple[str, ...]) -> int:
        agora = self.relogio()
        bruto = max((forca * 0.5 ** (max(0.0, agora - quando) / MEIA_VIDA_DA_LEITURA_S)
                     for t in topicos if t in self.ouvido
                     for forca, quando in [self.ouvido[t]]), default=0.0)
        return round(bruto * 100 / PASSO_DO_MEDIDOR) * PASSO_DO_MEDIDOR

    def ouvir(self, topico: str, dados: dict[str, Any]) -> None:
        forca = intensidade_do_evento(topico, dados)
        if forca is None:
            return
        agora = self.relogio()
        antes = self._ouvido_agora((topico,)) / 100 if topico in self.ouvido else 0.0
        self.ouvido[topico] = (max(forca, antes), agora)

    def linhas(self) -> list[dict[str, str]]:
        linhas: list[dict[str, str]] = []
        if self.preset is not None and self.receita.universal:
            linhas.append({"rotulo": "Estilo", "valor": self.preset})
        linhas.append({"rotulo": "Ajuste", "valor": self.escolhida.rotulo})
        if self.do_jogo is not None:
            linhas.append({"rotulo": "Ajuste do jogo", "valor": self.do_jogo.nome[:TETO_DO_VALOR]})
        sentem = self._sentem()
        if sentem:
            linhas.append({"rotulo": "Sentem", "valor": lista_curta([n for n, _u in sentem])})
        fora = [n for n, u in sentem if self._recusa_de_agora(u) is not None]
        if fora and len(fora) < len(sentem):
            linhas.append({"rotulo": "Não recebe", "valor": lista_curta(fora)})
        limiar = self.motor.limiar_do_clima()
        if self.preset == estilos.TERROR and limiar is not None and self.jogo is not None:
            linhas.append({"rotulo": "Tensão da cena",
                           "valor": tensao_da_cena(self.motor.clima(), limiar)})
        if self.jogo is not None and self._le_a_memoria() and not self.memoria_vale:
            linhas.append({"rotulo": "Memória", "valor": ESPERA_A_MEMORIA})
        if self.tela is not None:
            linhas.append({"rotulo": "Tela", "valor": self.tela})
        return linhas[:TETO_DAS_LINHAS]

    def _estado(self) -> dict[str, Any]:
        limiar = self.motor.limiar_do_clima()
        return {"ligado": True, "nivel": self.motor.clima(), "perfil": self.escolhida.rotulo,
                "aparelhos": self.aparelhos(), "conexoes": [],  # (noqa-acento)
                "linhas": self.linhas(), "presentes": self.presentes(),
                "situacao": self.situacao(), "leituras": self.leituras(),
                "trilhas": self.trilhas(),
                **({"limiar": limiar} if limiar is not None else {})}

    def trilhas(self) -> dict[str, str]:
        chave, dito = self.nativo_dito
        dito = dito if self.jogo is not None and chave == self.jogo else None
        if dito == NATIVO_CONFIRMADO and self.escolhida.origem == "complementar":
            jogo = AGINDO
        else:
            jogo = EM_ESPERA if dito == NATIVO_PROCURANDO else DESLIGADA
        le = self._le_a_memoria()
        memoria = (AGINDO if self.memoria_vale else EM_ESPERA) if le else DESLIGADA
        universal = EM_ESPERA if AGINDO in (jogo, memoria) else AGINDO
        return {"jogo": jogo, "memoria": memoria, "universal": universal}

    async def publicar_o_estado(self) -> None:
        estado = self._estado()
        with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
            await self.porta.pedir("acessorios.estado", estado)
            self.ultimo_estado = estado

    async def publicar_se_mudou(self) -> None:
        if self.ultimo_estado is not None and self._estado() != self.ultimo_estado:
            await self.publicar_o_estado()

    def _por_id(self) -> list[tuple[str, dict[str, Any]]]:
        return [(ajustes.id_do_controle(c.get("jogador"), n), c)
                for n, c in enumerate(self.controles, 1)]

    def aparelhos(self) -> list[dict[str, Any]]:
        return [{"id": ident, "nome": ajustes.nome_na_janela(c, n),
                 **ajustes.jogador_do_cartao(c),
                 "ligado": ident not in self.calados,
                 "controles": ajustes.controles_do_cartao(self.niveis, ident,
                                                          ident not in self.sem_impacto)}
                for n, (ident, c) in enumerate(self._por_id(), 1)]

    def _calar(self) -> None:
        por_id = self._por_id()
        self.motor.calar({c["uniq"] for ident, c in por_id if ident in self.calados})
        self.motor.calar_o_gatilho({c["uniq"] for ident, c in por_id if ident in self.sem_impacto})
        self.motor.nivelar({c["uniq"]: (
            ajustes.nivel(self.niveis, ajustes.CONTROLE_DA_FORCA, ident) / 100,
            ajustes.nivel(self.niveis, ajustes.CONTROLE_DO_VOLUME, ident) / 100)
            for ident, c in por_id})

    def _guardar_os_controles(self) -> None:
        if self.dados is not None:
            with contextlib.suppress(OSError):
                ajustes.guardar_os_controles(self.dados, self.calados, self.niveis,
                                             self.sem_impacto)

    async def nivelar(self, controle: str, alvo: Any, valor: Any) -> None:
        if not isinstance(alvo, str):
            return
        niveis = ajustes.ajustar_o_nivel(self.niveis, controle, alvo, valor)
        if niveis != self.niveis:
            self.niveis = niveis
            self._guardar_os_controles()
            self._calar()
        await self.publicar_se_mudou()

    async def sentir(self, alvo: Any, valor: Any) -> None:
        if not isinstance(alvo, str) or not isinstance(valor, bool):
            return
        calados = ajustes.sentir(self.calados, alvo, valor)
        if calados != self.calados:
            self.calados = calados
            self._guardar_os_controles()
            self._calar()
        await self.publicar_se_mudou()

    async def impactar(self, alvo: Any, valor: Any) -> None:
        if not isinstance(alvo, str) or not isinstance(valor, bool):
            return
        sem_impacto = ajustes.sentir(self.sem_impacto, alvo, valor)
        if sem_impacto != self.sem_impacto:
            self.sem_impacto = sem_impacto
            self._guardar_os_controles()
            self._calar()
        await self.publicar_se_mudou()

    async def escolher(self) -> None:
        if self.biblioteca is None:
            return
        self.biblioteca.nome_da_importada = ajustes.nome_da_importada(self.opcoes)
        self.importada_vista = self.biblioteca.marca_da_importada()
        self.do_jogo = (self.biblioteca.do_jogo(self.jogo)
                        if self.escolha == UNIVERSAL_SEMPRE else None)
        nova = self.biblioteca.para(self.jogo, self.escolha,
                                    nativo=self.jogo is not None and self.nativo_de == self.jogo)
        if (nova.marca == self.escolhida.marca and nova.nome == self.escolhida.nome
                and nova.receita.dados == self.receita.dados):
            return
        self.escolhida, self.receita = nova, nova.receita
        self._recusas_ditas.clear()
        self.motor.trocar(nova.receita)
        diario(f"vale a receita {nova.arquivo or 'universal'} ({nova.rotulo})")
        if fora := topicos_fora_da_porta(nova.receita):
            diario(f"a porta não entrega {', '.join(fora)}: os sentidos desses tópicos ficam parados")
        with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
            await self.assinar()
        await self.publicar_o_estado()

    def testar(self, acao: str) -> Teste:
        alvos = [c["uniq"] for c in self.controles]
        self.saida.recusados = {k: v for k, v in self.saida.recusados.items()
                                if k[0] not in alvos}
        tocados = self.motor.testar(ajustes.TESTES[acao], tipos=self._tipos_do_teste(acao))
        diario(f"teste: {', '.join(tocados)}" if tocados
               else "teste: a receita de agora não tem este efeito")
        efeitos = self.receita.secao("efeitos")
        canais = {str(efeitos[nome]["canal"]) for nome in tocados}
        teste = Teste(set(tocados), canais, alvos, {
            c["uniq"]: ajustes.nome_do_controle(c, n) for n, c in enumerate(self.controles, 1)})
        desligado = (ajustes.forca(self.motor.opcoes) <= 0
                     or canais <= ajustes.canais_calados(self.motor.opcoes))
        for ident, controle in self._por_id():
            uniq = controle["uniq"]
            if ident in self.calados:
                teste.decidir(uniq, False, MOTIVO_CALADO)
            elif not tocados:
                teste.decidir(uniq, False, MOTIVO_SEM_O_EFEITO)
            elif desligado:
                teste.decidir(uniq, False, MOTIVO_DESLIGADO)
            elif canais <= {"gatilho"} and ident in self.sem_impacto:
                teste.decidir(uniq, False, MOTIVO_SEM_IMPACTO)
            elif ajustes.nivel(self.niveis, ajustes.CONTROLE_DA_FORCA, ident) <= 0:
                teste.decidir(uniq, False, MOTIVO_SEM_FORCA)
        return teste

    def _tipos_do_teste(self, acao: str) -> dict[str, Any]:
        if ajustes.TESTES[acao] != ajustes.LADOS_DO_IMPACTO:
            return {}
        return {lado: valor for lado, valor in ajustes.gatilhos_do_estilo(
            self.opcoes, self.estilo_do_gatilho()).items() if valor is not None}

    async def responder_o_teste(self, teste: Teste, para: str) -> None:
        try:
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(teste.pronto.wait(), ESPERA_O_TESTE_S)
        finally:
            self.testes.remove(teste)
        controles = teste.fechar()
        with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
            await self.porta.pedir("extensao.resposta", {"para": para,
                                                         "dados": {"controles": controles}})

    async def ver_a_tela(self) -> None:
        if self.vendo:
            return
        try:
            await self.porta.pedir("tela.ver", self.receita.pedido_do_topico("jogo.tela"))
        except RecusaDaPorta as exc:
            antes = self.tela
            self.tela = TELA_SEM_O_PEDIDO if exc.codigo == METODO_DESCONHECIDO else TELA_RECUSADA
            if self.tela != antes:
                diario(f"tela.ver recusado: {exc}")
            await self.publicar_se_mudou()
            return
        except (RuntimeError, ConnectionError, asyncio.TimeoutError) as exc:
            diario(f"tela.ver sem resposta: {exc}")
            return
        await self._a_tela(True)

    async def parar_de_ver(self) -> None:
        if not self.vendo:
            if self.tela is not None:
                self.tela = None
                await self.publicar_se_mudou()
            return
        with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
            await self.porta.pedir("tela.parar", {})
        await self._a_tela(False)

    async def _a_tela(self, vendo: bool) -> None:
        self.vendo = vendo
        self.tela = TELA_VENDO if vendo else None
        self.opcoes = ajustes.com_a_tela(self.opcoes, vendo)
        self.motor.ajustar(self.opcoes)
        self.aplicar_o_gatilho()
        with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
            await self.assinar()
        await self.publicar_se_mudou()

    def aplicar_o_estilo(self) -> None:
        escolha = self.opcoes.get(estilos.OPCAO, estilos.PELO_JOGO)
        self.aplicar_o_gatilho()
        if not (isinstance(escolha, str) and escolha in estilos.PRESETS) and not self.estilo_dito:
            self.preset = None
            self.motor.estilo()
            return
        self.preset = estilos.preset(escolha, self.estilo_do_jogo)
        self.motor.estilo(*estilos.do_preset(self.preset))

    def estilo_do_gatilho(self) -> str:
        return estilos.preset(self.opcoes.get(estilos.OPCAO), self.estilo_do_jogo)

    def aplicar_o_gatilho(self) -> None:
        for lado, valor in ajustes.gatilhos_do_estilo(self.opcoes,
                                                      self.estilo_do_gatilho()).items():
            if valor is None:
                self.motor.opcoes.pop(lado, None)
            else:
                self.motor.opcoes[lado] = valor
        self.motor.acordar()

    async def reler_as_opcoes(self) -> None:
        antes = (self.escolha, ajustes.nome_da_importada(self.opcoes))
        self.opcoes = ajustes.com_a_tela(ler_as_opcoes(self.dados), self.vendo)
        self.motor.ajustar(self.opcoes)
        self.aplicar_o_estilo()
        if ((self.escolha, ajustes.nome_da_importada(self.opcoes)) != antes
                or self._importada_mudou()):
            await self.escolher()
            if self.jogo is not None:
                self.procurar_em_fundo()
        with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
            await self.assinar()
        await self.publicar_se_mudou()

    async def atualizar_os_controles(self) -> None:
        resposta = await self.porta.pedir("controles.lista", {})
        lista = resposta.get("controles", [])
        self.controles = [c for c in (lista if isinstance(lista, list) else [])
                          if isinstance(c, dict) and isinstance(c.get("uniq"), str)]
        self.motor.controles(self.controles)
        self._calar()
        await self.publicar_se_mudou()

    async def rever_os_controles(self, sempre: bool = False) -> None:
        if sempre or not all(isinstance(c.get("cor"), str) and c["cor"].strip()
                             for c in self.controles):
            with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
                await self.atualizar_os_controles()

    async def ao_evento(self, mensagem: dict[str, Any]) -> bool:
        if mensagem.get("method") == "porta.fechou":
            return False
        params = mensagem.get("params")
        if mensagem.get("method") != "evento" or not isinstance(params, dict):
            return True
        topico, nome = params.get("topico"), params.get("nome")
        dados = params.get("dados")
        if topico == "conexao":  # (noqa-acento)
            with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
                await self.atualizar_os_controles()
        elif topico == "perfil.jogo" and isinstance(dados, dict):
            jogo = dados.get("jogo")
            antes, self.jogo = self.jogo, jogo if isinstance(jogo, str) and jogo else None
            em_cena, perfil = dados.get("em_cena"), dados.get("perfil")
            self.em_cena = em_cena if isinstance(em_cena, bool) else self.jogo is not None
            self.nome_do_jogo = (perfil.strip() if self.em_cena and isinstance(perfil, str)
                                 and perfil.strip() else None)
            if self.vendo and antes is not None and self.jogo != antes:
                await self.parar_de_ver()
            self.memoria_vale = dados.get("memoria") is True
            await self.escolher()
            await self.publicar_se_mudou()
            if self.jogo is not None:
                self.procurar_em_fundo()
        elif topico == "jogo.identidade" and isinstance(dados, dict):
            chave = dados.get("chave")
            nativo_de = (chave if isinstance(chave, str) and chave
                         and dados.get("dualsense_nativo") == NATIVO_CONFIRMADO else None)
            dito = dados.get("dualsense_nativo")
            self.nativo_dito = (chave if isinstance(chave, str) and chave else None,
                                dito if isinstance(dito, str) else None)
            if nativo_de != self.nativo_de:
                self.nativo_de = nativo_de
                await self.escolher()
            await self.publicar_se_mudou()
        elif topico == "jogo.estilo" and isinstance(dados, dict):
            estilo = dados.get("estilo")
            self.estilo_do_jogo = estilo if isinstance(estilo, str) and estilo else None
            self.estilo_dito = True
            self.aplicar_o_estilo()
            await self.publicar_se_mudou()
        elif topico == "extensao.opcao" and isinstance(dados, dict):
            ident, valor = dados.get("id"), dados.get("valor")
            if ident == ajustes.SENTIDO_DA_TELA and isinstance(valor, bool):
                await (self.ver_a_tela() if valor else self.parar_de_ver())
            elif isinstance(ident, str) and isinstance(valor, (bool, int, float, str)):
                self.motor.opcoes[ident] = valor
                if ident == estilos.OPCAO:
                    self.opcoes = {**self.opcoes, ident: valor}
                    self.aplicar_o_estilo()
                    await self.publicar_se_mudou()
        elif (topico == "extensao.acao" and isinstance(dados, dict)
              and dados.get("acao") == ajustes.ACAO_DE_LIGAR):  # (noqa-acento)
            await self.sentir(dados.get("alvo"), dados.get("valor"))
        elif (topico == "extensao.acao" and isinstance(dados, dict)
              and dados.get("acao") in (ajustes.CONTROLE_DA_FORCA,  # (noqa-acento)
                                        ajustes.CONTROLE_DO_VOLUME)):
            await self.nivelar(str(dados.get("acao")), dados.get("alvo"), dados.get("valor"))  # (noqa-acento)
        elif (topico == "extensao.acao" and isinstance(dados, dict)
              and dados.get("acao") == ajustes.CONTROLE_DO_IMPACTO):  # (noqa-acento)
            await self.impactar(dados.get("alvo"), dados.get("valor"))
        elif (topico == "extensao.acao" and isinstance(dados, dict)
              and dados.get("acao") in ajustes.TESTES):  # (noqa-acento)
            teste = self.testar(str(dados.get("acao")))  # (noqa-acento)
            if isinstance(para := dados.get("id"), str) and para:
                self.testes.append(teste)
                tarefa = tarefa_de_fundo("respondendo", self.responder_o_teste(teste, para),
                                         self.ao_cair)
                self.respondendo.add(tarefa)
                tarefa.add_done_callback(self.respondendo.discard)
        if topico == "jogo.memoria" and not self.memoria_vale:
            return True
        if isinstance(topico, str) and isinstance(dados, dict):
            self.ouvir(topico, dados)
        if isinstance(topico, str) and isinstance(nome, str):
            uniq = params.get("uniq")
            dados = params.get("dados")
            self.motor.evento(topico, nome, uniq if isinstance(uniq, str) else None,
                              dados if isinstance(dados, dict) else {})
        return True


async def rodar(ao_nascer: Callable[[Extensao], None] | None = None) -> int:
    caminho, ficha = os.environ.get("HEFESTO_MOD_SOCKET"), os.environ.get("HEFESTO_MOD_FICHA")
    if not caminho or not ficha:
        diario("sem HEFESTO_MOD_SOCKET e HEFESTO_MOD_FICHA: quem abre esta extensão é o Hefesto")
        return 2
    dados = Path(os.environ["HEFESTO_MOD_DADOS"]) if os.environ.get("HEFESTO_MOD_DADOS") else None
    if dados is not None:
        with contextlib.suppress(OSError):
            ajustes.migrar(dados)
    porta = await Porta.abrir(caminho)
    await porta.pedir("mod.ola", {"ficha": ficha})
    biblioteca = Biblioteca(PASTA_DAS_ESTUDADAS, dados, carregar_o_universal, diario,
                            ajustes.arquivo_da_importada(pasta_da_pessoa(dados)),
                            carregar_a_complementar)
    opcoes = ler_as_opcoes(dados)
    biblioteca.nome_da_importada = ajustes.nome_da_importada(opcoes)
    extensao = Extensao(porta, biblioteca.para(None, escolha_da_receita(opcoes)), biblioteca,
                        dados, Comunidade(dados) if dados is not None else None)
    if fora := topicos_fora_da_porta(extensao.receita):
        diario(f"a porta não entrega {', '.join(fora)}: os sentidos desses tópicos ficam parados")
    await extensao.assinar()
    with contextlib.suppress(RuntimeError, ConnectionError, asyncio.TimeoutError):
        await extensao.atualizar_os_controles()
    await extensao.publicar_o_estado()
    if ao_nascer is not None:
        ao_nascer(extensao)

    fim = asyncio.Event()
    laco = asyncio.get_running_loop()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        with contextlib.suppress(NotImplementedError, RuntimeError):
            laco.add_signal_handler(sinal, fim.set)

    async def ouvir_a_porta() -> None:
        while await extensao.ao_evento(await porta.eventos.get()):
            pass
        fim.set()

    async def vigiar_as_opcoes() -> None:
        marca = _marca_das_opcoes(dados)
        while True:
            await asyncio.sleep(RELE_AS_OPCOES_S)
            agora = _marca_das_opcoes(dados)
            if agora != marca:
                marca = agora
                await extensao.reler_as_opcoes()

    async def resumir_o_minuto() -> None:
        while True:
            await asyncio.sleep(RESUMO_A_CADA_S)
            await extensao.rever_os_controles(sempre=True)
            extensao.fechar_o_minuto()

    async def esperar_a_cor() -> None:
        while True:
            await asyncio.sleep(RELE_OS_CONTROLES_S)
            await extensao.rever_os_controles()

    async def acompanhar_o_clima() -> None:
        while True:
            await asyncio.sleep(PUBLICA_O_CLIMA_S)
            await extensao.publicar_se_mudou()

    saida_do_processo = 0

    def cair(nome: str, erro: BaseException) -> None:
        nonlocal saida_do_processo
        diario(f"a tarefa {nome} caiu e a extensão sai:\n" + "".join(
            traceback.format_exception(type(erro), erro, erro.__traceback__)))
        saida_do_processo = 1
        fim.set()

    extensao.ao_cair = cair

    def criar(nome: str, corpo: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        return tarefa_de_fundo(nome, corpo, cair)

    ouvir = criar("ouvir", ouvir_a_porta())
    vigiar = criar("vigiar", vigiar_as_opcoes())
    clima = criar("clima", acompanhar_o_clima())
    resumo = criar("resumo", resumir_o_minuto())
    cor = criar("cor", esperar_a_cor())
    motor = criar("motor", rodar_o_laco(extensao.motor, extensao.saida, fim,
                                        pode_repousar=lambda: not extensao.testes))
    try:
        await fim.wait()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(motor, 2.0)
        extensao.fechar_o_minuto()
        if extensao.vendo:
            with contextlib.suppress(ConnectionError, asyncio.TimeoutError, RuntimeError):
                await asyncio.wait_for(extensao.porta.pedir("tela.parar", {}),
                                       ESPERA_O_FIM_DA_TELA_S)
    finally:
        tarefas = [ouvir, vigiar, clima, resumo, cor, motor, *extensao.respondendo,
                   *([extensao.procurando] if extensao.procurando else [])]
        for tarefa in tarefas:
            tarefa.cancel()
        await asyncio.gather(*tarefas, return_exceptions=True)
        for sinal in (signal.SIGTERM, signal.SIGINT):
            with contextlib.suppress(NotImplementedError, RuntimeError):
                laco.remove_signal_handler(sinal)
        porta.fechar()
    return saida_do_processo


def _marca_das_opcoes(dados: Path | None) -> tuple[int, int] | None:
    if dados is None:
        return None
    try:
        estado = (dados / ARQUIVO_DAS_OPCOES).stat()
    except OSError:
        return None
    return (estado.st_mtime_ns, estado.st_size)


def main() -> int:
    return asyncio.run(rodar())


if __name__ == "__main__":
    raise SystemExit(main())
