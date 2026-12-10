"""Step 1: create the three source systems used in the project.

Each source is built the way its department would keep it, so the
differences between them are real integration problems:

- Admissions (SQLite): its own admission numbers, first and last name in
  separate columns, ISO dates.
- Academics (XML): its own registration numbers, one "Surname, Given names"
  field, dates as DD/MM/YYYY, and a course catalogue.
- Finance (CSV): its own finance references, payer names in capitals,
  amounts as text ("KES 25,000"), and courses named by title, not code.
"""

import csv
import sqlite3
import xml.etree.ElementTree as ET

from common import ACADEMICS_XML, ADMISSIONS_DB, DATA_DIR, FINANCE_CSV, heading, rel

# ---------------------------------------------------------------------------
# Admissions: system of record for names, dates of birth and departments
# ---------------------------------------------------------------------------
APPLICANTS = [
    # admission_no, first, last, dob, email, department, admission_date
    ("ADM/2024/001", "Mary", "Wanjiku", "2005-03-15", "mary.wanjiku@students.miu.ac.ke", "Computing", "2024-01-15"),
    ("ADM/2024/002", "John", "Kamau", "2004-07-22", "john.kamau@students.miu.ac.ke", "Business", "2024-01-16"),
    ("ADM/2024/003", "Grace", "Achieng", "2005-11-02", "grace.achieng@students.miu.ac.ke", "Computing", "2024-01-18"),
    ("ADM/2024/004", "Peter", "Mwangi", "2003-05-30", "peter.mwangi@students.miu.ac.ke", "Communication", "2024-01-20"),
    ("ADM/2024/005", "Faith", "Njeri", "2005-01-09", "faith.njeri@students.miu.ac.ke", "Business", "2024-01-22"),
    ("ADM/2024/006", "Brian", "Otieno", "2004-09-18", "brian.otieno@students.miu.ac.ke", "Computing", "2024-01-25"),
    ("ADM/2020/014", "Esther", "Chebet", "2002-12-01", "esther.chebet@students.miu.ac.ke", "Business", "2020-01-20"),
    ("ADM/2024/007", "Kevin", "Mutua", "2005-06-25", "kevin.mutua@students.miu.ac.ke", "Communication", "2024-08-30"),
]

# ---------------------------------------------------------------------------
# Academics: course catalogue, student records and enrolments
# ---------------------------------------------------------------------------
DEPARTMENTS = [
    ("COMP", "Computing"),
    ("BUS", "Business"),
    ("COMM", "Communication"),
]

COURSES = [
    # code, title, credits, offering department code
    ("CS101", "Introduction to Programming", 3, "COMP"),
    ("CS102", "Database Systems", 3, "COMP"),
    ("CS201", "Data Structures", 4, "COMP"),
    ("BUS201", "Principles of Management", 3, "BUS"),
    ("BUS202", "Business Research Methods", 3, "BUS"),
    ("COM101", "Introduction to Communication", 3, "COMM"),
]

ACADEMIC_STUDENTS = [
    # reg_no, full name as typed by the registry, DOB DD/MM/YYYY, email, status,
    # [(semester, course code, grade)]
    ("MIU/CS/24/0001", "WANJIKU, Mary", "15/03/2005", "Mary.Wanjiku@students.miu.ac.ke", "Active",
     [("2024-S1", "CS101", "A"), ("2024-S1", "CS102", "B")]),
    ("MIU/BS/24/0002", "Kamau, John", "22/07/2004", "john.kamau@students.miu.ac.ke", "Active",
     [("2024-S1", "BUS201", "B"), ("2024-S1", "BUS202", "")]),
    ("MIU/CS/24/0003", "Achieng, Grace Atieno", "02/11/2005", "GRACE.ACHIENG@students.miu.ac.ke", "Active",
     [("2024-S1", "CS101", "A"), ("2024-S1", "CS201", "")]),
    # Peter has no email in the academic system: he is matched on name and DOB.
    ("MIU/CM/24/0004", "Mwangi, Peter", "30/05/2003", "", "Active",
     [("2024-S1", "COM101", "C")]),
    ("MIU/BS/24/0005", "Njeri, Faith", "09/01/2005", "faith.njeri@students.miu.ac.ke", "Active",
     [("2024-S1", "BUS201", "")]),
    ("MIU/CS/24/0006", "Otieno, Brian", "18/09/2004", "brian.otieno@students.miu.ac.ke", "Active",
     [("2024-S1", "CS102", "B")]),
    ("MIU/BS/20/0114", "Chebet, Esther", "01/12/2002", "esther.chebet@students.miu.ac.ke", "Graduated",
     [("2022-S2", "BUS202", "A")]),
    # Kevin Mutua was admitted in August 2024 and has no academic record yet.
]

