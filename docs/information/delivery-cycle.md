---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "delivery-cycle",
  "kind": "information",
  "version": 4,
  "title": "Five minute pull request delivery cycle",
  "status": "proposed",
  "owner": "wellmanifest/new-project",
  "scope": "repository",
  "created": "2026-12-18",
  "updated": "2026-12-19",
  "review_after": "2027-01-18",
  "source_revision": "492745bcf29403a7119d5cd885ff2c6b27a6dbb2",
  "affected_repositories": ["wellmanifest/new-project"],
  "evidence": ["repo://wellmanifest/new-project/governance/delivery-cycle.json", "repo://wellmanifest/new-project/governance/delivery-cycle.schema.json", "repo://wellmanifest/new-project/tests/delivery-cycle.test.sh"]
}
---

# Five minute pull request delivery cycle

<!-- docs:section purpose -->
## Purpose

A pull request should be merged within 5 minutes of being opened. CI measures
every stage of that time, and the measurement decides what to improve next.

<!-- docs:section scope -->
## Scope

The budget is in `governance/delivery-cycle.json`
(`new-project.delivery-cycle/v1`). An adopter may commit its own
`.governance/delivery-cycle.json`; without one the default applies.

The budget is a target for measurement. It does not grant a merge, skip a
required check, replace the independent Validator or permit deleting a test. A
pull request that is late still needs every check.

<!-- docs:section evidence -->
## Evidence

Baseline from 2026-12-11 to 2026-12-18, read from GitHub and from the OneDev job
records of the local host, for 2455 merged pull requests in 20 organizations:

| Measure | Value |
| --- | --- |
| Merged within 5 minutes | 69% |
| Opened to merged, p50 / p75 / p90 | 3.2 / 5.8 / 12.1 min |
| OneDev run including its queue, p50 / p90 | 0.3 / 3.4 min |
| Green status to merge, p50 / p90 | 1.9 / 5.7 min |
| OneDev runs that ended in failure | 709 of 1972 |

Largest stage of the pull requests that took longer than 5 minutes:

| Stage | Pull requests |
| --- | --- |
| No OneDev job recorded | 226 |
| Merged without a recorded success on the final commit | 202 |
| Waiting for the Validator after a green status | 187 |
| Running the checks | 59 |
| Waiting for the first status | 45 |
| Failed run and another commit | 28 |
| Waiting in the OneDev queue | 4 |

Tests are therefore the main cause in a few repositories, not in the fleet. The
slowest gates by median run time were `wellmanifest/new-project` (10.3 min),
`subactor/coding-agent` (6.3 min) and `semcod/planfile` (5.0 min).

The Validator already wakes on the CI result, and one wakeup run took 68 s at
p50 and 133 s at p90. Version 1 of this document said that high host load kept
it on one worker, so that green pull requests waited for each other. That was
wrong: 85 of 93 wakeups from 2026-12-16 to 2026-12-19 were for one repository
and need one worker. Load could matter only in the other 8.

The GitHub search API returns at most 1000 results per organization; no
organization reached that number. The job records cover one host.

<!-- docs:section content -->
## Stages and what to do about each

The stages follow each other and add up to the total time.

| Stage | From | To | Budget | When it is the largest |
| --- | --- | --- | --- | --- |
| `rework` | opened | last commit, plus repeated runs | 0 s | Run the repository gate on the merge with the current base before opening |
| `admission` | last commit | first status | 60 s | Check the coordinator poll interval, API budget and paused admission |
| `verification` | start of the passing run | green status | 180 s | Reduce or parallelize the tests |
| `publication` | green status | merge | 60 s | Check how long one Validator run takes and what it waits for |

A merge without a green status is reported as `unverified`, not as fast.

Measure a repository, and hold its test command to the budget in CI:

```bash
wellman delivery measure --repository OWNER/REPO --days 7
wellman delivery test-budget --junit junit.xml --receipt receipt.json -- \
  python3 -m pytest -q --junitxml=junit.xml
```

`test-budget` returns the result of the test command. With
`"enforcement": "enforce"` it also fails a passing command that is over budget.
Start with `report`, and switch once the repository fits.

### Reducing tests with testless

Use [`semcod/testless`](https://github.com/semcod/testless) when `verification`
is the largest stage:

```bash
testless scan
testless duplicates --min-overlap 0.85
testless planfiles --out .planfiles/
```

1. Run it outside the pull request gate. A coverage scan is slower than the suite.
2. Treat its findings as candidates. Remove a test only in a reviewed ticket that
   shows unchanged line coverage and a passing suite.
3. Keep tests for security, refusals, data loss and past regressions, even when
   their coverage overlaps another test.
4. Run independent test files in parallel before removing tests that still find
   errors.
5. Measure again, and record the time before and after in the ticket.

testless reads pytest suites. Shell test scripts need parallel execution or a
smaller fixture instead.

<!-- docs:section limitations -->
## Limits

- Stages are read from GitHub timestamps. Commit time stands in for push time, and
  the CI queue is part of `verification`.
- Only the final commit is inspected, so failed runs of earlier commits appear as
  `rework` time without their individual results.
- `wellman delivery` needs a Wellman release that contains it.
- This document does not deploy a timer, change the OneDev runner or change the
  Validator schedule. Those belong to `subactor/onedev-agent` and
  `subactor/validator-agent`.

<!-- docs:section next_actions -->
## Next actions

1. `subactor/onedev-agent`: measure the parallel gate of this repository on pull
   requests. It was deployed on 2026-12-19 and runs four `tests/*.test.sh` files
   at a time ([pull request 1397](https://github.com/subactor/onedev-agent/pull/1397)).
   Before deployment, the 36 suites took 5 min 8 s in an isolated container of the
   executor image on a busy host. That is still over the five minute target.
2. `subactor/onedev-agent`: admit new `semcod/planfile` lock digests without a
   deployment for each Goal release
   ([issue 734](https://github.com/subactor/onedev-agent/issues/734)).
3. Shorten one Validator run, or find what it waits for.

Done since version 1, each measured on one run:

| Change | Before | After |
| --- | --- | --- |
| Hosted `test` job of this repository: four suites at a time, longest first | 859 s | 248 s |
| OneDev tests of `subactor/coding-agent`: single tests spread over workers | 375 s on average | 176 s |
| Hosted `ci-loop` of `semcod/planfile`: every runner core | 372 s | 221 s |
| Hosted `test (3.10)` of `semcod/planfile`: every runner core | 258 s | 84 s |

Running tests in parallel gave these results; removing tests would not have. A
testless scan of `subactor/coding-agent` found 12 candidate pairs in 1734 tests.
Removing one test of each pair would save at most 2.2 s of 905 s of test time, so
none was removed. `semcod/planfile` was not scanned: its OneDev gate already runs
only the affected tests.

`tests/run_parallel.py` compares the hosted suites with `testBudget` and prints
a warning when they are over it.
