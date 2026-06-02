from __future__ import annotations

import argparse
import json
from pathlib import Path

from ds_agent_conformance.benchmark import dumps_report, render_benchmark_summary, run_benchmark
from ds_agent_conformance.codewhale import (
    build_codewhale_receipt,
    render_codewhale_summary,
    validate_codewhale_receipt,
)
from ds_agent_conformance.real_repo import (
    render_real_repo_summary,
    run_real_repo_readiness,
    validate_real_repo_dry_run,
)
from ds_agent_conformance.validator import (
    load_json,
    render_summary,
    validate_receipt,
    validate_trace,
    write_json,
)


def _default_root() -> Path:
    source_root = Path(__file__).resolve().parents[2]
    if (source_root / "fixtures").exists():
        return source_root
    packaged_root = Path(__file__).resolve().parent / "data"
    if (packaged_root / "fixtures").exists():
        return packaged_root
    return source_root


ROOT = _default_root()
EXAMPLE_ROOT = ROOT / "fixtures"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ds-agent-conformance",
        description="Offline DeepSeek agent continuity conformance validator.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_trace_parser = subparsers.add_parser("validate-trace", help="Validate a saved trace")
    validate_trace_parser.add_argument("path", type=Path)
    validate_trace_parser.add_argument("--receipt", type=Path)
    validate_trace_parser.add_argument("--format", choices=["summary", "json"], default="summary")

    render_parser = subparsers.add_parser("render-receipt", help="Render a receipt summary")
    render_parser.add_argument("path", type=Path)
    render_parser.add_argument("--format", choices=["summary", "json"], default="summary")

    validate_receipt_parser = subparsers.add_parser("validate-receipt", help="Validate a receipt object")
    validate_receipt_parser.add_argument("path", type=Path)
    validate_receipt_parser.add_argument("--format", choices=["summary", "json"], default="summary")

    examples_parser = subparsers.add_parser("examples", help="List bundled synthetic examples")
    examples_parser.add_argument("--json", action="store_true")

    benchmark_parser = subparsers.add_parser("benchmark", help="Run the local synthetic benchmark")
    benchmark_parser.add_argument("--root", type=Path, default=ROOT)
    benchmark_parser.add_argument("--repetitions", type=int, default=25)
    benchmark_parser.add_argument("--format", choices=["summary", "json"], default="summary")

    real_repo_parser = subparsers.add_parser("real-repo", help="Run read-only real repo dry-run checks")
    real_repo_subparsers = real_repo_parser.add_subparsers(dest="real_repo_command", required=True)
    real_repo_validate_parser = real_repo_subparsers.add_parser("validate", help="Validate one dry-run payload")
    real_repo_validate_parser.add_argument("path", type=Path)
    real_repo_validate_parser.add_argument("--format", choices=["summary", "json"], default="summary")
    real_repo_readiness_parser = real_repo_subparsers.add_parser("readiness", help="Validate all dry-run payloads")
    real_repo_readiness_parser.add_argument("--root", type=Path, default=ROOT)
    real_repo_readiness_parser.add_argument("--format", choices=["summary", "json"], default="summary")

    codewhale_parser = subparsers.add_parser("codewhale", help="Build or validate CodeWhale receipts")
    codewhale_subparsers = codewhale_parser.add_subparsers(dest="codewhale_command", required=True)
    codewhale_build_parser = codewhale_subparsers.add_parser(
        "build-receipt", help="Build a receipt from a CodeWhale runtime fixture"
    )
    codewhale_build_parser.add_argument("path", type=Path)
    codewhale_build_parser.add_argument("--receipt", type=Path)
    codewhale_build_parser.add_argument("--format", choices=["summary", "json"], default="summary")
    codewhale_validate_parser = codewhale_subparsers.add_parser(
        "validate-receipt", help="Validate a CodeWhale conformance receipt"
    )
    codewhale_validate_parser.add_argument("path", type=Path)
    codewhale_validate_parser.add_argument("--format", choices=["summary", "json"], default="summary")

    return parser


