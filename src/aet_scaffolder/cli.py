"""Command-line interface for local-first agent project scaffolding."""
import argparse
import json

from . import __version__
from .generator import GenerationError, SUPPORTED_PROVIDERS, generate
from .registry import DEFAULT_TEMPLATE, SUPPORTED_TEMPLATES, TEMPLATES, capabilities
from .validator import validate_project
from .provider_settings import parse_assignments


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentkit", description="Generate and verify local-first agent projects")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    new = subparsers.add_parser("new", help="Generate a ready-to-run project")
    new.add_argument("name", help="Lowercase hyphenated project name")
    new.add_argument("--template", default=DEFAULT_TEMPLATE, choices=SUPPORTED_TEMPLATES)
    new.add_argument("--provider", default="mock", choices=SUPPORTED_PROVIDERS)
    new.add_argument("--model", help="Local Ollama model identifier (only with --provider ollama)")
    new.add_argument("--provider-setting", action="append", default=[], metavar="KEY=VALUE",
                     help="Non-secret provider setting in .env.example (repeatable)")
    new.add_argument("--output-dir", default=".", help="Parent directory for generated project")

    inventory = subparsers.add_parser("list", help="List the supported templates and model providers")
    inventory.add_argument("--json", action="store_true", help="Machine-readable capabilities")
    studio = subparsers.add_parser("studio", help="Launch the local graphical project generator")
    studio.add_argument("--workspace", default=".", help="Existing trusted parent directory")
    studio.add_argument("--port", type=int, default=8765)
    studio.add_argument("--no-browser", action="store_true")
    studio.add_argument("--python", action="append", default=[], help="Add an absolute trusted Python executable (repeatable)")
    studio.add_argument("--discover-python", action="store_true", help="Probe Python executables on trusted absolute PATH entries")
    build = subparsers.add_parser("build", help="Plan or execute the shared project lifecycle")
    build.add_argument("name")
    build.add_argument("--workspace", default=".")
    build.add_argument("--template", choices=SUPPORTED_TEMPLATES, default=DEFAULT_TEMPLATE)
    build.add_argument("--provider", choices=SUPPORTED_PROVIDERS, default="mock")
    build.add_argument("--python", help="Absolute trusted Python executable")
    build.add_argument("--model", help="Local Ollama model identifier")
    build.add_argument("--provider-setting", action="append", default=[], metavar="KEY=VALUE",
                       help="Non-secret provider setting in .env.example (repeatable)")
    build.add_argument("--top-k", type=int, metavar="N", help="Passages retrieved per question, 1 to 5 (RAG templates only)")
    build.add_argument("--documents", metavar="DIR",
                       help="Use the .md and .txt files at the top level of DIR (RAG templates only)")
    build.add_argument("--provision", action="store_true", help="Plan isolated mock installation and tests")
    build.add_argument("--execute", action="store_true", help="Approve the displayed plan, including package downloads")
    doctor = subparsers.add_parser("doctor", help="Safely inspect generated project files and Python syntax")
    doctor.add_argument("path", nargs="?", default=".", help="Generated project directory (default: current)")
    doctor.add_argument("--json", action="store_true", help="Print machine-readable validation results")

    args = parser.parse_args(argv)
    if args.command == "studio":
        from .studio import serve
        try:
            serve(args.workspace, args.port, open_browser=not args.no_browser,
                  python_paths=tuple(args.python), discover_python=args.discover_python)
        except (ValueError, OSError) as exc:
            parser.exit(2, f"error: {exc}\n")
        return 0
    if args.command == "build":
        from .lifecycle import Workspace, make_plan, execute
        from .rag_corpus import ingest_directory
        try:
            workspace = Workspace(args.workspace, python_paths=(args.python,) if args.python else ())
            config = {
                "name": args.name, "template": args.template, "provider": args.provider,
                "provision": args.provision,
            }
            if args.python:
                import os
                from pathlib import Path
                requested = os.path.normcase(os.path.abspath(Path(args.python).expanduser()))
                matches = [i["id"] for i in workspace.interpreters.public()
                           if os.path.normcase(i["path"]) == requested]
                if not matches:
                    raise ValueError("Requested Python interpreter is unavailable or unsupported")
                config["interpreter_id"] = matches[0]
            if args.model is not None:
                config["model"] = args.model
            if args.provider_setting:
                config["provider_settings"] = parse_assignments(args.provider_setting)
            if args.top_k is not None:
                config["rag_settings"] = {"top_k": args.top_k}
            corpus = None
            if args.documents is not None:
                corpus = ingest_directory(args.documents)
                config["documents"] = corpus.sha256
            plan = make_plan(workspace, config, corpus=corpus)
            print(json.dumps(plan, indent=2), flush=True)
            if args.execute:
                status = execute(workspace, plan, lambda event: print(json.dumps(event), flush=True),
                                 corpus=corpus)
                if status != "passed":
                    return 1
        except (ValueError, OSError, RuntimeError) as exc:
            parser.exit(2, f"error: {exc}\n")
        return 0
    if args.command == "list":
        if args.json:
            print(json.dumps(capabilities(), indent=2))
            return 0
        for spec in TEMPLATES.values():
            print(f"Template: {spec.name}")
            print(f"  Supported providers: {', '.join(spec.providers)}")
        print("Providers: " + ", ".join(SUPPORTED_PROVIDERS))
        print(f"Default: {DEFAULT_TEMPLATE} with mock (offline, deterministic)")
        return 0
    if args.command == "doctor":
        report = validate_project(args.path)
        if args.json:
            print(json.dumps(report.as_dict(), indent=2))
        else:
            print(f"Checking generated project: {report.path}")
            for check in report.checks:
                print(f"  {'PASS' if check.passed else 'FAIL'} {check.name}: {check.message}")
            print("Scope: structural files, metadata and Python syntax only; runtime imports, tests and provider connectivity are not checked.")
            print("Result: PASS" if report.ok else "Result: FAIL")
        return 0 if report.ok else 1
    if args.command == "new":
        try:
            path = generate(
                args.name,
                output_dir=args.output_dir,
                template=args.template,
                provider=args.provider,
                model=args.model,
                provider_settings=parse_assignments(args.provider_setting),
            )
        except (GenerationError, ValueError) as exc:
            parser.exit(2, f"error: {exc}\n")
        print(f"Created {path}")
        print(f"Verify: agentkit doctor {path}")
        print(f'Next: cd {path.name} && python -m pip install -e ".[dev]" && python -m pytest')
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
