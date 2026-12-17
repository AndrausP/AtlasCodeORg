import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from atlas import api, estudo, exemplo, fluxo, rastros, repo, simbolos, tokens

MODULO = "finalizar pedido"


@pytest.fixture()
def loja(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_DB", str(tmp_path / "atlas.db"))
    return exemplo.criar()


def foto(raiz):
    return repo._git(raiz, "for-each-ref"), repo.atual(raiz)


def test_exemplo_confere_todas_as_ligacoes_com_codigo(loja):
    mapa = fluxo.obter_fluxo(loja["id"], MODULO, "main")
    sem_prova = [(l["de"], l["para"]) for l in mapa["ligacoes"] if not l["verificada"]]
    assert sem_prova == [("loja/pagamento.py#cobrar_cartao", "externo:operadora")]
    assert {n["estado"] for n in mapa["nos"]} == {"atual", "externo"}


def test_no_inventado_e_recusado_e_nada_e_salvo(loja):
    with pytest.raises(fluxo.ErroFluxo, match="não aparece"):
        fluxo.salvar_fluxo(loja["id"], {"modulo": "inventado", "nos": [
            {"id": "a", "arquivo": "loja/api.py", "simbolo": "nao_existe"}]})
    assert "inventado" not in [m["modulo"] for m in fluxo.modulos(loja["id"])]


def test_ligacao_sem_evidencia_fica_tracejada(loja):
    r = fluxo.salvar_fluxo(loja["id"], {"modulo": "x", "nos": [
        {"id": "a", "arquivo": "loja/api.py", "simbolo": "post_pedido"},
        {"id": "b", "arquivo": "loja/banco.py", "simbolo": "gravar_pedido"}],
        "ligacoes": [{"de": "a", "para": "b", "evidencia": "loja/api.py:7"}]})
    assert r["ligacoes_conferidas"] == 0 and r["nao_conferidas"] == ["a -> b"]


@pytest.mark.parametrize("ruim", ["../fora.py", "C:/Windows/win.ini", ".env", "config/.env.local",
                                  "chaves/a.pem", ".git/config"])
def test_caminho_perigoso_e_recusado(loja, ruim):
    with pytest.raises(repo.ErroRepo):
        repo.normalizar(loja["caminho"], ruim)


@pytest.mark.parametrize("ref", ["--output=x", "-h", ""])
def test_referencia_que_parece_opcao_e_recusada(loja, ref):
    with pytest.raises(repo.ErroRepo):
        repo.resolver(loja["caminho"], ref)


def test_branches_e_comparacao_nao_mexem_no_repositorio(loja):
    antes = foto(loja["caminho"])
    nomes = {b["nome"]: b for b in fluxo.resumo_branches(loja["id"])["branches"]}
    assert nomes["feature/pix"]["a_frente"] == 1 and nomes["main"]["mapas"] == 2
    d = fluxo.comparar(loja["id"], MODULO, "main", "feature/pix")
    estados = {n["titulo"]: n["diff"] for n in d["nos"]}
    assert estados["Cobrar no Pix"] == "novo"
    assert estados["Finalizar pedido"] == "mudou"
    assert estados["POST /pedidos"] == "igual"
    assert {"de": "loja/pedidos.py#finalizar_pedido", "para": "loja/pagamento.py#cobrar_cartao",
            "diff": "removido"}.items() <= next(
        l for l in d["ligacoes"] if l["diff"] == "removido").items()
    assert {"arquivo": "loja/avisos.py", "mudanca": "novo", "no_mapa": True} in d["arquivos"]
    assert foto(loja["caminho"]) == antes


def test_branch_sem_mapa_herda_da_base_e_aponta_o_que_mudou(loja):
    mapa = fluxo.obter_fluxo(loja["id"], MODULO, "fix/estoque")
    assert mapa["herdado"] and mapa["branch_do_mapa"] == "main"
    mudados = [n["titulo"] for n in mapa["nos"] if n["estado"] == "mudou"]
    assert mudados == ["Reservar estoque"]


def test_desenhe_antes_de_ver(loja):
    desenho = [{"de": "loja/api.py#post_pedido", "para": "loja/pedidos.py#finalizar_pedido"},
               {"de": "loja/api.py#post_pedido", "para": "loja/banco.py#gravar_pedido"}]
    r = estudo.corrigir(loja["id"], MODULO, desenho, "main")
    assert (len(r["certas"]), len(r["erradas"]), len(r["faltantes"])) == (1, 1, 6)
    assert estudo.tentativas(loja["id"], MODULO)[0]["certas"] == 1


def test_revisao_espacada(loja):
    card = estudo.cards(loja["id"])[0]
    assert estudo.revisar(card["id"], True)["dias"] == 1
    assert estudo.revisar(card["id"], True)["dias"] == 3
    assert estudo.revisar(card["id"], False)["dias"] == 0


@pytest.mark.parametrize("texto, segredo", [
    ("Password=abc123;Server=x", "abc123"), ('{"token": "zzz999"}', "zzz999"),
    ("Authorization: Bearer abcdefgh12345", "abcdefgh12345"),
    ("postgres://user:hunter2@host/db", "hunter2"), ("chave sk-ant-abcdefghijklmnop", "abcdefghijklmnop")])
def test_segredo_no_log_e_mascarado(texto, segredo):
    assert segredo not in rastros.mascarar(texto)


def test_blocos_com_chaves_e_por_recuo():
    cs = ["public void A()", "{", "  B();", "}", "public void B() { }"]
    py = ["def a():", "    b()", "", "def b():", "    pass"]
    assert simbolos.bloco(cs, 1) == (1, 4)
    assert simbolos.bloco(py, 1) == (1, 3)


def test_tokens_nao_contam_a_mesma_resposta_duas_vezes(tmp_path, monkeypatch):
    pasta = tmp_path / "t" / "proj"
    pasta.mkdir(parents=True)
    linha = json.dumps({"timestamp": tokens.datetime.now().astimezone().isoformat(), "requestId": "r1",
                        "sessionId": "s1", "cwd": str(tmp_path), "message": {
                            "id": "m1", "model": "modelo-x", "content": [],
                            "usage": {"input_tokens": 10, "output_tokens": 5}}})
    (pasta / "s1.jsonl").write_text(linha + "\n" + linha + "\n", "utf-8")
    monkeypatch.setenv("ATLAS_TRANSCRITOS", str(tmp_path / "t"))
    total = tokens.resumo(7)["total"]
    assert (total["entrada"], total["saida"], total["respostas"]) == (10, 5, 1)
    assert tokens.resumo(7, str(tmp_path / "outro"))["total"]["respostas"] == 0


def test_api_so_atende_este_computador(loja):
    local = TestClient(api.app, base_url="http://127.0.0.1")
    assert local.get("/api/projetos").status_code == 200
    assert local.get("/api/projetos", headers={"host": "atlas.exemplo.com"}).status_code == 403
    assert local.get("/api/projetos", headers={"origin": "http://exemplo.com"}).status_code == 403
    assert local.post("/api/exemplo", content="x",
                      headers={"content-type": "text/plain"}).status_code == 415
    r = local.get(f"/api/projetos/{loja['id']}/trecho",
                  params={"modulo": MODULO, "no": "loja/pedidos.py#finalizar_pedido"})
    assert "def finalizar_pedido" in r.json()["linhas"][0]


def test_registrar_pasta_de_usuario_e_recusado(loja):
    with pytest.raises(fluxo.ErroFluxo):
        fluxo.registrar_projeto("tudo", "~")


# ---- Execuções: captura automática, relato, estatísticas ----

CODIGO_MINI = '''def principal(n):
    return somar(n) + 1


def somar(n):
    if n < 0:
        raise ValueError("negativo")
    return n


def nunca_chamada():
    return 0
'''


@pytest.fixture()
def mini(tmp_path, monkeypatch):
    """Projeto git de verdade com três funções mapeadas e um servidor do Atlas numa porta livre."""
    import socket
    import threading
    import time
    import uvicorn

    monkeypatch.setenv("ATLAS_DB", str(tmp_path / "atlas.db"))
    raiz = tmp_path / "mini-projeto"
    (raiz / "mini").mkdir(parents=True)
    (raiz / "mini" / "app.py").write_text(CODIGO_MINI, encoding="utf-8")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    for comando in (["init", "-b", "main"], ["add", "."], ["commit", "-m", "inicio"]):
        subprocess.run(git + comando, cwd=raiz, check=True, capture_output=True)
    p = fluxo.registrar_projeto("Mini", str(raiz), "main")
    no = lambda simbolo, titulo: {"id": f"mini/app.py#{simbolo}", "tipo": "logica", "titulo": titulo,
                                  "arquivo": "mini/app.py", "simbolo": simbolo}
    fluxo.salvar_fluxo(p["id"], {"modulo": "somar", "nos": [
        no("principal", "Principal"), no("somar", "Somar"), no("nunca_chamada", "Nunca chamada")],
        "ligacoes": [{"de": "mini/app.py#principal", "para": "mini/app.py#somar", "evidencia": "mini/app.py:2"}]})

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    servidor = uvicorn.Server(uvicorn.Config(api.app, host="127.0.0.1", port=porta, log_level="warning"))
    threading.Thread(target=servidor.run, daemon=True).start()
    while not servidor.started:
        time.sleep(0.02)
    yield {"projeto": p, "raiz": raiz, "url": f"http://127.0.0.1:{porta}", "pasta": tmp_path}
    servidor.should_exit = True


def rastrear(mini, valor: int):
    pasta = mini["pasta"]
    (pasta / f"driver{valor}.py").write_text(
        f"import sys\nsys.path.insert(0, r'{mini['raiz']}')\nfrom mini import app\nprint(app.principal({valor}))\n",
        encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(Path(__file__).parents[1] / "atlas_rastro.py"), "--projeto", str(mini["projeto"]["id"]),
         "--modulo", "somar", "--url", mini["url"], "--", str(pasta / f"driver{valor}.py")],
        capture_output=True, text=True, timeout=60)


