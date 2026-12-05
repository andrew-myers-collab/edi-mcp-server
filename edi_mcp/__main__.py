"""Start the server: python -m edi_mcp [--http --port 8766 [--token-env NAME]]."""
import argparse
import os
import sys

from .settings import X12valMissing, load_settings

HOST = "127.0.0.1"  # HTTP mode binds localhost only; there is no --host option


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m edi_mcp", description="X12 tools over MCP (stdio by default).")
    ap.add_argument("--http", action="store_true", help=f"serve streamable HTTP on {HOST}")
    ap.add_argument("--port", type=int, default=8766, help="HTTP port (default 8766)")
    ap.add_argument("--token-env", metavar="NAME",
                    help="HTTP only: require 'Authorization: Bearer <token>', token read from variable NAME")
    args = ap.parse_args(argv)
    token = None
    if args.token_env is not None:
        from .auth import MIN_TOKEN
        if not args.http:
            print("--token-env needs --http", file=sys.stderr)
            return 2
        token = os.environ.get(args.token_env) or ""
        if len(token) < MIN_TOKEN:
            # Never print the token, only its variable name.
            print(f"environment variable {args.token_env} is missing or shorter than {MIN_TOKEN} characters",
                  file=sys.stderr)
            return 2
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
        if args.http and token:
            import uvicorn  # installed with the mcp SDK
            from .auth import bearer_guard
            app = bearer_guard(server.streamable_http_app(host=HOST), token)
            uvicorn.run(app, host=HOST, port=args.port, log_level="warning")
        elif args.http:
            server.run("streamable-http", host=HOST, port=args.port)
        else:
            server.run()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
