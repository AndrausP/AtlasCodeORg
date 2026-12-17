"""Execuções reais: um programa envia os passos, o Atlas acende o caminho no mapa."""
import math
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


def _locais(c, projeto_id: int, modulo: str) -> dict:
    """chave -> (arquivo, linha) do mapa mais recente do módulo."""
    linhas = db.linhas(c, """select n.chave, n.arquivo, n.linha from no n join mapa m on m.id = n.mapa_id
        where m.projeto_id=? and m.modulo=? order by m.criado_em asc""", projeto_id, modulo)
    return {l["chave"]: (l["arquivo"], l["linha"]) for l in linhas}


def detalhe(execucao_id: int) -> dict:
    with db.conectar() as c:
        execucao = db.uma(c, "select * from execucao where id=?", execucao_id)
        if not execucao:
            raise fluxo.ErroFluxo("execução não encontrada")
        execucao["passos"] = db.linhas(c, "select * from passo where execucao_id=? order by ordem", execucao_id)
        locais = _locais(c, execucao["projeto_id"], execucao["modulo"])
    for passo in execucao["passos"]:
        passo["arquivo"], passo["linha"] = locais.get(passo["chave"], ("", 0))
    return execucao


def _onde(passo: dict) -> str:
    return f"{passo['arquivo']}:{passo['linha']}" if passo.get("arquivo") else passo["chave"]


def relato(execucao_id: int) -> str:
    """Texto pronto para colar numa conversa: o que rodou, onde falhou e o que veio antes."""
    e = detalhe(execucao_id)
    passos = e["passos"]
    total = sum(p["duracao_ms"] for p in passos)
    linhas = [f"# Execução #{e['id']}: {e['nome']}", "",
              f"- Resultado: {'FALHOU' if e['status'] == 'erro' else 'ok'}",
              f"- Módulo: {e['modulo'] or '(sem módulo)'}", f"- Quando: {e['quando']}",
              f"- Passos: {len(passos)}, {total} ms no total", ""]
    erros = [p for p in passos if p["status"] == "erro"]
    if erros:
        falha = erros[-1]
        antes = [p for p in passos if p["ordem"] < falha["ordem"] and p["status"] == "ok"]
        linhas += ["## Onde falhou", f"- Passo {falha['ordem'] + 1}: {falha['titulo'] or falha['chave']}",
                   f"- Local no código: {_onde(falha)}"]
        if falha["log"]:
            linhas.append(f"- Mensagem: {falha['log']}")
        if antes:
            linhas.append(f"- Último passo que deu certo: {antes[-1]['titulo'] or antes[-1]['chave']} ({_onde(antes[-1])})")
        linhas.append("")
    linhas += ["## Passo a passo"]
    for p in passos:
        marca = "ERRO" if p["status"] == "erro" else "ok"
        linhas.append(f"{p['ordem'] + 1}. [{marca}] {p['titulo'] or p['chave']}, {p['duracao_ms']} ms, {_onde(p)}")
        if p["log"] and p["status"] != "erro":
            linhas.append(f"    log: {p['log'][:300]}")
    return "\n".join(linhas)


def ultima(identificador, so_erros: bool = False) -> int:
    """Id da execução mais recente do projeto (ou da mais recente que falhou)."""
    p = fluxo.projeto(identificador)
    with db.conectar() as c:
        achada = db.uma(c, "select id from execucao where projeto_id=?" + (" and status='erro'" if so_erros else "")
                        + " order by id desc limit 1", p["id"])
    if not achada:
        raise fluxo.ErroFluxo("nenhuma execução registrada" + (" com erro" if so_erros else ""))
    return achada["id"]


def _p95(valores: list[int]) -> int:
    ordenados = sorted(valores)
    return ordenados[max(0, math.ceil(len(ordenados) * 0.95) - 1)]


def estatisticas(identificador, modulo: str, branch: str = "") -> dict:
    """Por nó do mapa: quantas vezes rodou, quanto demorou, quantas vezes falhou. Mais os nós que nunca rodaram."""
    p = fluxo.projeto(identificador)
    mapa = fluxo.obter_fluxo(p["id"], modulo, branch)
    with db.conectar() as c:
        ids = [l["id"] for l in db.linhas(c, "select id from execucao where projeto_id=? and modulo=? "
                                              "order by id desc limit 200", p["id"], modulo)]
        passos = db.linhas(c, f"select execucao_id, chave, duracao_ms, status from passo where execucao_id in "
                              f"({','.join('?' * len(ids))})", *ids) if ids else []
    por_no: dict[str, dict] = {}
    for s in passos:
        no = por_no.setdefault(s["chave"], {"tempos": [], "erros": 0, "execucoes": set()})
        no["tempos"].append(s["duracao_ms"])
        no["erros"] += s["status"] == "erro"
        no["execucoes"].add(s["execucao_id"])
    nos = {chave: {"chamadas": len(v["tempos"]), "execucoes": len(v["execucoes"]), "erros": v["erros"],
                   "media_ms": round(sum(v["tempos"]) / len(v["tempos"])), "p95_ms": _p95(v["tempos"]),
                   "max_ms": max(v["tempos"])} for chave, v in por_no.items()}
    executaveis = [n["id"] for n in mapa["nos"] if n.get("arquivo") and n.get("estado") != "sumiu"]
    nunca = [i for i in executaveis if i not in nos]
    return {"execucoes": len(ids), "nos": nos, "nunca": nunca,
            "cobertura": {"total": len(executaveis), "executados": len(executaveis) - len(nunca)}}
