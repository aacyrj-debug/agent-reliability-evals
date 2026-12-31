# CI review of 1.1.0

The separate `ci/v1.1.0` branch adds a push-only [workflow](.github/workflows/release-checks.yml) for the documented commands. It updates the guide and checksums. The tagged release, original evaluation, test code, cases and frozen results remain unchanged. Hosted results apply only to the commit tested.

# Changes in 1.1.0

Compared with [the original evaluation](https://github.com/aacyrj-debug/agent-reliability-evals/tree/fb7c8d0ce1f752ba810e92448c79156c09f61ea9).

- A new offline demonstration exposes false confirmation from a stale receipt. A second scenario commits a synthetic job, rolls back its receipt, temporarily hides the destination and recovers by reading it again. See the [diagram](receipt-flow.svg) and [commands](README.md).
- The queue rule now returns `indeterminado` for any unrecognized state, even in a list that also contains valid arrivals. It preserves valid zero counts.
- The continuity rule checks record types, unique nonempty identifiers, nonnegative integer revisions and boolean evidence. A completed record requires `true`. Nested results are compared with their JSON types intact.
- Q24 now describes fresh connections in one process. A separate check repeats a committed event in another Python process and independently counts the effect. It does not restart a machine.
- The original 57 IDs, arguments, expected values, 12 injected responses, legacy date control and expected state digest are unchanged. The 15 unit test methods are separate. Running the replay on its own repeats one of those tests.

These deterministic examples do not measure model quality, clinical safety or production reliability. A local restart does not establish distributed delivery guarantees.
