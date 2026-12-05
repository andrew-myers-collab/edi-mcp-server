"""Shared helpers for the Round 1 tests: free port, an HTTP server subprocess, sample text."""
import socket
import subprocess
import sys
import time

from tests.helpers import REPO


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_http(port, args=(), env=None):
    """Start python -m edi_mcp --http on port and wait until it listens. Return the Popen."""
    proc = subprocess.Popen([sys.executable, "-m", "edi_mcp", "--http", "--port", str(port), *args],
                            cwd=REPO, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    deadline = time.time() + 30
    while True:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return proc
        except OSError:
            if time.time() > deadline or proc.poll() is not None:
                proc.kill()
                raise RuntimeError(f"HTTP server did not start: {proc.stderr.read().decode()[:500]}")
            time.sleep(0.2)


def stop(proc):
    proc.terminate()
    proc.wait(timeout=10)
    proc.stderr.close()


def sample_text(name):
    return (REPO / "samples" / name).read_text(encoding="utf-8")
