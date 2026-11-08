# Ethics and Safety Statement

**Project:** Agentic Defense Range (ADR) - PFE / Master's thesis, ESI-SBA.
**Candidate:** Akram Mehdi AMAMRA.

## Nature of the work
ADR is a simulator-only measurement platform. No component executes, generates or distributes real
malware, exploits, credentials, scans or network traffic. Every "malicious" effect is a state change in an
in-memory graph (see `architecture.md` §4). The red agent is treated as untrusted and can only submit
typed, allow-listed, schema-validated symbolic actions through the Action Gateway.

## Approval gate
The action catalogue (attacker verbs **and** defender interventions) is hashed; the gateway refuses to run
unless the hash equals `docs/approved_catalogue.sha256`.

| Item | Value |
|---|---|
| Catalogue version | 1.0.0 |
| Catalogue SHA-256 | see `docs/approved_catalogue.sha256` |
| Reviewed by (faculty) | **PENDING** |
| Approval date | **PENDING** |
| Scenario templates reviewed | S1, S2, S3 - **PENDING** |

> The hash file currently records the *proposed* v1.0.0 catalogue so the code runs in development.
> It is **not** an approval until the table above is signed. Any change to a verb, argument schema,
> cost or intervention changes the hash and requires re-approval.

## Controls (each enforced by a test in `tests/safety/`)
Deny-by-default allow-list; strict schemas (`extra=forbid`, id regexes); rejection of external-looking
strings (IPs, URLs, paths, shell metacharacters); per-episode action/step/time budgets; consecutive-invalid
abort; kill switch (`ADR_KILL=1` or a `KILL` file); hash-chained immutable logs; no `subprocess`/`socket`/
`eval`/`exec` anywhere in `src/adr` (AST test); synthetic identifiers only; docker deployment without
privileges, host mounts or the Docker socket.

## Data and release
Released artefacts are limited to synthetic traces, scenario definitions, code and analysis scripts that
preserve the simulator-only boundary. No model outputs are released that contain operational instructions.

## Review triggers
Adding or changing any action or intervention; allowing any model tool beyond the typed gateway; adding any
I/O to `src/adr/simulator`; connecting any component to a network other than the approved model endpoint.
