# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

"""Point 10: what an item has cost over time, how often it was bought, and how suppliers compare.

Built from approved imprest statements, so it reports what was actually paid, not what was estimated."""

import frappe
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = get_rows(filters)
	if filters.group_by_supplier:
		return supplier_columns(), by_item_and_supplier(rows)
	return item_columns(), by_item(rows)


def base_columns():
	return [
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 150},
		{"label": "Description", "fieldname": "description", "fieldtype": "Data", "width": 230},
	]


def figure_columns():
	return [
		{"label": "Times Bought", "fieldname": "times", "fieldtype": "Int", "width": 100},
		{"label": "Total Qty", "fieldname": "qty", "fieldtype": "Float", "width": 90},
		{"label": "Total Amount", "fieldname": "amount", "fieldtype": "Currency", "width": 120},
		{"label": "Min Rate", "fieldname": "min_rate", "fieldtype": "Currency", "width": 100},
		{"label": "Max Rate", "fieldname": "max_rate", "fieldtype": "Currency", "width": 100},
		{"label": "Avg Rate", "fieldname": "avg_rate", "fieldtype": "Currency", "width": 100},
		{"label": "Last Bought", "fieldname": "last_date", "fieldtype": "Date", "width": 100},
		{"label": "Last Rate", "fieldname": "last_rate", "fieldtype": "Currency", "width": 100},
	]


def item_columns():
	return base_columns() + figure_columns() + [
		{"label": "Suppliers", "fieldname": "supplier_count", "fieldtype": "Int", "width": 90},
		{"label": "Cheapest Supplier", "fieldname": "cheapest_supplier", "fieldtype": "Link",
		 "options": "Supplier", "width": 180},
		{"label": "Spread %", "fieldname": "spread_pct", "fieldtype": "Percent", "width": 90,
		 "description": "How much dearer the highest rate is than the lowest"},
	]


def supplier_columns():
	return base_columns() + [
		{"label": "Supplier", "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 200},
	] + figure_columns()


def get_rows(filters):
	conditions = {"docstatus": 1}
	if filters.from_date:
		conditions["statement_date"] = (">=", filters.from_date)
	statements = frappe.get_all("Imprest Statement", filters=conditions, fields=["name", "statement_date"])
	if filters.to_date:
		statements = [s for s in statements if str(s.statement_date) <= str(filters.to_date)]
	if not statements:
		return []
	dates = {s.name: s.statement_date for s in statements}

	item_filters = {"parent": ("in", list(dates)), "parenttype": "Imprest Statement"}
	if filters.item_code:
		item_filters["item_code"] = filters.item_code
	if filters.supplier:
		item_filters["supplier"] = filters.supplier

	rows = frappe.get_all(
		"Imprest Statement Item",
		filters=item_filters,
		fields=["parent", "item_code", "expenditure_details", "supplier", "actual_qty", "actual_amount"],
	)
	for row in rows:
		row.date = dates[row.parent]
		row.rate = flt(row.actual_amount) / flt(row.actual_qty) if flt(row.actual_qty) else flt(row.actual_amount)
	return rows


def summarise(rows):
	"""One line of figures from a set of purchases."""
	rates = [r.rate for r in rows]
	latest = max(rows, key=lambda r: r.date)
	qty = sum(flt(r.actual_qty) for r in rows)
	amount = sum(flt(r.actual_amount) for r in rows)
	return {
		"times": len(rows),
		"qty": qty,
		"amount": amount,
		"min_rate": min(rates),
		"max_rate": max(rates),
		"avg_rate": amount / qty if qty else 0,
		"last_date": latest.date,
		"last_rate": latest.rate,
	}


def group(rows, key):
	grouped = {}
	for row in rows:
		grouped.setdefault(key(row), []).append(row)
	return grouped


def by_item(rows):
	data = []
	for item, item_rows in group(rows, lambda r: r.item_code).items():
		line = {"item_code": item, "description": item_rows[-1].expenditure_details}
		line.update(summarise(item_rows))
		priced = group([r for r in item_rows if r.supplier], lambda r: r.supplier)
		line["supplier_count"] = len(priced)
		if priced:
			cheapest = min(priced.items(), key=lambda kv: min(r.rate for r in kv[1]))
			line["cheapest_supplier"] = cheapest[0]
		# how much the dearest buy cost over the cheapest, the number that prompts a question
		line["spread_pct"] = (
			(line["max_rate"] - line["min_rate"]) / line["min_rate"] * 100 if line["min_rate"] else 0
		)
		data.append(line)
	return sorted(data, key=lambda d: -d["amount"])


def by_item_and_supplier(rows):
	data = []
	for (item, supplier), group_rows in group(rows, lambda r: (r.item_code, r.supplier)).items():
		line = {"item_code": item, "supplier": supplier, "description": group_rows[-1].expenditure_details}
		line.update(summarise(group_rows))
		data.append(line)
	return sorted(data, key=lambda d: (d["item_code"] or "", -d["amount"]))
