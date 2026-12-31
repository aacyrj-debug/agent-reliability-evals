# Agent reliability evaluations

Offline and reproducible regression tests for workflow agents: queue scope, synchronization, source abstention, transactional idempotency, authentication state, pause and recovery, scientific evidence, and continuity.

This public-facing candidate is a curated refactoring of an internally developed regression kit (v1.1 plus its isolated date-aware v1.2 extension). It intentionally omits external transcription evidence, spreadsheets, operational schedules, logs and private records. It adds a synthetic continuity-audit module. No live assistant, model, account, portal, browser, or network is evaluated.

## Quick start

Use Python 3.10+ with standard library SQLite supporting UPSERT (SQLite >= 3.24). No package installation or credentials are required.

    python run_evals.py
    python run_battery.py

A clean run exits 0. A chosen negative control exits 1 with exactly that case failing; run the battery for every known injected control, the actual earlier date-unaware queue rule, then a second clean run. An unknown control exits 2. The SQLite fixture also deliberately creates a duplicate in a disposable database and expects duplicate detection.

This edition freezes the order of Q01 through Q57 and twelve distinct injected IDs. Duplicate JSON keys, wrong control mappings and controls equal to the reference answer are rejected. The battery reconstructs the expected trace from the cases and checks each child report, including its digest, exact failure IDs, counts, exit status and empty stderr. The legacy Q07 probe deliberately shares a result with the Q07 injection. A matching report alone cannot authenticate which implementation ran. Review the fixtures, expected results and validator together before changing the edition.

## Continuity audit

The method uses one canonical task registry and derives status-only views instead of creating conflicting memories. A proof-bearing source may mark completion; a projection may not add proof or extra fields. A revision check prevents stale views from being accepted; duplicate, missing, divergent and unexpected records are flagged. In real deployments, evaluate read-back at each authorized destination, not merely delivery or cache receipt; preserve originals and compare content hashes. The present module tests synthetic record comparison only, not synchronization with external software, durable memory, or an interface.

## Evidence and limits

A prior internal summary reported a v1.3 run of 66/66 cases and 12 negative controls. That historical package was not located during this extraction and the numbers are not independently reproduced. They are not results for this candidate. See RESULTS.json for the actual rerun of this edition. Injected controls replace a result before the common judge; they are not source-code mutation coverage. The date regression directly invokes an earlier implementation. These tests validate only the explicit deterministic logic, not model accuracy, production reliability, clinical safety or generalized scientific discovery. Author-defined fixtures are not blinded external validation.

## Dependencies and references

No third-party application code, models, binaries, test data or documentation are bundled. Runtime uses Python's standard library and SQLite. See [Python license](https://docs.python.org/3/license.html), [SQLite public-domain statement](https://www.sqlite.org/copyright.html) and [SQLite UPSERT reference](https://www.sqlite.org/lang_upsert.html). References are links, not redistributed text. Source provenance is the original local project and this curated AI-assisted release. The owner has granted MIT for the project-owned software listed in LICENSE-SCOPE.md. No third-party model or dataset license is granted.

All sample records are invented; not for medical decisions.
