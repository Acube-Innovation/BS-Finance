# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

"""Shared imprest rules: quarter boundaries, and the allocated/spent/balance figures.

Allocation rows are additive: a top-up adds another row for the same department and quarter rather than
editing the original, so every figure here is the total over the group of rows that share
(schedule, department, quarter)."""

import frappe
from frappe.utils import add_days, add_months, flt, getdate

QUARTERS = ("Q1", "Q2", "Q3", "Q4")


def get_quarter_dates(fiscal_year, quarter):
	"""Counted from the fiscal year's own start, so a non-April fiscal year works too."""
	start = frappe.db.get_value("Fiscal Year", fiscal_year, "year_start_date")
	if not start:
		frappe.throw(f"Fiscal Year {fiscal_year} has no start date")
	from_date = add_months(getdate(start), 3 * QUARTERS.index(quarter))
	return getdate(from_date), getdate(add_days(add_months(from_date, 3), -1))


def get_quarter(fiscal_year, date):
	for quarter in QUARTERS:
		from_date, to_date = get_quarter_dates(fiscal_year, quarter)
		if from_date <= getdate(date) <= to_date:
			return quarter


def get_allocation_rows(schedule, department, quarter):
	return frappe.get_all(
		"Imprest Schedule Allocation",
		filters={
			"parent": schedule,
			"parenttype": "Imprest Schedule",
			"department": department,
			"quarter": quarter,
		},
		fields=["name", "imprest_amount"],
	)


def get_spent(schedule, department, quarter, exclude=None):
	"""Committed against the quarter: the total of submitted cash purchase indents."""
	filters = {
		"imprest_schedule": schedule,
		"department": department,
		"quarter": quarter,
		"docstatus": 1,
	}
	if exclude:
		filters["name"] = ("!=", exclude)
	return flt(
		frappe.get_all("Cash Purchase Indent", filters=filters, fields=["sum(total_cost) as total"])[0].total
	)


@frappe.whitelist()
def get_balance(schedule, department, quarter=None, date=None, exclude=None):
	# the indent's quarter is only filled on save, so fall back to deriving it from the date
	if not quarter:
		quarter = get_quarter(frappe.db.get_value("Imprest Schedule", schedule, "fiscal_year"), date)
	if not quarter:
		return {"rows": 0, "allocated": 0, "spent": 0, "balance": 0}
	rows = get_allocation_rows(schedule, department, quarter)
	allocated = sum(flt(row.imprest_amount) for row in rows)
	spent = get_spent(schedule, department, quarter, exclude)
	return {
		"quarter": quarter,
		"rows": len(rows),
		"allocated": allocated,
		"spent": spent,
		"balance": allocated - spent,
	}


def update_schedule_balance(schedule, department, quarter):
	"""Write the group's spent and balance back onto every row of the group, so the schedule shows them live."""
	if not (schedule and department and quarter):
		return
	rows = get_allocation_rows(schedule, department, quarter)
	allocated = sum(flt(row.imprest_amount) for row in rows)
	spent = get_spent(schedule, department, quarter)
	for row in rows:
		frappe.db.set_value(
			"Imprest Schedule Allocation",
			row.name,
			{"spent_amount": spent, "balance_amount": allocated - spent},
			update_modified=False,
		)
