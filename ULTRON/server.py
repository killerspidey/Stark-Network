import sys
from pathlib import Path as _Path
# Ensure this agent's package is importable when spawned from network root
_HERE = _Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

"""
U.L.T.R.O.N. MCP Server
Unified Logistics & Tactical Response Operating Network
Runs on port 8003.

Start: python server.py
"""
import logging
import os
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from ultron.tools import register_all_tools

load_dotenv()
logging.basicConfig(
    level=logging.DEBUG if os.getenv("DEBUG","false").lower() == "true" else logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("ultron.server")

mcp = FastMCP("ULTRON")
register_all_tools(mcp)

if __name__ == "__main__":
    host = os.getenv("MCP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_PORT", "8003"))
    logger.info("U.L.T.R.O.N. MCP server starting on %s:%d", host, port)
    mcp.run(transport="sse", host=host, port=port)
