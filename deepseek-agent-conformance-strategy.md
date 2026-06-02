# DeepSeek Agent Conformance Strategy

Date: 2026-06-01
Status: strategy and governance design, not an adoption claim.

## Executive Decision

Proceed, but narrow the strategy from "DeepSeek ecosystem contribution" to a
testable conformance layer for DeepSeek agent integrations.

The highest-ROI contribution is not another agent framework. It is a small,
provider-neutral gate that lets maintainers prove that their DeepSeek V4 agent
integration preserves context lineage, tool-call state, cache evidence, and
memory boundaries without pretending to run live side effects.

Claim ceiling today:

- Allowed: local strategy, local fixtures, proposed schemas, dry-run reports,
  public-safe examples.
- Not allowed: public adoption, DeepSeek endorsement, compatibility
  certification, benchmark superiority, safety proof, or major-significance
  claim.

## Source Facts That Shape The Strategy

DeepSeek's official agent integration repo is a guide index. Its contribution
rules require current model names, 1M context handling, max thinking support,
pricing freshness, and verified config fields. They do not yet require a
continuity or memory-governance receipt.

Important repository-fit constraint: `awesome-deepseek-agent` is currently a
guide index, not a standards body. A PR that adds a conformance tool directly
may be out of scope. The safer path is to first produce actionable issues or
PRs in individual agent projects, then propose a small "verification" section
for one guide only if the maintainers have already accepted the value.

DeepSeek API docs create concrete conformance obligations:

- Models are `deepseek-v4-pro` and `deepseek-v4-flash`.
- V4 exposes 1M context and up to 384K output.
- Thinking mode returns `reasoning_content`.
- If a thinking-mode turn performs a tool call, `reasoning_content` must be
  passed back in subsequent requests.
- In thinking mode, sampling parameters such as temperature and top_p are not
  effective; conformance examples must not rely on them.
- Context caching is automatic, best-effort, and observable through
  `prompt_cache_hit_tokens` and `prompt_cache_miss_tokens`.
- Tool strict mode has a specific supported JSON Schema subset.

Useful source URLs:

- https://github.com/deepseek-ai/awesome-deepseek-agent
- https://raw.githubusercontent.com/deepseek-ai/awesome-deepseek-agent/main/CONTRIBUTING.md
- https://api-docs.deepseek.com/guides/thinking_mode
- https://api-docs.deepseek.com/guides/kv_cache
- https://api-docs.deepseek.com/guides/tool_calls
- https://api-docs.deepseek.com/quick_start/pricing
- https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash
- https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro/resolve/main/DeepSeek_V4.pdf

## Product Wedge

Name: DeepSeek Agent Continuity Conformance Kit.

One-line promise:

> Run one offline command and get a receipt showing whether a DeepSeek agent
> integration preserves context, tool-call reasoning custody, cache evidence,
> and memory side-effect boundaries.

Non-goals:

- Do not train or serve models.
- Do not compete with DeepSeek-TUI, Reasonix, Codex, Claude Code, OpenCode, or
  other listed agents.
- Do not call providers in the default path.
- Do not write project instruction files in the default path.
- Do not certify broad compatibility.

Initial surfaces:

- `ds-agent-conformance validate-trace <saved-trace.json>`
- `ds-agent-conformance render-receipt <receipt.json>`
- `ds-agent-conformance validate-receipt <receipt.json>`
- `ds-agent-conformance examples`

Core receipt objects:

- `DeepSeekAgentContinuityReceipt`
- `ReasoningContentCustodyReceipt`
- `ToolCallLineageReceipt`
- `CacheEvidenceReceipt`
- `MemorySidecarReceipt`
- `FalseSideEffectBoundary`

MGP sidecar objects reused from CtxGov:

- `MemoryEvidencePacket`
- `ConsequenceVisa`
- `ModelStateSurfacePassport`

## Target Selection

Start with four integration families, not every repo in the index.

1. DeepSeek-TUI
   - Why: DeepSeek-native, tool execution, sub-agents, MCP, 1M context.
   - Test pressure: sandbox claims, sub-agent lineage, RLM context boundaries.

2. Reasonix
   - Why: DeepSeek-native, cache-first, tool-call repair, cost loop.
   - Test pressure: cache receipts and flash/pro routing.

