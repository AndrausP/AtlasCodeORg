"""Localiza um símbolo e o bloco dele. É análise de texto, não de compilador."""
import hashlib
import re

# Palavras que costumam anteceder uma definição (C#, TypeScript, Python, Java, Go).
_DEFINICAO = re.compile(
    r"\b(class|interface|record|struct|enum|def|func|function|public|private|protected|internal|"
    r"static|async|export|const)\b")
JANELA = 5


def nome_curto(simbolo: str) -> str:
    return re.split(r"[.:#]", simbolo.split("(")[0].strip())[-1]


def _padrao(simbolo: str) -> re.Pattern:
    return re.compile(rf"(?<![\w$]){re.escape(nome_curto(simbolo))}(?![\w$])")


def cita(texto: str, simbolo: str) -> bool:
    return bool(nome_curto(simbolo)) and bool(_padrao(simbolo).search(texto))


def localizar(linhas: list[str], simbolo: str, linha: int = 0) -> int:
    """Número (1-based) da linha do símbolo, ou 0. Prefere definição e a mais próxima."""
    if not nome_curto(simbolo):
        return 0
    padrao = _padrao(simbolo)
    achados = [i for i, texto in enumerate(linhas, 1) if padrao.search(texto)]
    if not achados:
        return 0
    perto = [i for i in achados if linha and abs(i - linha) <= JANELA]
    definicoes = [i for i in achados if _DEFINICAO.search(linhas[i - 1])]
    candidatos = [i for i in perto if i in definicoes] or definicoes or perto or achados
    return min(candidatos, key=lambda i: abs(i - linha))


def bloco(linhas: list[str], inicio: int, maximo: int = 200) -> tuple[int, int]:
    """Intervalo (1-based, inclusivo) do bloco que começa em `inicio`."""
    if not 0 < inicio <= len(linhas):
        return (0, 0)
    primeira = linhas[inicio - 1]
    recuo = len(primeira) - len(primeira.lstrip())
    fim_maximo = min(len(linhas), inicio + maximo - 1)
    abertas = 0
    abriu = False
    for i in range(inicio, fim_maximo + 1):
        texto = linhas[i - 1]
        abertas += texto.count("{") - texto.count("}")
        abriu = abriu or "{" in texto
        if abriu and abertas <= 0:
            return (inicio, i)
        if not abriu:
            if i == inicio and texto.rstrip().endswith(";"):
                return (inicio, i)
            seguinte = linhas[i] if i < len(linhas) else ""
            # Sem chaves (Python): o bloco acaba quando o recuo volta.
            if (i > inicio and seguinte.strip() and not seguinte.lstrip().startswith("{")
                    and len(seguinte) - len(seguinte.lstrip()) <= recuo):
                return (inicio, i)
    return (inicio, fim_maximo)


def impressao(linhas: list[str], inicio: int) -> str:
    """Hash do bloco, ignorando espaços, para saber se o trecho mudou."""
    a, b = bloco(linhas, inicio)
    if not a:
        return ""
    texto = "\n".join("".join(l.split()) for l in linhas[a - 1:b] if l.strip())
    return hashlib.sha256(texto.encode()).hexdigest()[:16]
