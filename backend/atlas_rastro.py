"""Captura automática de execuções para o Atlas. Só biblioteca padrão, Python 3.12 ou mais novo.

Roda o seu programa normalmente e, no fim, envia ao Atlas as funções do mapa que foram chamadas:
ordem, tempo de cada uma (sem contar as outras funções do mapa que ela chamou) e onde falhou.

    python atlas_rastro.py --projeto 1 --modulo "finalizar pedido" -- app.py argumentos
    python atlas_rastro.py --projeto 1 --modulo "finalizar pedido" -- -m pacote.principal

O projeto e o módulo precisam já estar mapeados no Atlas: só as funções que são nós do mapa entram.
Limites: funções geradoras e async não são acompanhadas; no máximo 200 passos por execução.
"""
import argparse
import json
import os
import runpy
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MAX_PASSOS = 200
GERADORA = 0x20 | 0x80 | 0x100 | 0x200  # CO_GENERATOR, CO_COROUTINE, CO_ITERABLE_COROUTINE, CO_ASYNC_GENERATOR


def pedir(url: str, caminho: str, corpo: dict | None = None):
    pedido = urllib.request.Request(
        url.rstrip("/") + caminho, method="POST" if corpo is not None else "GET",
        data=None if corpo is None else json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=10) as r:
            return json.load(r)
    except urllib.error.HTTPError as erro:
        try:
            detalhe = json.load(erro).get("erro", "")
        except Exception:
            detalhe = ""
        raise SystemExit(f"[atlas] o Atlas recusou o pedido: {detalhe or erro}") from None
    except OSError:
        raise SystemExit(f"[atlas] não consegui falar com o Atlas em {url}. Ele está aberto?") from None


def achar_projeto(url: str, ref: str) -> dict:
    for p in pedir(url, "/api/projetos"):
        if ref in (str(p["id"]), p["nome"], p["caminho"]) or ref.lower() == p["nome"].lower():
            return p
    raise SystemExit(f"[atlas] projeto não registrado no Atlas: {ref}")


class Rastreador:
    """Registra, para cada função que é nó do mapa, quando começou, quanto durou e se falhou."""

    def __init__(self, raiz: Path, nos: list[dict]):
        self.raiz = raiz.resolve()
        self.indice: dict[str, list[tuple[str, str]]] = {}
        for n in nos:
            if n.get("arquivo") and n.get("simbolo"):
                self.indice.setdefault(n["arquivo"].replace("\\", "/").casefold(), []).append((n["simbolo"], n["id"]))
        self.titulos = {n["id"]: n.get("titulo") or n["id"] for n in nos}
        self.cache: dict = {}
        self.passos: list[dict] = []
        self.local = threading.local()
        self.trava = threading.Lock()
        self.erros_vistos: set[int] = set()
        self.descartados = 0

    def _chave(self, code):
        if code in self.cache:
            return self.cache[code]
        chave = None
        if not code.co_flags & GERADORA:
            try:
                relativo = Path(code.co_filename).resolve().relative_to(self.raiz).as_posix().casefold()
            except (ValueError, OSError):
                relativo = None
            candidatos = self.indice.get(relativo, []) if relativo else []
            nome = code.co_qualname
            chave = next((i for s, i in candidatos if s == nome), None) or \
                next((i for s, i in candidatos if nome.endswith("." + s)), None)
        self.cache[code] = chave
        return chave

    def _pilha(self) -> list:
        if not hasattr(self.local, "pilha"):
            self.local.pilha = []
        return self.local.pilha

    def iniciar(self, code, _):
        chave = self._chave(code)
        if chave is None:
            return sys.monitoring.DISABLE
        passo = {"no": chave, "titulo": self.titulos[chave], "status": "ok", "log": "", "filhos": 0.0,
                 "duracao": 0.0, "code": code}
        with self.trava:
            if len(self.passos) < MAX_PASSOS:
                self.passos.append(passo)
            else:
                self.descartados += 1
                passo["descartado"] = True
        passo["t0"] = time.perf_counter()
        self._pilha().append(passo)

    def _encerrar(self, code, erro: BaseException | None):
        agora = time.perf_counter()
        if self._chave(code) is None:
            return sys.monitoring.DISABLE
        pilha = self._pilha()
        if not pilha or pilha[-1]["code"] is not code:
            return None  # a função começou antes do rastreio
        passo = pilha.pop()
        total = agora - passo["t0"]
        passo["duracao"] = max(0.0, total - passo["filhos"])
        if pilha:
            pilha[-1]["filhos"] += total
        if erro is not None:
            passo["status"] = "erro"
            primeiro = id(erro) not in self.erros_vistos
            self.erros_vistos.add(id(erro))
            local = ""
            tb = erro.__traceback__
            while tb is not None:
                if tb.tb_frame.f_code is code:
                    local = f" ({self._relativo(code)}:{tb.tb_lineno})"
                tb = tb.tb_next
            passo["log"] = (f"{type(erro).__name__}: {erro}{local}" if primeiro
                            else f"o erro {type(erro).__name__} veio de dentro e passou por aqui")

    def _relativo(self, code) -> str:
        try:
            return Path(code.co_filename).resolve().relative_to(self.raiz).as_posix()
        except (ValueError, OSError):
            return code.co_filename

    def retornar(self, code, _, __):
        return self._encerrar(code, None)

    def desenrolar(self, code, _, erro):
        self._encerrar(code, erro)  # PY_UNWIND não aceita DISABLE: o retorno é ignorado

    def corpo(self, projeto, modulo: str, nome: str) -> dict:
        passos = [{"no": p["no"], "titulo": p["titulo"], "status": p["status"], "log": p["log"],
                   "duracao_ms": round(p["duracao"] * 1000)} for p in self.passos]
        if self.descartados:
            nome += f" (só os primeiros {MAX_PASSOS} passos; {self.descartados} ficaram de fora)"
        return {"projeto": projeto, "modulo": modulo, "nome": nome, "passos": passos}


