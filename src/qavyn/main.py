"""CLI entry point for QAVYN — runs the pipeline on a query."""

import json
import sys

from qavyn.application.workflows.shopping_workflow import run_pipeline
from qavyn.config.logging import setup_logging


def main():
    setup_logging()
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = input("Describe what you're looking for:\n> ")

    result = run_pipeline(query)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
