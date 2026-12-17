"""Projeto de exemplo: uma lojinha fictícia com três branches, mapas, cards e execuções.

É o único lugar do Atlas que escreve em um repositório, e só no que ele mesmo cria
em dados/exemplo-loja.
"""
import subprocess
from pathlib import Path

from . import db, estudo, fluxo, rastros, repo

NOME = "Loja de exemplo"

PRINCIPAL = {
    "loja/api.py": '''from loja.atendente import responder
from loja.pedidos import finalizar_pedido


def post_pedido(corpo):
    """POST /pedidos"""
    return finalizar_pedido(corpo["cliente"], corpo["itens"])


def post_pergunta(corpo):
    """POST /atendente"""
    return responder(corpo["texto"])
''',
    "loja/pedidos.py": '''from loja import banco, estoque, pagamento


def finalizar_pedido(cliente, itens):
    estoque.reservar(itens)
    total = calcular_total(itens)
    pagamento.cobrar_cartao(cliente, total)
    return banco.gravar_pedido(cliente, itens, total)


def calcular_total(itens):
    return sum(i["preco"] * i["quantidade"] for i in itens)
''',
    "loja/estoque.py": '''from loja import banco


def reservar(itens):
    for item in itens:
        banco.baixar_estoque(item["produto"], item["quantidade"])
''',
    "loja/pagamento.py": '''from loja import operadora


def cobrar_cartao(cliente, total):
    return operadora.autorizar(cliente["cartao"], total)
''',
    "loja/banco.py": '''PEDIDOS = []
ESTOQUE = {"caneca": 12, "camiseta": 4}


def gravar_pedido(cliente, itens, total):
    PEDIDOS.append({"cliente": cliente["nome"], "itens": itens, "total": total})
    return len(PEDIDOS)


def baixar_estoque(produto, quantidade):
    if ESTOQUE.get(produto, 0) < quantidade:
        raise ValueError("sem estoque")
    ESTOQUE[produto] -= quantidade


def buscar_produtos(texto):
    return [p for p in ESTOQUE if p in texto.lower()]
''',
    "loja/atendente.py": '''from loja import banco, modelo


def responder(texto):
    produtos = banco.buscar_produtos(texto)
    pedido = montar_pedido(texto, produtos)
    return modelo.gerar(pedido)


def montar_pedido(texto, produtos):
    return f"Produtos: {produtos}. Cliente perguntou: {texto}"
''',
    "loja/modelo.py": '''def gerar(pedido):
    # Em um sistema real, aqui sairia a chamada ao modelo de linguagem.
    return f"(resposta do modelo para: {pedido[:40]})"
''',
}

PIX = {
    "loja/pedidos.py": '''from loja import avisos, banco, estoque, pagamento


def finalizar_pedido(cliente, itens):
    estoque.reservar(itens)
    total = calcular_total(itens)
    pagamento.cobrar(cliente, total)
    numero = banco.gravar_pedido(cliente, itens, total)
    avisos.enviar_comprovante(cliente, numero)
    return numero


def calcular_total(itens):
    return sum(i["preco"] * i["quantidade"] for i in itens)
''',
    "loja/pagamento.py": '''from loja import operadora


def cobrar(cliente, total):
    if cliente.get("forma") == "pix":
        return cobrar_pix(cliente, total)
    return cobrar_cartao(cliente, total)


def cobrar_cartao(cliente, total):
    return operadora.autorizar(cliente["cartao"], total)


def cobrar_pix(cliente, total):
    return operadora.gerar_qrcode(cliente["chave_pix"], total)
''',
    "loja/avisos.py": '''def enviar_comprovante(cliente, numero):
    print(f"Comprovante do pedido {numero} para {cliente['nome']}")
''',
}

ESTOQUE_CORRIGIDO = {
    "loja/estoque.py": '''from loja import banco


def reservar(itens):
    if not itens:
        raise ValueError("pedido vazio")
    for item in itens:
        banco.baixar_estoque(item["produto"], item["quantidade"])
''',
}


def _no(arquivo, simbolo, tipo, titulo):
    return {"id": f"{arquivo}#{simbolo}", "tipo": tipo, "titulo": titulo, "arquivo": arquivo,
            "simbolo": simbolo, "linha": 0}


