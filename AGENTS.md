# AGENTS.md

This is a Mistral Apps workspace: a Bun workspace and a uv workspace under one NX graph, assembled from capabilities by the `mistral` CLI.

## Commands

- `bun run install-all`: install both workspaces. Run it after cloning and after any dependency or capability change.
- `mistral dev`: run the app locally.
- `bun run check`: build, then run every project's checks. Run it before calling a change done. `bunx nx run <project>:check` checks one project.
- `bash tools/uv.sh add --package <member> <dependency>`: add a Python dependency. `bun run lock` refreshes `uv.lock`.
- `mistral deploy`: deploy the pushed commit, so commit and push first. `mistral apps modules` lists the modules it deploys.
- `mistral apps logs <module>`: read a deployed module's logs, `--build` for its latest build. Leave the module out to read the gateway.

## Capabilities

Each part of this app comes from a capability. `.agents/skills/` holds the skills of the installed capabilities: read the one that covers what you are changing before you change it, and before reading package sources under `node_modules/` or `.venv/`.

- `mistral apps capability list` shows what the registry offers and `mistral apps capability add <id>` adds one. Add a capability rather than rebuilding what it provides.
- `mistral apps capability update` updates the installed capabilities.

## Documentation

If the `docstral` MCP server is available, use it: it is highly recommended. It serves docs for the Mistral SDKs, packages and the `mistral` CLI, checked against the released versions. Search it (`search_docs`) before using a Mistral package or a `mistral` command you have not used yet, and before reading installed package sources.

## Rules

- `install-all` runs the bun version that `packageManager` in `package.json` pins, and downloads it when another one is on PATH. Keep that pin, and do not install another bun.
- Install with `install-all` and `tools/uv.sh`, not a bare `bun install` or `uv sync`: the wrapper sets up the package indexes, and `uv sync` without `--all-packages` leaves workspace members out.
- `.env` is generated from the installed capabilities and is not committed. A setting that your own code reads is declared in `.env.example`, which says how.

## Definition of done

A change is done only when all of this holds:

- New or changed behavior is covered by tests: pytest for the API (`apps/api/tests/`), `bun test` for the web. Run the affected suites, not necessarily everything.
- `bun run check` passes.
- Affected docs are updated in the same change — `docs/DESIGN.md` when the spec changes, this file when the conventions change.
- UI changes got a visual check in the browser on desktop and mobile, light and dark. The agent cannot see the browser: ask the human to look and confirm.
- What could not be tested locally is stated openly in the commit or PR description.

## Generated files — never edit by hand

- `uv.lock` — regenerate with `bun run lock`.
- `apps/api/openapi.json` — regenerate with `bunx nx run api:gen-openapi`.
- `apps/web/src/api/generated/` — regenerate with `bunx nx run fastapi-tanstack-start:gen-types` (run `api:gen-openapi` first).
- `apps/web/src/routeTree.gen.ts` — regenerate with `bunx nx run web:gen-routes` (gitignored).
- `.github/workflows/` (once CI exists) — change only with explicit approval, and never weaken an existing check.

## Working together

- Do not push directly to `main`; work on a branch and open a pull request. **Exception:** docs-only changes — files under `docs/`, this `AGENTS.md`, `README.md` — may be committed and pushed directly to `main`.
- An agent merges a pull request only after the human explicitly approved that pull request.
- The GitHub App connector is read-only (every API write answers `403 Resource not accessible by integration`). The `gh` CLI is installed and authenticated as the repo owner (token scope `repo`), so the agent can create and comment on issues via `gh issue` / `gh api`. Pull requests still follow the standing workflow below — the human opens and approves them:
  1. The agent implements on a branch, runs the definition of done, commits and pushes the branch, and supplies a **pre-filled compare link**: `https://github.com/<owner>/<repo>/compare/main...<branch>?expand=1&title=<url-encoded title>&body=<url-encoded body>` — the PR form opens with title and body already filled in (body follows the PR-description structure below), so the human only reviews and clicks create.
  2. The human opens the PR via that link, reviews — including the visual UI check — and gives merge approval in chat.
  3. **Before merging, the agent verifies that an open PR exists for the branch.** The repo is public, so an unauthenticated `GET https://api.github.com/repos/<owner>/<repo>/pulls?state=open&head=<owner>:<branch>` suffices. Only then does the agent merge locally (`git merge --no-ff`), push `main` (GitHub then marks the PR as merged automatically), delete the branch locally and remotely, and return to `main`. Without an open PR the agent does not merge and reminds the human to open it first; if the PR was already merged on GitHub, the agent pulls `main` and only cleans up the branch.
  If the app ever gains write permissions, steps 2–3 move to the API.
- Third-party code stays exactly pinned: `bun.lock` and `uv.lock` are committed, and lockfile or hash checks are never weakened. GitHub Actions (once CI exists) are pinned by full commit SHA with the version in a comment, e.g. `uses: actions/checkout@<40 chars>  # v4` — look the SHA up in the action's repository, never from memory.
- PR descriptions follow a fixed structure, in this order, written for a human
  reader first:
  1. **Summary** — one or two sentences: what the change contains and why it
     matters, understandable without technical knowledge.
  2. **Features** — a bullet list of the user-visible functions, each with a
     short description of what it does and how to use it. Skip this section when
     a change has no user-visible functions (e.g. pure refactorings or fixes).
  3. **Technical notes** — implementation details, bugs fixed, schema or API
     changes; may be as compact as needed.
  4. **Tests** — what was run and, stated openly, what was not tested.
  Full sentences rather than keyword chains.
