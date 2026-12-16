from __future__ import annotations

import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    """Yapılandırılmış tek satırlı uygulama loglaması."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    if root.handlers:
        root.setLevel(numeric_level)
        return

    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    root.setLevel(numeric_level)
    root.addHandler(handler)
