import os


class BColors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    MAGENTA = "\033[95m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"
    BG_MAGENTA = "\033[45m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"


VERBOSE = os.environ.get("PROPTECH_VERBOSE", "1") not in ("0", "false", "False")


def verbose(msg: str, color: str = BColors.ENDC) -> None:
    """Print a coloured debug line when verbose logging is enabled."""
    if VERBOSE:
        print(f"{color}{msg}{BColors.ENDC}", flush=True)  # noqa: T201
