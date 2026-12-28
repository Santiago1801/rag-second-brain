"""Shared pytest configuration."""

from __future__ import annotations

import os

# Environment variables win over the developer's local .env, so enabling
# authentication for a real deployment never changes how the suite behaves.
os.environ["AUTH_ENABLED"] = "false"
