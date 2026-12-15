# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

"""Capital Consumable Reclassification: capital items booked under consumable stores or expense heads, and consumable
items booked under the Capital Store or capital heads, for the Accounts team to pass the adjustment entries.

An item is capital when its Item Group is under "Capital Store", consumable when under "Consumable Store" (SCD and
Finished Goods items are not checked). A warehouse is in the Capital Store when its store name is "Capital Store"
(Capital Store-Restricted / -Unrestricted, as in Item Group Wise Stock); warehouses under the Departments and Vendor
Warehouse groups hold stock issued to a department or sent to a vendor and are not stores here; every other warehouse
is a non-capital store (Consumable Store, Store, Raw Material Store ...). All stores post to the same stock account
(Stock In Hand), so a store is a heading of the stock reports, while an expense or a fixed-asset account is a head in
the books.

Checks, one row each:
    Capital item received in a non-capital store    stock ledger: a Purchase Receipt, an opening upload, or a transfer
        from the Capital Store or a department, into a non-capital store, in the period (a later move between two
        non-capital stores is the same stock and is not listed again)
    Capital item charged to an expense head         a Purchase Invoice row or a Material Issue row of a capital item
        debited to an expense account, in the period
    Capital item held in a non-capital store        closing stock as on the To Date: what is to be reclassified now
    Consumable item received in the Capital Store / charged to a capital head (Fixed Asset or Capital Work in
        Progress account; a Purchase Receipt of a consumable item set as Is Fixed Asset) / held in the Capital Store
        - the same, the other way round
The value is the stock ledger value of the movement (stock rows) or the amount in company currency (invoice / issue
rows). An item listed may itself be in the wrong Item Group (DIESEL under Vehicles): the Item Group is shown.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from a3_finance.a3_finance.report.item_group_wise_stock.item_group_wise_stock import get_store_names

CAPITAL, CONSUMABLE = "Capital Store", "Consumable Store"
CAPITAL_STORE = "Capital Store"
OUTSIDE_STORES = ("Departments", "Vendor Warehouse")  # group warehouses: stock issued / sent out
CAPITAL_HEAD_TYPES = ("Fixed Asset", "Capital Work in Progress")

CHECKS = {
	"cap_received": _("Capital item received in a non-capital store"),
	"cap_expensed": _("Capital item charged to an expense head"),
	"cap_held": _("Capital item held in a non-capital store"),
	"con_received": _("Consumable item received in the Capital Store"),
	"con_capitalised": _("Consumable item charged to a capital head"),
	"con_held": _("Consumable item held in the Capital Store"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.to_date = getdate(filters.to_date)
	filters.from_date = getdate(filters.from_date) if filters.get("from_date") else None
	data = get_data(filters)
	return get_columns(), data, None, None, get_summary(data)


def get_columns():
	return [
		{"label": _("Check"), "fieldname": "check", "fieldtype": "Data", "width": 300},
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Data", "width": 130},
		{
			"label": _("Voucher No"),
			"fieldname": "voucher_no",
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 180,
		},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 180},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 220},
		{
			"label": _("Item Group"),
			"fieldname": "item_group",
			"fieldtype": "Link",
			"options": "Item Group",
			"width": 170,
		},
		{
			"label": _("Warehouse"),
			"fieldname": "warehouse",
			"fieldtype": "Link",
			"options": "Warehouse",
			"width": 200,
		},
		{"label": _("Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 220},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 90},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("Value"), "fieldname": "value", "fieldtype": "Currency", "width": 140},
	]


def get_data(filters):
	classes = get_item_classes(filters)
	if not classes:
		return []
	stores = get_store_classes(filters)
	stock_account = get_stock_accounts(filters, stores)

	rows = []
	for cls, wrong in ((CAPITAL, "other"), (CONSUMABLE, "capital")):
		if cls not in classes:
			continue
		prefix = "cap" if cls == CAPITAL else "con"
		wrong_warehouses = [w for w, kind in stores.items() if kind == wrong]
		rows += received_rows(
			filters, classes[cls], wrong_warehouses, stores, wrong, CHECKS[f"{prefix}_received"], stock_account
		)
		head_check = CHECKS["cap_expensed" if cls == CAPITAL else "con_capitalised"]
		rows += head_rows(filters, cls, classes[cls], head_check)
		rows += held_rows(filters, classes[cls], wrong_warehouses, CHECKS[f"{prefix}_held"], stock_account)

	order = {label: i for i, label in enumerate(CHECKS.values())}
	rows.sort(key=lambda r: (order[r["check"]], r.get("posting_date") or filters.to_date, r.get("voucher_no") or ""))
	set_item_details(rows)
	return rows


def get_item_classes(filters):
	"""{CAPITAL / CONSUMABLE: an SQL condition on an item code column `{col}`, and its params}: the items of the
	Item Groups under each root, narrowed by the Item Group / Item filters."""
	classes = {}
	narrow = ""
	values = {}
	if filters.get("item_group"):
		lft, rgt = frappe.db.get_value("Item Group", filters.item_group, ["lft", "rgt"])
		narrow += f" and ig.lft >= {int(lft)} and ig.rgt <= {int(rgt)}"
	if filters.get("item"):
		narrow += " and i.name = %(item)s"
		values["item"] = filters.item
	for root in (CAPITAL, CONSUMABLE):
		bounds = frappe.db.get_value("Item Group", root, ["lft", "rgt"])
		if not bounds:
			continue
		lft, rgt = bounds
		condition = f"""{{col}} in (select i.name from `tabItem` i join `tabItem Group` ig on ig.name = i.item_group
			where ig.lft >= {int(lft)} and ig.rgt <= {int(rgt)} {narrow})"""
		classes[root] = frappe._dict(condition=condition, params=values)
	return classes


def get_store_classes(filters):
	"""{warehouse: "capital" / "other" / "outside"} for the company's warehouses (not groups)."""
	conditions = {"is_group": 0}
	if filters.get("company"):
		conditions["company"] = filters.company
	warehouses = frappe.get_all("Warehouse", filters=conditions, pluck="name")
	outside = set()
	for group in frappe.get_all(
		"Warehouse", filters={"is_group": 1}, fields=["name", "lft", "rgt"], order_by="lft"
	):
		if group.name.startswith(OUTSIDE_STORES):
			outside.update(
				frappe.get_all("Warehouse", filters={"lft": [">", group.lft], "rgt": ["<", group.rgt]}, pluck="name")
			)
	store_of = get_store_names(warehouses)
	classes = {}
	for w in warehouses:
		if store_of[w] == CAPITAL_STORE:
			classes[w] = "capital"
		elif w in outside:
			classes[w] = "outside"
		else:
			classes[w] = "other"
	return classes


