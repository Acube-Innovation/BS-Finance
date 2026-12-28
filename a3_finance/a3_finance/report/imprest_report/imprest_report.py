# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

"""Imprest position per schedule: sanctioned, spent, recouped and what is left, against the budget."""

import frappe
from frappe.utils import flt

from a3_finance.utils.imprest import get_position


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	columns = [
		{"label": "Schedule", "fieldname": "schedule", "fieldtype": "Link",
		 "options": "Imprest Schedule", "width": 190},
		{"label": "Financial Year", "fieldname": "fiscal_year", "fieldtype": "Link",
		 "options": "Fiscal Year", "width": 110},
		{"label": "Imprest", "fieldname": "imprest_amount", "fieldtype": "Currency", "width": 110},
		{"label": "Spent", "fieldname": "spent", "fieldtype": "Currency", "width": 110},
		{"label": "Recouped", "fieldname": "recouped", "fieldtype": "Currency", "width": 110},
		{"label": "Available", "fieldname": "available", "fieldtype": "Currency", "width": 110},
		{"label": "Budget", "fieldname": "budget", "fieldtype": "Currency", "width": 110},
		{"label": "Budget Left", "fieldname": "budget_balance", "fieldtype": "Currency", "width": 110},
	]
	if filters.show_indents:
		columns += [
			{"label": "Indent", "fieldname": "indent", "fieldtype": "Link",
			 "options": "Cash Purchase Indent", "width": 130},
			{"label": "Date", "fieldname": "indent_date", "fieldtype": "Date", "width": 95},
			{"label": "Department", "fieldname": "department", "fieldtype": "Link",
			 "options": "Department", "width": 150},
			{"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 190},
			{"label": "Purpose", "fieldname": "purpose", "fieldtype": "Data", "width": 240},
		]
	return columns


def get_data(filters):
	schedule_filters = {}
	if filters.fiscal_year:
		schedule_filters["fiscal_year"] = filters.fiscal_year
	if filters.imprest_schedule:
		schedule_filters["name"] = filters.imprest_schedule

	data = []
	for schedule in frappe.get_all(
		"Imprest Schedule", filters=schedule_filters, fields=["name", "fiscal_year"], order_by="name"
	):
		position = get_position(schedule.name)
		data.append({"schedule": schedule.name, "fiscal_year": schedule.fiscal_year, **position})
		if not filters.show_indents:
			continue

		indent_filters = {"imprest_schedule": schedule.name, "docstatus": ("<", 2)}
		if filters.department:
			indent_filters["department"] = filters.department
		for indent in frappe.get_all(
			"Cash Purchase Indent",
			filters=indent_filters,
			fields=["name", "posting_date", "department", "purpose", "total_cost", "workflow_state", "docstatus"],
			order_by="posting_date, name",
		):
			data.append(
				{
					"spent": flt(indent.total_cost) if indent.docstatus == 1 else 0,
					"indent": indent.name,
					"indent_date": indent.posting_date,
					"department": indent.department,
					"status": indent.workflow_state or ("Approved" if indent.docstatus == 1 else "Draft"),
					"purpose": indent.purpose,
				}
			)
	return data
