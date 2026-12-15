"""Safe CSV export (formula neutralization) and bulk employee CSV import."""
import csv
import io
import re
from typing import List, Tuple

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def escape_csv_cell(value) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in FORMULA_PREFIXES:
        text = f"'{text}"
    return text


def to_csv(headers: List[str], rows: List[List]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow([escape_csv_cell(h) for h in headers])
    for row in rows:
        writer.writerow([escape_csv_cell(cell) for cell in row])
    return buf.getvalue()


def parse_employee_csv(csv_text: str) -> Tuple[List[dict], List[str]]:
    lines = [line.strip() for line in csv_text.splitlines() if line.strip()]
    if not lines:
        return [], ["CSV file is empty."]

    reader = csv.reader(io.StringIO("\n".join(lines)))
    parsed_rows = list(reader)
    if not parsed_rows:
        return [], ["CSV file is empty."]

    headers = [re.sub(r"[^a-z0-9]", "", h.strip().lower()) for h in parsed_rows[0]]

    def find_col(aliases):
        for idx, h in enumerate(headers):
            if h in aliases:
                return idx
        return -1

    code_idx = find_col({"employeecode", "employeeid", "empid", "code", "id"})
    name_idx = find_col({"fullname", "name", "employeename"})
    email_idx = find_col({"email", "companyemail"})
    phone_idx = find_col({"phone", "phonenumber", "mobile"})
    batch_idx = find_col({"batch", "team", "group"})
    gender_idx = find_col({"gender", "sex"})
    dept_idx = find_col({"department", "dept"})
    desig_idx = find_col({"designation", "role", "title"})

    if code_idx == -1 or name_idx == -1 or email_idx == -1:
        return [], [
            "CSV must contain header columns for Employee ID (employee_code), Full Name (full_name), and Email (email)."
        ]

    rows: List[dict] = []
    errors: List[str] = []

    for row_num, cols in enumerate(parsed_rows[1:], start=2):
        emp_code = (cols[code_idx] if code_idx < len(cols) else "").strip().upper()
        full_name = (cols[name_idx] if name_idx < len(cols) else "").strip()
        email = (cols[email_idx] if email_idx < len(cols) else "").strip().lower()
        phone = (
            (cols[phone_idx] if phone_idx != -1 and phone_idx < len(cols) else "").strip()
        )
        batch = (
            (cols[batch_idx] if batch_idx != -1 and batch_idx < len(cols) else "").strip()
        )
        gender = (
            (cols[gender_idx] if gender_idx != -1 and gender_idx < len(cols) else "").strip().title()
        )
        dept = (
            (cols[dept_idx] if dept_idx != -1 and dept_idx < len(cols) else "").strip()
            or batch
            or "General"
        )
        desig = (
            (cols[desig_idx] if desig_idx != -1 and desig_idx < len(cols) else "").strip()
            or batch
            or "Employee"
        )

        if not emp_code or not full_name or "@" not in email:
            errors.append(
                f"Row {row_num}: Missing valid Employee ID, Full Name, or Email."
            )
            continue

        rows.append(
            {
                "employee_code": emp_code,
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "batch": batch or dept,
                "gender": gender,
                "department": dept,
                "designation": desig,
            }
        )

    return rows, errors
