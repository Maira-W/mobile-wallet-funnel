"""Command line: python -m walletfunnel {ingest|verify|simulate|analyze|report|notebook|all}"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="walletfunnel", description=__doc__)
    parser.add_argument("command", choices=["ingest", "verify", "simulate", "analyze", "report", "notebook", "all"])
    parser.add_argument("--refresh", action="store_true", help="download the raw files again (ingest)")
    args = parser.parse_args(argv)

    if args.command == "ingest":
        from . import ingest
        ingest.run(refresh=args.refresh)
    elif args.command == "verify":
        from . import ingest
        problems = ingest.verify()
        print("\n".join(problems) if problems else "every raw file is present and matches the manifest")
        return 1 if problems else 0
    if args.command in ("simulate", "all"):
        from . import simulate
        simulate.run()
    if args.command in ("analyze", "all"):
        from . import analysis
        analysis.run()
    if args.command in ("report", "all"):
        from . import report
        report.run()
    if args.command == "notebook":
        from . import notebook
        notebook.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
