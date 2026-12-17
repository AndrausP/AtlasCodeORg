"""Acesso somente leitura ao repositório registrado.

Nenhuma função aqui escreve no projeto: nada de checkout, commit, fetch ou merge.
"""
import os
import subprocess
from pathlib import Path

SEM_GIT = "sem-git"
TAMANHO_MAXIMO = 2_000_000
# No aplicativo (sem console) cada processo filho abriria uma janela preta.
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Arquivos que o Atlas nunca abre, mesmo dentro do projeto.
_NOMES_PROIBIDOS = {"appsettings.production.json", "id_rsa", "id_ed25519", "secrets.json"}
_EXTENSOES_PROIBIDAS = {".pfx", ".pem", ".key", ".p12", ".keystore", ".snk"}


class ErroRepo(Exception):
    pass


def proibido(relativo: str) -> bool:
    nome = Path(relativo).name.lower()
    return (nome == ".env" or nome.startswith(".env.") or nome in _NOMES_PROIBIDOS
            or Path(nome).suffix in _EXTENSOES_PROIBIDAS)


def normalizar(raiz: str, relativo: str) -> str:
    """Devolve o caminho relativo com barras normais, ou falha se sair do projeto."""
    if not relativo or "\x00" in relativo:
        raise ErroRepo("caminho vazio ou inválido")
    base = Path(raiz).resolve()
    alvo = (base / relativo).resolve()
    if not alvo.is_relative_to(base) or alvo == base:
        raise ErroRepo(f"caminho fora do projeto: {relativo}")
    limpo = alvo.relative_to(base).as_posix()
    if proibido(limpo) or limpo.split("/")[0] == ".git":
        raise ErroRepo(f"arquivo protegido, o Atlas não abre: {limpo}")
    return limpo


def _git(raiz: str, *argumentos: str) -> str:
    # fsmonitor e hooks do repositório podem executar programas: desligados.
    comando = ["git", "-C", raiz, "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}",
               "-c", "core.quotepath=off", *argumentos]
    ambiente = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    try:
        r = subprocess.run(comando, capture_output=True, timeout=30, env=ambiente,
                           stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
    except (OSError, subprocess.TimeoutExpired) as erro:
        raise ErroRepo(f"git não respondeu: {erro}") from erro
    if r.returncode != 0:
        raise ErroRepo(r.stderr.decode("utf-8", "replace").strip() or "git falhou")
    return r.stdout.decode("utf-8", "replace")


def tem_git(raiz: str) -> bool:
    try:
        topo = _git(raiz, "rev-parse", "--show-toplevel").strip()
    except ErroRepo:
        return False
    return Path(topo).resolve() == Path(raiz).resolve()


def resolver(raiz: str, ref: str) -> str:
    if not ref or ref.startswith("-"):
        raise ErroRepo(f"referência inválida: {ref!r}")
    return _git(raiz, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").strip()


def atual(raiz: str) -> dict:
    """Branch em uso, commit e se há mudança sem commit."""
    if not tem_git(raiz):
        return {"git": False, "branch": SEM_GIT, "commit": "", "sujo": False}
    try:
        branch = _git(raiz, "symbolic-ref", "--short", "HEAD").strip()
    except ErroRepo:
        branch = _git(raiz, "rev-parse", "--short", "HEAD").strip()
    try:
        commit = resolver(raiz, "HEAD")
    except ErroRepo:
        commit = ""
    sujo = bool(_git(raiz, "status", "--porcelain").strip())
    return {"git": True, "branch": branch, "commit": commit, "sujo": sujo}


def base_padrao(raiz: str) -> str:
    if not tem_git(raiz):
        return SEM_GIT
    for nome in ("main", "master", "develop"):
        try:
            resolver(raiz, f"refs/heads/{nome}")
            return nome
        except ErroRepo:
            continue
    return atual(raiz)["branch"]


def branches(raiz: str, base: str) -> list[dict]:
    if not tem_git(raiz):
        return []
    formato = "%(refname)%00%(committerdate:iso8601-strict)%00%(authorname)%00%(subject)"
    saida = _git(raiz, "for-each-ref", f"--format={formato}", "refs/heads", "refs/remotes")
    em_uso = atual(raiz)["branch"]
    lista = []
    for linha in saida.splitlines():
        ref, data, autor, assunto = linha.split("\x00", 3)
        remota = ref.startswith("refs/remotes/")
        nome = ref.removeprefix("refs/remotes/").removeprefix("refs/heads/")
        if remota and nome.endswith("/HEAD"):
            continue
        item = {"nome": nome, "remota": remota, "data": data, "autor": autor, "assunto": assunto,
                "em_uso": not remota and nome == em_uso, "a_frente": 0, "atras": 0,
                "incorporada": False}
        try:
            atras, a_frente = _git(raiz, "rev-list", "--left-right", "--count",
                                   "--end-of-options", f"{resolver(raiz, base)}...{resolver(raiz, ref)}"
                                   ).split()
            item.update(a_frente=int(a_frente), atras=int(atras),
                        incorporada=int(a_frente) == 0 and nome != base)
        except (ErroRepo, ValueError):
            pass
        lista.append(item)
    lista.sort(key=lambda b: b["data"], reverse=True)
    return lista


def arquivos_alterados(raiz: str, a: str, b: str) -> list[dict]:
    if not tem_git(raiz):
        return []
    saida = _git(raiz, "diff", "--no-ext-diff", "--no-textconv", "--name-status", "--no-renames",
                 "--end-of-options", resolver(raiz, a), resolver(raiz, b))
    mudancas = {"A": "novo", "D": "removido", "M": "alterado"}
    return [{"arquivo": arquivo, "mudanca": mudancas.get(estado[0], "alterado")}
            for estado, arquivo in (l.split("\t", 1) for l in saida.splitlines() if "\t" in l)]


class Leitor:
    """Lê arquivos de um ponto do projeto: uma branch ou o disco (ref=None)."""

    def __init__(self, raiz: str, ref: str | None = None):
        self.raiz = raiz
        self.commit = resolver(raiz, ref) if ref else None
        self._cache: dict[str, list[str] | None] = {}

    def linhas(self, relativo: str) -> list[str] | None:
        if relativo not in self._cache:
            self._cache[relativo] = self._ler(relativo)
        return self._cache[relativo]

    def _ler(self, relativo: str) -> list[str] | None:
        try:
            limpo = normalizar(self.raiz, relativo)
            if self.commit:
                texto = _git(self.raiz, "show", "--no-textconv", "--end-of-options",
                             f"{self.commit}:{limpo}")
            else:
                arquivo = Path(self.raiz) / limpo
                if arquivo.stat().st_size > TAMANHO_MAXIMO:
                    return None
                texto = arquivo.read_text("utf-8", "replace")
        except (ErroRepo, OSError):
            return None
        return texto.splitlines() if len(texto) <= TAMANHO_MAXIMO else None


def leitor_da_branch(raiz: str, branch: str) -> Leitor:
    """A branch em uso é lida do disco (inclui o que ainda não foi commitado)."""
    estado = atual(raiz)
    if not estado["git"] or branch == estado["branch"]:
        return Leitor(raiz)
    return Leitor(raiz, branch)
