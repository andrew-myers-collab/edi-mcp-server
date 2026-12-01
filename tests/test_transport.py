"""Transport smoke tests: python -m edi_mcp over stdio and over HTTP on 127.0.0.1."""
import os
import socket
import subprocess
import sys
import time
import unittest

from mcp import Client, StdioServerParameters

from tests.helpers import REPO


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_lists_11_tools(self):
        params = StdioServerParameters(command=sys.executable, args=["-m", "edi_mcp"],
                                       cwd=str(REPO), env=dict(os.environ))
        async with Client(params) as c:
            tools = (await c.list_tools()).tools
        self.assertEqual(len(tools), 11)

    async def test_http_binds_localhost(self):
        bad = subprocess.run([sys.executable, "-m", "edi_mcp", "--http", "--host", "0.0.0.0"],
                             cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(bad.returncode, 2)  # there is no --host option
        port = free_port()
        proc = subprocess.Popen([sys.executable, "-m", "edi_mcp", "--http", "--port", str(port)],
                                cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.time() + 30
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=1).close()
                    break
                except OSError:
                    if time.time() > deadline or proc.poll() is not None:
                        self.fail("HTTP server did not listen on 127.0.0.1")
                    time.sleep(0.2)
            async with Client(f"http://127.0.0.1:{port}/mcp") as c:
                self.assertEqual(len((await c.list_tools()).tools), 11)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
