"""Check-in deletion under ``/api/habit-entries`` (phase 2).

The hyphenated URL segment is declared here because a Python module name cannot
contain one; ``route.py`` inside this package serves the endpoints. Creation and
listing stay nested under the habit (``/api/habits/{id}/entries``).
"""

segment = "habit-entries"
