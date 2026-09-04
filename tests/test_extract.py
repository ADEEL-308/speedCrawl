"""Offline tests for LLM-agnostic extraction."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

from speedcrawl.errors import ExtractionError
