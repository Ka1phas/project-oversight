"""Series rule reads under ``/api/recurrence-rules`` (phase 2).

The hyphenated URL segment is declared here because a Python module name cannot
contain one; ``route.py`` inside this package serves the endpoint. Rules are
created and removed through the task endpoints (``PUT/DELETE /api/tasks/{id}/recurrence``).
"""

segment = "recurrence-rules"
