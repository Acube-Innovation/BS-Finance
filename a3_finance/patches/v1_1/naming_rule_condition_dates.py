"""Document Naming Rule conditions on a date field written as day-month-year (01-12-2026) are rewritten as ISO dates
(2026-12-01).

Frappe reads the value of such a condition with getdate(), which takes an ambiguous day-month-year as month-first:
"01-12-2026" is 12 January 2026, "01-11-2026" 11 January, while "31-12-2026" (no 31st month) is 31 December. So the
Journal Entry rules "B-JV/.FY./MM/" (Bank Entry, posting date from the 1st to the last of the month) covered 12 January
to 31 December for December, 5 January to 31 May for May, and so on: they overlapped, and a Bank Entry got the first
rule that matched, not its month's (the November payroll bank entry: B-JV/2026-2027/12/004; April entries: /05/,
/12/). The other rules (JV/.FY./MM/) were saved as 2026-11-01 and are right.

Only conditions on a Date / Datetime field whose value is day-month-year (separator -, / or .) are changed, and only
when the system date format is day first (dd-mm-yyyy, the format the values were typed in). Names already given are
not changed.
"""

import re

import frappe

DAY_MONTH_YEAR = re.compile(r"^\s*(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\s*$")


def execute():
	date_format = frappe.db.get_single_value("System Settings", "date_format") or ""
	if not date_format.startswith("dd"):
		return

	rows = frappe.db.sql(
		"""
		SELECT c.name, c.parent, c.field, c.value, r.document_type
		FROM `tabDocument Naming Rule Condition` c
		JOIN `tabDocument Naming Rule` r ON r.name = c.parent
		""",
		as_dict=True,
	)
	changed = set()
	changed_rules = set()
	for row in rows:
		match = DAY_MONTH_YEAR.match(row.value or "")
		if not match or not frappe.db.exists("DocType", row.document_type):
			continue
		df = frappe.get_meta(row.document_type).get_field(row.field)
		if not df or df.fieldtype not in ("Date", "Datetime"):
			continue
		day, month, year = (int(part) for part in match.groups())
		if not (1 <= day <= 31 and 1 <= month <= 12):
			continue
		frappe.db.set_value(
			"Document Naming Rule Condition",
			row.name,
			"value",
			f"{year:04d}-{month:02d}-{day:02d}",
			update_modified=False,
		)
		changed.add(row.document_type)
		changed_rules.add(row.parent)

	# naming reads the rules from the cache (frappe.model.naming.set_naming_from_document_naming_rule)
	for doctype in changed:
		frappe.cache_manager.clear_doctype_map("Document Naming Rule", doctype)
	for rule in changed_rules:
		frappe.clear_document_cache("Document Naming Rule", rule)
