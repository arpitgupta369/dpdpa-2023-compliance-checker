#!/usr/bin/env python3
"""
DPDP Act 2023 Compliance Checker
===============================

Score an organisation's readiness against the obligations of India's Digital
Personal Data Protection Act, 2023, list the gaps, and print the remediation
step for each unmet obligation.

Answers per obligation: yes / partial / no / na.
Readiness % is the weighted share of obligations met (yes=1.0, partial=0.5,
no=0.0; na items are excluded from the denominator).

Usage:
    python dpdpa_check.py --demo                     # sample org profile
    python dpdpa_check.py assess --answers ans.json  # score from an answers file
    python dpdpa_check.py template --out ans.json    # write a blank answers file
    python dpdpa_check.py list                        # list all obligations
"""

import argparse
import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHECKLIST_FILE = os.path.join(BASE_DIR, "dpdpa_checklist.json")
SAMPLE_FILE = os.path.join(BASE_DIR, "sample_answers.json")

SCALE = {"yes": 1.0, "partial": 0.5, "no": 0.0}


def load_checklist():
    with open(CHECKLIST_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def all_items(checklist):
    for section in checklist["sections"]:
        for item in section["items"]:
            yield section["category"], item


def item_index(checklist):
    return {item["id"]: (cat, item) for cat, item in all_items(checklist)}


def assess(answers):
    checklist = load_checklist()
    idx = item_index(checklist)

    earned = 0.0
    possible = 0.0
    per_category = {}
    gaps = []

    for item_id, (cat, item) in idx.items():
        ans = str(answers.get(item_id, "no")).lower()
        per_category.setdefault(cat, {"earned": 0.0, "possible": 0.0})
        if ans == "na":
            continue
        if ans not in SCALE:
            raise ValueError(f"Answer for '{item_id}' must be yes/partial/no/na, got '{ans}'")
        weight = item["weight"]
        earned += SCALE[ans] * weight
        possible += weight
        per_category[cat]["earned"] += SCALE[ans] * weight
        per_category[cat]["possible"] += weight
        if ans != "yes":
            gaps.append({
                "id": item_id, "category": cat, "ref": item["ref"],
                "status": ans, "question": item["question"],
                "remediation": item["remediation"], "weight": weight,
            })

    readiness = round(earned / possible * 100, 1) if possible else 0.0
    # Order gaps: 'no' before 'partial', then by weight desc.
    gaps.sort(key=lambda g: (g["status"] != "no", -g["weight"]))
    return readiness, per_category, gaps


def readiness_label(pct):
    if pct >= 85:
        return "Substantially compliant"
    if pct >= 60:
        return "Partially compliant - remediation required"
    if pct >= 35:
        return "Significant gaps"
    return "Non-compliant - urgent action"


def print_report(answers, org_name="Organisation"):
    readiness, per_category, gaps = assess(answers)
    print("\n" + "=" * 62)
    print(f" DPDP ACT 2023 - READINESS REPORT: {org_name}")
    print("=" * 62)
    print(f" Overall readiness : {readiness}%  ({readiness_label(readiness)})")
    print("-" * 62)
    print(" By obligation area:")
    for cat, sc in per_category.items():
        pct = round(sc["earned"] / sc["possible"] * 100, 1) if sc["possible"] else 0.0
        bar = "#" * int(round(pct / 5)) + "." * (20 - int(round(pct / 5)))
        print(f"   {cat:<38} {pct:>5.1f}%  {bar}")
    print("-" * 62)
    print(f" Gaps found: {len(gaps)}")
    for g in gaps:
        flag = "NOT MET" if g["status"] == "no" else "PARTIAL"
        print(f"\n  [{flag}] {g['id']} ({g['ref']}) - {g['category']}")
        print(f"    Q: {g['question']}")
        print(f"    -> Remediation: {g['remediation']}")
    if not gaps:
        print("\n  No gaps - all assessed obligations met.")
    print("\n" + "=" * 62)


def write_template(out_path):
    checklist = load_checklist()
    template = {item["id"]: "no" for _, item in all_items(checklist)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(template, fh, indent=2)
    return len(template)


def list_obligations():
    checklist = load_checklist()
    for cat, item in all_items(checklist):
        print(f"  {item['id']:<24} [{item['ref']:<14}] {item['question'][:60]}")


SAMPLE_ANSWERS = {
    "notice": "yes", "consent_free": "partial", "consent_withdraw": "partial",
    "purpose_limit": "yes", "accuracy": "partial", "retention_erasure": "no",
    "right_access": "partial", "right_correction_erasure": "yes", "grievance": "yes",
    "nomination": "no",
    "consent_manager": "no", "consent_records": "partial",
    "security_safeguards": "yes", "breach_notification": "no", "processor_contracts": "partial",
    "child_consent": "no", "child_no_harm": "partial", "child_no_tracking": "no",
    "dpo": "no", "dpia_audit": "no", "independent_auditor": "na",
}


def run_demo():
    print("Assessing a sample org profile (a mid-size public-health data platform)...")
    with open(SAMPLE_FILE, "w", encoding="utf-8") as fh:
        json.dump(SAMPLE_ANSWERS, fh, indent=2)
    print_report(SAMPLE_ANSWERS, org_name="HealthData Platform (sample)")
    print(f"Sample answers written to {os.path.basename(SAMPLE_FILE)}. "
          "Edit it and run: python dpdpa_check.py assess --answers sample_answers.json")


def build_parser():
    p = argparse.ArgumentParser(description="India DPDP Act 2023 compliance checker.")
    p.add_argument("--demo", action="store_true", help="Assess a sample org profile.")
    sub = p.add_subparsers(dest="command")

    a = sub.add_parser("assess", help="Score readiness from an answers JSON file")
    a.add_argument("--answers", required=True)
    a.add_argument("--org", default="Organisation")

    t = sub.add_parser("template", help="Write a blank answers file")
    t.add_argument("--out", default="answers.json")

    sub.add_parser("list", help="List all obligations")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.demo:
            run_demo()
        elif args.command == "assess":
            with open(args.answers, "r", encoding="utf-8") as fh:
                answers = json.load(fh)
            print_report(answers, org_name=args.org)
        elif args.command == "template":
            n = write_template(args.out)
            print(f"Wrote blank answers template with {n} obligations to {args.out}")
        elif args.command == "list":
            list_obligations()
        else:
            build_parser().print_help()
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
