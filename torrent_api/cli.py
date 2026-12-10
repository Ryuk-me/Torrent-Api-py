"""`torrent-api serve`: runs the HTTP API (needs the server extra)."""
import argparse
import sys

HINT = 'Install the server extra: pip install "torrent-api-py[server]"'


class _Help(argparse.ArgumentDefaultsHelpFormatter, argparse.RawDescriptionHelpFormatter):
    """Shows defaults, and keeps the epilog's install command on one line."""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="torrent-api", formatter_class=_Help)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the HTTP API server", epilog=HINT, formatter_class=_Help)
    serve.add_argument("--host", default="0.0.0.0", help="address to listen on")
    serve.add_argument("--port", type=int, default=8009, help="port to listen on")
    serve.add_argument("--workers", type=int, default=1, help="worker processes (uvicorn's own supervisor)")
    args = parser.parse_args(argv)
    try:
        import fastapi  # noqa: F401
        import uvicorn
    except ImportError:
        print(HINT, file=sys.stderr)
        return 1
    uvicorn.run("torrent_api.server.app:app", host=args.host, port=args.port, workers=args.workers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