def test_captura_automatica_registra_passos_na_ordem_com_falha_e_local(mini):
    ok = rastrear(mini, 2)
    assert ok.returncode == 0 and "3" in ok.stdout and "2 passos" in ok.stderr
    quebrou = rastrear(mini, -1)
    assert quebrou.returncode == 1 and "ValueError" in quebrou.stderr  # o erro do programa continua visível

    lista = rastros.listar(mini["projeto"]["id"], "somar")
    assert [e["status"] for e in lista] == ["erro", "ok"]
    certo = rastros.detalhe(lista[1]["id"])["passos"]
    assert [p["chave"] for p in certo] == ["mini/app.py#principal", "mini/app.py#somar"]
    assert certo[0]["arquivo"] == "mini/app.py" and certo[0]["linha"] > 0

    ruim = rastros.detalhe(lista[0]["id"])["passos"]
    assert [p["status"] for p in ruim] == ["erro", "erro"]
    assert "ValueError: negativo (mini/app.py:7)" in ruim[1]["log"]  # onde nasceu o erro
    assert "veio de dentro" in ruim[0]["log"]


def test_relato_aponta_onde_falhou_e_o_ultimo_passo_bom(mini):
    with pytest.raises(fluxo.ErroFluxo, match="nenhuma execução"):
        rastros.ultima(mini["projeto"]["id"])
    rastrear(mini, -1)
    texto = rastros.relato(rastros.ultima(mini["projeto"]["id"], so_erros=True))
    assert "FALHOU" in texto and "ValueError: negativo" in texto and "mini/app.py" in texto