3. Codex via Moon Bridge
   - Why: bridge/proxy path is a common place to lose provider-specific state.
   - Test pressure: Responses translation, reasoning effort mapping, metadata
     preservation.

4. Claude Code through DeepSeek Anthropic endpoint
   - Why: official guide uses Anthropic-compatible config and max effort.
   - Test pressure: thinking payload shape, managed files, tool-state boundary.

Do not start with broad outreach. One high-quality issue or PR with a receipt is
worth more than a generic announcement.

## Non-Negotiable Invariants

These invariants make the strategy governable. If any invariant fails, stop and
downgrade the claim.

- Offline by default: default validation must not call DeepSeek, OpenAI,
  Anthropic, Google, local runtimes, or memory backends.
- No secret capture: examples and receipts must not contain API keys, private
  paths, raw credentials, or private repository source excerpts.
- No raw reasoning by default: raw `reasoning_content` is stored only in
  synthetic fixtures; real traces store hashes, custody flags, and lineage.
- Tool-call custody: if a thinking-mode assistant message has tool calls, the
  trace must preserve the assistant message including `reasoning_content`,
  `content`, and `tool_calls` before the tool result.
- No fake execution: receipts must distinguish "planned", "rehearsed",
  "dry-run", "sandbox", and "executed"; default examples must keep executed
  side effects false.
- Cache humility: cache evidence may report observed hit/miss tokens, but must
  not require or promise a 100% hit rate.
- Schema subset discipline: strict tool-call examples must use only JSON Schema
  constructs supported by DeepSeek strict mode.
- Versioned semantics: field meaning changes require a new schema version.
- Bilingual constraint for official guide work: any PR to
  `awesome-deepseek-agent` must include English and Simplified Chinese updates
  if it touches guide content.
- No endorsement wording: never imply DeepSeek, tool maintainers, or framework
  authors endorse the kit unless there is an explicit public statement.

## Go/No-Go Gates

Phase A, private local:

- Go when synthetic traces, negative corpus, schema validation, leak scan, and
  claim lint pass.
- No-go if the validator needs a provider key, writes outside its output
  directory, or stores raw private reasoning.

Phase B, public examples:

- Go when examples are synthetic or sanitized, source facts are rechecked, and
  the public copy says "preview" and "not compatibility certification".
- No-go if examples mention real maintainer adoption, safety, endorsement, or
  benchmark superiority.

Phase C, external issue/PR:

- Go only when the receipt identifies one concrete integration gap and proposes
  a minimal fix or test.
- No-go for broad "please adopt our framework" issues, multi-project spam, or
  issues that require maintainers to trust private evidence.

Phase D, adoption evidence:

- Go only after a maintainer or downstream team changes docs, tests, code, or
  policy and the evidence can be cited within permission and source-freshness
  limits.
- No-go if evidence is only stars, forks, views, self-authored examples, or
  private dogfood.

## Strategy Loop

### Loop 0: Original Idea

Hypothesis:

DeepSeek's open ecosystem lacks a conformance layer for agent continuity and
memory governance.

Failure modes found:

- The idea is too broad and can sound like a platform claim.
- "Adoption" can become vanity metrics instead of downstream design change.
- Live provider tests can create cost, privacy, and state mutation risk.
- Benchmark savings can be gamed by dropping source coverage or rollback
  evidence.
- Maintainers may reject external governance reports as noise.

Fix:

Move from ecosystem narrative to a small offline receipt validator with strict
claim ceilings.

### Loop 1: Conformance Kit

Hypothesis:

Maintainers will accept a conformance receipt if it names an actionable bug or
missing test in their integration.

Required tests:

- Valid saved traces pass schema validation.
- Invalid traces fail with precise diagnostics.
- Tool-call traces fail if `reasoning_content` custody is missing after a tool
  call.
- Cache claims fail if no usage fields or cache-hit/miss evidence exists.
- Memory claims fail if no source refs, consequence ceiling, and rollback mode
  exist.
- Receipts fail if they assert live provider calls, target writes, memory backend
  writes, publication, or endorsement in the default path.

Audit artifacts:

- Input trace hash.
- Source doc version hash or retrieval date.
- Receipt hash.
- Negative corpus result.
- Claim ceiling.

Rollback:

- Delete generated receipts.
- Revoke issue/PR claim text if source facts drift.
- Supersede schemas with new versioned receipts rather than mutating old
  meanings.

