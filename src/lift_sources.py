"""Step 3: lift each source into RDF using that source's own vocabulary.

Lifting changes the format (table, XML, CSV -> triples) but not the
meaning: field names and values are kept exactly as the source has them,
under a namespace per source (adm:, acad:, fin:, link:). Translating them
into the shared ontology is the job of the SPARQL mappings in step 4.

The SQLite lift follows the idea of the W3C Direct Mapping: one resource
per row, one property per column.
"""

import csv
import sqlite3
import xml.etree.ElementTree as ET
from urllib.parse import quote

from rdflib import RDF, Graph, Literal, Namespace, URIRef

from common import (
    ACADEMICS_XML,
    ADMISSIONS_DB,
    COURSE_LOOKUP_CSV,
    CROSSWALK_CSV,
    FINANCE_CSV,
    OUTPUT_DIR,
    RAW_GRAPH,
    SRC_ACAD,
    SRC_ADM,
    SRC_FIN,
    SRC_LINK,
    bind_prefixes,
    heading,
    rel,
)

ADM = Namespace(SRC_ADM)
ACAD = Namespace(SRC_ACAD)
FIN = Namespace(SRC_FIN)
LINK = Namespace(SRC_LINK)


def node(ns: Namespace, kind: str, key: str) -> URIRef:
    return URIRef(f"{ns}{kind}/{quote(key, safe='')}")


def add_fields(g: Graph, subject: URIRef, ns: Namespace, fields: dict) -> None:
    for column, value in fields.items():
        if value is None or str(value) == "":
            continue
        g.add((subject, ns[column], Literal(str(value))))


def lift_admissions(g: Graph) -> int:
    with sqlite3.connect(ADMISSIONS_DB) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute("SELECT * FROM applicants")]
    for row in rows:
        s = node(ADM, "applicant", row["admission_no"])
        g.add((s, RDF.type, ADM.Applicant))
        add_fields(g, s, ADM, row)
    return len(rows)


def lift_academics(g: Graph) -> int:
    root = ET.parse(ACADEMICS_XML).getroot()
    count = 0
    for d in root.iter("Department"):
        s = node(ACAD, "department", d.get("code"))
        g.add((s, RDF.type, ACAD.Department))
        add_fields(g, s, ACAD, {"code": d.get("code"), "name": d.text})
        count += 1
    for c in root.iter("Course"):
        s = node(ACAD, "course", c.get("code"))
        g.add((s, RDF.type, ACAD.Course))
        add_fields(
            g, s, ACAD,
            {"code": c.get("code"), "title": c.text, "credits": c.get("credits"), "department": c.get("department")},
        )
        count += 1
    for st in root.iter("Student"):
        reg_no = st.get("regNo")
        s = node(ACAD, "student", reg_no)
        g.add((s, RDF.type, ACAD.Student))
        add_fields(
            g, s, ACAD,
            {
                "regNo": reg_no,
                "status": st.get("status"),
                "fullName": st.findtext("FullName"),
                "dob": st.findtext("DOB"),
                "email": st.findtext("Email"),
            },
        )
        count += 1
        for e in st.iter("Enrolment"):
            key = f"{reg_no}|{e.get('semester')}|{e.get('course')}"
            en = node(ACAD, "enrolment", key)
            g.add((en, RDF.type, ACAD.Enrolment))
            add_fields(
                g, en, ACAD,
                {"regNo": reg_no, "semester": e.get("semester"), "course": e.get("course"), "grade": e.get("grade")},
            )
            count += 1
    return count


def lift_csv(g: Graph, path, ns: Namespace, kind: str, cls: str, key_column: str | None) -> int:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for i, row in enumerate(rows, start=1):
        key = row[key_column] if key_column else str(i)
        s = node(ns, kind, key)
        g.add((s, RDF.type, ns[cls]))
        add_fields(g, s, ns, row)
    return len(rows)


def main() -> Graph:
    heading("Step 3: lift sources to RDF (source vocabularies)")
    g = Graph()
    bind_prefixes(g)

    n = lift_admissions(g)
    print(f"Admissions (SQLite): {n} rows")
    n = lift_academics(g)
    print(f"Academics (XML): {n} elements")
    n = lift_csv(g, FINANCE_CSV, FIN, "transaction", "Transaction", "TxnID")
    print(f"Finance (CSV): {n} rows")
    n = lift_csv(g, CROSSWALK_CSV, LINK, "student-link", "StudentLink", None)
    n2 = lift_csv(g, COURSE_LOOKUP_CSV, LINK, "course-link", "CourseLink", None)
    print(f"Linkage tables: {n} student links, {n2} course links")

    OUTPUT_DIR.mkdir(exist_ok=True)
    g.serialize(RAW_GRAPH, format="turtle")
    print(f"Raw graph: {len(g)} triples -> {rel(RAW_GRAPH)}")
    return g


if __name__ == "__main__":
    main()
