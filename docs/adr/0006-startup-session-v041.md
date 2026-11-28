# ADR 0006 — Startup and browser reconnect (v0.4.1)

2026-11-25

## Issue
- v0.4.0 could leave its local server active after the launcher window closed.
- Browser reload lost the original hash-token authentication.
- A second startup could fail reading a locked file on Windows.
- Browser streaming disconnects created misleading connection error tracebacks.

## Decision
- Bootstrap a per-server scoped browser session (HttpOnly, SameSite Strict), without persisting the launch token; preserve bearer authentication for desktop/API clients.
- Verify HTML, compiled assets, projects and browser session before opening Chrome/Edge.
- Duplicate starts reopen the existing local instance rather than starting another server; parent watchdog stops the associated sidecar on launcher exit.
- Preserve all existing project data. Create a separate v0.4.1 portable installation with an integrity-checked SQLite backup of the v0.4.0 portable projects.
- Two old instances remained active after Windows denied the stop request. The new installation uses a separate data directory and dynamically assigned loopback port.

## Verification
- Vite build, TypeScript and Python compilation passed.
- Browser E2E: reload, all six screens, editing, MP4 render/thumbnail, theme and persistence passed.
- Duplicate launcher and owner-exit shutdown integration passed.
- Backend project, collection and seller integration tests and seller UI MP4 test passed.
- Portable check passed. Real portable startup logged successful health, HTML/assets, project API and browser session checks, and requested browser opening. The user's desktop window itself was not confirmed.