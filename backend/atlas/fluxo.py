"""Regras do Atlas: projetos, mapas conferidos contra o código, branches e comparação."""
import re
from pathlib import Path

from . import db, repo, simbolos

TIPOS_NO = ("tela", "endpoint", "logica", "dados", "ia", "externo")
MAXIMO_NOS = 60


class ErroFluxo(Exception):
    pass


# ---------- projetos ----------

def registrar_projeto(nome: str, caminho: str, branch_base: str = "") -> dict:
    pasta = Path(caminho.strip().strip('"')).expanduser()
    if not pasta.is_dir():
        raise ErroFluxo(f"a pasta não existe: {pasta}")
    pasta = pasta.resolve()
    if pasta == Path(pasta.anchor) or pasta == Path.home().resolve():
        raise ErroFluxo("registre a pasta de um projeto, não o disco nem a sua pasta de usuário")
    raiz = str(pasta)
    base = branch_base.strip() or repo.base_padrao(raiz)
    with db.conectar() as c:
        existente = db.uma(c, "select * from projeto where caminho = ?", raiz)
        if existente:
            return existente
        c.execute("insert into projeto (nome, caminho, branch_base, criado_em) values (?,?,?,?)",
                  (nome.strip() or pasta.name, raiz, base, db.agora()))
        return db.uma(c, "select * from projeto where caminho = ?", raiz)


def projeto(identificador) -> dict:
    """Aceita id, nome ou caminho."""
    texto = str(identificador).strip()
    with db.conectar() as c:
        p = (db.uma(c, "select * from projeto where id = ?", int(texto)) if texto.isdigit() else None)
        p = p or db.uma(c, "select * from projeto where lower(nome) = lower(?)", texto)
        if not p and texto and Path(texto).is_dir():
            p = db.uma(c, "select * from projeto where caminho = ?", str(Path(texto).resolve()))
    if not p:
        raise ErroFluxo(f"projeto não registrado no Atlas: {identificador}")
    return p


def projetos() -> list[dict]:
    with db.conectar() as c:
        lista = db.linhas(c, """select p.*, count(distinct m.modulo) as modulos,
            count(distinct m.branch) as branches_mapeadas
            from projeto p left join mapa m on m.projeto_id = p.id group by p.id order by p.nome""")
    for p in lista:
        p["existe"] = Path(p["caminho"]).is_dir()
        try:
            p["estado"] = repo.atual(p["caminho"]) if p["existe"] else None
        except repo.ErroRepo:
            p["estado"] = None
    return lista


def remover_projeto(projeto_id: int) -> None:
    """Apaga só o que o Atlas guardou. A pasta do projeto não é tocada."""
    with db.conectar() as c:
        c.execute("delete from projeto where id = ?", (projeto_id,))


# ---------- salvar e conferir ----------

def _chave_valida(chave) -> str:
    chave = str(chave or "").strip().replace("\\", "/")
    if not chave or len(chave) > 300:
        raise ErroFluxo("cada nó precisa de um id curto, de preferência 'caminho#simbolo'")
    return chave


def _conferir_no(leitor: repo.Leitor, no: dict) -> tuple[dict, str | None]:
    tipo = no.get("tipo") if no.get("tipo") in TIPOS_NO else "logica"
    arquivo = str(no.get("arquivo") or "").replace("\\", "/").strip()
    simbolo = str(no.get("simbolo") or "").strip()
    limpo = {"chave": _chave_valida(no.get("id")), "tipo": tipo,
             "titulo": str(no.get("titulo") or simbolo or no.get("id"))[:120],
             "arquivo": arquivo, "linha": int(no.get("linha") or 0), "simbolo": simbolo,
             "verificado": 0, "hash_trecho": ""}
    if not arquivo:
        # Serviço externo, tabela, etc.: não há o que conferir, fica tracejado.
        return limpo, None
    try:
        limpo["arquivo"] = repo.normalizar(leitor.raiz, arquivo)
    except repo.ErroRepo as erro:
        return limpo, str(erro)
    linhas = leitor.linhas(limpo["arquivo"])
    if linhas is None:
        return limpo, f"arquivo não encontrado: {arquivo}"
    if not simbolo:
        return limpo, f"o nó {limpo['chave']} tem arquivo mas não tem 'simbolo'"
    achada = simbolos.localizar(linhas, simbolo, limpo["linha"])
    if not achada:
        return limpo, f"o símbolo '{simbolo}' não aparece em {arquivo}"
    limpo.update(linha=achada, verificado=1, hash_trecho=simbolos.impressao(linhas, achada))
    return limpo, None


