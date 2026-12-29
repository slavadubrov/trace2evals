"""Reusable deterministic scorers and a small educational evaluation pipeline."""

from importlib.metadata import version

from .models import Trajectory
from .scorers import argument_mismatches, tool_correctness

__version__ = version("trace2evals")
__all__ = ["Trajectory", "argument_mismatches", "tool_correctness"]
