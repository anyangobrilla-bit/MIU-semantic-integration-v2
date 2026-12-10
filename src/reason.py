"""Step 5: add the facts the ontology implies (OWL 2 RL reasoning).

The mappings state only what the sources say. The reasoner adds what
follows from the ontology, for example:

- every Student (and so every Alumnus) is also a Person;
- every Charge and Payment is a FinancialTransaction;
- inverse properties: hasEnrolment -> enrolmentOf, hasTransaction ->
  transactionOf, belongsToDepartment -> hasMember, offersCourse -> offeredBy.

Only triples about the university's own resources are kept afterwards,
so the saved file holds instance data, not the ontology or the
reasoner's housekeeping facts.
"""

import owlrl
from rdflib import OWL, RDF, Graph, Namespace

from common import (
    INFERRED_GRAPH,
    INTEGRATED_GRAPH,
    MIU,
    ONTOLOGY_FILE,
    RES,
    bind_prefixes,
    heading,
    rel,
)

M = Namespace(MIU)

CHECKS = [
    ("Person (class)", lambda g: len(set(g.subjects(RDF.type, M.Person)))),
    ("Student (class)", lambda g: len(set(g.subjects(RDF.type, M.Student)))),
    ("FinancialTransaction (class)", lambda g: len(set(g.subjects(RDF.type, M.FinancialTransaction)))),
    ("enrolmentOf (inverse)", lambda g: len(list(g.triples((None, M.enrolmentOf, None))))),
    ("transactionOf (inverse)", lambda g: len(list(g.triples((None, M.transactionOf, None))))),
    ("hasMember (inverse)", lambda g: len(list(g.triples((None, M.hasMember, None))))),
    ("offeredBy (inverse)", lambda g: len(list(g.triples((None, M.offeredBy, None))))),
]


def infer(integrated: Graph) -> Graph:
    ontology = Graph().parse(ONTOLOGY_FILE, format="xml")

    combined = Graph()
    for triple in ontology:
        combined.add(triple)
    for triple in integrated:
        combined.add(triple)

    owlrl.DeductiveClosure(
        owlrl.OWLRL_Semantics,
        axiomatic_triples=False,
        datatype_axioms=False,
    ).expand(combined)

    # Keep instance data only: triples about the university's own
    # resources. This drops the ontology's axioms and the reasoner's
    # housekeeping facts (owl:Thing, owl:sameAs x x, datatype declarations).
    inferred = Graph()
    bind_prefixes(inferred)
    inferred.namespace_manager.bind("res", RES)
    for s, p, o in combined:
        if not str(s).startswith(RES):
            continue
        if o == OWL.Thing or (p == OWL.sameAs and s == o):
            continue
        inferred.add((s, p, o))
    return inferred


def main(integrated: Graph | None = None) -> Graph:
    heading("Step 5: OWL 2 RL reasoning")
    if integrated is None:
        integrated = Graph().parse(INTEGRATED_GRAPH, format="turtle")

    inferred = infer(integrated)

    print(f"  {'fact':30} {'asserted':>9} {'after reasoning':>16}")
    for label, count in CHECKS:
        print(f"  {label:30} {count(integrated):>9} {count(inferred):>16}")

    inferred.serialize(INFERRED_GRAPH, format="turtle")
    print(f"Graph after reasoning: {len(inferred)} triples ({len(inferred) - len(integrated)} inferred) -> {rel(INFERRED_GRAPH)}")
    return inferred


if __name__ == "__main__":
    main()
