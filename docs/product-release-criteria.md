# Product Release Criteria

Date: 2026-06-01
Status: local product release criteria for `ds-compatible` v0.1.0.

This standard defines what can be shipped as a local/offline conformance product.
It does not define external adoption, DeepSeek endorsement, compatibility
certification, safety certification, or product-optimization proof.

## Shippable Product Surface

The product can be released when these surfaces work offline:

- DeepSeek saved-trace validator and receipt renderer
- CodeWhale runtime fixture receipt builder
- CodeWhale receipt validator
- synthetic positive and negative fixture corpus
- real-repo dry-run readiness packet
- local product-impact proxy telemetry
- benchmark CLI
- machine-readable product release gate

## Release Gate

Run:

```bash
PYTHONPATH=src python3 scripts/check_product_release_gate.py
```

The gate writes:

```text
artifacts/release/product-release-readiness-2026-06-01.json
```

The release gate must pass with:

- synthetic positive pass rate: `1.0`
- synthetic negative rejection rate: `1.0`
- synthetic diagnostic localization rate: `1.0`
- invariant coverage rate: `1.0`
- CodeWhale positive fixture pass rate: `1.0`
- CodeWhale negative rejection rate: `1.0`
- CodeWhale negative diagnostic rate: `1.0`
- no provider call
- no tool replay
- no target write
- no memory backend write
- no outreach beyond the already recorded CodeWhale proposal issue

## Claim Boundary

Allowed:

- local product release readiness
- proposal issue published
- public-safe fixture coverage
- local benchmark results
- local product-impact proxy results

Blocked:

- adoption evidence
- external product optimization evidence
- DeepSeek endorsement
- compatibility certification
- safety proof
- major-significance claim
- target-code PR readiness

## Post-Release Rules

After local release:

- monitor CodeWhale issue #2556 without posting follow-up unless a new gate
  passes
- prepare local protocol fixtures and receipt-builder improvements
- do not open a target-code PR unless there is maintainer fit signal and a new
  owner gate
- do not claim external impact until there is maintainer action, downstream
  integration, or independently reproducible usage evidence
