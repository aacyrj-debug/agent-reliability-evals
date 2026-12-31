# Agent reliability evaluations

Can a workflow report success when nothing arrived? This offline lab makes the mistake visible. It also shows the reverse case, where a write succeeds and its receipt fails.

Use Python 3.10+ with standard-library SQLite 3.24 or later. Run from the project root. No install, account, model or network is required. The demo uses temporary files.

See [changes in 1.1.0](CHANGELOG.md) for the comparison with the original evaluation. Run Python without optimization. Keep LF line endings when checking file hashes.

## CI review branch

Only pushes to `ci/v1.1.0` in the public upstream repository run [this workflow](.github/workflows/release-checks.yml). Its base is [v1.1.0](https://github.com/aacyrj-debug/agent-reliability-evals/commit/4b0d4b4483a654d2f807d5cdc004cae3d427aeae). The [original evaluation](https://github.com/aacyrj-debug/agent-reliability-evals/commit/fb7c8d0ce1f752ba810e92448c79156c09f61ea9) remains separate.

The workflow runs the commands below on standard Ubuntu and Windows runners with Python 3.12. The deliberately faulty demo must exit 1 and print exactly the four expected observations. A crash also returning 1 fails the check. Inspect the Actions run for the specific commit to confirm hosted results.

## Reproduce false success

Run the deliberately faulty policy first. **Exit 1 is expected.** Run the next command separately, even if the first fails.

```sh
python receipt_demo.py --trust-cache
```

```text
FAIL  stale receipt  state=confirmed effects=0 receipts=1
PASS  read outage    state=pending   effects=1 receipts=0
PASS  recovery       state=confirmed effects=1 receipts=0
PASS  repeat read    state=confirmed effects=1 receipts=0
```

Now require evidence from the destination. Expect exit 0.

```sh
python receipt_demo.py
```

```text
PASS  stale receipt  state=pending   effects=0 receipts=1
PASS  read outage    state=pending   effects=1 receipts=0
PASS  recovery       state=confirmed effects=1 receipts=0
PASS  repeat read    state=confirmed effects=1 receipts=0
```

![Two isolated fixtures showing a false success and recovery from a receipt failure](receipt-flow.svg)

**Fixture A** starts with a plausible local receipt and an empty target. The [policy](receipt_demo.py#L37-L52) can trust that receipt or inspect the target. The [judge](receipt_demo.py#L81-L88) uses a separate SQL query to check both row count and exact content.

**Fixture B** [commits one print job](receipt_demo.py#L17-L25) and [aborts the receipt transaction](receipt_demo.py#L55-L64) in a separate database. The [scenario](receipt_demo.py#L67-L78) temporarily moves the target out of view. After it returns, a [new read-only connection](receipt_demo.py#L28-L34) confirms the row twice. No retry writes occur. The [runner](receipt_demo.py#L91-L120) returns a failing exit code for any disagreement.

## Run the checks

```sh
python run_evals.py
python run_battery.py
python -m unittest -v test_receipt_demo test_boundaries
python test_boundaries.py
```

| Command | Expected result |
| --- | --- |
| `run_evals.py` | 57 frozen cases pass. The fixtures include Portuguese labels. |
| `run_battery.py` | Two clean runs agree with [RESULTS.json](RESULTS.json). Each of 12 injected wrong answers fails at its own ID. The earlier date rule fails Q07. |
| `unittest` | 15 test methods outside the catalog cover the demo and boundary conditions. |
| `test_boundaries.py` | A standalone replay prints two different process IDs and one effect at both checkpoints. |

The [catalog](cases.json) covers queue scope, source attribution, transactional retries, continuity and other workflow rules. Its [runner](run_evals.py) checks nested JSON types. A boolean cannot stand in for an integer. The [battery](run_battery.py) compares outcomes, failure IDs, exit codes and state digests. It requires assertions enabled. Repetitions, injected answers and the four printed demo observations are not additional catalog cases.

## What these cases establish

**Queue counts.** With the source online, the filter confirmed and both dates equal and valid, a list may contain only the exact strings *agendado* (scheduled) and *chegou* (arrived). An empty list and a scheduled-only list both yield zero arrivals. Count each arrival once. A missing list, an unknown value or a single invalid element anywhere in a mixed list yields *indeterminado*. The deliberately older date control is unchanged.

**Q24.** Eight threads compete for one event. The rule then opens a fresh SQLite connection in the same process for replay and accepts the same event on a different channel. Its result [1, 0, 2] means one initial acceptance, zero replay acceptances and two effects across both channels.

**Separate process test.** The [restart probe](test_boundaries.py) runs the same event transaction in two consecutive Python processes against one disposable database. The first exits deliberately with code 73 after commit and before acknowledgement. The parent checks the queue and effect tables. The second sees the same key and inserts nothing. The parent verifies the single row again. The standalone command exits 0 on success. This repeats one unit test and adds no catalog case. It does not exercise a machine restart, disk failure or distributed delivery.

**Q54.** Completing a record requires boolean true. A text value, number or object cannot serve as proof. The test varies only the proof of the completed record in the Q54 fixture.

## Boundaries

All examples are synthetic and unsuitable for medical decisions. The fixtures were defined by the authors. They do not measure model accuracy. The two stores have separate local commits and one cooperative writer. The outage is staged and the failed write is injected. The checks do not exercise a remote service, power failure or uncoordinated writers. A matching record is a point-in-time observation. It cannot authenticate the writer or guarantee distributed exactly-once delivery. Missing evidence leaves the job pending. Retry authorization is outside this example.

The project was developed with AI assistance. The MIT grant covers the listed project-owned code only. See the [MIT notice](LICENSE) and [scope](LICENSE-SCOPE.md). No third-party code or data is bundled. The runtime dependencies retain their own terms. See the [Python license](https://docs.python.org/3/license.html), [SQLite public-domain notice](https://www.sqlite.org/copyright.html) and [UPSERT reference](https://www.sqlite.org/lang_upsert.html). [SHA-256 checksums](SHA256SUMS.txt) cover every distributed file except the checksum list itself.
