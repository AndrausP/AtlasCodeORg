# -*- mode: python -*-
# Gera dois executáveis que dividem a mesma pasta: Atlas.exe (janela) e atlas-mcp.exe (console,
# para o Claude Code). Uso: .\empacotar.ps1
tela = [("../frontend/dist", "frontend/dist"), ("atlas_rastro.py", ".")]

janela = Analysis(["desktop.py"], datas=tela, excludes=["pytest"])
ponte = Analysis(["servidor_mcp.py"], excludes=["pytest", "webview"])

exe_janela = EXE(PYZ(janela.pure), janela.scripts, exclude_binaries=True, name="Atlas",
                 console=False, icon="atlas.ico", upx=False)
exe_ponte = EXE(PYZ(ponte.pure), ponte.scripts, exclude_binaries=True, name="atlas-mcp",
                console=True, icon="atlas.ico", upx=False)

COLLECT(exe_janela, janela.binaries, janela.datas,
        exe_ponte, ponte.binaries, ponte.datas, name="Atlas", upx=False)
