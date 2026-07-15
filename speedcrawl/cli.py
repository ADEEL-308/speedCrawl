"""Command-line interface: `python -m speedcrawl scrape <url>`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
