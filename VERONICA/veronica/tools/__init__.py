"""
V.E.R.O.N.I.C.A. Tool Registry
"""
from veronica.tools import gmail, outlook, slack, telegram, drafting


def register_all_tools(mcp):
    gmail.register(mcp)
    outlook.register(mcp)
    slack.register(mcp)
    telegram.register(mcp)
    drafting.register(mcp)
