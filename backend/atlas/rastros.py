"""Execuções reais: um programa envia os passos, o Atlas acende o caminho no mapa."""
import re

from . import db, fluxo

_SEGREDOS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}"),
    re.compile(r"\b(sk|ghp|gho|github_pat|xox[bp]|AKIA|AIza)[-_A-Za-z0-9]{12,}"),
    re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"""(?i)(password|passwd|pwd|senha|secret|token|api[_-]?key|connectionstring)"""
               r"""(["']?\s*[:=]\s*["']?)([^\s"';,&}]+)"""),
    re.compile(r"(?i)(://[^/\s:@]+:)([^@\s/]+)(@)"),
]


def mascarar(texto: str) -> str:
    for i, padrao in enumerate(_SEGREDOS):
        if i == 4:
            texto = padrao.sub(r"\1\2[oculto]", texto)
        elif i == 5:
            texto = padrao.sub(r"\1[oculto]\3", texto)
        else:
            texto = padrao.sub("[oculto]", texto)
    return texto


def _numero(valor) -> int:
    try:
        return max(0, int(valor or 0))
    except (TypeError, ValueError):
        return 0


def registrar(dados: dict) -> dict:
    p = fluxo.projeto(dados.get("projeto", ""))
    passos = dados.get("passos") or []
    if not passos or len(passos) > 200:
        raise fluxo.ErroFluxo("envie de 1 a 200 passos")
    falhou = any(s.get("status") == "erro" for s in passos)
    with db.conectar() as c:
        execucao_id = c.execute(
            "insert into execucao (projeto_id, modulo, nome, status, quando) values (?,?,?,?,?)",
            (p["id"], str(dados.get("modulo") or "")[:80], mascarar(str(dados.get("nome") or "execução"))[:120],
             "erro" if falhou else "ok", db.agora())).lastrowid
        for ordem, s in enumerate(passos):
            c.execute("""insert into passo (execucao_id, ordem, chave, titulo, duracao_ms, status, log,
                tokens_entrada, tokens_saida) values (?,?,?,?,?,?,?,?,?)""",
                      (execucao_id, ordem, str(s.get("no") or "")[:300], mascarar(str(s.get("titulo") or ""))[:120],
                       _numero(s.get("duracao_ms")), "erro" if s.get("status") == "erro" else "ok",
                       mascarar(str(s.get("log") or "")[:20000])[:4000],
                       _numero(s.get("tokens_entrada")), _numero(s.get("tokens_saida"))))
    return {"id": execucao_id}


def listar(identificador, modulo: str = "") -> list[dict]:
    p = fluxo.projeto(identificador)
    sql = """select e.*, count(s.ordem) as passos, coalesce(sum(s.duracao_ms),0) as duracao_ms,
        coalesce(sum(s.tokens_entrada),0) as tokens_entrada, coalesce(sum(s.tokens_saida),0) as tokens_saida
        from execucao e left join passo s on s.execucao_id = e.id where e.projeto_id=?"""
    parametros = [p["id"]]
    if modulo:
        sql += " and e.modulo=?"
        parametros.append(modulo)
    with db.conectar() as c:
        return db.linhas(c, sql + " group by e.id order by e.id desc limit 50", *parametros)


def detalhe(execucao_id: int) -> dict:
    with db.conectar() as c:
        execucao = db.uma(c, "select * from execucao where id=?", execucao_id)
        if not execucao:
            raise fluxo.ErroFluxo("execução não encontrada")
        execucao["passos"] = db.linhas(c, "select * from passo where execucao_id=? order by ordem", execucao_id)
    return execucao
