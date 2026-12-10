"""Step 2: match records that describe the same student or course.

The three systems share no common key. This step links them and writes
two lookup tables that the semantic mappings use:

- student_crosswalk.csv: one canonical student ID per admission record,
  with the academics registration number and finance reference that
  belong to it, and how each link was made.
- course_lookup.csv: the course code for every finance description that
  names a course by its title.

Admissions is treated as the system of record for identity, so every
canonical student starts from an admission record.
"""

import csv
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime
from difflib import SequenceMatcher

from common import (
    ACADEMICS_XML,
    ADMISSIONS_DB,
    COURSE_LOOKUP_CSV,
    CROSSWALK_CSV,
    FINANCE_CSV,
    heading,
    rel,
)

FUZZY_THRESHOLD = 0.85


def norm_email(value: str) -> str:
    return (value or "").strip().lower()


def name_tokens(value: str) -> list[str]:
    cleaned = (value or "").replace(",", " ").replace(".", " ").lower()
    return sorted(t for t in cleaned.split() if t)


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def load_admissions() -> list[dict]:
    with sqlite3.connect(ADMISSIONS_DB) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM applicants ORDER BY admission_date, admission_no").fetchall()
    return [dict(r) for r in rows]


def load_academic_students() -> list[dict]:
    root = ET.parse(ACADEMICS_XML).getroot()
    students = []
    for s in root.iter("Student"):
        full = s.findtext("FullName", "")
        surname, _, given = full.partition(",")
        dob = datetime.strptime(s.findtext("DOB", ""), "%d/%m/%Y").date().isoformat()
        students.append(
            {
                "reg_no": s.get("regNo"),
                "surname": surname.strip(),
                "given": given.strip(),
                "dob": dob,
                "email": s.findtext("Email", ""),
            }
        )
    return students


def load_finance_payers() -> dict[str, dict]:
    payers: dict[str, dict] = {}
    with open(FINANCE_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            p = payers.setdefault(row["StudentRef"], {"name": row["PayerName"], "email": ""})
            if row["PayerEmail"] and not p["email"]:
                p["email"] = row["PayerEmail"]
    return payers


def match_academics(applicant: dict, students: list[dict], used: set) -> tuple[str, str, float]:
    """Return (reg_no, method, score) for the academic record of one applicant."""
    for s in students:
        if s["reg_no"] in used:
            continue
        if norm_email(s["email"]) and norm_email(s["email"]) == norm_email(applicant["email"]):
            return s["reg_no"], "email", 1.0
    for s in students:
        if s["reg_no"] in used:
            continue
        first_given = s["given"].split()[0].lower() if s["given"] else ""
        if (
            s["surname"].lower() == applicant["last_name"].lower()
            and first_given == applicant["first_name"].lower()
            and s["dob"] == applicant["date_of_birth"]
        ):
            return s["reg_no"], "name and date of birth", 0.95
    return "", "no academic record", 0.0


def match_finance(applicant: dict, payers: dict[str, dict], used: set) -> tuple[str, str, float]:
    """Return (finance_ref, method, score) for the finance account of one applicant."""
    for ref, p in payers.items():
        if ref in used:
            continue
        if norm_email(p["email"]) and norm_email(p["email"]) == norm_email(applicant["email"]):
            return ref, "email", 1.0

    target = name_tokens(f"{applicant['first_name']} {applicant['last_name']}")
    for ref, p in payers.items():
        if ref in used:
            continue
        if name_tokens(p["name"]) == target:
            return ref, "name (same words, any order)", 0.9

    best_ref, best_score = "", 0.0
    for ref, p in payers.items():
        if ref in used:
            continue
        score = similarity(" ".join(name_tokens(p["name"])), " ".join(target))
        if score > best_score:
            best_ref, best_score = ref, score
    if best_score >= FUZZY_THRESHOLD:
        return best_ref, "name (fuzzy, needs review)", round(best_score, 2)
    return "", "no finance account", 0.0


def build_crosswalk() -> list[dict]:
    applicants = load_admissions()
    students = load_academic_students()
    payers = load_finance_payers()

    used_reg, used_fin = set(), set()
    crosswalk = []
    for i, a in enumerate(applicants, start=1):
        reg_no, reg_method, reg_score = match_academics(a, students, used_reg)
        fin_ref, fin_method, fin_score = match_finance(a, payers, used_fin)
        if reg_no:
            used_reg.add(reg_no)
        if fin_ref:
            used_fin.add(fin_ref)
        crosswalk.append(
            {
                "student_id": f"S{i:04d}",
                "admission_no": a["admission_no"],
                "reg_no": reg_no,
                "reg_match_method": reg_method,
                "reg_match_score": reg_score,
                "finance_ref": fin_ref,
                "fin_match_method": fin_method,
                "fin_match_score": fin_score,
            }
        )

    # Records that matched no admission are kept, unlinked, so validation
    # can report them instead of losing them silently.
    for ref in payers:
        if ref not in used_fin:
            crosswalk.append(
                {
                    "student_id": "",
                    "admission_no": "",
                    "reg_no": "",
                    "reg_match_method": "",
                    "reg_match_score": "",
                    "finance_ref": ref,
                    "fin_match_method": "unmatched",
                    "fin_match_score": 0.0,
                }
            )
    for s in students:
        if s["reg_no"] not in used_reg:
            crosswalk.append(
                {
                    "student_id": "",
                    "admission_no": "",
                    "reg_no": s["reg_no"],
                    "reg_match_method": "unmatched",
                    "reg_match_score": 0.0,
                    "finance_ref": "",
                    "fin_match_method": "",
                    "fin_match_score": "",
                }
            )
    return crosswalk


def build_course_lookup() -> list[dict]:
    root = ET.parse(ACADEMICS_XML).getroot()
    titles = {c.text.strip().lower(): c.get("code") for c in root.iter("Course")}

    descriptions = []
    with open(FINANCE_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = row["Description"]
            if d.startswith("Tuition - ") and d not in descriptions:
                descriptions.append(d)

    lookup = []
    for d in descriptions:
        title = d.removeprefix("Tuition - ").strip().lower()
        if title in titles:
            lookup.append({"description": d, "course_code": titles[title], "method": "exact title", "score": 1.0})
            continue
        best_title = max(titles, key=lambda t: similarity(t, title))
        score = round(similarity(best_title, title), 2)
        if score >= FUZZY_THRESHOLD:
            lookup.append({"description": d, "course_code": titles[best_title], "method": "fuzzy title", "score": score})
        else:
            lookup.append({"description": d, "course_code": "", "method": "unmatched", "score": score})
    return lookup


def write_csv(path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    heading("Step 2: match students and courses across sources")

    crosswalk = build_crosswalk()
    write_csv(CROSSWALK_CSV, crosswalk)
    for row in crosswalk:
        print(
            f"  {row['student_id'] or '-----':5}  {row['admission_no'] or '-':13}  "
            f"{row['reg_no'] or '-':15} ({row['reg_match_method'] or '-'})  "
            f"{row['finance_ref'] or '-':9} ({row['fin_match_method'] or '-'})"
        )
    print(f"Crosswalk: {sum(1 for r in crosswalk if r['student_id'])} students -> {rel(CROSSWALK_CSV)}")

    lookup = build_course_lookup()
    write_csv(COURSE_LOOKUP_CSV, lookup)
    for row in lookup:
        print(f"  {row['description']:42} -> {row['course_code'] or '-':7} ({row['method']}, {row['score']})")
    print(f"Course lookup: {len(lookup)} descriptions -> {rel(COURSE_LOOKUP_CSV)}")


if __name__ == "__main__":
    main()