API = _no("loja/api.py", "post_pedido", "endpoint", "POST /pedidos")
FINALIZAR = _no("loja/pedidos.py", "finalizar_pedido", "logica", "Finalizar pedido")
RESERVAR = _no("loja/estoque.py", "reservar", "logica", "Reservar estoque")
TOTAL = _no("loja/pedidos.py", "calcular_total", "logica", "Calcular total")
BAIXAR = _no("loja/banco.py", "baixar_estoque", "dados", "Baixar estoque")
GRAVAR = _no("loja/banco.py", "gravar_pedido", "dados", "Gravar pedido")
CARTAO = _no("loja/pagamento.py", "cobrar_cartao", "logica", "Cobrar no cartão")
COBRAR = _no("loja/pagamento.py", "cobrar", "logica", "Escolher a cobrança")
PIX_NO = _no("loja/pagamento.py", "cobrar_pix", "logica", "Cobrar no Pix")
AVISO = _no("loja/avisos.py", "enviar_comprovante", "logica", "Enviar comprovante")
OPERADORA = {"id": "externo:operadora", "tipo": "externo", "titulo": "Operadora de pagamento"}


def _lig(raiz: Path, de, para, tipo="chama"):
    """Acha no arquivo a linha em que a origem cita o destino, para servir de evidência."""
    evidencia = ""
    if de.get("arquivo") and para.get("simbolo"):
        linhas = (raiz / de["arquivo"]).read_text("utf-8").splitlines()
        inicio = next((i for i, l in enumerate(linhas) if f"def {de['simbolo']}(" in l), 0)
        for i in range(inicio + 1, len(linhas)):
            if para["simbolo"] + "(" in linhas[i]:
                evidencia = f"{de['arquivo']}:{i + 1}"
                break
    return {"de": de["id"], "para": para["id"], "tipo": tipo, "evidencia": evidencia}


def _git(raiz: Path, *argumentos):
    subprocess.run(["git", "-C", str(raiz), "-c", "user.name=Atlas Exemplo",
                    "-c", "user.email=exemplo@atlas.local", "-c", "commit.gpgsign=false",
                    "-c", "core.autocrlf=false", *argumentos], check=True, capture_output=True,
                   creationflags=repo.SEM_JANELA)


def _escrever(raiz: Path, arquivos: dict, mensagem: str):
    for relativo, texto in arquivos.items():
        destino = raiz / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, "utf-8", newline="\n")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", mensagem)


def _criar_repositorio(raiz: Path):
    raiz.mkdir(parents=True, exist_ok=True)
    _git(raiz, "init", "-q", "-b", "main")
    _escrever(raiz, PRINCIPAL, "feat: loja com pedidos e atendente")
    _git(raiz, "checkout", "-q", "-b", "feature/pix")
    _escrever(raiz, PIX, "feat: pagamento por pix e comprovante")
    _git(raiz, "checkout", "-q", "-b", "fix/estoque", "main")
    _escrever(raiz, ESTOQUE_CORRIGIDO, "fix: recusar pedido sem itens")
    _git(raiz, "checkout", "-q", "main")


def _mapas(projeto_id: int, raiz: Path):
    fluxo.salvar_fluxo(projeto_id, {"modulo": "finalizar pedido",
        "nos": [API, FINALIZAR, RESERVAR, TOTAL, BAIXAR, CARTAO, GRAVAR, OPERADORA],
        "ligacoes": [_lig(raiz, API, FINALIZAR), _lig(raiz, FINALIZAR, RESERVAR),
                     _lig(raiz, FINALIZAR, TOTAL), _lig(raiz, FINALIZAR, CARTAO),
                     _lig(raiz, FINALIZAR, GRAVAR, "grava"), _lig(raiz, RESERVAR, BAIXAR, "grava"),
                     _lig(raiz, CARTAO, OPERADORA, "envia")]})
    pergunta = _no("loja/api.py", "post_pergunta", "endpoint", "POST /atendente")
    responder = _no("loja/atendente.py", "responder", "logica", "Responder cliente")
    buscar = _no("loja/banco.py", "buscar_produtos", "dados", "Buscar produtos")
    montar = _no("loja/atendente.py", "montar_pedido", "logica", "Montar o pedido ao modelo")
    gerar = _no("loja/modelo.py", "gerar", "ia", "Chamar o modelo")
    fluxo.salvar_fluxo(projeto_id, {"modulo": "atendente com IA",
        "nos": [pergunta, responder, buscar, montar, gerar],
        "ligacoes": [_lig(raiz, pergunta, responder), _lig(raiz, responder, buscar, "lê"),
                     _lig(raiz, responder, montar), _lig(raiz, responder, gerar)]})
    _git(raiz, "checkout", "-q", "feature/pix")
    try:
        fluxo.salvar_fluxo(projeto_id, {"modulo": "finalizar pedido",
            "nos": [API, FINALIZAR, RESERVAR, TOTAL, BAIXAR, COBRAR, CARTAO, PIX_NO, GRAVAR, AVISO, OPERADORA],
            "ligacoes": [_lig(raiz, API, FINALIZAR), _lig(raiz, FINALIZAR, RESERVAR),
                         _lig(raiz, FINALIZAR, TOTAL), _lig(raiz, FINALIZAR, COBRAR),
                         _lig(raiz, COBRAR, CARTAO), _lig(raiz, COBRAR, PIX_NO),
                         _lig(raiz, FINALIZAR, GRAVAR, "grava"), _lig(raiz, FINALIZAR, AVISO),
                         _lig(raiz, RESERVAR, BAIXAR, "grava"), _lig(raiz, CARTAO, OPERADORA, "envia"),
                         _lig(raiz, PIX_NO, OPERADORA, "envia")]})
    finally:
        _git(raiz, "checkout", "-q", "main")


