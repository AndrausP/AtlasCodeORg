"""Laboratório: o mesmo pedido em modelos diferentes, lado a lado."""
import json
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

from . import db, fluxo, repo

OLLAMA = "http://127.0.0.1:11434"
CLAUDE = ("haiku", "sonnet", "opus")


def _abrir(caminho: str, corpo: dict | None = None, espera: int = 3):
    pedido = urllib.request.Request(OLLAMA + caminho, data=json.dumps(corpo).encode() if corpo else None,
                                    headers={"Content-Type": "application/json"})
    # Sem proxy: o Ollama é local.
    abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with abridor.open(pedido, timeout=espera) as resposta:
        return json.load(resposta)


def modelos() -> list[dict]:
    lista = []
    if shutil.which("claude"):
        lista += [{"id": f"claude:{m}", "nome": f"Claude {m.title()}", "local": False} for m in CLAUDE]
    try:
        lista += [{"id": f"ollama:{m['name']}", "nome": m["name"], "local": True}
                  for m in _abrir("/api/tags", espera=1)["models"]]
    except (urllib.error.URLError, OSError, KeyError, ValueError):
        pass
    return lista


def _claude(modelo: str, pedido: str) -> dict:
    executavel = shutil.which("claude")
    if not executavel or modelo not in CLAUDE:
        raise fluxo.ErroFluxo("Claude Code não encontrado ou modelo inválido")
    # Sem ferramentas, sem MCP e sem salvar sessão: o pedido só gera texto.
    comando = [executavel, "-p", "--model", modelo, "--output-format", "json", "--tools", "",
               "--strict-mcp-config", "--no-session-persistence", "--setting-sources", ""]
    with tempfile.TemporaryDirectory() as vazia:
        r = subprocess.run(comando, input=pedido, capture_output=True, timeout=180, cwd=vazia,
                           encoding="utf-8", errors="replace", creationflags=repo.SEM_JANELA)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        raise fluxo.ErroFluxo((r.stderr or r.stdout or "o Claude Code não respondeu").strip()[:400]) from None
    if d.get("is_error"):
        raise fluxo.ErroFluxo(str(d.get("result") or "erro no Claude Code")[:400])
    uso = d.get("usage") or {}
    return {"resposta": d.get("result") or "",
            "entrada": sum(int(uso.get(k) or 0) for k in
                           ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
            "saida": int(uso.get("output_tokens") or 0)}


def _ollama(modelo: str, pedido: str) -> dict:
    d = _abrir("/api/generate", {"model": modelo, "prompt": pedido, "stream": False}, espera=300)
    return {"resposta": d.get("response", ""), "entrada": d.get("prompt_eval_count", 0),
            "saida": d.get("eval_count", 0)}


def rodar(pedido: str, escolhidos: list[str]) -> dict:
    pedido = pedido.strip()
    if not pedido or len(pedido) > 20000:
        raise fluxo.ErroFluxo("escreva um pedido de até 20 mil caracteres")
    if not 1 <= len(escolhidos) <= 3:
        raise fluxo.ErroFluxo("escolha de um a três modelos")
    resultados = []
    for identificador in escolhidos:
        origem, _, modelo = identificador.partition(":")
        inicio = time.perf_counter()
        item = {"modelo": identificador, "erro": "", "resposta": "", "entrada": 0, "saida": 0}
        try:
            if origem not in ("claude", "ollama"):
                raise fluxo.ErroFluxo("modelo desconhecido")
            item.update(_claude(modelo, pedido) if origem == "claude" else _ollama(modelo, pedido))
        except (fluxo.ErroFluxo, subprocess.TimeoutExpired, urllib.error.URLError, OSError, ValueError) as erro:
            item["erro"] = str(erro)
        item["segundos"] = round(time.perf_counter() - inicio, 1)
        resultados.append(item)
    with db.conectar() as c:
        c.execute("insert into experimento (quando, pedido, resultados) values (?,?,?)",
                  (db.agora(), pedido, json.dumps(resultados)))
    return {"resultados": resultados}


def historico() -> list[dict]:
    with db.conectar() as c:
        lista = db.linhas(c, "select * from experimento order by id desc limit 15")
    return [{**e, "resultados": json.loads(e["resultados"])} for e in lista]
