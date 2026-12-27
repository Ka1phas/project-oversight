"""The app's data surface, hung directly off ``/api`` (``segment = ""``).

Phase 1 serves one person — the seeded default user — without caller authentication, so
the access rule is declared empty on purpose, the way ``internal`` declares its own. The
declaration is explicit because the loader fails closed: a subtree that omits it raises
``UndeclaredAccessRuleError`` rather than defaulting to public. Phase 4 replaces the
empty tuple with the gateway-identity dependency; no route moves when that happens.
"""

from fastapi import params

segment = ""

dependencies: tuple[params.Depends, ...] = ()
