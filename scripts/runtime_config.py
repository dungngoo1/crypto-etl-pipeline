"""Runtime configuration validation helpers."""
import os


def required_env(name):
    """Return a non-blank environment value or fail with a safe message."""
    value = os.getenv(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return value
