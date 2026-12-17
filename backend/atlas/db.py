"""SQLite: um arquivo local em atlas/dados (no aplicativo, em %LOCALAPPDATA%\\Atlas)."""
import os
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# No aplicativo empacotado os arquivos do programa são descartáveis: os dados ficam fora deles.
EMPACOTADO = getattr(sys, "frozen", False)
RAIZ = Path(sys._MEIPASS) if EMPACOTADO else Path(__file__).resolve().parents[2]
DADOS = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Atlas" if EMPACOTADO else RAIZ / "dados"

ESQUEMA = """
create table if not exists projeto (
    id integer primary key, nome text not null, caminho text not null unique,
    branch_base text not null default '', criado_em text not null);
create table if not exists mapa (
    id integer primary key, projeto_id integer not null references projeto(id) on delete cascade,
    modulo text not null, branch text not null, commit_sha text not null,
    sujo integer not null default 0, criado_em text not null,
    unique (projeto_id, modulo, branch));
create table if not exists no (
    mapa_id integer not null references mapa(id) on delete cascade,
    chave text not null, tipo text not null, titulo text not null,
    arquivo text not null default '', linha integer not null default 0,
    simbolo text not null default '', verificado integer not null default 0,
    hash_trecho text not null default '', x real, y real,
    primary key (mapa_id, chave));
create table if not exists ligacao (
    mapa_id integer not null references mapa(id) on delete cascade,
    de text not null, para text not null, tipo text not null default 'chama',
    rotulo text not null default '', evidencia text not null default '',
    verificada integer not null default 0,
    primary key (mapa_id, de, para, tipo));
create table if not exists card (
    id integer primary key, projeto_id integer not null references projeto(id) on delete cascade,
    modulo text not null, alvo text not null, pergunta text not null, resposta text not null,
    intervalo integer not null default 0, revisar_em text not null, criado_em text not null,
    unique (projeto_id, modulo, alvo, pergunta));
create table if not exists tentativa (
    id integer primary key, projeto_id integer not null references projeto(id) on delete cascade,
    modulo text not null, quando text not null,
    certas integer not null, erradas integer not null, faltantes integer not null);
create table if not exists execucao (
    id integer primary key, projeto_id integer not null references projeto(id) on delete cascade,
    modulo text not null default '', nome text not null, status text not null, quando text not null);
create table if not exists passo (
    execucao_id integer not null references execucao(id) on delete cascade,
    ordem integer not null, chave text not null default '', titulo text not null default '',
    duracao_ms integer not null default 0, status text not null default 'ok', log text not null default '',
    tokens_entrada integer not null default 0, tokens_saida integer not null default 0,
    primary key (execucao_id, ordem));
create table if not exists experimento (
    id integer primary key, quando text not null, pedido text not null, resultados text not null);
"""


def caminho_banco() -> Path:
    return Path(os.environ.get("ATLAS_DB", DADOS / "atlas.db"))


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def conectar():
    caminho = caminho_banco()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho, timeout=10)
    conexao.row_factory = sqlite3.Row
    conexao.execute("pragma foreign_keys = on")
    conexao.executescript(ESQUEMA)
    try:
        yield conexao
        conexao.commit()
    finally:
        conexao.close()


def linhas(conexao, sql: str, *parametros) -> list[dict]:
    return [dict(r) for r in conexao.execute(sql, parametros)]


def uma(conexao, sql: str, *parametros) -> dict | None:
    r = conexao.execute(sql, parametros).fetchone()
    return dict(r) if r else None
