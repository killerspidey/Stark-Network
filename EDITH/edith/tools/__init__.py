"""E.D.I.T.H. Tool Registry"""
from edith.tools import research, osint, memory


def register_all_tools(mcp):
    research.register(mcp)
    osint.register(mcp)
    memory.register(mcp)
