# Validation report

SHACL validation (shapes/miu_shapes.ttl): **conforms**

## Source data compared with the integrated graph

| Check | From the source files | From the graph (SPARQL) | Result |
| --- | --- | --- | --- |
| Students (admissions rows vs miu:Student) | 8 | 8 | PASS |
| Full names match admissions first + last name | 8 records | 8 of 8 | PASS |
| Enrolments (XML elements vs miu:Enrolment) | 10 | 10 | PASS |
| Each student's course codes (XML vs graph) | 7 students | 7 identical | PASS |
| Transactions for known students (CSV vs graph) | 19 | 19 | PASS |
| Total charged, KES (CSV vs graph) | 255,000 | 255,000 | PASS |
| Total paid, KES (CSV vs graph) | 200,000 | 200,000 | PASS |
| Total outstanding, KES (CSV vs graph) | 55,000 | 55,000 | PASS |
| Each student's balance (CSV vs graph) | 8 students | 8 identical | PASS |
| Tuition charges linked to a catalogue course | all | 0 unlinked | PASS |
| Finance rows with no matching student (kept out) | T0020 (FIN-0099, SAMUEL KIPROTICH) | not in graph | PASS |
| Reasoning: students inferred to be miu:Person | 0 asserted | 8 after reasoning | PASS |

12 of 12 checks passed.
