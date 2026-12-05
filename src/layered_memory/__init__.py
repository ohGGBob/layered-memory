"""分层记忆服务（schema v4）。

本包包装用户交付的修复实现；upstream/ 为基线。0.4.1 起 service 相对基线有有意语义收紧，见 CHANGELOG。
"""

# SPDX-License-Identifier: MIT

from layered_memory.service import (
    APP_ID,
    DAY,
    MAX_ID,
    SCHEMA,
    SCHEMA_VERSION,
    Access,
    Admission,
    Detail,
    Draft,
    Hit,
    MemoryService,
    Search,
    Ticket,
    bounded_int,
    clean,
    fingerprint,
    key_list,
    number,
    optional_text,
    relevance,
    stamp,
    tokens,
)

__version__ = "0.4.2"

__all__ = [
    "APP_ID",
    "DAY",
    "MAX_ID",
    "SCHEMA",
    "SCHEMA_VERSION",
    "Access",
    "Admission",
    "Detail",
    "Draft",
    "Hit",
    "MemoryService",
    "Search",
    "Ticket",
    "bounded_int",
    "clean",
    "fingerprint",
    "key_list",
    "number",
    "optional_text",
    "relevance",
    "stamp",
    "tokens",
    "__version__",
]

# Batch helpers are available as layered_memory.batch
