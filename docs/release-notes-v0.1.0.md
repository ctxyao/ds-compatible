# ds-compatible v0.1.0 Release Notes

Status: ready for local product release.

## What Ships

- Offline DeepSeek saved-trace validator
- Continuity receipt renderer and validator
- CodeWhale runtime fixture receipt builder
- CodeWhale receipt validator
- Synthetic positive and negative fixture corpus
- CodeWhale positive and negative fixture corpus
- Real-repo dry-run readiness telemetry
- Product release gate and release manifest

## CodeWhale Surface

The CodeWhale receipt builder consumes a public-safe runtime fixture and emits a
receipt covering:

- reasoning custody without raw reasoning export
- tool-call to persisted-result lineage
- cache evidence availability
- append-only event sequence continuity
- approval, sandbox, command, file-change, and auto-approve boundaries
- rollback snapshot availability

## Verification

Run:

```bash
PYTHONPATH=src python3 -m unittest tests/test_validator.py tests/test_benchmark.py tests/test_real_repo.py tests/test_codewhale.py
PYTHONPATH=src python3 -m ds_agent_conformance benchmark
PYTHONPATH=src python3 scripts/check_product_release_gate.py
```

Expected release gate status:

```text
ready_for_local_product_release
```

## Boundaries

This release is not:

- adoption evidence
- external product optimization evidence
- DeepSeek endorsement
- compatibility certification
- safety proof
- major-significance evidence

The only external ecosystem action recorded so far is the proposal issue:

https://github.com/Hmbown/CodeWhale/issues/2556