### Loop 2: MGP Sidecar

Hypothesis:

The three-object MGP sidecar is easier for external projects to adopt than a
full CtxVault dependency.

Required tests:

- Sidecar validates independently with JSON Schema.
- Each memory item has selected, omitted, contradicted, or missing source
  status.
- Each future-behavior effect maps to a consequence ceiling.
- Each mutation has rollback mode or quarantine mode.
- Provider/runtime/cache state is xray-only unless explicit approval exists.

Audit artifacts:

- Schema version.
- Source refs.
- Policy profile.
- Review decision.
- Rollback plan.

Rollback:

- Treat sidecar examples as non-normative until at least one external project
  maps a real trace into the format.
- Remove or rename fields that maintainers find ambiguous before stable spec
  claims.

### Loop 3: OSS Efficiency Benchmark

Hypothesis:

The conformance layer improves integration efficiency only when quality gates
stay equal or better.

Required tests:

- Correctness score is not lower than baseline.
- Source coverage score is not lower than baseline.
- Governance coverage score is not lower than baseline.
- Savings are reported only after all quality gates pass.
- Hidden holdout cases exist before any public benchmark claim.

Audit artifacts:

- Case manifest hash.
- Baseline telemetry.
- CtxGov/conformance telemetry.
- Quality deltas.
- Savings deltas.
- Public-claim gate set to false until external replication exists.

Rollback:

- If a case fails any quality gate, savings for that case are zeroed.
- If hidden holdout performance regresses, public benchmark copy is blocked.
- If telemetry provenance is weak, downgrade the result to private fixture
  evidence.

### Loop 4: External Adoption Evidence

Hypothesis:

Major-significance evidence requires external projects to change behavior using
our method, not merely star or mention it.

Required tests:

- Maintainer issue, PR, release note, design doc, or review comment links to a
  conformance receipt or Memory X-Ray report.
- The external project changes tests, docs, code, or policy because of the
  report.
- Permission and source freshness checks pass before public case-study use.
- Claim lint blocks "endorsed by DeepSeek", "certified", "safe", "compatible",
  and "major significance" wording until independently supportable.

Audit artifacts:

- External URL.
- Snapshot date.
- Evidence type.
- Concrete downstream change.
- Permission status.
- Claim ceiling.

Rollback:

- If maintainer disputes the interpretation, downgrade to "external feedback"
  and remove adoption wording.
- If source disappears, preserve only a private evidence pointer and do not use
  it publicly without permission.

## Remaining Uncertainties Converted To Constraints

| Uncertainty | Testable constraint | Audit artifact | Rollback |
| --- | --- | --- | --- |
| DeepSeek API behavior may change | Source recheck before release and before PR comments | Source-recheck receipt | Supersede docs and block stale examples |
| `awesome-deepseek-agent` may reject tool/spec PRs | Treat it as guide index; start in target repos | Repo-fit receipt | Reframe as guide verification note or withdraw |
| Maintainers may not want reports | Start with one actionable issue per repo, no broad blast | Issue/PR response receipt | Close or retract without claiming adoption |
| Receipt schema may be too heavy | Keep standalone JSON Schema and minimal CLI first | Schema validation report | Split fields into optional profiles |
| Tool traces differ by agent | Define a small normalized saved-trace envelope plus adapter-specific parsers | Parser fixture matrix | Mark unsupported instead of failing silently |
| Reasoning content may be sensitive | Store hashes and custody flags by default, not raw CoT | Redaction receipt | Delete raw fixture, keep synthetic fixture |
| Thinking-mode examples may rely on ineffective sampling params | Validator warns when temperature/top_p are presented as effective in thinking mode | Parameter-effect receipt | Remove misleading config from examples |
| Strict tool schema examples may use unsupported JSON Schema | Fixture validator restricts examples to DeepSeek-supported strict-mode subset | Strict-schema receipt | Mark strict-mode unsupported for that tool |
| Cache evidence is best-effort | Require observed usage fields, never require 100% hit rate | Cache evidence receipt | Downgrade to advisory if usage unavailable |
| Benchmark can optimize for speed only | Count savings only when correctness/source/governance are equal or better | Telemetry receipt | Zero savings for failed-gate cases |
| Public examples can look like compatibility claims | Label examples as non-normative preview | Claim-lint receipt | Remove example from public pack |
| External adoption evidence can be overclaimed | Require concrete downstream change, not stars | Adoption evidence receipt | Downgrade claim ceiling |
| Live provider tests can mutate state or cost money | Default path offline; live adapter behind explicit approval | Approval plan | Delete live results and rotate keys if needed |
| Legal/immigration framing can overreach | Separate technical evidence from legal claim | Claim-source binding | Use counsel-reviewed wording only |
| DeepSeek endorsement risk | No use of endorsement language without explicit statement | Claim lint | Retract and correct public copy |
| Project name may imply official DeepSeek status | Use neutral naming in package metadata and disclaim unofficial status | Naming review receipt | Rename before publication |
| External CI may distrust opaque binaries | Ship source-first, offline, pinned fixtures; avoid binary-only install | Supply-chain receipt | Fall back to script-only examples |

