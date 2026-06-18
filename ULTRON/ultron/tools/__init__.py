"""U.L.T.R.O.N. Tool Registry"""
from ultron.tools import automation


def register_all_tools(mcp):
    automation.register(mcp)
