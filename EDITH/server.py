import sys
from pathlib import Path as _Path
# Ensure this agent's package is importable when spawned from network root
_HERE = _Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

"""
E.D.I.T.H. MCP Server
Even Dead, I'm The Hero — Research + OSINT Agent
Runs on port 8002.

Start: python server.py
"""
import logging
import os
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from edith.tools import register_all_tools

load_dotenv()
logging.basicConfig(
    level=logging.DEBUG if os.getenv("DEBUG","false").lower() == "true" else logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("edith.server")

mcp = FastMCP("EDITH")
register_all_tools(mcp)

if __name__ == "__main__":
    host = os.getenv("MCP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_PORT", "8002"))
    logger.info("E.D.I.T.H. MCP server starting on %s:%d", host, port)
    mcp.run(transport="sse", host=host, port=port)
