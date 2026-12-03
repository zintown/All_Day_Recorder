"""Real stdio protocol smoke test; skip only when optional SDK is unavailable."""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

from s6bridge import store


@unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP SDK not installed')
class MCPSmoke(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_list_search_get(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inbox = root / 'inbox'
            inbox.mkdir()
            db = root / 'db.sqlite3'
            (inbox / 'sample.txt').write_text('Synthetic verification sample')
            store.scan(inbox, db, 0)
            rid = store.list_transcripts(db)[0]['id']
            params = StdioServerParameters(command=sys.executable,
                args=['-m', 's6bridge.mcp_server'], env={**os.environ, 'S6BRIDGE_DB': str(db)})
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertEqual({t.name for t in tools.tools}, {'list_transcripts', 'search_transcripts', 'get_transcript'})
                    for name, args in [('list_transcripts', {}), ('search_transcripts', {'query': 'verification'}), ('get_transcript', {'record_id': rid})]:
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.isError, name)
                        self.assertIn(rid, str(result.content))
