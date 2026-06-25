# src/examen/__init__.py
"""Examen — self-administered comprehension quiz for AI-assisted code."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("examen")
except PackageNotFoundError:  # running from a source tree without an install
    __version__ = "0.0.0+unknown"
