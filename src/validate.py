"""Step 6: validate the integrated graph.

Two kinds of check:

1. SHACL: the graph after reasoning must meet the rules in
   shapes/miu_shapes.ttl (cardinalities, datatypes, patterns, links).
2. Source comparison: figures are computed twice, once straight from the
   original SQLite / XML / CSV files with plain Python, and once from the
   graph with SPARQL. They must agree. This is how the integration is
   shown to be accurate, not just complete.
"""

import csv
import sqlite3
import xml.etree.ElementTree as ET
from collections import defaultdict
from decimal import Decimal

from pyshacl import validate as shacl_validate
from rdflib import Graph

from common import (
    ACADEMICS_XML,
    ADMISSIONS_DB,
    CROSSWALK_CSV,
    FINANCE_CSV,
    INFERRED_GRAPH,
    INTEGRATED_GRAPH,
    PREFIXES,
    SHAPES_FILE,
    VALIDATION_REPORT,
    heading,
    rel,
)


def sparql(g: Graph, query: str) -> list:
    return list(g.query(PREFIXES + query))


def kes(text: str) -> Decimal:
    return Decimal(text.replace("KES", "").replace(",", "").strip())


# ---------------------------------------------------------------------------
# Figures straight from the sources (no RDF involved)
# ---------------------------------------------------------------------------
def source_figures() -> dict:
    with sqlite3.connect(ADMISSIONS_DB) as conn:
        applicants = conn.execute("SELECT admission_no, first_name, last_name FROM applicants").fetchall()

    with open(CROSSWALK_CSV, newline="", encoding="utf-8") as f:
        crosswalk = list(csv.DictReader(f))
    reg_to_sid = {r["reg_no"]: r["student_id"] for r in crosswalk if r["student_id"] and r["reg_no"]}
    fin_to_sid = {r["finance_ref"]: r["student_id"] for r in crosswalk if r["student_id"] and r["finance_ref"]}
    adm_to_sid = {r["admission_no"]: r["student_id"] for r in crosswalk if r["student_id"]}

    root = ET.parse(ACADEMICS_XML).getroot()
    courses_by_sid = defaultdict(set)
    enrolments = 0
    for st in root.iter("Student"):
        sid = reg_to_sid.get(st.get("regNo"))
        for e in st.iter("Enrolment"):
            if sid:
                courses_by_sid[sid].add(e.get("course"))
                enrolments += 1

    charges, payments = Decimal(0), Decimal(0)
    balance_by_sid = defaultdict(Decimal)
    unmatched_rows, matched_rows = [], 0
    with open(FINANCE_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sid = fin_to_sid.get(row["StudentRef"])
            if not sid:
                unmatched_rows.append(row)
                continue
            matched_rows += 1
            amount = kes(row["Amount"])
            if row["Type"] == "CHARGE":
                charges += amount
                balance_by_sid[sid] += amount
            else:
                payments += amount
                balance_by_sid[sid] -= amount

    return {
        "students": len(applicants),
        "names": {adm_to_sid[a]: f"{first} {last}" for a, first, last in applicants},
        "enrolments": enrolments,
        "courses_by_sid": {k: sorted(v) for k, v in courses_by_sid.items()},
        "transactions": matched_rows,
        "charges": charges,
        "payments": payments,
        "balances": {k: v for k, v in balance_by_sid.items()},
        "unmatched_rows": unmatched_rows,
    }


# ---------------------------------------------------------------------------
# The same figures from the graph (SPARQL only)
# ---------------------------------------------------------------------------
def graph_figures(g: Graph) -> dict:
    students = int(sparql(g, "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s a miu:Student }")[0].n)
    names = {
        str(r.sid): str(r.name)
        for r in sparql(g, "SELECT ?sid ?name WHERE { ?s miu:studentNumber ?sid ; miu:fullName ?name }")
    }
    enrolments = int(sparql(g, "SELECT (COUNT(?e) AS ?n) WHERE { ?e a miu:Enrolment }")[0].n)
    courses = defaultdict(set)
    for r in sparql(g, "SELECT ?sid ?code WHERE { ?s miu:studentNumber ?sid ; miu:hasEnrolment/miu:isForCourse/miu:courseCode ?code }"):
        courses[str(r.sid)].add(str(r.code))
    transactions = int(sparql(g, "SELECT (COUNT(?t) AS ?n) WHERE { ?t a miu:FinancialTransaction }")[0].n)

    def total(cls: str) -> Decimal:
        r = sparql(g, f"SELECT (SUM(?a) AS ?n) WHERE {{ ?t a miu:{cls} ; miu:amountKES ?a }}")[0]
        return Decimal(str(r.n.toPython())) if r.n is not None else Decimal(0)

    balances = defaultdict(Decimal)
    for r in sparql(g, """
        SELECT ?sid ?a ?isCharge WHERE {
          ?s miu:studentNumber ?sid ; miu:hasTransaction ?t .
          ?t miu:amountKES ?a .
          BIND (EXISTS { ?t a miu:Charge } AS ?isCharge)
        }"""):
        amount = Decimal(str(r.a.toPython()))
        balances[str(r.sid)] += amount if r.isCharge.toPython() else -amount

    untyped_tuition = int(sparql(g, """
        SELECT (COUNT(?t) AS ?n) WHERE {
          ?t a miu:Charge ; miu:description ?d .
          FILTER (STRSTARTS(?d, "Tuition"))
          FILTER NOT EXISTS { ?t miu:relatesToCourse ?c }
        }""")[0].n)

    return {
        "students": students,
        "names": names,
        "enrolments": enrolments,
        "courses_by_sid": {k: sorted(v) for k, v in courses.items()},
        "transactions": transactions,
        "charges": total("Charge"),
        "payments": total("Payment"),
        "balances": {k: v for k, v in balances.items()},
        "tuition_without_course": untyped_tuition,
    }


def compare(src: dict, gr: dict, persons_before: int, persons_after: int) -> list[tuple]:
    checks = []

    def add(name, source_value, graph_value, ok=None):
        passed = (source_value == graph_value) if ok is None else ok
        checks.append((name, str(source_value), str(graph_value), "PASS" if passed else "FAIL"))

    add("Students (admissions rows vs miu:Student)", src["students"], gr["students"])
    name_mismatches = [sid for sid, n in src["names"].items() if gr["names"].get(sid) != n]
    add("Full names match admissions first + last name", f"{len(src['names'])} records" if not name_mismatches else name_mismatches,
        f"{len(src['names']) - len(name_mismatches)} of {len(src['names'])}", ok=not name_mismatches)
    add("Enrolments (XML elements vs miu:Enrolment)", src["enrolments"], gr["enrolments"])
    course_mismatches = [sid for sid in src["courses_by_sid"] if src["courses_by_sid"][sid] != gr["courses_by_sid"].get(sid)]
    add("Each student's course codes (XML vs graph)", f"{len(src['courses_by_sid'])} students",
        f"{len(src['courses_by_sid']) - len(course_mismatches)} identical", ok=not course_mismatches)
    add("Transactions for known students (CSV vs graph)", src["transactions"], gr["transactions"])
    add("Total charged, KES (CSV vs graph)", f"{src['charges']:,.0f}", f"{gr['charges']:,.0f}")
    add("Total paid, KES (CSV vs graph)", f"{src['payments']:,.0f}", f"{gr['payments']:,.0f}")
    outstanding_src = sum(v for v in src["balances"].values() if v > 0)
    outstanding_gr = sum(v for v in gr["balances"].values() if v > 0)
    add("Total outstanding, KES (CSV vs graph)", f"{outstanding_src:,.0f}", f"{outstanding_gr:,.0f}")
    balance_mismatches = [sid for sid in src["balances"] if src["balances"][sid] != gr["balances"].get(sid)]
    add("Each student's balance (CSV vs graph)", f"{len(src['balances'])} students",
        f"{len(src['balances']) - len(balance_mismatches)} identical", ok=not balance_mismatches)
    add("Tuition charges linked to a catalogue course", "all", f"{gr['tuition_without_course']} unlinked",
        ok=gr["tuition_without_course"] == 0)
    unmatched = ", ".join(f"{r['TxnID']} ({r['StudentRef']}, {r['PayerName']})" for r in src["unmatched_rows"])
    add("Finance rows with no matching student (kept out)", unmatched or "none", "not in graph", ok=True)
    add("Reasoning: students inferred to be miu:Person", f"{persons_before} asserted", f"{persons_after} after reasoning",
        ok=persons_before == 0 and persons_after == src["students"])
    return checks


def main(integrated: Graph | None = None, inferred: Graph | None = None) -> bool:
    heading("Step 6: validation")
    if integrated is None:
        integrated = Graph().parse(INTEGRATED_GRAPH, format="turtle")
    if inferred is None:
        inferred = Graph().parse(INFERRED_GRAPH, format="turtle")

    shapes = Graph().parse(SHAPES_FILE, format="turtle")
    conforms, _, shacl_text = shacl_validate(inferred, shacl_graph=shapes, inference="none", advanced=True)
    print(f"SHACL: {'conforms' if conforms else 'DOES NOT CONFORM'}")

    persons = "SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?p a miu:Person }"
    before = int(sparql(integrated, persons)[0].n)
    after = int(sparql(inferred, persons)[0].n)

    checks = compare(source_figures(), graph_figures(inferred), before, after)
    width = max(len(c[0]) for c in checks)
    for name, s, g, result in checks:
        print(f"  {result}  {name:{width}}  source: {s}  |  graph: {g}")

    passed = sum(1 for c in checks if c[3] == "PASS")
    all_ok = conforms and passed == len(checks)
    print(f"Source comparison: {passed} of {len(checks)} checks passed")

    lines = [
        "# Validation report",
        "",
        f"SHACL validation (shapes/miu_shapes.ttl): **{'conforms' if conforms else 'does not conform'}**",
        "",
        "## Source data compared with the integrated graph",
        "",
        "| Check | From the source files | From the graph (SPARQL) | Result |",
        "| --- | --- | --- | --- |",
    ]
    lines += [f"| {n} | {s} | {g} | {r} |" for n, s, g, r in checks]
    lines += ["", f"{passed} of {len(checks)} checks passed.", ""]
    if not conforms:
        lines += ["## SHACL results", "", "```", shacl_text.strip(), "```", ""]
    VALIDATION_REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report -> {rel(VALIDATION_REPORT)}")
    if not conforms:
        print(shacl_text)
    return all_ok


if __name__ == "__main__":
    main()
