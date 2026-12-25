"""CLI entry point for SmartBuy AI — runs the pipeline on a query."""

import sys
import json
import logging
from orchestration.shopping_workflow import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


def main():
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = input("Describe what you're looking for:\n> ")

    result = run_pipeline(query)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