def test_estatisticas_mostram_tempo_erro_e_codigo_que_nunca_rodou(mini):
    rastrear(mini, 2)
    rastrear(mini, 3)
    rastrear(mini, -1)
    e = rastros.estatisticas(mini["projeto"]["id"], "somar", "main")
    somar = e["nos"]["mini/app.py#somar"]
    assert e["execucoes"] == 3 and somar["chamadas"] == 3 and somar["erros"] == 1
    assert somar["max_ms"] >= somar["p95_ms"] >= 0
    assert e["nunca"] == ["mini/app.py#nunca_chamada"]
    assert e["cobertura"] == {"total": 3, "executados": 2}


def test_api_expoe_relato_estatisticas_e_comando_do_capturador(mini):
    rastrear(mini, -1)
    cliente = TestClient(api.app, base_url="http://127.0.0.1")
    eid = cliente.get(f"/api/projetos/{mini['projeto']['id']}/execucoes").json()[0]["id"]
    assert "Onde falhou" in cliente.get(f"/api/execucoes/{eid}/relato").json()["texto"]
    est = cliente.get(f"/api/projetos/{mini['projeto']['id']}/estatisticas", params={"modulo": "somar"}).json()
    assert est["nos"]["mini/app.py#somar"]["erros"] == 1
    assert "atlas_rastro.py" in cliente.get("/api/conexao").json()["rastrear"]
