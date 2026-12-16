# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

"""Imprest position per department and quarter: allocated, spent and balance, with the indents behind it."""

import frappe
from frappe.utils import flt

from a3_finance.utils.imprest import get_quarter_dates, get_spent


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.fiscal_year:
		frappe.throw("Select a financial year")
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	columns = [
		{"label": "Department", "fieldname": "department", "fieldtype": "Link", "options": "Department", "width": 200},
		{"label": "Quarter", "fieldname": "quarter", "fieldtype": "Data", "width": 70},
		{"label": "From", "fieldname": "from_date", "fieldtype": "Date", "width": 95},
		{"label": "To", "fieldname": "to_date", "fieldtype": "Date", "width": 95},
		{"label": "Allocated", "fieldname": "allocated", "fieldtype": "Currency", "width": 120},
		{"label": "Spent", "fieldname": "spent", "fieldtype": "Currency", "width": 120},
		{"label": "Balance", "fieldname": "balance", "fieldtype": "Currency", "width": 120},
	]
	if filters.show_indents:
		columns += [
			{"label": "Indent", "fieldname": "indent", "fieldtype": "Link", "options": "Cash Purchase Indent", "width": 130},
			{"label": "Date", "fieldname": "indent_date", "fieldtype": "Date", "width": 95},
			{"label": "Purpose", "fieldname": "purpose", "fieldtype": "Data", "width": 240},
		]
	return columns


def get_data(filters):
	schedules = frappe.get_all(
		"Imprest Schedule", filters={"fiscal_year": filters.fiscal_year}, pluck="name"
	)
	if not schedules:
		return []

	allocation_filters = {"parent": ("in", schedules), "parenttype": "Imprest Schedule"}
	if filters.department:
		allocation_filters["department"] = filters.department
	if filters.quarter:
		allocation_filters["quarter"] = filters.quarter

	allocations = frappe.get_all(
		"Imprest Schedule Allocation",
		filters=allocation_filters,
		fields=["parent", "department", "quarter", "imprest_amount"],
	)

	# top-ups add rows, so one line per schedule + department + quarter
	groups = {}
	for row in allocations:
		groups.setdefault((row.parent, row.department, row.quarter), 0)
		groups[(row.parent, row.department, row.quarter)] += flt(row.imprest_amount)

	data = []
	for (schedule, department, quarter), allocated in sorted(groups.items(), key=lambda g: g[0][1:]):
		from_date, to_date = get_quarter_dates(filters.fiscal_year, quarter)
		spent = get_spent(schedule, department, quarter)
		data.append(
			{
				"department": department,
				"quarter": quarter,
				"from_date": from_date,
				"to_date": to_date,
				"allocated": allocated,
				"spent": spent,
				"balance": allocated - spent,
			}
		)
		if filters.show_indents:
			for indent in frappe.get_all(
				"Cash Purchase Indent",
				filters={
					"imprest_schedule": schedule,
					"department": department,
					"quarter": quarter,
					"docstatus": 1,
				},
				fields=["name", "posting_date", "purpose", "total_cost"],
				order_by="posting_date, name",
			):
				data.append(
					{
						"spent": indent.total_cost,
						"indent": indent.name,
						"indent_date": indent.posting_date,
						"purpose": indent.purpose,
					}
				)
	return data
