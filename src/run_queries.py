"""Step 7: run the SPARQL queries in queries/*.rq on the integrated graph.

Results are printed as tables and saved, with the query text, to
output/query_results.md. Queries that rely on reasoning (Q6, Q7) are also
run on the graph from before reasoning, to show what the reasoner adds.
"""

from datetime import date
from decimal import Decimal

from rdflib import Graph

from common import (
    INFERRED_GRAPH,
    INTEGRATED_GRAPH,
    PREFIXES,
    QUERIES_DIR,
    QUERY_RESULTS,
    heading,
    rel,
)

NEEDS_REASONING = {"q6_department_membership.rq", "q7_transactions_by_type.rq"}


def fmt(value) -> str:
    if value is None:
        return "-"
    v = value.toPython()
    if isinstance(v, Decimal):
        return f"{v:,.0f}" if v == v.to_integral_value() else f"{v:,.2f}"
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


def run(g: Graph, path) -> tuple[list[str], list[list[str]]]:
    result = g.query(PREFIXES + path.read_text(encoding="utf-8"))
    columns = [str(v) for v in result.vars]
    rows = [[fmt(row[c]) for c in columns] for row in result]
    return columns, rows


def print_table(columns: list[str], rows: list[list[str]]) -> None:
    widths = [max(len(c), *(len(r[i]) for r in rows)) if rows else len(c) for i, c in enumerate(columns)]
    print("  " + "  ".join(c.ljust(w) for c, w in zip(columns, widths)))
    print("  " + "  ".join("-" * w for w in widths))
    for r in rows:
        print("  " + "  ".join(v.ljust(w) for v, w in zip(r, widths)))


def markdown_table(columns: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return lines


def main(integrated: Graph | None = None, inferred: Graph | None = None) -> None:
    heading("Step 7: SPARQL queries on the integrated graph")
    if integrated is None:
        integrated = Graph().parse(INTEGRATED_GRAPH, format="turtle")
    if inferred is None:
        inferred = Graph().parse(INFERRED_GRAPH, format="turtle")

    md = ["# Query results", "", f"Run against `{rel(INFERRED_GRAPH)}` ({len(inferred)} triples).", ""]
    for path in sorted(QUERIES_DIR.glob("*.rq")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        columns, rows = run(inferred, path)

        print()
        print(title)
        print_table(columns, rows)
        md += [f"## {title}", "", f"File: `queries/{path.name}`", "", "```sparql", text.strip(), "```", ""]
        md += markdown_table(columns, rows) + [""]

        if path.name in NEEDS_REASONING:
            _, rows_before = run(integrated, path)
            note = f"Without reasoning this query returns {len(rows_before)} rows; with reasoning, {len(rows)}."
            print(f"  ({note})")
            md += [note, ""]

    QUERY_RESULTS.write_text("\n".join(md), encoding="utf-8")
    print()
    print(f"Results -> {rel(QUERY_RESULTS)}")


if __name__ == "__main__":
    main()
