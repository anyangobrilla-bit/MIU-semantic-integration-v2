# MIU semantic data integration

A semantic integration framework that brings together student data from three heterogeneous systems at Meridian International University (MIU): an admissions database (SQLite), academic records (XML) and finance transactions (CSV). The data is lifted to RDF, mapped onto an OWL ontology with SPARQL CONSTRUCT mappings, enriched by OWL 2 RL reasoning, checked with SHACL and against the source files, and queried with SPARQL.

## Results at a glance

| | |
| --- | --- |
| Sources | 8 admission records, 7 academic records with 10 enrolments, 20 finance transactions |
| Students linked across all three systems | 8 (one finance record correctly left unmatched) |
| Integrated graph | 306 triples; 376 after reasoning (70 inferred) |
| SHACL validation | Conforms |
| Source-versus-graph checks | 12 of 12 passed |
| Sample queries | 8, in `queries/`; results in `output/query_results.md` |

## How it works

```mermaid
flowchart LR
    A[(admissions.db<br/>SQLite)] --> L
    B[academics.xml<br/>XML] --> L
    C[finance.csv<br/>CSV] --> L
    A & B & C --> M[Entity matching<br/>crosswalk + course lookup]
    M --> L[Lift to RDF<br/>source vocabularies]
    L --> S[SPARQL CONSTRUCT<br/>mappings]
    O[miu_university.owl] --> S
    S --> R[OWL 2 RL<br/>reasoning]
    R --> V[SHACL + source<br/>comparison]
    R --> Q[SPARQL queries]
```

| Step | Script | Output |
| --- | --- | --- |
| 1. Create the three source systems | `src/create_sources.py` | `data/admissions.db`, `data/academics.xml`, `data/finance.csv` |
| 2. Match students and courses across sources | `src/match_entities.py` | `data/student_crosswalk.csv`, `data/course_lookup.csv` |
| 3. Lift each source to RDF in its own vocabulary | `src/lift_sources.py` | `output/01_raw_sources.ttl` |
| 4. Apply the semantic mappings | `src/apply_mappings.py` + `mappings/*.rq` | `output/02_integrated.ttl` |
| 5. Reason with the ontology (OWL 2 RL) | `src/reason.py` | `output/03_integrated_inferred.ttl` |
| 6. Validate with SHACL and against the sources | `src/validate.py` + `shapes/miu_shapes.ttl` | `output/validation_report.md` |
| 7. Run the SPARQL queries | `src/run_queries.py` + `queries/*.rq` | `output/query_results.md` |

## Running it

Requires Python 3.10 or later.

```bash
pip install -r requirements.txt
python run_pipeline.py
```

The full console output is saved to `output/run_log.txt`. Each step can also be run on its own, for example `python src/run_queries.py`.

## Project structure

```
data/         the three sources and the two matching tables
docs/         data source descriptions and the conflicts between them
mappings/     SPARQL CONSTRUCT mappings, source vocabularies -> ontology
ontology/     miu_university.owl (OWL, RDF/XML; opens in Protégé)
output/       generated graphs, validation report and query results
queries/      SPARQL queries
shapes/       SHACL shapes
src/          pipeline steps
```

## Design decisions

- **Admissions is the system of record for identity.** Every canonical student starts from an admission record; names and dates of birth come from there. Academic and finance records are attached to it through the crosswalk.
- **Matching before mapping.** The three systems share no key. Students are matched on email (case-insensitive), then on name and date of birth (academics) or on the same name words in any order (finance), with fuzzy matching as a flagged last resort. A record that matches nothing is kept out of the graph and reported, not guessed.
- **Mappings are declarative.** Each mapping is a SPARQL CONSTRUCT query in its own `.rq` file. The Python code only runs them, so the mapping logic can be read and changed without touching code.
- **Lifting keeps the source's meaning.** Step 3 changes the format but not the field names (`adm:first_name`, `fin:Amount`), so the ontology mapping in step 4 is the only place where meaning is translated.
- **The ontology does work.** Subclasses (Alumnus ⊑ Student ⊑ Person; Charge, Payment ⊑ FinancialTransaction), inverse and functional properties and disjoint classes let the reasoner add 70 facts that no mapping asserts. Queries Q6 and Q7 return nothing without reasoning.
- **Validation compares against the sources.** Every figure in `output/validation_report.md` is computed twice: once from the SQLite, XML and CSV files with plain Python, and once from the graph with SPARQL.
