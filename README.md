# Personal AI Second Brain OS

Local-first, file-canonical, agent-neutral Second Brain. Obsidian, a model provider, and the React console are optional viewers/interfaces rather than the durable Brain.

## Run

Install the locked Python environment:

```powershell
uv sync --all-groups
```

Use the CLI without the API or console:

```powershell
uv run brain --root . health --json
uv run brain --root . project list --json
```

Start the API:

```powershell
uv run uvicorn interfaces.api:default_api --factory --host 127.0.0.1 --port 8000
```

Start the console in another terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

The console proxies `/api` to `127.0.0.1:8000`. Unconfigured model synthesis is reported as `not_configured`; task execution exports a Manual Handoff package and does not claim autonomous execution.

## Verify

```powershell
uv run pytest -q
Set-Location frontend
npm test
npm run build
```
