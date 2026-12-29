"""CalDAV connection settings (phase 3).

The credential key encrypts stored CalDAV passwords at rest (AES-GCM, see
``api.routers.api.app.calendar._crypto``). Workspace secrets are read-only at
runtime, so a password entered in the UI cannot be written there directly —
it is stored encrypted in Postgres instead, and this key never is. The key
comes from the local `.env` (which wins) or the workspace secret of the same
name on Mistral Apps. Generate one with:
``python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"``.
"""

from typing import Annotated

from env import BaseEnv, WorkspaceSecret


class Env(BaseEnv):
    caldav_credential_key: Annotated[str | None, WorkspaceSecret()] = None


env = Env()
