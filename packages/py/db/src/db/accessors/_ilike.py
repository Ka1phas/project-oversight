"""Shared ILIKE helper for substring search (phase 2.5 R5)."""


def ilike_pattern(query: str) -> str:
    """A ``%…%`` pattern with the user's wildcards escaped.

    Use with ``Column.ilike(pattern, escape="\\")`` so a query containing
    ``%`` or ``_`` matches those characters literally instead of acting as
    wildcards.
    """
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
