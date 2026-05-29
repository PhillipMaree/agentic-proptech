import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:     %(name)s - %(message)s",
    stream=sys.stderr,
)


def logger(name: str) -> logging.Logger:
    """Return a configured logger scoped to the provided name."""
    return logging.getLogger(name)