def _conferir_ligacao(leitor: repo.Leitor, ligacao: dict, nos: dict) -> dict:
    de, para = _chave_valida(ligacao.get("de")), _chave_valida(ligacao.get("para"))
    if de not in nos or para not in nos:
        raise ErroFluxo(f"ligação cita um nó que não existe: {de} -> {para}")
    evidencia = str(ligacao.get("evidencia") or "").replace("\\", "/").strip()
    verificada = 0
    m = re.fullmatch(r"(.+):(\d+)", evidencia)
    origem, destino = nos[de], nos[para]
    if m and origem["verificado"] and destino["simbolo"]:
        arquivo, numero = m.group(1), int(m.group(2))
        linhas = leitor.linhas(arquivo) if arquivo == origem["arquivo"] else None
        if linhas and any(simbolos.cita(t, destino["simbolo"])
                          for t in linhas[max(0, numero - 2):numero + 1]):
            verificada = 1
    return {"de": de, "para": para, "tipo": str(ligacao.get("tipo") or "chama")[:30],
            "rotulo": str(ligacao.get("rotulo") or "")[:60], "evidencia": evidencia[:300],
            "verificada": verificada}


def salvar_fluxo(identificador, fluxo: dict) -> dict:
    """Confere cada nó e ligação contra o código da branch em uso e grava o mapa."""
    p = projeto(identificador)
    modulo = str(fluxo.get("modulo") or "").strip()[:80]
    brutos = fluxo.get("nos") or []
    if not modulo or not brutos:
        raise ErroFluxo("o fluxo precisa de 'modulo' e de 'nos'")
    if len(brutos) > MAXIMO_NOS:
        raise ErroFluxo(f"mapa grande demais ({len(brutos)} nós). Divida em módulos de até {MAXIMO_NOS}")
    estado = repo.atual(p["caminho"])
    leitor = repo.Leitor(p["caminho"])

    nos, erros = {}, []
    for bruto in brutos:
        limpo, erro = _conferir_no(leitor, bruto)
        if erro:
            erros.append(erro)
        nos[limpo["chave"]] = limpo
    if erros:
        raise ErroFluxo("nada foi salvo. Corrija e envie de novo:\n- " + "\n- ".join(erros))
    ligacoes = [_conferir_ligacao(leitor, l, nos) for l in fluxo.get("ligacoes") or []]

    with db.conectar() as c:
        antigo = db.uma(c, "select id from mapa where projeto_id=? and modulo=? and branch=?",
                        p["id"], modulo, estado["branch"])
        posicoes = {}
        if antigo:
            posicoes = {n["chave"]: (n["x"], n["y"]) for n in
                        db.linhas(c, "select chave, x, y from no where mapa_id=?", antigo["id"])}
            c.execute("delete from mapa where id=?", (antigo["id"],))
        mapa_id = c.execute(
            "insert into mapa (projeto_id, modulo, branch, commit_sha, sujo, criado_em) values (?,?,?,?,?,?)",
            (p["id"], modulo, estado["branch"], estado["commit"], int(estado["sujo"]), db.agora())).lastrowid
        for n in nos.values():
            x, y = posicoes.get(n["chave"], (None, None))
            c.execute("""insert into no (mapa_id, chave, tipo, titulo, arquivo, linha, simbolo,
                verificado, hash_trecho, x, y) values (?,?,?,?,?,?,?,?,?,?,?)""",
                      (mapa_id, n["chave"], n["tipo"], n["titulo"], n["arquivo"], n["linha"],
                       n["simbolo"], n["verificado"], n["hash_trecho"], x, y))
        for l in ligacoes:
            c.execute("""insert or replace into ligacao (mapa_id, de, para, tipo, rotulo, evidencia, verificada)
                values (?,?,?,?,?,?,?)""", (mapa_id, l["de"], l["para"], l["tipo"], l["rotulo"],
                                             l["evidencia"], l["verificada"]))
    return {"modulo": modulo, "branch": estado["branch"], "sujo": estado["sujo"],
            "nos": len(nos), "nos_conferidos": sum(n["verificado"] for n in nos.values()),
            "ligacoes": len(ligacoes), "ligacoes_conferidas": sum(l["verificada"] for l in ligacoes),
            "nao_conferidas": [f"{l['de']} -> {l['para']}" for l in ligacoes if not l["verificada"]]}


