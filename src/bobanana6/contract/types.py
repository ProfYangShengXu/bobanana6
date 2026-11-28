"""Contract data types re-exported for the node-graph layer.

The canonical definitions live in :mod:`bobanana6.core.model` (the dependency
sink). This module exists so the node-graph contract has one import surface that
does not reach into ``core`` directly from callers that only speak contracts.
"""

from __future__ import annotations

from ..core.model import (
    COMPRESS_MODES,
    CUT_MODES,
    DESC_BLOCK_MAX_CHARS,
    DESC_MAX_CHARS,
    MERGE_MODES,
    NODE_KINDS,
    DeliverableField,
    Node,
    TaskContract,
)

__all__ = [
    "COMPRESS_MODES",
    "CUT_MODES",
    "DESC_BLOCK_MAX_CHARS",
    "DESC_MAX_CHARS",
    "MERGE_MODES",
    "NODE_KINDS",
    "DeliverableField",
    "Node",
    "TaskContract",
]