# ---------------------------------------------------------------------------
# Finance: one row per transaction, with finance's own references
# ---------------------------------------------------------------------------
FINANCE_ROWS = [
    # TxnID, StudentRef, PayerName, PayerEmail, TxnDate, Type, Description, Amount
    ("T0001", "FIN-0001", "MARY WANJIKU", "mary.wanjiku@students.miu.ac.ke", "2024-01-29", "CHARGE", "Tuition - Introduction to Programming", "KES 25,000"),
    ("T0002", "FIN-0001", "MARY WANJIKU", "mary.wanjiku@students.miu.ac.ke", "2024-01-29", "CHARGE", "Tuition - Database Systems", "KES 25,000"),
    ("T0003", "FIN-0001", "MARY WANJIKU", "mary.wanjiku@students.miu.ac.ke", "2024-02-05", "PAYMENT", "M-Pesa payment", "KES 50,000"),
    ("T0004", "FIN-0002", "JOHN KAMAU", "john.kamau@students.miu.ac.ke", "2024-01-29", "CHARGE", "Tuition - Principles of Management", "KES 25,000"),
    ("T0005", "FIN-0002", "JOHN KAMAU", "john.kamau@students.miu.ac.ke", "2024-01-29", "CHARGE", "Tuition - Business Research Methods", "KES 25,000"),
    ("T0006", "FIN-0002", "JOHN KAMAU", "john.kamau@students.miu.ac.ke", "2024-02-10", "PAYMENT", "Bank deposit", "KES 30,000"),
    # Grace's rows have no email, so she can only be matched on her name.
    ("T0007", "FIN-0003", "GRACE ACHIENG", "", "2024-01-29", "CHARGE", "Tuition - Introduction to Programming", "KES 25,000"),
    ("T0008", "FIN-0003", "GRACE ACHIENG", "", "2024-01-29", "CHARGE", "Tuition - Data Structures", "KES 25,000"),
    ("T0009", "FIN-0003", "GRACE ACHIENG", "", "2024-03-01", "PAYMENT", "M-Pesa payment", "KES 30,000"),
    ("T0010", "FIN-0004", "PETER MWANGI", "peter.mwangi@students.miu.ac.ke", "2024-01-29", "CHARGE", "Tuition - Introduction to Communication", "KES 25,000"),
    ("T0011", "FIN-0004", "PETER MWANGI", "peter.mwangi@students.miu.ac.ke", "2024-02-02", "PAYMENT", "Bank deposit", "KES 25,000"),
    # "Managment" is misspelt in the finance system.
    ("T0012", "FIN-0005", "FAITH NJERI", "faith.njeri@students.miu.ac.ke", "2024-01-29", "CHARGE", "Tuition - Principles of Managment", "KES 25,000"),
    ("T0013", "FIN-0005", "FAITH NJERI", "faith.njeri@students.miu.ac.ke", "2024-02-20", "PAYMENT", "M-Pesa payment", "KES 10,000"),
    # Brian's name is stored surname first and his email is missing.
    ("T0014", "FIN-0006", "OTIENO BRIAN", "", "2024-01-29", "CHARGE", "Tuition - Database Systems", "KES 25,000"),
    ("T0015", "FIN-0006", "OTIENO BRIAN", "", "2024-02-14", "PAYMENT", "Bank deposit", "KES 25,000"),
    ("T0016", "FIN-0114", "ESTHER CHEBET", "esther.chebet@students.miu.ac.ke", "2022-08-01", "CHARGE", "Tuition - Business Research Methods", "KES 25,000"),
    ("T0017", "FIN-0114", "ESTHER CHEBET", "esther.chebet@students.miu.ac.ke", "2022-08-15", "PAYMENT", "Bank deposit", "KES 25,000"),
    ("T0018", "FIN-0007", "KEVIN MUTUA", "kevin.mutua@students.miu.ac.ke", "2024-09-02", "CHARGE", "Admission fee", "KES 5,000"),
    ("T0019", "FIN-0007", "KEVIN MUTUA", "kevin.mutua@students.miu.ac.ke", "2024-09-02", "PAYMENT", "M-Pesa payment", "KES 5,000"),
    # A payment from someone with no admission record: it must not be guessed.
    ("T0020", "FIN-0099", "SAMUEL KIPROTICH", "", "2024-03-12", "PAYMENT", "Bank deposit", "KES 10,000"),
]