# ---------- ler, herdar e comparar ----------

def _escolher_mapa(c, p: dict, modulo: str, branch: str) -> dict | None:
    """Mapa da branch; se não houver, o da base; se não, o mais recente."""
    return db.uma(c, """select * from mapa where projeto_id=? and modulo=?
        order by (branch = ?) desc, (branch = ?) desc, criado_em desc limit 1""",
                  p["id"], modulo, branch, p["branch_base"])


def modulos(identificador, branch: str = "") -> list[dict]:
    p = projeto(identificador)
    branch = branch or repo.atual(p["caminho"])["branch"]
    with db.conectar() as c:
        nomes = [r["modulo"] for r in db.linhas(
            c, "select distinct modulo from mapa where projeto_id=? order by modulo", p["id"])]
    lista = []
    for nome in nomes:
        mapa = obter_fluxo(p["id"], nome, branch)
        mudados = sum(n["estado"] in ("mudou", "sumiu") for n in mapa["nos"])
        lista.append({"modulo": nome, "nos": len(mapa["nos"]), "herdado": mapa["herdado"],
                      "mudados": mudados})
    return lista


def obter_fluxo(identificador, modulo: str, branch: str = "") -> dict:
    """Mapa de um módulo visto de uma branch, com o estado de cada nó nela."""
    p = projeto(identificador)
    branch = branch or repo.atual(p["caminho"])["branch"]
    with db.conectar() as c:
        mapa = _escolher_mapa(c, p, modulo, branch)
        if not mapa:
            raise ErroFluxo(f"ainda não há mapa para o módulo '{modulo}'")
        nos = db.linhas(c, "select * from no where mapa_id=?", mapa["id"])
        ligacoes = db.linhas(c, "select de, para, tipo, rotulo, evidencia, verificada from ligacao where mapa_id=?",
                             mapa["id"])
    try:
        leitor = repo.leitor_da_branch(p["caminho"], branch)
    except repo.ErroRepo as erro:
        raise ErroFluxo(f"não consegui ler a branch '{branch}': {erro}") from erro

    for n in nos:
        del n["mapa_id"]
        n["id"] = n.pop("chave")
        n["estado"] = "externo" if not n["arquivo"] else "atual"
        n["trecho_atual"] = ""
        if n["arquivo"]:
            linhas = leitor.linhas(n["arquivo"])
            achada = simbolos.localizar(linhas, n["simbolo"], n["linha"]) if linhas else 0
            if not achada:
                n["estado"] = "sumiu"
            else:
                n["linha"] = achada
                n["trecho_atual"] = simbolos.impressao(linhas, achada)
                if n["trecho_atual"] != n["hash_trecho"]:
                    n["estado"] = "mudou"
    return {"modulo": modulo, "branch": branch, "branch_do_mapa": mapa["branch"],
            "herdado": mapa["branch"] != branch, "commit": mapa["commit_sha"],
            "sujo": bool(mapa["sujo"]), "criado_em": mapa["criado_em"],
            "nos": nos, "ligacoes": ligacoes}