def executar(alvo: list[str]):
    if alvo[0] == "-m":
        if len(alvo) < 2:
            raise SystemExit("[atlas] depois de -m diga o módulo.")
        sys.argv = alvo[1:]
        sys.path.insert(0, os.getcwd())
        runpy.run_module(alvo[1], run_name="__main__", alter_sys=True)
    else:
        sys.argv = alvo
        sys.path.insert(0, str(Path(alvo[0]).resolve().parent))
        runpy.run_path(alvo[0], run_name="__main__")


def main() -> int:
    if sys.version_info < (3, 12):
        raise SystemExit("[atlas] o capturador automático precisa do Python 3.12 ou mais novo.")
    argumentos = sys.argv[1:]
    if "--" not in argumentos:
        raise SystemExit("[atlas] separe o programa com --. Exemplo: atlas_rastro.py --projeto 1 --modulo x -- app.py")
    corte = argumentos.index("--")
    opcoes, alvo = argumentos[:corte], argumentos[corte + 1:]
    if not alvo:
        raise SystemExit("[atlas] faltou dizer qual programa rodar depois do --.")

    conf = argparse.ArgumentParser(prog="atlas_rastro.py", description=__doc__.split("\n")[0])
    conf.add_argument("--projeto", required=True, help="id, nome ou caminho do projeto no Atlas")
    conf.add_argument("--modulo", required=True, help="módulo já mapeado")
    conf.add_argument("--nome", default="", help="nome desta execução")
    conf.add_argument("--url", default="http://127.0.0.1:8777", help="endereço do Atlas")
    conf.add_argument("--raiz", default="", help="pasta do projeto (padrão: a registrada no Atlas)")
    a = conf.parse_args(opcoes)

    projeto = achar_projeto(a.url, a.projeto)
    mapa = pedir(a.url, f"/api/projetos/{projeto['id']}/fluxo?" + urllib.parse.urlencode({"modulo": a.modulo}))
    rastreador = Rastreador(Path(a.raiz or projeto["caminho"]), mapa["nos"])

    mon = sys.monitoring
    ferramenta = mon.PROFILER_ID
    mon.use_tool_id(ferramenta, "atlas")
    mon.register_callback(ferramenta, mon.events.PY_START, rastreador.iniciar)
    mon.register_callback(ferramenta, mon.events.PY_RETURN, rastreador.retornar)
    mon.register_callback(ferramenta, mon.events.PY_UNWIND, rastreador.desenrolar)
    mon.set_events(ferramenta, mon.events.PY_START | mon.events.PY_RETURN | mon.events.PY_UNWIND)

    saida = 0
    erro_do_programa = None
    inicio = time.strftime("%H:%M:%S")
    try:
        executar(alvo)
    except SystemExit as e:
        saida = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException as e:  # o programa falhou: o Atlas registra e o erro continua visível
        erro_do_programa = e
        saida = 1
    finally:
        mon.set_events(ferramenta, 0)
        mon.free_tool_id(ferramenta)

    if not rastreador.passos:
        print(f"[atlas] nenhuma função do módulo '{a.modulo}' foi chamada; nada enviado.", file=sys.stderr)
    else:
        corpo = rastreador.corpo(projeto["id"], a.modulo, a.nome or f"{Path(alvo[0]).name} às {inicio}")
        r = pedir(a.url, "/api/rastros", corpo)
        falhas = sum(p["status"] == "erro" for p in corpo["passos"])
        print(f"[atlas] execução #{r['id']} enviada: {len(corpo['passos'])} passos"
              f"{f', {falhas} com erro' if falhas else ''}.", file=sys.stderr)
    if erro_do_programa is not None:
        raise erro_do_programa
    return saida


if __name__ == "__main__":
    sys.exit(main())
