"""Optional read-only local MCP server. Run over stdio with a trusted client."""

from mcp.server.fastmcp import FastMCP

from agent.library import search_documents
from agent.tools import calculate, search_notes

mcp = FastMCP("Foxsan")
mcp.tool()(search_documents)
mcp.tool(description="Search the user's private study notes by keyword.")(search_notes)
mcp.tool(description="Evaluate a basic arithmetic expression.")(calculate)

if __name__ == "__main__":
    mcp.run(transport="stdio")