def trecho(identificador, modulo: str, chave: str, branch: str = "") -> dict:
    """Código do nó, lido na branch pedida."""
    mapa = obter_fluxo(identificador, modulo, branch)
    no = next((n for n in mapa["nos"] if n["id"] == chave), None)
    if not no:
        raise ErroFluxo("nó não encontrado neste mapa")
    vazio = {"arquivo": no["arquivo"], "inicio": 0, "linhas": []}
    if not no["arquivo"] or no["estado"] == "sumiu":
        return vazio
    p = projeto(identificador)
    linhas = repo.leitor_da_branch(p["caminho"], mapa["branch"]).linhas(no["arquivo"]) or []
    inicio, fim = simbolos.bloco(linhas, no["linha"], 60)
    return {"arquivo": no["arquivo"], "inicio": inicio, "linhas": linhas[inicio - 1:fim]} if inicio else vazio


def salvar_posicao(identificador, modulo: str, branch: str, chave: str, x: float, y: float) -> None:
    p = projeto(identificador)
    with db.conectar() as c:
        mapa = _escolher_mapa(c, p, modulo, branch)
        if mapa:
            c.execute("update no set x=?, y=? where mapa_id=? and chave=?", (x, y, mapa["id"], chave))


def limpar_posicoes(identificador, modulo: str, branch: str) -> None:
    """Esquece as posições arrastadas: o mapa volta ao layout automático."""
    p = projeto(identificador)
    with db.conectar() as c:
        mapa = _escolher_mapa(c, p, modulo, branch)
        if mapa:
            c.execute("update no set x=null, y=null where mapa_id=?", (mapa["id"],))


def comparar(identificador, modulo: str, a: str, b: str) -> dict:
    """Une os dois mapas e marca cada item: novo, removido, mudou ou igual (de `a` para `b`)."""
    p = projeto(identificador)
    mapa_a, mapa_b = obter_fluxo(p["id"], modulo, a), obter_fluxo(p["id"], modulo, b)
    nos_a = {n["id"]: n for n in mapa_a["nos"] if n["estado"] != "sumiu"}
    nos_b = {n["id"]: n for n in mapa_b["nos"] if n["estado"] != "sumiu"}
    nos = []
    for chave in {**nos_a, **nos_b}:
        if chave not in nos_a:
            nos.append({**nos_b[chave], "diff": "novo"})
        elif chave not in nos_b:
            nos.append({**nos_a[chave], "diff": "removido"})
        else:
            mudou = nos_a[chave]["trecho_atual"] != nos_b[chave]["trecho_atual"]
            nos.append({**nos_b[chave], "diff": "mudou" if mudou else "igual"})

    def indexar(mapa, presentes):
        return {(l["de"], l["para"], l["tipo"]): l for l in mapa["ligacoes"]
                if l["de"] in presentes and l["para"] in presentes}

    lig_a, lig_b = indexar(mapa_a, nos_a), indexar(mapa_b, nos_b)
    ligacoes = [{**(lig_b.get(k) or lig_a[k]),
                 "diff": "novo" if k not in lig_a else "removido" if k not in lig_b else "igual"}
                for k in {**lig_a, **lig_b}]

    mapeados = {n["arquivo"] for n in nos if n["arquivo"]}
    arquivos = [{**f, "no_mapa": f["arquivo"] in mapeados}
                for f in repo.arquivos_alterados(p["caminho"], a, b)]
    return {"modulo": modulo, "de": a, "para": b, "nos": nos, "ligacoes": ligacoes, "arquivos": arquivos,
            "herdado_de": mapa_a["herdado"], "herdado_para": mapa_b["herdado"]}


def resumo_branches(identificador) -> dict:
    p = projeto(identificador)
    lista = repo.branches(p["caminho"], p["branch_base"])
    with db.conectar() as c:
        mapas = db.linhas(c, "select branch, count(*) as total from mapa where projeto_id=? group by branch", p["id"])
    por_branch = {m["branch"]: m["total"] for m in mapas}
    for b in lista:
        b["mapas"] = por_branch.get(b["nome"], 0)
    return {"base": p["branch_base"], "branches": lista}


def contexto(identificador) -> dict:
    p = projeto(identificador)
    estado = repo.atual(p["caminho"])
    return {"projeto": p["nome"], "caminho": p["caminho"], "branch_base": p["branch_base"], **estado,
            "modulos": modulos(p["id"], estado["branch"]), "tipos_de_no": list(TIPOS_NO)}
