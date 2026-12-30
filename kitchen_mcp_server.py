"""Read-only MCP boundary for the kitchen's operational workspace.

The application selects CHEF_DB before launch. No caller can supply a path,
execute SQL, approve competence or create a shift through this server.
"""
from mcp.server.fastmcp import FastMCP

mcp=FastMCP('SousChef kitchen records')

@mcp.tool()
def read_kitchen_workspace() -> dict:
    """Read existing employee, shift and event records for this kitchen."""
    import app
    if not app.DB.is_file():
        raise ValueError('Kitchen database is not configured')
    # Opening read-only also prevents accidental file/schema creation.
    import sqlite3,json
    from contextlib import closing
    result={}
    with closing(sqlite3.connect(app.DB.resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        for kind in ('employee','shift','event'):
            result[kind]=[json.loads(row[0]) for row in connection.execute(
                'SELECT data FROM records WHERE kind=? ORDER BY rowid DESC LIMIT 100',(kind,))]
    return {**result,'transport':'MCP stdio','source':'operational kitchen database',
            'read_only':True,'limit_per_kind':100}

if __name__=='__main__':
    mcp.run(transport='stdio')