def _cards(pid: int):
    for no, pergunta, resposta in (
        (FINALIZAR, "O que acontece se faltar estoque?",
         "O pedido para na reserva: baixar_estoque levanta erro antes de cobrar o cliente."),
        (FINALIZAR, "O pedido é gravado antes ou depois da cobrança?",
         "Depois. Primeiro reserva o estoque, calcula o total, cobra e só então grava."),
        (RESERVAR, "Qual o risco desta reserva?",
         "Se a cobrança falhar, o estoque já foi baixado e nada devolve. É um bom bug para corrigir."),
        (TOTAL, "Como o total é calculado?", "Soma de preço vezes quantidade de cada item."),
    ):
        estudo.salvar_card(pid, "finalizar pedido", no["id"], pergunta, resposta)


def _execucoes(pid: int):
    def passo(no, ms, log, status="ok", entrada=0, saida=0):
        return {"no": no["id"], "titulo": no["titulo"], "duracao_ms": ms, "log": log, "status": status,
                "tokens_entrada": entrada, "tokens_saida": saida}

    rastros.registrar({"projeto": pid, "modulo": "finalizar pedido", "nome": "Pedido de 2 canecas", "passos": [
        passo(API, 4, "recebido pedido com 1 item"), passo(FINALIZAR, 6, "cliente identificado"),
        passo(RESERVAR, 12, "2 canecas reservadas"), passo(TOTAL, 1, "total 59.80"),
        passo(CARTAO, 640, "autorizado pela operadora"), passo(GRAVAR, 18, "pedido 1 gravado")]})
    rastros.registrar({"projeto": pid, "modulo": "finalizar pedido", "nome": "Pedido sem estoque", "passos": [
        passo(API, 3, "recebido pedido com 1 item"), passo(FINALIZAR, 4, "cliente identificado"),
        passo(RESERVAR, 9, "reservando 9 camisetas"), passo(BAIXAR, 2, "ValueError: sem estoque", "erro")]})
    rastros.registrar({"projeto": pid, "modulo": "atendente com IA", "nome": "Pergunta sobre caneca", "passos": [
        {"no": "loja/api.py#post_pergunta", "titulo": "POST /atendente", "duracao_ms": 3},
        {"no": "loja/banco.py#buscar_produtos", "titulo": "Buscar produtos", "duracao_ms": 7,
         "log": "1 produto encontrado"},
        {"no": "loja/modelo.py#gerar", "titulo": "Chamar o modelo", "duracao_ms": 1830,
         "tokens_entrada": 412, "tokens_saida": 96, "log": "resposta gerada"}]})


def criar() -> dict:
    raiz = db.caminho_banco().parent / "exemplo-loja"
    existente = next((p for p in fluxo.projetos() if Path(p["caminho"]) == raiz.resolve()), None)
    if existente:
        return existente
    if not (raiz / ".git").is_dir():
        _criar_repositorio(raiz)
    p = fluxo.registrar_projeto(NOME, str(raiz), "main")
    _mapas(p["id"], raiz)
    _cards(p["id"])
    _execucoes(p["id"])
    return p
