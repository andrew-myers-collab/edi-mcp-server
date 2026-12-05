"""Optional bearer token for HTTP mode (--token-env)."""
import json
import os
import subprocess
import sys
import unittest
import urllib.error
import urllib.request

from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

from tests.helpers import REPO
from tests.helpers2 import free_port, start_http, stop

TOKEN = "demo-token-0123456789-abcdefghijklmnop"  # synthetic, 38 characters
INIT = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()


def post(port, headers):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/mcp", data=INIT, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Accept": "application/json, text/event-stream", **headers})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, exc.read()


class AuthTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.proc = start_http(cls.port, ["--token-env", "EDI_MCP_TEST_TOKEN"],
                              env={**os.environ, "EDI_MCP_TEST_TOKEN": TOKEN})

    @classmethod
    def tearDownClass(cls):
        stop(cls.proc)

    def test_no_header_401(self):
        status, body = post(self.port, {})
        self.assertEqual(status, 401)
        self.assertEqual(json.loads(body), {"error": "MCP009 missing or wrong bearer token"})

    def test_wrong_token_401(self):
        status, body = post(self.port, {"Authorization": "Bearer " + TOKEN[:-1] + "X"})
        self.assertEqual(status, 401)
        self.assertIn(b"MCP009", body)

    async def test_right_token_lists_11_tools(self):
        http = create_mcp_http_client(headers={"Authorization": f"Bearer {TOKEN}"})
        async with http:
            transport = streamable_http_client(f"http://127.0.0.1:{self.port}/mcp", http_client=http)
            async with Client(transport) as c:
                self.assertEqual(len((await c.list_tools()).tools), 11)


class TokenOptionTests(unittest.TestCase):
    def run_main(self, args, token):
        env = {k: v for k, v in os.environ.items() if k != "EDI_MCP_TEST_TOKEN"}
        if token is not None:
            env["EDI_MCP_TEST_TOKEN"] = token
        return subprocess.run([sys.executable, "-m", "edi_mcp", *args], cwd=REPO, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_short_or_missing_token_exits_2(self):
        args = ["--http", "--port", str(free_port()), "--token-env", "EDI_MCP_TEST_TOKEN"]
        short = self.run_main(args, "x" * 31)
        self.assertEqual(short.returncode, 2)
        self.assertNotIn("x" * 31, short.stderr)  # never print the token
        self.assertEqual(self.run_main(args, None).returncode, 2)

    def test_token_env_without_http_exits_2(self):
        proc = self.run_main(["--token-env", "EDI_MCP_TEST_TOKEN"], TOKEN)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--http", proc.stderr)


if __name__ == "__main__":
    unittest.main()
