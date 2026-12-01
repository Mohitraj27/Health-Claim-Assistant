from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "Claim Checklist Assistant.html"

# A condition is an OR of groups; each group is an AND of comparisons.
ALWAYS = [[]]
KNOWN_ROUTE = [[["route", "known", True]]]
CASHLESS = [[["route", "eq", "cashless"]]]
REIMB = [[["route", "eq", "reimb"]]]


def eq(field: str, value: str) -> list:
    return [[[field, "eq", value]]]


def flag(value: str) -> list:
    return [[["flags", "contains", value]]]


# ID, title, category, condition, condition label, level, explanation, aliases.
RULES = [
    ("R01", "Health e-card or policy copy", "Policy & identity", ALWAYS, "Always", "required", "Identifies the policy and cover.", "e card|ecard|health card|policy copy|policy"),
    ("R02", "Patient photo ID", "Policy & identity", ALWAYS, "Always", "required", "Aadhaar, PAN, passport or voter ID.", "aadhaar|aadhar|pan|passport|voter|photo id|id proof"),
    ("R03", "Proposer KYC (ID and address proof)", "Policy & identity", [[["patient", "ne", "self"]], [["amount", "gte", 100000]]], "Patient is not the proposer, or claim is at least INR 1 lakh", "required", "Identifies the proposer when someone else was treated or the claim reaches the sample KYC threshold.", "kyc|address proof|proposer"),
    ("R04", "Proof of relationship", "Policy & identity", [[["patient", "ne", "self"], ["policy", "ne", "individual"]]], "Dependant on a floater, group or senior policy", "suggested", "Insurers may ask how the patient is related to you.", "marriage certificate|birth certificate|relationship"),
    ("R05", "Employee ID or HR letter", "Policy & identity", eq("policy", "group"), "Group / employer policy", "required", "Shows you are covered under the employer's policy.", "employee|emp id|hr letter|hr"),
    ("R06", "Claim intimation reference number", "Policy & identity", ALWAYS, "Always", "required", "Quote it on every form and call.", "intimation|reference|claim number|claim no"),
    ("R07", "Doctor's advice for admission", "Medical records", [[["admission", "ne", "emergency"]]], "Planned or day-care admission", "required", "Shows that hospitalisation was medically advised.", "advice|prescription|consultation|referral"),
    ("R10", "Pre-authorisation form (signed)", "Cashless", CASHLESS, "Cashless", "required", "The hospital raises it; you or your family sign it.", "pre auth|preauth|pre authorisation|pre authorization"),
    ("R11", "Cashless approval letter", "Cashless", CASHLESS, "Cashless", "suggested", "Keep it in case the final bill is disputed.", "approval|authorisation letter|authorization letter"),
    ("R12", "Final discharge authorisation", "Cashless", CASHLESS, "Cashless", "required", "Final sign-off from the insurer at discharge.", "final authorisation|final authorization|discharge approval"),
    ("R20", "Claim form Part A (signed by insured)", "Claim forms", REIMB, "Reimbursement", "required", "Your details, bank details and declaration.", "part a|claim form"),
    ("R21", "Claim form Part B (hospital stamped)", "Claim forms", REIMB, "Reimbursement", "required", "Filled in and stamped by the hospital.", "part b"),
    ("R22", "Original discharge summary", "Medical records", KNOWN_ROUTE, "Once the claim route is known", "required", "Diagnosis, treatment and dates, signed by the doctor.", "discharge summary|discharge card|discharge"),
    ("R23", "Itemised final hospital bill", "Bills & payment", KNOWN_ROUTE, "Required for reimbursement; suggested for cashless", "route_dependent", "Keep the itemised breakup. Reimbursement uses originals; for cashless, keep a copy to check deductions.", "final bill|hospital bill|itemized bill|itemised bill|invoice|bill"),
    ("R24", "Payment receipts", "Bills & payment", REIMB, "Reimbursement", "required", "Proof of every amount you paid.", "receipt|payment"),
    ("R25", "Investigation reports", "Medical records", KNOWN_ROUTE, "Once the claim route is known", "required", "Lab tests and imaging such as X-ray, CT and MRI.", "report|lab|x ray|xray|scan|mri|ct|blood test"),
    ("R26", "Pharmacy bills with prescriptions", "Bills & payment", REIMB, "Reimbursement", "required", "Each medicine bill needs a matching prescription.", "pharmacy|medicine|chemist|pharmacy bills"),
    ("R27", "Cancelled cheque or bank details", "Bills & payment", REIMB, "Reimbursement", "required", "For the NEFT payout to the proposer.", "cheque|check|bank|passbook|neft"),
    ("R30", "Implant sticker or invoice", "Case-specific", flag("surg"), "Surgery / implant", "required", "Stent, lens, plate or joint details.", "implant|sticker|stent|implant invoice"),
    ("R31", "Operation (OT) notes", "Case-specific", flag("surg"), "Surgery / implant", "required", "The surgeon's notes on the procedure.", "ot notes|ot note|operation notes|surgery notes|operation"),
    ("R32", "MLC or FIR copy", "Case-specific", flag("acc"), "Accident", "required", "Medico-legal record of the injury.", "mlc|fir|police"),
    ("R33", "Antenatal records", "Case-specific", flag("mat"), "Maternity", "required", "Scans and ANC visit notes.", "antenatal|anc|obstetric"),
    ("R34", "Delivery notes", "Case-specific", flag("mat"), "Maternity", "required", "Type of delivery and dates.", "delivery notes|delivery"),
    ("R35", "Pre-hospitalisation bills and prescriptions", "Case-specific", flag("pre"), "Pre/post-hospital bills", "required", "Tests and visits in the days before admission.", "pre hospitalisation|pre hospitalization|pre hosp"),
    ("R36", "Post-hospitalisation bills", "Case-specific", flag("pre"), "Pre/post-hospital bills", "suggested", "The sample files these later as a separate claim under the same claim number.", "post hospitalisation|post hospitalization|post hosp|follow up"),
    ("R37", "Settlement letter from the first insurer", "Case-specific", flag("multi"), "Claiming from a second policy", "required", "Shows how much the first policy paid.", "settlement letter|settlement"),
    ("R38", "Attested copies of bills", "Case-specific", flag("multi"), "Claiming from a second policy", "required", "The first insurer keeps the originals.", "attested|certified copy"),
    ("R39", "Indoor case papers", "Medical records", [[["amount", "gte", 500000]]], "Claim of at least INR 5 lakh", "suggested", "High-value claims often get queries asking for these.", "case papers|indoor|icp"),
    ("R40", "Day-care treatment record", "Medical records", eq("admission", "daycare"), "Day-care procedure", "required", "Confirms the procedure qualifies as day-care.", "day care|daycare"),
]

