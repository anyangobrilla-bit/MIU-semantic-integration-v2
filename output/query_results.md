# Query results

Run against `output/03_integrated_inferred.ttl` (376 triples).

## Q1. One profile per student, joining the three departments' IDs.

File: `queries/q1_unified_student_profile.rq`

```sparql
# Q1. One profile per student, joining the three departments' IDs.
# The name comes from admissions, the registration number from academics
# and the finance reference from finance: three IDs, one person.

SELECT ?studentNumber ?name ?department ?admissionNumber ?registrationNumber ?financeReference ?status
WHERE {
  ?s a miu:Student ;
     miu:studentNumber   ?studentNumber ;
     miu:fullName        ?name ;
     miu:admissionNumber ?admissionNumber ;
     miu:belongsToDepartment/miu:departmentName ?department .
  OPTIONAL { ?s miu:registrationNumber ?registrationNumber }
  OPTIONAL { ?s miu:financeReference   ?financeReference }
  BIND (IF(EXISTS { ?s a miu:Alumnus }, "Alumnus", "Current") AS ?status)
}
ORDER BY ?studentNumber
```

| studentNumber | name | department | admissionNumber | registrationNumber | financeReference | status |
| --- | --- | --- | --- | --- | --- | --- |
| S0001 | Esther Chebet | Business | ADM/2020/014 | MIU/BS/20/0114 | FIN-0114 | Alumnus |
| S0002 | Mary Wanjiku | Computing | ADM/2024/001 | MIU/CS/24/0001 | FIN-0001 | Current |
| S0003 | John Kamau | Business | ADM/2024/002 | MIU/BS/24/0002 | FIN-0002 | Current |
| S0004 | Grace Achieng | Computing | ADM/2024/003 | MIU/CS/24/0003 | FIN-0003 | Current |
| S0005 | Peter Mwangi | Communication | ADM/2024/004 | MIU/CM/24/0004 | FIN-0004 | Current |
| S0006 | Faith Njeri | Business | ADM/2024/005 | MIU/BS/24/0005 | FIN-0005 | Current |
| S0007 | Brian Otieno | Computing | ADM/2024/006 | MIU/CS/24/0006 | FIN-0006 | Current |
| S0008 | Kevin Mutua | Communication | ADM/2024/007 | - | FIN-0007 | Current |

## Q2. Courses by department with the number of students enrolled.

File: `queries/q2_courses_and_enrolments.rq`

```sparql
# Q2. Courses by department with the number of students enrolled.

SELECT ?department ?courseCode ?courseTitle ?credits (COUNT(?enrolment) AS ?enrolled)
WHERE {
  ?d miu:departmentName ?department ;
     miu:offersCourse ?c .
  ?c miu:courseCode  ?courseCode ;
     miu:courseTitle ?courseTitle ;
     miu:credits     ?credits .
  OPTIONAL { ?enrolment miu:isForCourse ?c }
}
GROUP BY ?department ?courseCode ?courseTitle ?credits
ORDER BY ?department ?courseCode
```

| department | courseCode | courseTitle | credits | enrolled |
| --- | --- | --- | --- | --- |
| Business | BUS201 | Principles of Management | 3 | 2 |
| Business | BUS202 | Business Research Methods | 3 | 2 |
| Communication | COM101 | Introduction to Communication | 3 | 1 |
| Computing | CS101 | Introduction to Programming | 3 | 2 |
| Computing | CS102 | Database Systems | 3 | 2 |
| Computing | CS201 | Data Structures | 4 | 1 |

## Q3. Fee position per student: total charged, total paid, balance.

File: `queries/q3_fee_position.rq`

```sparql
# Q3. Fee position per student: total charged, total paid, balance.
# Charges and payments are summed separately, then compared.

SELECT ?studentNumber ?name ?charged ?paid ((?charged - ?paid) AS ?balance)
WHERE {
  ?s a miu:Student ;
     miu:studentNumber ?studentNumber ;
     miu:fullName      ?name .
  OPTIONAL {
    SELECT ?s (SUM(?a) AS ?chargedSum)
    WHERE { ?s miu:hasTransaction ?t . ?t a miu:Charge ; miu:amountKES ?a . }
    GROUP BY ?s
  }
  OPTIONAL {
    SELECT ?s (SUM(?a) AS ?paidSum)
    WHERE { ?s miu:hasTransaction ?t . ?t a miu:Payment ; miu:amountKES ?a . }
    GROUP BY ?s
  }
  BIND (COALESCE(?chargedSum, 0) AS ?charged)
  BIND (COALESCE(?paidSum, 0)    AS ?paid)
}
ORDER BY DESC(?balance) ?studentNumber
```

| studentNumber | name | charged | paid | balance |
| --- | --- | --- | --- | --- |
| S0003 | John Kamau | 50,000 | 30,000 | 20,000 |
| S0004 | Grace Achieng | 50,000 | 30,000 | 20,000 |
| S0006 | Faith Njeri | 25,000 | 10,000 | 15,000 |
| S0001 | Esther Chebet | 25,000 | 25,000 | 0 |
| S0002 | Mary Wanjiku | 50,000 | 50,000 | 0 |
| S0005 | Peter Mwangi | 25,000 | 25,000 | 0 |
| S0007 | Brian Otieno | 25,000 | 25,000 | 0 |
| S0008 | Kevin Mutua | 5,000 | 5,000 | 0 |

## Q4. Students who owe fees, with their department, courses and balance.

File: `queries/q4_students_owing_by_course.rq`

