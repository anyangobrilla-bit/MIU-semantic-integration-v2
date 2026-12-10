"""Step 4: translate the lifted source data into the MIU ontology.

Every semantic mapping is a SPARQL CONSTRUCT query in mappings/*.rq. The
queries read the source vocabularies (adm:, acad:, fin:, link:) and build
triples that use only the ontology's terms (miu:). Keeping the mappings in
separate .rq files means they can be read, reviewed and changed without
touching the Python code.
"""

from rdflib import Graph

from common import (
    INTEGRATED_GRAPH,
    MAPPINGS_DIR,
    PREFIXES,
    RAW_GRAPH,
    RES,
    bind_prefixes,
    heading,
    rel,
)


def run_mappings(raw: Graph) -> Graph:
    integrated = Graph()
    bind_prefixes(integrated)
    integrated.namespace_manager.bind("res", RES)

    for mapping in sorted(MAPPINGS_DIR.glob("*.rq")):
        query = PREFIXES + mapping.read_text(encoding="utf-8")
        result = raw.query(query)
        before = len(integrated)
        for triple in result:
            integrated.add(triple)
        print(f"  {mapping.name:32} {len(result):4} triples built, {len(integrated) - before:4} new")
    return integrated


def main(raw: Graph | None = None) -> Graph:
    heading("Step 4: apply semantic mappings (SPARQL CONSTRUCT)")
    if raw is None:
        raw = Graph().parse(RAW_GRAPH, format="turtle")

    integrated = run_mappings(raw)
    integrated.serialize(INTEGRATED_GRAPH, format="turtle")
    print(f"Integrated graph: {len(integrated)} triples -> {rel(INTEGRATED_GRAPH)}")
    return integrated


if __name__ == "__main__":
    main()