def get_stock_accounts(filters, stores):
	"""{warehouse: stock account} (the warehouse's account, else its parent's, else the company's)."""
	from erpnext.stock import get_warehouse_account_map

	try:
		account_map = get_warehouse_account_map(filters.get("company"))
	except Exception:
		return {}
	return {w: (account_map.get(w) or {}).get("account") for w in stores}


def date_condition(filters, column="posting_date"):
	condition = f" and {column} <= %(to_date)s"
	if filters.from_date:
		condition += f" and {column} >= %(from_date)s"
	return condition


def received_rows(filters, item_class, wrong_warehouses, stores, wrong, check, stock_account):
	"""Stock coming into a wrong store in the period, from outside the wrong stores."""
	if not wrong_warehouses:
		return []
	values = {**filters, **item_class.params, "warehouses": tuple(wrong_warehouses)}
	entries = frappe.db.sql(
		f"""
		select sle.posting_date, sle.voucher_type, sle.voucher_no, sle.item_code, sle.warehouse,
			sle.actual_qty as qty, sle.stock_value_difference as value, sle.stock_uom as uom
		from `tabStock Ledger Entry` sle
		where sle.is_cancelled = 0 and sle.actual_qty > 0 and sle.warehouse in %(warehouses)s
			{date_condition(filters, "sle.posting_date")}
			{" and sle.company = %(company)s" if filters.get("company") else ""}
			and {item_class.condition.format(col="sle.item_code")}
		order by sle.posting_date, sle.posting_time, sle.creation
		""",
		values,
		as_dict=True,
	)
	# the same voucher took the item out of another wrong store: a move between wrong stores, not a new receipt
	vouchers = list({e.voucher_no for e in entries})
	moved = set()
	if vouchers:
		for voucher_no, item_code, warehouse in frappe.db.sql(
			"""
			select voucher_no, item_code, warehouse from `tabStock Ledger Entry`
			where is_cancelled = 0 and actual_qty < 0 and voucher_no in %(vouchers)s
			""",
			{"vouchers": tuple(vouchers)},
		):
			if stores.get(warehouse) == wrong:
				moved.add((voucher_no, item_code))
	return [
		dict(e, check=check, account=stock_account.get(e.warehouse))
		for e in entries
		if (e.voucher_no, e.item_code) not in moved
	]


