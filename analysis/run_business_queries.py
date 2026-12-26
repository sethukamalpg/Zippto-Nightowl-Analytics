"""Use the same SQL text for execution and documentation."""
import html
import re

import duckdb
import pandas as pd

if __package__:
    from .unit_economics import ROOT, SQL, REPORTS, setup
else:
    from unit_economics import ROOT, SQL, REPORTS, setup


def queries():
    source = (SQL / "business_questions.sql").read_text(encoding="utf-8")
    chunks = re.split(r"(?m)^-- Q(\d+)\s*$", source)
    statements = {int(n): sql.strip() for n, sql in zip(chunks[1::2], chunks[2::2])}
    if list(statements) != list(range(1, 13)):
        raise ValueError("Expected Q1 through Q12 in order")
    return statements


def interpret(q, rows):
    first = rows[0]
    if q == 2:
        return f"{first[0]} leads after refunds."
    if q in (4, 5, 9):
        metric = {4: "gross basket value", 5: "on-time share", 9: "refund share"}[q]
        return f"{max(rows, key=lambda r: r[1])[0]} has higher {metric}."
    if q == 6:
        return " ".join(f"{band} {'covers' if cm >= 0 else 'falls short of'} supplied costs."
                        for band, cm in rows)
    if q == 7:
        return f"{first[0]} has the lowest night contribution per delivery."
    if q == 12:
        direction = "more" if first[2] > 0 else "fewer" if first[2] < 0 else "the same number of"
        return f"Free delivery recorded {direction} night orders per assigned user, including inactive users."
    return {
        1: "Each delivered ID counts once across both periods.",
        3: f"About {first[0]:.0f} in 100 deliveries were placed before 04:00 IST.",
        8: f"About {first[0]:.0f} in 100 night buyers ordered at night again.",
        10: "Includes exact copies and equivalent events after normalization.",
        11: "These raw timestamps needed conversion before assigning dates and rates."
    }[q]


def report(db):
    text = (ROOT / "data/raw/questions.md").read_text(encoding="utf-8")
    questions = re.findall(r"(?m)^\d+\. (.+)$", text.replace("**", ""))
    if len(questions) != 12:
        raise ValueError("Check the question list")
    output = []
    for q, sql in queries().items():
        result = db.execute(sql)
        labels = [field[0] for field in result.description]
        rows = result.fetchall()
        digits = 6 if q == 12 else 2
        def display(value):
            return str(value) if isinstance(value, (str, int)) else f"{value:,.{digits}f}"
        answer = " / ".join(", ".join(f"{key}={display(value)}" for key, value in zip(labels, row))
                            for row in rows)
        output.append([q, questions[q-1], answer, sql, interpret(q, rows)])
        print(q, answer)
    columns = ["Question number", "Business question", "Calculated answer", "Exact SQL", "Interpretation"]
    pd.DataFrame(output, columns=columns).to_csv(REPORTS / "business_answers.csv", index=False)
    lines = ["# Business answers", "",
             "Amounts in INR. Run sql/setup.sql then sql/unit_economics.sql in one DuckDB session "
             "from the project root after cleaning. Q10 uses IDs verified equivalent by cleaning.", "",
             " | ".join(columns), "---|---|---|---|---"]
    for number, question, answer, sql, note in output:
        code = html.escape(sql, quote=False).replace("\n", "<br>")
        lines.append(f"{number} | {question} | {answer} | <code>{code}</code> | {note}")
    (REPORTS / "business_answers.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    with duckdb.connect() as connection:
        setup(connection)
        report(connection)
