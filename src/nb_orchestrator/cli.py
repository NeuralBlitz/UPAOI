"""Reproducible local demo: read -> transform -> validate in a sandbox."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
from . import Agent, Capability, Engine, Registry, Step, Store, Workflow


def demo(db: str) -> dict:
    reg = Registry()
    obj = {"type":"object","additionalProperties":False,"required":["text"],"properties":{"text":{"type":"string"}}}
    result = {"type":"object","additionalProperties":False,"required":["text"],"properties":{"text":{"type":"string"}}}
    reg.register(Capability("sandbox","read_text","1",("read","research"),"P0",obj,result))
    reg.register(Capability("sandbox","summarize","1",("transform","analysis"),"P0",obj,result))
    reg.register(Capability("sandbox","verify","1",("verify","quality"),"P0",obj,{"type":"object","required":["valid","text"],"properties":{"valid":{"type":"boolean"},"text":{"type":"string"}}}))
    adapters={
       "sandbox.read_text":lambda a:{"text":a["text"]},
       "sandbox.summarize":lambda a:{"text":a["text"].strip()[:120]},
       "sandbox.verify":lambda a:{"valid":len(a["text"])>0,"text":a["text"]},
    }
    agents={"researcher":Agent("researcher",frozenset({"sandbox.read_text","sandbox.summarize"})),
            "verifier":Agent("verifier",frozenset({"sandbox.verify"}))}
    workflow=Workflow("read-summarize-verify","1",(
        Step("read","sandbox.read_text","1","researcher",{"text":"NeuralBlitz coordinates research, engineering, and validation agents."}),
        Step("summarize","sandbox.summarize","1","researcher",{"text":{"$ref":"read.text"}},("read",)),
        Step("verify","sandbox.verify","1","verifier",{"text":{"$ref":"summarize.text"}},("summarize",)),
    ))
    store=Store(db)
    try:
        response=Engine(reg,store,agents,adapters).run(workflow,request_id="demo-001",principal_id="local-cli",requested_grants=set(adapters))
        return {"status":response.status,"outputs":response.outputs,"reason":response.reason,"events":store.events("demo-001")}
    finally:
        store.connection.close()


def main() -> None:
    p=argparse.ArgumentParser(description="NeuralBlitz UPAOI local prototype")
    p.add_argument("command",choices=["demo","agents","sources","health","audit-verify","audit-anchor","preflight","preflight-challenge","preflight-attest","preflight-verify","preflight-issue","preflight-verify-once","preflight-correlate","preflight-reconcile","preflight-review-issue","preflight-review-verify-once","preflight-review-ledger-snapshot","preflight-review-checkpoint-verify","ci-premerge"])
    p.add_argument("--db",default=":memory:")
    p.add_argument("--pr-number", type=int, help="UPAOI pull request number for read-only CI evidence check")
    p.add_argument("--expected-head", help="Exact current 40-hex pull request head commit SHA")
    p.add_argument("--expected-main", help="Exact current 40-hex main commit SHA")
    p.add_argument("--audit-db",help="Existing gateway audit SQLite file")
    p.add_argument("--anchor-file",help="External signed anchor JSON (audit-verify only)")
    p.add_argument("--principal-id",default="local-cli",help="Operator-scoped local identity label; NOT authentication")
    p.add_argument("--request-id",default="sources-001")
    p.add_argument("--repo",help="Explicit allowed GitHub owner/repository for read-only source collection")
    p.add_argument("--page-id",help="Explicit allowed Notion page UUID for read-only collection")
    p.add_argument("--inventory",default="data/plugin-health-2026-11-22.json")
    p.add_argument("--fixture",action="store_true",help="Use synthetic providers; never calls live APIs")
    p.add_argument("--challenge",help="Operator-generated 256-bit hex preflight challenge")
    p.add_argument("--challenge-db",help="Private, verifier-owned absolute SQLite path for single-use challenges")
    p.add_argument("--evidence-file",help="Signed preflight receipt JSON to verify (max 8 KiB)")
    p.add_argument("--observation-file",help="Private M3.5 correlation observation JSON (M3.6 only)")
    p.add_argument("--review-file",help="Private signed independent reviewer assertion JSON (M3.6 only)")
    p.add_argument("--review-ledger-db",help="Private verifier-owned SQLite database for M3.7 one-time reviewer challenges")
    p.add_argument("--review-anchor-file",help="Separately signed external M3.8 checkpoint evidence JSON (private file)")
    args=p.parse_args()
    if args.command=="ci-premerge":
        from .ci_gate import check_ci_premerge
        if args.pr_number is None or not args.expected_head or not args.expected_main:
            p.error("CI evidence requires --pr-number, --expected-head and --expected-main")
        try:
            evidence = check_ci_premerge(args.pr_number, args.expected_head, args.expected_main)
        except ValueError:
            p.error("invalid UPAOI CI evidence request")
        print(json.dumps(evidence, indent=2, ensure_ascii=False))
        if evidence["state"] != "CI_EVIDENCE_VERIFIED":
            raise SystemExit(2)
    elif args.command=="demo":
        print(json.dumps(demo(args.db),indent=2,ensure_ascii=False))
    elif args.command=="agents":
        from .agent_workflow import demo_agents
        print(json.dumps(demo_agents(args.db,principal_id=args.principal_id),indent=2,ensure_ascii=False))
    elif args.command=="health":
        from .health import HealthSnapshot
        snapshot=HealthSnapshot.from_file(args.inventory)
        print(json.dumps({"date":snapshot.date,"observations":len(snapshot.entries),
                          "counts":snapshot.counts(),"blocked":snapshot.blocked(),
                          "warning":"These are historical probes, not live access grants."},indent=2))
    elif args.command in ("audit-verify", "audit-anchor"):
        from .enterprise_audit import AuditJournal, AuditIntegrityError
        if not args.audit_db or not Path(args.audit_db).is_file():
            p.error("audit verification/anchoring requires an existing --audit-db")
        encoded=os.environ.get("UPAOI_AUDIT_KEY_HEX", "")
        try:
            key=bytes.fromhex(encoded)
        except ValueError:
            p.error("UPAOI_AUDIT_KEY_HEX must be valid hex from a protected environment")
        if len(key)<32:
            p.error("UPAOI_AUDIT_KEY_HEX signing key must be at least 32 bytes")
        audit=AuditJournal(args.audit_db,signing_key=key)
        try:
            if args.command == "audit-anchor":
                verified=audit.issue_anchor()
            elif args.anchor_file:
                verified=audit.verify_anchor(json.loads(Path(args.anchor_file).read_text()))
            else:
                verified=audit.verify()
        except (AuditIntegrityError, ValueError, OSError):
            p.error("audit chain integrity check failed; halt admission and investigate")
        finally:
            audit.close()
        print(json.dumps(verified,indent=2))
        # Preserve audit-anchor output on an independent protected system;
        # a local file on the same host does not provide rollback detection.
    elif args.command in ("preflight-challenge", "preflight-attest", "preflight-verify",
                         "preflight-issue", "preflight-verify-once"):
        from .pilot_evidence import (EvidenceRejected, new_challenge,
                                     attest_configured_preflight,
                                     verify_configured_attestation)
        if args.command == "preflight-challenge":
            # Legacy stateless challenge generation; use preflight-issue for M3.3
            # single-use acceptance guarantees.
            print(json.dumps({"challenge": new_challenge(), "purpose": "external-verifier-m3-readonly",
                              "single_use": False}, indent=2))
        elif args.command == "preflight-issue":
            if args.fixture or args.repo or args.page_id or args.evidence_file or args.challenge or not args.challenge_db:
                p.error("preflight-issue requires only protected configuration and --challenge-db")
            from .pilot_challenges import ChallengeLedger, issue_configured_challenge
            try:
                with ChallengeLedger(args.challenge_db, create=True) as ledger:
                    result = issue_configured_challenge(os.environ, ledger)
            except EvidenceRejected:
                p.error("protected verifier challenge issuance failed")
            print(json.dumps(result, indent=2))
        else:
            if args.fixture or args.repo or args.page_id or not args.challenge:
                p.error("attestation requires protected live source configuration and --challenge")
            try:
                if args.command == "preflight-attest":
                    if args.evidence_file:
                        p.error("preflight-attest prints the receipt; it never writes a local file")
                    result = attest_configured_preflight(os.environ, challenge=args.challenge)
                else:
                    if not args.evidence_file:
                        p.error("preflight-verify requires --evidence-file")
                    path = Path(args.evidence_file)
                    if not path.is_absolute() or path.is_symlink():
                        raise EvidenceRejected("invalid operator evidence path")
                    with path.open("rb") as stream:
                        raw = stream.read(8193)
                    if len(raw) > 8192:
                        raise EvidenceRejected("operator evidence too large")
                    envelope = json.loads(raw.decode("utf-8"))
                    if args.command == "preflight-verify-once":
                        if not args.challenge_db:
                            p.error("single-use verification requires an existing --challenge-db")
                        from .pilot_challenges import ChallengeLedger, verify_registered_attestation
                        with ChallengeLedger(args.challenge_db, create=False) as ledger:
                            result = verify_registered_attestation(
                                envelope, os.environ, ledger, challenge=args.challenge)
                    else:
                        result = verify_configured_attestation(
                            envelope, os.environ, challenge=args.challenge)
            except (EvidenceRejected, ValueError, OSError, UnicodeError):
                p.error("preflight attestation failed; check trusted configuration")
            print(json.dumps(result, indent=2))
    elif args.command in ("preflight-review-issue", "preflight-review-verify-once"):
        from .pilot_reconciliation import ReviewRejected, read_private_evidence_json
        from .pilot_review_ledger import ReviewChallengeLedger
        if (args.fixture or args.repo or args.page_id or args.challenge or args.evidence_file
                or args.challenge_db or not args.observation_file or not args.review_ledger_db
                or (args.command == "preflight-review-issue" and args.review_file)
                or (args.command == "preflight-review-verify-once" and not args.review_file)):
            p.error("one-time independent review requires private evidence and reviewer ledger")
        try:
            observation = read_private_evidence_json(args.observation_file)
            if args.command == "preflight-review-issue":
                with ReviewChallengeLedger(args.review_ledger_db, create=True) as ledger:
                    result = ledger.issue(observation, os.environ)
            else:
                signed_review = read_private_evidence_json(args.review_file)
                with ReviewChallengeLedger(args.review_ledger_db, create=False) as ledger:
                    result = ledger.accept(observation, signed_review, os.environ)
        except ReviewRejected:
            p.error("protected one-time reviewer verification failed; no release authorization")
        print(json.dumps(result, indent=2))
    elif args.command in ("preflight-review-ledger-snapshot", "preflight-review-checkpoint-verify"):
        from .pilot_reconciliation import ReviewRejected, read_private_evidence_json
        from .pilot_review_anchor import snapshot_review_ledger, verify_signed_checkpoint
        if (not args.review_ledger_db or args.fixture or args.repo or args.page_id
                or args.observation_file or args.review_file or args.challenge
                or args.challenge_db or args.evidence_file
                or (args.command == "preflight-review-ledger-snapshot" and args.review_anchor_file)
                or (args.command == "preflight-review-checkpoint-verify" and not args.review_anchor_file)):
            p.error("offline ledger checkpoint requires an existing protected ledger and separate anchor file")
        try:
            if args.command == "preflight-review-ledger-snapshot":
                result = snapshot_review_ledger(args.review_ledger_db)
            else:
                checkpoint = read_private_evidence_json(args.review_anchor_file, max_bytes=8192)
                result = verify_signed_checkpoint(args.review_ledger_db, checkpoint, os.environ)
        except ReviewRejected:
            p.error("reviewer ledger checkpoint verification denied; independent audit required")
        print(json.dumps(result, indent=2))
    elif args.command == "preflight-reconcile":
        from .pilot_reconciliation import (ReviewRejected, read_private_evidence_json,
                                           verify_reviewer_attestation)
        if (args.fixture or args.repo or args.page_id or args.challenge
                or args.evidence_file or not args.observation_file or not args.review_file):
            p.error("offline reconciliation requires private observation and reviewer files only")
        try:
            observation = read_private_evidence_json(args.observation_file)
            signed_review = read_private_evidence_json(args.review_file)
            result = verify_reviewer_attestation(observation, signed_review, os.environ)
        except ReviewRejected:
            p.error("offline reviewer evidence rejected; independent security review remains required")
        print(json.dumps(result, indent=2))
    elif args.command == "preflight-correlate":
        from .pilot_correlation import run_correlated_preflight
        from .pilot_preflight import PreflightFailed
        if args.fixture or args.repo or args.page_id or args.challenge or args.evidence_file:
            p.error("provider correlation requires protected configured sources, not CLI supplied IDs")
        try:
            result = run_correlated_preflight(os.environ)
        except PreflightFailed:
            p.error("read-only provider correlation denied; inspect protected staging logs")
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command=="preflight":
        from .pilot_preflight import PreflightFailed, run_fixture_preflight, run_configured_preflight
        try:
            if args.fixture:
                if not args.repo or not args.page_id:
                    p.error("preflight --fixture requires --repo and --page-id")
                result = run_fixture_preflight(args.repo, args.page_id)
            else:
                # Operator-managed credentials ONLY. Do not accept source ACLs
                # from untrusted CLI flags in the live execution mode.
                if args.repo or args.page_id:
                    p.error("live preflight source allowlists come only from protected configuration")
                result = run_configured_preflight(os.environ)
        except PreflightFailed as exc:
            p.error(str(exc))
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command=="sources":
        if not args.repo or not args.page_id:
            p.error("sources requires --repo OWNER/REPO and --page-id NOTION_UUID")
        from .integration_workflow import run_read_only_sources
        options = {}
        request_id = args.request_id
        if args.fixture:
            from .fixtures import fixture_readers
            readers = fixture_readers(args.repo,args.page_id)
            options = {"github_reader":readers[0],"notion_reader":readers[1]}
            request_id = "fixture-" + request_id
        result = run_read_only_sources(args.db, request_id=request_id,principal_id=args.principal_id,
                     repo=args.repo, page_id=args.page_id,**options)
        result["mode"] = "synthetic_fixture" if args.fixture else "live_read_only"
        print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
