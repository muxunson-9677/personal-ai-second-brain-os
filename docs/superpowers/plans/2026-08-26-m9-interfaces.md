# M9 CLI, API, and Console Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expose the same canonical services through an independent CLI, FastAPI, and a restrained React console that renders only real or explicitly unavailable state.

- [x] Add FastAPI/Typer/TestClient and React/Vite/Vitest dependencies without adding a provider or cloud runtime.
- [x] Write RED application-composition tests for cold restart and projection rebuild.
- [x] Write RED Typer integration tests for ingest/search/ask/task/continue/feedback/capabilities/health/project and stable JSON.
- [x] Write RED FastAPI contract tests for every required endpoint, persistence, 404/422 behavior, and secret-safe errors.
- [x] Implement one application composition root and interface-facing application service; keep business rules in Core services.
- [x] Implement CLI commands that run with API, frontend, Obsidian, and model providers absent.
- [x] Implement FastAPI endpoints over the same application service with honest availability states.
- [x] Write RED React component tests for primary prompt, required navigation, real loading/empty/error states, and no fabricated metrics.
- [x] Implement the minimal React/TypeScript/Vite console and real API bindings.
- [x] Run backend suite/coverage, frontend suite/build, compile/diff checks, and mandatory 14-point review.
- [x] Commit with `feat: add cli api and management console`.
