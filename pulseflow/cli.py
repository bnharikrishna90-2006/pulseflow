"""PulseFlow command-line interface (zero shell=True execution)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .audit import run_security_audit
from .server import create_server
from .storage import RunStore
from .tokens import generate_token


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pulseflow",
        description="PulseFlow: Secure-by-design AI, ML & RL workflow platform",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List built-in ML, AI, RL & hybrid templates")

    p_run = sub.add_parser("run", help="Execute a built-in template locally")
    p_run.add_argument("template_id", help="Template identifier (e.g. streaming_recsys_hybrid)")
    p_run.add_argument("--store-dir", default=".pulseflow_runs", help="Artifact store directory")
    p_run.add_argument("--config-json", default=None, help="Optional JSON config override object")

    p_dag = sub.add_parser("dag", help="Export a template DAG specification as JSON")
    p_dag.add_argument("template_id", help="Template identifier")

    sub.add_parser("audit", help="Run built-in security invariant self-audit")

    p_tok = sub.add_parser("token", help="Generate a cryptographically secure deployment token")
    p_tok.add_argument("--prefix", default="prod", help="Token namespace prefix")

    p_srv = sub.add_parser("server", help="Start the PulseFlow Studio dashboard server")
    p_srv.add_argument("--host", default="127.0.0.1", help="Bind host (default: loopback 127.0.0.1)")
    p_srv.add_argument("--port", type=int, default=8420, help="Bind port (default: 8420)")
    p_srv.add_argument("--store-dir", default=".pulseflow_runs", help="Artifact store directory")
    p_srv.add_argument("--scope-flow", default=None, help="Optional flow_id to strictly scope API access")

    args = parser.parse_args(argv)

    if args.command == "list":
        from templates import TEMPLATE_REGISTRY

        for key in sorted(TEMPLATE_REGISTRY.keys()):
            flow = TEMPLATE_REGISTRY[key]()
            print(f"{key:28s} [{flow.category:10s}] {flow.title}")
        return 0

    if args.command == "dag":
        from templates import TEMPLATE_REGISTRY

        factory = TEMPLATE_REGISTRY.get(args.template_id)
        if factory is None:
            print(f"Unknown template: {args.template_id}", file=sys.stderr)
            return 2
        print(json.dumps(factory().describe_dag(), indent=2))
        return 0

    if args.command == "run":
        from templates import TEMPLATE_REGISTRY

        factory = TEMPLATE_REGISTRY.get(args.template_id)
        if factory is None:
            print(f"Unknown template: {args.template_id}", file=sys.stderr)
            return 2
        override = json.loads(args.config_json) if args.config_json else None
        store = RunStore(args.store_dir)
        result = factory().run(store=store, config_override=override)
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.status == "succeeded" else 1

    if args.command == "audit":
        report = run_security_audit()
        print(json.dumps(report, indent=2))
        return 0 if report["overall"] == "passed" else 1

    if args.command == "token":
        print(generate_token(prefix=args.prefix))
        return 0

    if args.command == "server":
        server = create_server(
            host=args.host,
            port=args.port,
            store_dir=args.store_dir,
            allowed_flow_id=args.scope_flow,
        )
        print(f"PulseFlow Studio serving at http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    return 1
