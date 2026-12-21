"""Loopback development API runner with a psycopg-compatible event loop."""

import argparse
import asyncio

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    server = uvicorn.Server(
        uvicorn.Config("app.main:app", host="127.0.0.1", port=args.port, access_log=False)
    )
    asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    main()