def create_admissions() -> None:
    if ADMISSIONS_DB.exists():
        ADMISSIONS_DB.unlink()
    with sqlite3.connect(ADMISSIONS_DB) as conn:
        conn.execute(
            """
            CREATE TABLE applicants (
                admission_no   TEXT PRIMARY KEY,
                first_name     TEXT NOT NULL,
                last_name      TEXT NOT NULL,
                date_of_birth  TEXT NOT NULL,
                email          TEXT,
                department     TEXT NOT NULL,
                admission_date TEXT NOT NULL
            )
            """
        )
        conn.executemany("INSERT INTO applicants VALUES (?, ?, ?, ?, ?, ?, ?)", APPLICANTS)
    print(f"Admissions: {len(APPLICANTS)} applicants -> {rel(ADMISSIONS_DB)}")


def create_academics() -> None:
    root = ET.Element("AcademicRecords", institution="Meridian International University")

    depts = ET.SubElement(root, "Departments")
    for code, name in DEPARTMENTS:
        ET.SubElement(depts, "Department", code=code).text = name

    catalogue = ET.SubElement(root, "CourseCatalogue")
    for code, title, credits, dept in COURSES:
        course = ET.SubElement(catalogue, "Course", code=code, department=dept, credits=str(credits))
        course.text = title

    students = ET.SubElement(root, "Students")
    enrolment_count = 0
    for reg_no, full_name, dob, email, status, enrolments in ACADEMIC_STUDENTS:
        s = ET.SubElement(students, "Student", regNo=reg_no, status=status)
        ET.SubElement(s, "FullName").text = full_name
        ET.SubElement(s, "DOB").text = dob
        ET.SubElement(s, "Email").text = email
        for semester, course_code, grade in enrolments:
            e = ET.SubElement(s, "Enrolment", semester=semester, course=course_code)
            if grade:
                e.set("grade", grade)
            enrolment_count += 1

    ET.indent(root)
    ET.ElementTree(root).write(ACADEMICS_XML, encoding="UTF-8", xml_declaration=True)
    print(
        f"Academics: {len(COURSES)} courses, {len(ACADEMIC_STUDENTS)} students, "
        f"{enrolment_count} enrolments -> {rel(ACADEMICS_XML)}"
    )


def create_finance() -> None:
    with open(FINANCE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["TxnID", "StudentRef", "PayerName", "PayerEmail", "TxnDate", "Type", "Description", "Amount"])
        writer.writerows(FINANCE_ROWS)
    print(f"Finance: {len(FINANCE_ROWS)} transactions -> {rel(FINANCE_CSV)}")


def main() -> None:
    heading("Step 1: create source systems")
    DATA_DIR.mkdir(exist_ok=True)
    create_admissions()
    create_academics()
    create_finance()


if __name__ == "__main__":
    main()
