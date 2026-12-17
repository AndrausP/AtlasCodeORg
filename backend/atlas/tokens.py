"""Consumo do Claude Code, lido dos transcritos locais.

Só números, modelo, data e pasta. O texto das conversas não é guardado nem devolvido.
"""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

CAMPOS = {"entrada": "input_tokens", "saida": "output_tokens",
          "cache_lido": "cache_read_input_tokens", "cache_gravado": "cache_creation_input_tokens"}
_cache: dict[str, tuple[tuple, list]] = {}


def pasta_transcritos() -> Path:
    return Path(os.environ.get("ATLAS_TRANSCRITOS", Path.home() / ".claude" / "projects"))


def _ler(arquivo: Path) -> list[dict]:
    """Um registro por resposta do modelo (a mesma resposta aparece em várias linhas)."""
    respostas: dict[str, dict] = {}
    with arquivo.open(encoding="utf-8", errors="replace") as f:
        for linha in f:
            if '"usage"' not in linha:
                continue
            try:
                d = json.loads(linha)
                m = d["message"]
                uso = m["usage"]
                chave = f"{m.get('id')}:{d.get('requestId')}"
                quando = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone()
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
            item = {"chave": chave, "dia": quando.date().isoformat(), "quando": quando.isoformat(),
                    "modelo": m.get("model") or "?", "cwd": d.get("cwd") or "",
                    "sessao": d.get("sessionId") or arquivo.stem, "atlas": False,
                    **{nome: int(uso.get(campo) or 0) for nome, campo in CAMPOS.items()}}
            conteudo = m.get("content")
            item["atlas"] = isinstance(conteudo, list) and any(
                isinstance(p, dict) and str(p.get("name", "")).startswith("mcp__atlas__") for p in conteudo)
            anterior = respostas.get(chave)
            if anterior:
                item["atlas"] = item["atlas"] or anterior["atlas"]
            respostas[chave] = item
    return [r for r in respostas.values() if r["modelo"] != "<synthetic>"]


def _registros(desde: datetime) -> list[dict]:
    pasta = pasta_transcritos()
    if not pasta.is_dir():
        return []
    vistos: dict[str, dict] = {}
    for arquivo in pasta.rglob("*.jsonl"):
        try:
            info = arquivo.stat()
            if info.st_mtime < desde.timestamp():
                continue
            marca = (info.st_mtime_ns, info.st_size)
            if _cache.get(str(arquivo), (None,))[0] != marca:
                _cache[str(arquivo)] = (marca, _ler(arquivo))
        except OSError:
            continue
        for r in _cache[str(arquivo)][1]:
            vistos.setdefault(r["chave"], r)
    return list(vistos.values())


def _dentro(cwd: str, raiz: str) -> bool:
    if not cwd:
        return False
    a, b = os.path.normcase(os.path.normpath(cwd)), os.path.normcase(os.path.normpath(raiz))
    return a == b or a.startswith(b + os.sep)


def _somar(registros) -> dict:
    total = {nome: 0 for nome in CAMPOS}
    total["respostas"] = 0
    for r in registros:
        for nome in CAMPOS:
            total[nome] += r[nome]
        total["respostas"] += 1
    return total


def _agrupar(registros, chave) -> dict:
    grupos: dict = {}
    for r in registros:
        grupos.setdefault(chave(r), []).append(r)
    return grupos


def resumo(dias: int = 14, raiz: str = "") -> dict:
    dias = max(1, min(dias, 90))
    hoje = datetime.now().astimezone()
    primeiro = (hoje - timedelta(days=dias - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    corte = primeiro.date().isoformat()
    registros = [r for r in _registros(primeiro)
                 if r["dia"] >= corte and (not raiz or _dentro(r["cwd"], raiz))]

    por_dia = _agrupar(registros, lambda r: r["dia"])
    serie = [{"dia": d, **_somar(por_dia.get(d, []))}
             for d in ((primeiro + timedelta(days=i)).date().isoformat() for i in range(dias))]
    modelos = [{"modelo": m, **_somar(rs)} for m, rs in _agrupar(registros, lambda r: r["modelo"]).items()]
    sessoes = [{"sessao": s, "inicio": min(r["quando"] for r in rs), "fim": max(r["quando"] for r in rs),
                "pasta": Path(rs[0]["cwd"]).name if rs[0]["cwd"] else "?",
                "desenhou_mapa": any(r["atlas"] for r in rs), **_somar(rs)}
               for s, rs in _agrupar(registros, lambda r: r["sessao"]).items()]
    return {"total": _somar(registros), "dias": serie,
            "modelos": sorted(modelos, key=lambda m: -m["saida"]),
            "sessoes": sorted(sessoes, key=lambda s: s["fim"], reverse=True)[:40]}
