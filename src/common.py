"""Shared paths, namespaces and small helpers used by every pipeline step."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
ONTOLOGY_DIR = BASE_DIR / "ontology"
MAPPINGS_DIR = BASE_DIR / "mappings"
QUERIES_DIR = BASE_DIR / "queries"
SHAPES_DIR = BASE_DIR / "shapes"
OUTPUT_DIR = BASE_DIR / "output"

ADMISSIONS_DB = DATA_DIR / "admissions.db"
ACADEMICS_XML = DATA_DIR / "academics.xml"
FINANCE_CSV = DATA_DIR / "finance.csv"
CROSSWALK_CSV = DATA_DIR / "student_crosswalk.csv"
COURSE_LOOKUP_CSV = DATA_DIR / "course_lookup.csv"

ONTOLOGY_FILE = ONTOLOGY_DIR / "miu_university.owl"
SHAPES_FILE = SHAPES_DIR / "miu_shapes.ttl"

RAW_GRAPH = OUTPUT_DIR / "01_raw_sources.ttl"
INTEGRATED_GRAPH = OUTPUT_DIR / "02_integrated.ttl"
INFERRED_GRAPH = OUTPUT_DIR / "03_integrated_inferred.ttl"
VALIDATION_REPORT = OUTPUT_DIR / "validation_report.md"
QUERY_RESULTS = OUTPUT_DIR / "query_results.md"

# Ontology and instance-data namespaces
MIU = "http://www.miu.ac.ke/ontology/university#"
RES = "http://data.miu.ac.ke/resource/"

# Source-level vocabularies: one per system, so lifted data keeps the
# original field names until the mappings translate them.
SRC_ADM = "http://data.miu.ac.ke/source/admissions#"
SRC_ACAD = "http://data.miu.ac.ke/source/academics#"
SRC_FIN = "http://data.miu.ac.ke/source/finance#"
SRC_LINK = "http://data.miu.ac.ke/source/linkage#"

PREFIXES = f"""PREFIX miu: <{MIU}>
PREFIX res: <{RES}>
PREFIX adm: <{SRC_ADM}>
PREFIX acad: <{SRC_ACAD}>
PREFIX fin: <{SRC_FIN}>
PREFIX link: <{SRC_LINK}>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""


def rel(path: Path) -> str:
    """Path relative to the project folder, for log messages."""
    try:
        return path.resolve().relative_to(BASE_DIR).as_posix()
    except ValueError:
        return path.name


def heading(title: str) -> None:
    print()
    print(title)
    print("-" * len(title))


def bind_prefixes(graph) -> None:
    graph.bind("miu", MIU)
    graph.bind("res", RES)
    graph.bind("adm", SRC_ADM)
    graph.bind("acad", SRC_ACAD)
    graph.bind("fin", SRC_FIN)
    graph.bind("link", SRC_LINK)