def _print_payload(payload: dict, output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(render_summary(payload))


def _examples_payload() -> dict:
    traces = sorted(str(path.relative_to(ROOT)) for path in (EXAMPLE_ROOT / "traces").glob("*.json"))
    negative = sorted(
        str(path.relative_to(ROOT)) for path in (EXAMPLE_ROOT / "negative-corpus").glob("*.json")
    )
    codewhale = sorted(
        str(path.relative_to(ROOT)) for path in (EXAMPLE_ROOT / "codewhale").glob("*.json")
    )
    codewhale_negative = sorted(
        str(path.relative_to(ROOT)) for path in (EXAMPLE_ROOT / "codewhale-negative").glob("*.json")
    )
    return {
        "schema_id": "ds-compatible.examples/v0",
        "claim_ceiling": [
            "local_strategy",
            "synthetic_fixture",
            "proposed_schema",
            "dry_run_receipt",
            "public_safe_example",
        ],
        "traces": traces,
        "negative_corpus": negative,
        "codewhale": codewhale,
        "codewhale_negative": codewhale_negative,
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate-trace":
        trace = load_json(args.path)
        result = validate_trace(trace)
        if args.receipt:
            write_json(args.receipt, result.receipt)
        _print_payload(result.receipt, args.format)
        return 0 if result.passed else 1

    if args.command == "render-receipt":
        receipt = load_json(args.path)
        _print_payload(receipt, args.format)
        return 0 if receipt.get("status") == "pass" else 1

    if args.command == "validate-receipt":
        receipt = load_json(args.path)
        result = validate_receipt(receipt)
        _print_payload(result.receipt, args.format)
        return 0 if result.passed else 1

    if args.command == "examples":
        payload = _examples_payload()
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print("Synthetic traces:")
            for path in payload["traces"]:
                print(f"- {path}")
            print("Negative corpus:")
            for path in payload["negative_corpus"]:
                print(f"- {path}")
            print("CodeWhale fixtures:")
            for path in payload["codewhale"]:
                print(f"- {path}")
            print("CodeWhale negative corpus:")
            for path in payload["codewhale_negative"]:
                print(f"- {path}")
        return 0

    if args.command == "benchmark":
        report = run_benchmark(args.root, repetitions=args.repetitions)
        if args.format == "json":
            print(dumps_report(report))
        else:
            print(render_benchmark_summary(report))
        return 0 if report["status"] == "pass" else 1

    if args.command == "real-repo":
        if args.real_repo_command == "validate":
            payload = load_json(args.path)
            report = validate_real_repo_dry_run(payload)
            if args.format == "json":
                print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
            else:
                print(
                    "\n".join(
                        [
                            "Real Repo Dry-Run Validation",
                            f"- status: {report['status']}",
                            f"- target: {report['target_id']}",
                            f"- issue_count: {report['metrics']['issue_count']}",
                            f"- actionability: {report['metrics']['maintainer_actionability_score']:.3f}",
                            f"- failures: {len(report['failures'])}",
                            "- claim_ceiling: read-only dry-run only",
                        ]
                    )
                )
            return 0 if report["status"] == "pass" else 1
        if args.real_repo_command == "readiness":
            report = run_real_repo_readiness(args.root)
            if args.format == "json":
                print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
            else:
                print(render_real_repo_summary(report))
            return 0 if report["status"] == "pass" else 1

    if args.command == "codewhale":
        if args.codewhale_command == "build-receipt":
            fixture = load_json(args.path)
            result = build_codewhale_receipt(fixture)
            if args.receipt:
                write_json(args.receipt, result.receipt)
            if args.format == "json":
                print(json.dumps(result.receipt, ensure_ascii=False, indent=2, sort_keys=True))
            else:
                print(render_codewhale_summary(result.receipt))
            return 0 if result.passed else 1
        if args.codewhale_command == "validate-receipt":
            receipt = load_json(args.path)
            result = validate_codewhale_receipt(receipt)
            if args.format == "json":
                print(json.dumps(result.receipt, ensure_ascii=False, indent=2, sort_keys=True))
            else:
                print(render_codewhale_summary(result.receipt))
            return 0 if result.passed else 1

    parser.error(f"unknown command: {args.command}")
    return 2
