"""API local e interface. Escuta só em 127.0.0.1."""
import sys
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, estudo, exemplo, fluxo, lab, rastros, repo, tokens

LOCAIS = {"127.0.0.1", "localhost"}
TELA = db.RAIZ / "frontend" / "dist"
app = FastAPI(title="Atlas", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def so_local(pedido: Request, seguir):
    """Barra DNS rebinding (Host) e páginas de outros sites chamando a API (Origin)."""
    host = urlsplit("//" + pedido.headers.get("host", "")).hostname
    origem = pedido.headers.get("origin")
    if host not in LOCAIS or (origem and urlsplit(origem).hostname not in LOCAIS):
        return JSONResponse({"erro": "o Atlas só responde a este computador"}, status_code=403)
    escreve = pedido.method not in ("GET", "HEAD", "OPTIONS")
    if escreve and pedido.method != "DELETE" and \
            not pedido.headers.get("content-type", "").startswith("application/json"):
        return JSONResponse({"erro": "envie JSON"}, status_code=415)
    resposta = await seguir(pedido)
    resposta.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "frame-ancestors 'none'")
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    return resposta


@app.exception_handler(fluxo.ErroFluxo)
@app.exception_handler(repo.ErroRepo)
async def erro_de_uso(_, erro):
    return JSONResponse({"erro": str(erro)}, status_code=400)


class NovoProjeto(BaseModel):
    nome: str = ""
    caminho: str
    branch_base: str = ""


class Posicao(BaseModel):
    modulo: str
    branch: str
    no: str
    x: float
    y: float


class Desenho(BaseModel):
    modulo: str
    branch: str = ""
    ligacoes: list[dict]


class NovoCard(BaseModel):
    modulo: str
    alvo: str
    pergunta: str
    resposta: str


class Revisao(BaseModel):
    acertou: bool


class Experimento(BaseModel):
    pedido: str
    modelos: list[str]


@app.get("/api/projetos")
def listar_projetos():
    return fluxo.projetos()


@app.post("/api/projetos")
def criar_projeto(novo: NovoProjeto):
    return fluxo.registrar_projeto(novo.nome, novo.caminho, novo.branch_base)


@app.delete("/api/projetos/{pid}")
def apagar_projeto(pid: int):
    fluxo.remover_projeto(pid)
    return {"ok": True}


@app.post("/api/exemplo")
def criar_exemplo(_: dict | None = None):
    return exemplo.criar()


@app.get("/api/projetos/{pid}/modulos")
def listar_modulos(pid: int, branch: str = ""):
    return fluxo.modulos(pid, branch)


@app.get("/api/projetos/{pid}/fluxo")
def ver_fluxo(pid: int, modulo: str, branch: str = ""):
    return fluxo.obter_fluxo(pid, modulo, branch)


@app.get("/api/projetos/{pid}/trecho")
def ver_trecho(pid: int, modulo: str, no: str, branch: str = ""):
    return fluxo.trecho(pid, modulo, no, branch)


@app.put("/api/projetos/{pid}/posicao")
def mover(pid: int, p: Posicao):
    fluxo.salvar_posicao(pid, p.modulo, p.branch, p.no, p.x, p.y)
    return {"ok": True}


@app.delete("/api/projetos/{pid}/posicoes")
def reorganizar(pid: int, modulo: str, branch: str = ""):
    fluxo.limpar_posicoes(pid, modulo, branch)
    return {"ok": True}


@app.get("/api/projetos/{pid}/branches")
def ver_branches(pid: int):
    return fluxo.resumo_branches(pid)


@app.get("/api/projetos/{pid}/comparar")
def ver_comparacao(pid: int, modulo: str, de: str, para: str):
    return fluxo.comparar(pid, modulo, de, para)


@app.get("/api/projetos/{pid}/cards")
def ver_cards(pid: int, modulo: str = "", alvo: str = "", vencidos: bool = False):
    return estudo.cards(pid, modulo, alvo, vencidos)


@app.post("/api/projetos/{pid}/cards")
def novo_card(pid: int, c: NovoCard):
    return estudo.salvar_card(pid, c.modulo, c.alvo, c.pergunta, c.resposta)


@app.post("/api/cards/{cid}/revisao")
def revisar_card(cid: int, r: Revisao):
    return estudo.revisar(cid, r.acertou)


@app.get("/api/projetos/{pid}/desafio")
def ver_desafio(pid: int, modulo: str, branch: str = ""):
    return estudo.desafio(pid, modulo, branch)


@app.post("/api/projetos/{pid}/desafio")
def corrigir_desafio(pid: int, d: Desenho):
    return estudo.corrigir(pid, d.modulo, d.ligacoes, d.branch)


@app.get("/api/projetos/{pid}/tentativas")
def ver_tentativas(pid: int, modulo: str):
    return estudo.tentativas(pid, modulo)


@app.get("/api/tokens")
def ver_tokens(dias: int = 14, projeto: int = 0):
    return tokens.resumo(dias, fluxo.projeto(projeto)["caminho"] if projeto else "")


@app.post("/api/rastros")
def receber_rastro(dados: dict):
    return rastros.registrar(dados)


@app.get("/api/projetos/{pid}/execucoes")
def ver_execucoes(pid: int, modulo: str = ""):
    return rastros.listar(pid, modulo)


@app.get("/api/execucoes/{eid}")
def ver_execucao(eid: int):
    return rastros.detalhe(eid)


@app.get("/api/execucoes/{eid}/relato")
def ver_relato(eid: int):
    return {"texto": rastros.relato(eid)}


@app.get("/api/projetos/{pid}/estatisticas")
def ver_estatisticas(pid: int, modulo: str, branch: str = ""):
    return rastros.estatisticas(pid, modulo, branch)


@app.get("/api/lab")
def ver_lab():
    return {"modelos": lab.modelos(), "historico": lab.historico()}


@app.post("/api/lab")
def rodar_lab(e: Experimento):
    return lab.rodar(e.pedido, e.modelos)


if TELA.is_dir():
    app.mount("/assets", StaticFiles(directory=TELA / "assets"), name="assets")

    @app.get("/")
    def inicio():
        # Sem cache: o index.html aponta para arquivos com hash novo a cada build; se a janela
        # guardar o antigo, continua mostrando o design velho.
        return FileResponse(TELA / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/conexao")
def ver_conexao():
    """Comandos para ligar o Claude Code e um programa observado ao Atlas."""
    if db.EMPACOTADO:
        comando = f'"{Path(sys.executable).with_name("atlas-mcp.exe")}"'
        rastreador = db.RAIZ / "atlas_rastro.py"
    else:
        comando = f'"{sys.executable}" "{db.RAIZ / "backend" / "servidor_mcp.py"}"'
        rastreador = db.RAIZ / "backend" / "atlas_rastro.py"
    return {"mcp": f"claude mcp add --scope user atlas -- {comando}", "rastrear": f'python "{rastreador}"'}
