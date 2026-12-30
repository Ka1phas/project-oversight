"""``/api/import``: restore a JSON backup into an empty instance (issue #14).

The directory name cannot be ``import`` (a Python keyword), so the package
declares its URL segment explicitly; ``route.py`` is the directory index and
``_import.py`` a private helper, per the file-router rules.
"""

segment = "import"