## 30-Day Operating Plan

## Local Benchmark Gate

Before Week 2 implementation, the local implementation must pass a synthetic
benchmark:

```bash
PYTHONPATH=src python3 -m ds_agent_conformance benchmark
PYTHONPATH=src python3 scripts/check_week1_gate.py
```

Current local benchmark result:

- positive fixture pass rate: 1.0
- negative corpus rejection rate: 1.0
- diagnostic localization rate: 1.0
- invariant-family coverage: 12/12
- risk rejection lift versus a no-gate baseline: +100 percentage points on the
  synthetic negative corpus
- runtime overhead: sub-millisecond mean validation on the local synthetic
  corpus
- receipt-to-trace size ratio: about 2.9x
- product-impact proxy: local fixture-only review-time reduction,
  actionability, source preservation, and rollback/action-boundary preservation
  are now measured, but are not external product evidence

Interpretation:

- This is sufficient to continue local fixture mapping.
- This is not sufficient to claim product optimization, external integration
  efficiency, public benchmark performance, adoption, or major significance.
- The next milestone must add real integration dry-run telemetry before any
  claim about helping downstream products.

Planning adjustment:

- Week 2 starts with local CtxVault Session Continuity and Memory X-Ray fixture
  mapping only; this has a local proxy benchmark, not external proof.
- Week 2 must not add public outreach.
- Week 2 product-impact telemetry fields are now required for any next dry-run:
  baseline review time, conformance review time, issue count, fix suggestion
  count, source refs preserved, rollback/action boundary preserved, and
  maintainer-actionability score.
- Week 3 may run dry-runs against real agent repos only after the product-impact
  telemetry schema exists and passes on local fixtures.

Week 1:

- Freeze schema names and claim ceiling.
- Create synthetic DeepSeek saved traces for:
  - no tool call, thinking mode
  - tool call with reasoning custody
  - missing reasoning custody negative case
  - cache-hit/miss receipt
  - memory mutation proposal negative case
- Implement offline validator and renderer.

Week 2:

- Map one CtxVault Session Continuity fixture into the new receipt.
- Map one Memory X-Ray fixture into MGP sidecar.
- Add negative corpus and local CI gate.
- Produce public-safe examples with no private paths, keys, or raw reasoning.

Week 3:

- Run dry-run reviews against DeepSeek-TUI, Reasonix, Codex/Moon Bridge, and
  Claude Code guide paths.
- Pick only the best one or two actionable findings.
- Draft issue/PR text with receipt summary and precise fix suggestion.

Week 4:

- Open one external issue/PR only if the receipt identifies a concrete gap.
- Record adoption-evidence receipt only if maintainer responds or changes
  behavior.
- Expand benchmark only after the first external feedback loop.

## Confidence Assessment

I do not have 100% confidence that the strategy will produce external adoption
or major-significance evidence. No one can honestly guarantee maintainer
response, ecosystem timing, or legal interpretation.

I do have near-100% confidence in the revised governance shape if the gates
above are enforced:

- It prevents premature claims.
- It turns every material uncertainty into a test, receipt, or approval gate.
- It gives a rollback path for stale sources, rejected maintainer feedback,
  schema churn, benchmark failure, and public-copy overclaim.
- It focuses on a real gap in the DeepSeek ecosystem: agent continuity,
  reasoning-content custody, cache evidence, and memory governance.

Decision:

Proceed only under this bounded strategy. Any public artifact must pass
source-recheck, schema validation, negative corpus, leak scan, and claim lint
before publication or outreach.
