"""Servidor MCP (stdio): é por aqui que o Claude Code desenha os mapas."""
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from . import estudo, fluxo, rastros

mcp = FastMCP("atlas", instructions=(
    "Atlas guarda mapas de fluxo do código. Antes de desenhar, chame obter_contexto. "
    "Leia o código de verdade: cada nó precisa de arquivo, linha e símbolo reais, e cada ligação de "
    "evidencia 'arquivo:linha' do nó de origem onde o destino é citado. O Atlas confere tudo e "
    "rejeita o que não existe. Escreva títulos e cards em português simples."))


class No(BaseModel):
    id: str = Field(description="'caminho/relativo#Simbolo', estável entre branches")
    tipo: str = Field(description="tela, endpoint, logica, dados, ia ou externo")
    titulo: str = Field(description="nome curto e claro, em português")
    arquivo: str = Field("", description="caminho relativo ao projeto; vazio só para serviço externo")
    linha: int = 0
    simbolo: str = Field("", description="nome do método, função ou classe no arquivo")


class Ligacao(BaseModel):
    de: str
    para: str
    tipo: str = Field("chama", description="chama, le, grava, publica...")
    rotulo: str = ""
    evidencia: str = Field("", description="'arquivo:linha' no nó de origem que cita o destino")


@mcp.tool()
def listar_projetos() -> list[dict]:
    """Projetos registrados no Atlas."""
    return [{k: p[k] for k in ("id", "nome", "caminho", "branch_base", "modulos")} for p in fluxo.projetos()]


@mcp.tool()
def obter_contexto(projeto: str) -> dict:
    """Branch em uso, commit, mudanças pendentes e módulos já mapeados. `projeto`: id, nome ou caminho."""
    return fluxo.contexto(projeto)


@mcp.tool()
def obter_fluxo(projeto: str, modulo: str) -> dict:
    """Mapa salvo de um módulo na branch em uso, com o que mudou desde que foi desenhado."""
    return fluxo.obter_fluxo(projeto, modulo)


@mcp.tool()
def salvar_fluxo(projeto: str, modulo: str, nos: list[No], ligacoes: list[Ligacao]) -> dict:
    """Grava (ou atualiza) o mapa de um módulo na branch em uso, depois de conferir no código."""
    return fluxo.salvar_fluxo(projeto, {"modulo": modulo, "nos": [n.model_dump() for n in nos],
                                        "ligacoes": [l.model_dump() for l in ligacoes]})


@mcp.tool()
def salvar_card(projeto: str, modulo: str, no: str, pergunta: str, resposta: str) -> dict:
    """Card de explicação de um nó: uma pergunta e uma resposta curta, em português simples."""
    return estudo.salvar_card(projeto, modulo, no, pergunta, resposta)


@mcp.tool()
def listar_execucoes(projeto: str, modulo: str = "") -> list[dict]:
    """Execuções reais recentes do projeto (mais nova primeiro): id, nome, status, duração e tokens."""
    return rastros.listar(projeto, modulo)


@mcp.tool()
def obter_execucao(projeto: str, execucao: int = 0, so_erros: bool = True) -> dict:
    """Relato de uma execução real: onde falhou (arquivo:linha), o último passo bom e o passo a passo.
    `execucao` 0 pega a mais recente do projeto; com `so_erros`, a mais recente que falhou."""
    eid = execucao or rastros.ultima(projeto, so_erros)
    return {"id": eid, "relato": rastros.relato(eid), "passos": rastros.detalhe(eid)["passos"]}


if __name__ == "__main__":
    mcp.run()
