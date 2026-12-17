"""Cards com revisão espaçada e o exercício "desenhe antes de ver"."""
import random
from datetime import date, timedelta

from . import db, fluxo

INTERVALOS = (1, 3, 7, 16, 35)


def salvar_card(identificador, modulo: str, alvo: str, pergunta: str, resposta: str) -> dict:
    p = fluxo.projeto(identificador)
    if not all(t.strip() for t in (modulo, alvo, pergunta, resposta)):
        raise fluxo.ErroFluxo("o card precisa de módulo, alvo, pergunta e resposta")
    with db.conectar() as c:
        c.execute("""insert into card (projeto_id, modulo, alvo, pergunta, resposta, revisar_em, criado_em)
            values (?,?,?,?,?,?,?) on conflict (projeto_id, modulo, alvo, pergunta)
            do update set resposta = excluded.resposta""",
                  (p["id"], modulo.strip(), alvo.strip().replace("\\", "/"), pergunta.strip()[:300],
                   resposta.strip()[:4000], date.today().isoformat(), db.agora()))
    return {"salvo": True}


def cards(identificador, modulo: str = "", alvo: str = "", so_vencidos: bool = False) -> list[dict]:
    p = fluxo.projeto(identificador)
    sql, parametros = "select * from card where projeto_id=?", [p["id"]]
    for coluna, valor in (("modulo", modulo), ("alvo", alvo)):
        if valor:
            sql += f" and {coluna}=?"
            parametros.append(valor)
    if so_vencidos:
        sql += " and revisar_em <= ?"
        parametros.append(date.today().isoformat())
    with db.conectar() as c:
        return db.linhas(c, sql + " order by revisar_em, id", *parametros)


def revisar(card_id: int, acertou: bool) -> dict:
    with db.conectar() as c:
        card = db.uma(c, "select * from card where id=?", card_id)
        if not card:
            raise fluxo.ErroFluxo("card não encontrado")
        nivel = INTERVALOS.index(card["intervalo"]) if card["intervalo"] in INTERVALOS else -1
        intervalo = INTERVALOS[min(nivel + 1, len(INTERVALOS) - 1)] if acertou else 0
        proxima = (date.today() + timedelta(days=intervalo)).isoformat()
        c.execute("update card set intervalo=?, revisar_em=? where id=?", (intervalo, proxima, card_id))
    return {"revisar_em": proxima, "dias": intervalo}


def desafio(identificador, modulo: str, branch: str = "") -> dict:
    """Os nós do módulo, embaralhados e sem ligações."""
    mapa = fluxo.obter_fluxo(identificador, modulo, branch)
    nos = [{"id": n["id"], "tipo": n["tipo"], "titulo": n["titulo"]} for n in mapa["nos"]]
    random.shuffle(nos)
    return {"modulo": modulo, "nos": nos, "total_ligacoes": len({(l["de"], l["para"]) for l in mapa["ligacoes"]})}


def corrigir(identificador, modulo: str, desenho: list[dict], branch: str = "") -> dict:
    p = fluxo.projeto(identificador)
    mapa = fluxo.obter_fluxo(p["id"], modulo, branch)
    reais = {(l["de"], l["para"]) for l in mapa["ligacoes"]}
    suas = {(l["de"], l["para"]) for l in desenho}
    certas, erradas, faltantes = suas & reais, suas - reais, reais - suas
    with db.conectar() as c:
        c.execute("insert into tentativa (projeto_id, modulo, quando, certas, erradas, faltantes) values (?,?,?,?,?,?)",
                  (p["id"], modulo, db.agora(), len(certas), len(erradas), len(faltantes)))
    como_lista = lambda pares: [{"de": a, "para": b} for a, b in sorted(pares)]
    return {"certas": como_lista(certas), "erradas": como_lista(erradas), "faltantes": como_lista(faltantes)}


def tentativas(identificador, modulo: str) -> list[dict]:
    p = fluxo.projeto(identificador)
    with db.conectar() as c:
        return db.linhas(c, """select quando, certas, erradas, faltantes from tentativa
            where projeto_id=? and modulo=? order by id desc limit 12""", p["id"], modulo)
