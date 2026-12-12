from django.test import SimpleTestCase
from secret_santa.csv_utils import escape_csv_cell, parse_employee_csv, to_csv


class CsvUtilsTests(SimpleTestCase):
    def test_neutralizes_formula_injection(self):
        self.assertEqual(escape_csv_cell("=CMD()"), "'=CMD()")
        self.assertEqual(escape_csv_cell("+123"), "'+123")
        self.assertEqual(escape_csv_cell("-123"), "'-123")
        self.assertEqual(escape_csv_cell("@SUM(A1)"), "'@SUM(A1)")

    def test_generates_csv(self):
        out = to_csv(["ID", "Name"], [["KGS001", 'Aarav "Ace" Menon']])
        self.assertEqual(out, 'ID,Name\r\nKGS001,"Aarav ""Ace"" Menon"\r\n')

    def test_parses_employee_csv(self):
        csv_text = (
            "employee_code,full_name,email,phone,department,designation\n"
            "kgs011,Neha Kapoor,Neha.Kapoor@kaizentrix.com,+91 98450 11011,Engineering,Software Engineer\n"
            "KGS012,Arjun Rao,invalid-email,,Engineering,QA"
        )
        rows, errs = parse_employee_csv(csv_text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["employee_code"], "KGS011")
        self.assertEqual(rows[0]["email"], "neha.kapoor@kaizentrix.com")
        self.assertEqual(len(errs), 1)