```sparql
# Q4. Students who owe fees, with their department, courses and balance.
# The department comes from admissions, the courses from academics and the
# balance from finance: before integration this needed all three systems.

SELECT ?name ?department ?courses ?balance
WHERE {
  {
    SELECT ?s (SUM(?signed) AS ?balance)
    WHERE {
      ?s miu:hasTransaction ?t .
      { ?t a miu:Charge ;  miu:amountKES ?a . BIND (?a AS ?signed) }
      UNION
      { ?t a miu:Payment ; miu:amountKES ?a . BIND (-?a AS ?signed) }
    }
    GROUP BY ?s
  }
  FILTER (?balance > 0)
  ?s miu:fullName ?name ;
     miu:belongsToDepartment/miu:departmentName ?department .
  {
    SELECT ?s (GROUP_CONCAT(?code; separator=", ") AS ?courses)
    WHERE { ?s miu:hasEnrolment/miu:isForCourse/miu:courseCode ?code . }
    GROUP BY ?s
  }
}
ORDER BY DESC(?balance) ?name
```

| name | department | courses | balance |
| --- | --- | --- | --- |
| Grace Achieng | Computing | CS101, CS201 | 20,000 |
| John Kamau | Business | BUS202, BUS201 | 20,000 |
| Faith Njeri | Business | BUS201 | 15,000 |

## Q5. How finance's course titles were resolved to catalogue courses.

File: `queries/q5_course_resolution.rq`

```sparql
# Q5. How finance's course titles were resolved to catalogue courses.
# Finance writes "Tuition - <title>", sometimes misspelt; the graph links
# each charge to the course it is for.

SELECT ?transactionId ?financeDescription ?courseCode ?catalogueTitle
WHERE {
  ?t a miu:Charge ;
     miu:transactionId ?transactionId ;
     miu:description   ?financeDescription ;
     miu:relatesToCourse ?c .
  ?c miu:courseCode  ?courseCode ;
     miu:courseTitle ?catalogueTitle .
}
ORDER BY ?courseCode ?transactionId
```

| transactionId | financeDescription | courseCode | catalogueTitle |
| --- | --- | --- | --- |
| T0004 | Tuition - Principles of Management | BUS201 | Principles of Management |
| T0012 | Tuition - Principles of Managment | BUS201 | Principles of Management |
| T0005 | Tuition - Business Research Methods | BUS202 | Business Research Methods |
| T0016 | Tuition - Business Research Methods | BUS202 | Business Research Methods |
| T0010 | Tuition - Introduction to Communication | COM101 | Introduction to Communication |
| T0001 | Tuition - Introduction to Programming | CS101 | Introduction to Programming |
| T0007 | Tuition - Introduction to Programming | CS101 | Introduction to Programming |
| T0002 | Tuition - Database Systems | CS102 | Database Systems |
| T0014 | Tuition - Database Systems | CS102 | Database Systems |
| T0008 | Tuition - Data Structures | CS201 | Data Structures |

## Q6. Department membership, read through miu:hasMember and miu:Person.

File: `queries/q6_department_membership.rq`

```sparql
# Q6. Department membership, read through miu:hasMember and miu:Person.
# Neither is asserted by any mapping: both come from the reasoner
# (hasMember is the inverse of belongsToDepartment; Student is a Person).

SELECT ?department (COUNT(DISTINCT ?p) AS ?members) (COUNT(DISTINCT ?alumnus) AS ?alumni)
WHERE {
  ?d miu:departmentName ?department ;
     miu:hasMember ?p .
  ?p a miu:Person .
  OPTIONAL { ?p a miu:Alumnus . BIND (?p AS ?alumnus) }
}
GROUP BY ?department
ORDER BY ?department
```

| department | members | alumni |
| --- | --- | --- |
| Business | 3 | 1 |
| Communication | 2 | 0 |
| Computing | 3 | 0 |

Without reasoning this query returns 0 rows; with reasoning, 3.

## Q7. Financial transactions by type, using inferred classes and links.

File: `queries/q7_transactions_by_type.rq`

```sparql
# Q7. Financial transactions by type, using inferred classes and links.
# Uses the inferred superclass miu:FinancialTransaction and the inferred
# inverse property miu:transactionOf.

SELECT ?type (COUNT(?t) AS ?transactions) (SUM(?a) AS ?totalKES) (COUNT(DISTINCT ?s) AS ?students)
WHERE {
  ?t a miu:FinancialTransaction ;
     miu:amountKES ?a ;
     miu:transactionOf ?s .
  BIND (IF(EXISTS { ?t a miu:Charge }, "Charge", "Payment") AS ?type)
}
GROUP BY ?type
ORDER BY ?type
```

| type | transactions | totalKES | students |
| --- | --- | --- | --- |
| Charge | 11 | 255,000 | 8 |
| Payment | 8 | 200,000 | 8 |

Without reasoning this query returns 0 rows; with reasoning, 2.

## Q8. Data quality: admitted students with no enrolment yet.

File: `queries/q8_admitted_not_enrolled.rq`

```sparql
# Q8. Data quality: admitted students with no enrolment yet.

SELECT ?studentNumber ?name ?admissionDate ?department
WHERE {
  ?s a miu:Student ;
     miu:studentNumber ?studentNumber ;
     miu:fullName      ?name ;
     miu:admissionDate ?admissionDate ;
     miu:belongsToDepartment/miu:departmentName ?department .
  FILTER NOT EXISTS { ?s miu:hasEnrolment ?e }
}
ORDER BY ?studentNumber
```

| studentNumber | name | admissionDate | department |
| --- | --- | --- | --- |
| S0008 | Kevin Mutua | 2024-08-30 | Communication |
