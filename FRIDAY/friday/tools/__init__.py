"""
Tool registry — imports and registers all tool modules with the MCP server.
"""

from friday.tools import web, system, utils, weather, markets, scheduler


def register_all_tools(mcp):
    """Register all tool groups onto the MCP server instance."""
    web.register(mcp)
    system.register(mcp)
    utils.register(mcp)
    weather.register(mcp)
    markets.register(mcp)
    scheduler.register(mcp)
