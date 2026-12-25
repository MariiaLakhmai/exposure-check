"""The fixed wording per rule now lives in wording.py, so that the check results can use it
too. This module keeps the old import path working."""

from ..wording import WORDING, Wording

__all__ = ["WORDING", "Wording"]
