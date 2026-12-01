"""Start the server: python -m edi_mcp [--http --port 8766]."""
import argparse
import sys

from .settings import X12valMissing, load_settings

HOST = "127.0.0.1"  # HTTP mode binds localhost only; there is no --host option


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m edi_mcp", description="X12 tools over MCP (stdio by default).")
    ap.add_argument("--http", action="store_true", help=f"serve streamable HTTP on {HOST}")
    ap.add_argument("--port", type=int, default=8766, help="HTTP port (default 8766)")
    args = ap.parse_args(argv)
    settings = load_settings()
    if not settings.samples_dir.is_dir():
        print(f"samples folder not found: {settings.samples_dir}; set EDI_MCP_SAMPLES", file=sys.stderr)
        return 2
    try:
        from .server import build_server
        server = build_server(settings)
    except X12valMissing as exc:
        print(exc, file=sys.stderr)
        return 2
    try:
        if args.http:
            server.run("streamable-http", host=HOST, port=args.port)
        else:
            server.run()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
