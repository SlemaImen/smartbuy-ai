"""Use the private `qavyn_core` package when it is installed.

The prompts, weights and scoring in this repository are a simple demo version. Each of those modules
ends with `globals().update(private_core("name"))`, which replaces it with the private one.
`QAVYN_CORE=demo` keeps the demo version even when the package is installed.
"""

import os
from importlib import import_module
from typing import Any


def private_core(module: str) -> dict[str, Any]:
    """The public names of `qavyn_core.<module>`, or nothing when the package is not installed."""
    if os.getenv("QAVYN_CORE") == "demo":
        return {}
    try:
        core = import_module(f"qavyn_core.{module}")
    except ModuleNotFoundError as error:
        if error.name != "qavyn_core":
            raise  # The package is there but broken: do not fall back silently.
        return {}
    return {name: value for name, value in vars(core).items() if not name.startswith("_")}