# ID, title, text, search aliases, condition (if a warning), condition label, settings.
GUIDANCE = [
    ("G01", "Cashless or reimbursement?", "Cashless means the hospital insurance desk coordinates payment with the insurer. For reimbursement, you pay and then claim it back. Confirm your route if it is unclear.", "route paid bill cashless reimbursement unsure", None, None, {}),
    ("W01", "Reimbursement submission deadline", "The sample allows 30 days from discharge. If late, submit with a letter explaining the delay and confirm the actual deadline with your insurer.", "deadline days late submit discharge", [[["route", "eq", "reimb"], ["discharge_date", "known", True]]], "Reimbursement with a discharge date", {"days": 30, "urgent_days": 10}),
    ("W02", "Intimate at least 48 hours before admission", "Under the sample rule, planned cashless treatment needs advance notice. Check the actual notice period with your insurer.", "planned cashless intimation notice 48 hours deadline", [[["route", "eq", "cashless"], ["admission", "eq", "planned"]]], "Planned cashless admission", {}),
    ("W03", "Intimate within 24 hours", "For an emergency cashless claim, the sample uses a 24-hour notice window. Check the insurer's actual process.", "emergency cashless intimation notice 24 hours deadline", [[["route", "eq", "cashless"], ["admission", "eq", "emergency"]]], "Emergency cashless admission", {}),
    ("W04", "Check the co-pay clause", "Senior citizen policies may have a co-pay, which reduces the amount paid out.", "senior copay co pay deductible", eq("policy", "senior"), "Senior citizen policy", {}),
    ("W05", "Confirm the maternity waiting period", "Maternity claims during the waiting period may not be covered. Check the policy wording.", "maternity coverage waiting period exclusion", flag("mat"), "Maternity", {}),
    ("W06", "Claim from the primary policy first", "Send the second insurer the first insurer's settlement letter.", "secondary insurer dual multiple policies order second policy", flag("multi"), "Claiming from a second policy", {}),
]


def open_catalog() -> sqlite3.Connection:
    content = SOURCE.read_bytes()
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE sources (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, sha256 TEXT NOT NULL, content BLOB NOT NULL
            );
            CREATE TABLE documents (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, aliases TEXT NOT NULL
            );
            CREATE TABLE rules (
                id TEXT PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id),
                document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
                condition TEXT NOT NULL, condition_label TEXT NOT NULL, level TEXT NOT NULL,
                explanation TEXT NOT NULL
            );
            CREATE TABLE guidance (
                id TEXT PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id),
                title TEXT NOT NULL, explanation TEXT NOT NULL, condition TEXT,
                condition_label TEXT, settings TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, title, body, aliases,
                tokenize='porter unicode61');
        """)
        with db:
            db.execute("INSERT INTO sources VALUES (1, ?, ?, ?)", (SOURCE.name, hashlib.sha256(content).hexdigest(), content))
            for id_, title, category, condition, label, level, why, aliases in RULES:
                db.execute("INSERT INTO documents VALUES (?, ?, ?, ?)", (id_, title, category, aliases))
                db.execute("INSERT INTO rules VALUES (?, 1, ?, ?, ?, ?, ?)", (id_, id_, json.dumps(condition), label, level, why))
                db.execute("INSERT INTO search VALUES (?, ?, ?, ?)", (id_, title, f"{label}. {why}", aliases))
            for id_, title, why, aliases, condition, label, settings in GUIDANCE:
                db.execute("INSERT INTO guidance VALUES (?, 1, ?, ?, ?, ?, ?)", (
                    id_, title, why, json.dumps(condition) if condition is not None else None, label, json.dumps(settings),
                ))
                db.execute("INSERT INTO search VALUES (?, ?, ?, ?)", (id_, title, why, aliases))
        db.execute("PRAGMA query_only = ON")
    except (sqlite3.Error, ValueError):
        db.close()
        raise
    return db
