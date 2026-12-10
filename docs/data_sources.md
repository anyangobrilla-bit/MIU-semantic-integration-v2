# Data sources

Meridian International University (MIU) keeps student data in three systems. Each one was built for its own department, so the same student appears under a different ID, with a different name format, in each.

## 1. Admissions: SQLite (`data/admissions.db`)

System of record for identity: names, date of birth, email and department.

Table `applicants`:

| Column | Type | Example | Notes |
| --- | --- | --- | --- |
| admission_no | TEXT, primary key | `ADM/2024/001` | Admissions' own ID |
| first_name | TEXT | `Mary` | |
| last_name | TEXT | `Wanjiku` | |
| date_of_birth | TEXT | `2005-03-15` | ISO date |
| email | TEXT | `mary.wanjiku@students.miu.ac.ke` | |
| department | TEXT | `Computing` | Department name in words |
| admission_date | TEXT | `2024-01-15` | ISO date |

8 rows, including one student admitted in 2020 who has since graduated and one admitted in August 2024 who has not enrolled yet.

## 2. Academics: XML (`data/academics.xml`)

Course catalogue, student records and enrolments.

```xml
<AcademicRecords institution="Meridian International University">
  <Departments>
    <Department code="COMP">Computing</Department>
  </Departments>
  <CourseCatalogue>
    <Course code="CS101" department="COMP" credits="3">Introduction to Programming</Course>
  </CourseCatalogue>
  <Students>
    <Student regNo="MIU/CS/24/0001" status="Active">
      <FullName>WANJIKU, Mary</FullName>
      <DOB>15/03/2005</DOB>
      <Email>Mary.Wanjiku@students.miu.ac.ke</Email>
      <Enrolment semester="2024-S1" course="CS101" grade="A"/>
    </Student>
  </Students>
</AcademicRecords>
```

| Item | Format | Differs from admissions in |
| --- | --- | --- |
| `regNo` | `MIU/CS/24/0001` | A different ID scheme |
| `FullName` | `Surname, Given names`, any case | One field instead of two; middle names included |
| `DOB` | `DD/MM/YYYY` | Date format |
| `Email` | Mixed case, sometimes missing | Case; one student has none |
| `status` | `Active` or `Graduated` | Not held by admissions |
| Departments | Codes (`COMP`) | Admissions uses names (`Computing`) |

3 departments, 6 courses, 7 students, 10 enrolments.

## 3. Finance: CSV (`data/finance.csv`)

One row per charge or payment.

| Column | Example | Notes |
| --- | --- | --- |
| TxnID | `T0001` | |
| StudentRef | `FIN-0001` | Finance's own ID |
| PayerName | `MARY WANJIKU` | Capitals; one stored surname first (`OTIENO BRIAN`) |
| PayerEmail | `mary.wanjiku@...` | Missing for two students |
| TxnDate | `2024-01-29` | ISO date |
| Type | `CHARGE` or `PAYMENT` | |
| Description | `Tuition - Introduction to Programming` | Course named by title, not code; one title misspelt (`Managment`) |
| Amount | `KES 25,000` | Text with currency and thousands separator |

20 rows. One payment (`T0020`, `FIN-0099`) is from a person with no admission record.

## Conflicts the integration has to resolve

| Conflict | Where | Resolution |
| --- | --- | --- |
| Three unrelated student ID schemes | All sources | Entity matching builds `data/student_crosswalk.csv`; each student gets one university number (`S0001`) |
| Name in one field vs two | Academics vs admissions | Admissions is the system of record for names; academics names are used only for matching |
| Email case and gaps | Academics, finance | Compared in lower case; name (and date of birth) used when email is missing |
| Date formats | Academics | `DD/MM/YYYY` converted to `xsd:date` |
| Course title vs code | Finance | Title looked up in the catalogue, with fuzzy matching for typos (`data/course_lookup.csv`) |
| Amounts as text | Finance | `KES 25,000` converted to `xsd:decimal` 25000 |
| Department name vs code | Admissions vs academics | Joined on the department name in the catalogue |
| Record with no match | Finance `FIN-0099` | Not mapped; reported by validation |
