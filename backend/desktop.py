"""Atlas como aplicativo: servidor local em segundo plano e uma janela nativa (WebView2)."""
import ctypes
import socket
import sys
import threading
import time

from atlas import db

HOST, PORTA = "127.0.0.1", 8777  # porta fixa: programas observados enviam execuções para ela


def avisar(texto: str):
    ctypes.windll.user32.MessageBoxW(None, texto, "Atlas", 0x30)


def reservar_porta() -> socket.socket | None:
    """Ocupa a porta antes de tudo; falha se outro Atlas (ou outro programa) já estiver nela."""
    soquete = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        soquete.bind((HOST, PORTA))
    except OSError:
        soquete.close()
        return None
    return soquete


def main():
    db.DADOS.mkdir(parents=True, exist_ok=True)
    if sys.stderr is None:  # executável sem console: erros vão para um arquivo
        sys.stdout = sys.stderr = open(db.DADOS / "atlas.log", "w", encoding="utf-8", buffering=1)

    soquete = reservar_porta()
    if soquete is None:
        avisar(f"A porta {PORTA} já está em uso.\n\nO Atlas já está aberto? Feche o outro e tente de novo.")
        return 1

    import uvicorn
    import webview

    from atlas.api import app

    servidor = uvicorn.Server(uvicorn.Config(app, log_config=None, log_level="warning"))
    linha = threading.Thread(target=servidor.run, kwargs={"sockets": [soquete]}, daemon=True)
    linha.start()
    limite = time.monotonic() + 20
    while not servidor.started:
        if not linha.is_alive() or time.monotonic() > limite:
            avisar(f"O Atlas não conseguiu iniciar.\n\nDetalhes em {db.DADOS / 'atlas.log'}")
            return 1
        time.sleep(0.05)

    webview.settings["ALLOW_DOWNLOADS"] = True  # exportar o mapa (SVG, PNG, JSON, Mermaid)
    webview.create_window("Atlas", f"http://{HOST}:{PORTA}", width=1400, height=900,
                          min_size=(900, 600), background_color="#000000", text_select=True)
    try:
        # Perfil persistente: a interface lembra o projeto escolhido.
        webview.start(gui="edgechromium", private_mode=False, storage_path=str(db.DADOS / "janela"))
    finally:
        servidor.should_exit = True
        linha.join(timeout=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
