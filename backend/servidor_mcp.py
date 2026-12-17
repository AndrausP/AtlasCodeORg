"""Atalho para o Claude Code iniciar o servidor MCP de qualquer pasta."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from atlas.mcp_server import mcp  # noqa: E402

mcp.run()
# O mcp fecha a saída ao terminar, e o executável ainda tenta esvaziá-la antes de sair.
sys.stdout = sys.__stdout__ = open(os.devnull, "w")