def head_rows(filters, cls, item_class, check):
	"""Purchase Invoice and Material Issue rows charged to the wrong kind of head; Purchase Receipts of consumable
	items set as Is Fixed Asset."""
	if cls == CAPITAL:
		account_condition = "a.root_type = 'Expense'"
	else:
		account_condition = "a.account_type in ('Fixed Asset', 'Capital Work in Progress')"
	values = {**filters, **item_class.params}
	company = " and doc.company = %(company)s" if filters.get("company") else ""
	rows = frappe.db.sql(
		f"""
		select doc.posting_date, 'Purchase Invoice' as voucher_type, doc.name as voucher_no, row.item_code,
			row.warehouse, row.stock_qty as qty, row.stock_uom as uom, row.base_net_amount as value,
			row.expense_account as account
		from `tabPurchase Invoice Item` row
		join `tabPurchase Invoice` doc on doc.name = row.parent
		join `tabAccount` a on a.name = row.expense_account
		where doc.docstatus = 1 and {account_condition} {company} {date_condition(filters, "doc.posting_date")}
			and {item_class.condition.format(col="row.item_code")}
		union all
		select doc.posting_date, 'Stock Entry', doc.name, row.item_code, row.s_warehouse, row.transfer_qty,
			row.stock_uom, row.amount, row.expense_account
		from `tabStock Entry Detail` row
		join `tabStock Entry` doc on doc.name = row.parent
		join `tabAccount` a on a.name = row.expense_account
		where doc.docstatus = 1 and doc.purpose = 'Material Issue' and ifnull(row.t_warehouse, '') = ''
			and {account_condition} {company} {date_condition(filters, "doc.posting_date")}
			and {item_class.condition.format(col="row.item_code")}
		""",
		values,
		as_dict=True,
	)
	if cls == CONSUMABLE:
		receipts = frappe.db.sql(
			f"""
			select doc.posting_date, 'Purchase Receipt' as voucher_type, doc.name as voucher_no, row.item_code,
				row.warehouse, row.stock_qty as qty, row.stock_uom as uom, row.base_net_amount as value,
				row.asset_category
			from `tabPurchase Receipt Item` row
			join `tabPurchase Receipt` doc on doc.name = row.parent
			join `tabItem` i on i.name = row.item_code
			where doc.docstatus = 1 and i.is_fixed_asset = 1 {company} {date_condition(filters, "doc.posting_date")}
				and {item_class.condition.format(col="row.item_code")}
			""",
			values,
			as_dict=True,
		)
		for r in receipts:
			r.account = asset_account(r.pop("asset_category"), filters.get("company"))
		rows += receipts
	return [dict(r, check=check) for r in rows]


def asset_account(asset_category, company):
	if not asset_category:
		return None
	accounts = frappe.get_all(
		"Asset Category Account",
		filters={"parent": asset_category, **({"company_name": company} if company else {})},
		fields=["fixed_asset_account", "capital_work_in_progress_account"],
		limit=1,
	)
	return (accounts[0].capital_work_in_progress_account or accounts[0].fixed_asset_account) if accounts else None


def held_rows(filters, item_class, wrong_warehouses, check, stock_account):
	"""Closing stock as on the To Date in the wrong stores."""
	if not wrong_warehouses:
		return []
	values = {**filters, **item_class.params, "warehouses": tuple(wrong_warehouses)}
	rows = frappe.db.sql(
		f"""
		select sle.item_code, sle.warehouse, sum(sle.actual_qty) as qty,
			sum(sle.stock_value_difference) as value, max(sle.stock_uom) as uom
		from `tabStock Ledger Entry` sle
		where sle.is_cancelled = 0 and sle.posting_date <= %(to_date)s and sle.warehouse in %(warehouses)s
			{" and sle.company = %(company)s" if filters.get("company") else ""}
			and {item_class.condition.format(col="sle.item_code")}
		group by sle.item_code, sle.warehouse
		""",
		values,
		as_dict=True,
	)
	return [
		dict(r, check=check, posting_date=filters.to_date, account=stock_account.get(r.warehouse))
		for r in rows
		if round(flt(r.qty), 6) or abs(flt(r.value)) >= 0.005
	]


def set_item_details(rows):
	codes = list({r["item_code"] for r in rows})
	if not codes:
		return
	items = {
		i.name: i
		for i in frappe.get_all("Item", filters={"name": ["in", codes]}, fields=["name", "item_name", "item_group"])
	}
	for r in rows:
		item = items.get(r["item_code"]) or frappe._dict()
		r["item_name"] = item.get("item_name")
		r["item_group"] = item.get("item_group")


def get_summary(data):
	summary = []
	for label in CHECKS.values():
		rows = [r for r in data if r["check"] == label]
		if rows:
			summary.append(
				{
					"label": f"{label} ({len(rows)})",
					"value": sum(flt(r.get("value")) for r in rows),
					"datatype": "Currency",
					"indicator": "Blue" if "held" in label else "Orange",
				}
			)
	return summary
