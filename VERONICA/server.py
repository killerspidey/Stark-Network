import sys
from pathlib import Path as _Path
# Ensure this agent's package is importable when spawned from network root
_HERE = _Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

"""
V.E.R.O.N.I.C.A. MCP Server
Runs on port 8001 (F.R.I.D.A.Y. uses 8000).
Start: python server.py
"""
import logging
import os
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from veronica.tools import register_all_tools

load_dotenv()
logging.basicConfig(
    level=logging.DEBUG if os.getenv("DEBUG", "false").lower() == "true" else logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("veronica.server")

mcp = FastMCP("VERONICA")
register_all_tools(mcp)

if __name__ == "__main__":
    host = os.getenv("MCP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_PORT", "8001"))
    logger.info("V.E.R.O.N.I.C.A. MCP server starting on %s:%d", host, port)
    mcp.run(transport="sse", host=host, port=port)
