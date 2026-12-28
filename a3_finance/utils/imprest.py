# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

"""Shared imprest rules.

One standing float per schedule, shared by every department:

	available = imprest amount + recouped - spent

`spent` is the total of approved cash purchase indents. `recouped` is the total of submitted top up
journal entries, which must never take the year past the schedule's budget."""

import frappe
from frappe.utils import flt

INDENT_APPROVAL_THRESHOLD = 5000  # above this an indent needs the GM in the chain as well


def get_spent(schedule, exclude=None):
	filters = {"imprest_schedule": schedule, "docstatus": 1}
	if exclude:
		filters["name"] = ("!=", exclude)
	return flt(
		frappe.get_all("Cash Purchase Indent", filters=filters, fields=["sum(total_cost) as total"])[0].total
	)


def get_recouped(schedule, exclude=None):
	"""Top up journals are linked to a statement, which is linked to the schedule."""
	statements = frappe.get_all(
		"Imprest Statement", filters={"imprest_schedule": schedule, "docstatus": 1}, pluck="name"
	)
	if not statements:
		return 0.0
	filters = {"custom_imprest_statement": ("in", statements), "docstatus": 1}
	if exclude:
		filters["name"] = ("!=", exclude)
	return flt(
		frappe.get_all("Journal Entry", filters=filters, fields=["sum(total_debit) as total"])[0].total
	)


@frappe.whitelist()
def get_position(schedule, exclude_indent=None, exclude_journal=None):
	sanctioned, budget = frappe.db.get_value("Imprest Schedule", schedule, ["imprest_amount", "budget"])
	spent = get_spent(schedule, exclude_indent)
	recouped = get_recouped(schedule, exclude_journal)
	return {
		"imprest_amount": flt(sanctioned),
		"budget": flt(budget),
		"spent": spent,
		"recouped": recouped,
		"available": flt(sanctioned) + recouped - spent,
		"budget_balance": flt(budget) - recouped,
	}


def update_schedule_position(schedule):
	"""Recomputed from the indents and journals themselves, so the schedule cannot drift."""
	if not schedule:
		return
	position = get_position(schedule)
	frappe.db.set_value(
		"Imprest Schedule",
		schedule,
		{
			"total_spent": position["spent"],
			"total_recouped": position["recouped"],
			"available_balance": position["available"],
			"budget_balance": position["budget_balance"],
		},
		update_modified=False,
	)


def get_claimed_qty(indent_item_rows, exclude_statement=None):
	"""Quantity of each indent line already taken onto a statement, so nothing is claimed twice.

	Drafts count: two statements being prepared at once must not both claim the same line."""
	if not indent_item_rows:
		return {}
	filters = {"indent_item": ("in", list(indent_item_rows)), "docstatus": ("<", 2)}
	if exclude_statement:
		filters["parent"] = ("!=", exclude_statement)
	claimed = {}
	for row in frappe.get_all(
		"Imprest Statement Item",
		filters=filters,
		fields=["indent_item", "sum(actual_qty) as qty"],
		group_by="indent_item",
	):
		claimed[row.indent_item] = flt(row.qty)
	return claimed


@frappe.whitelist()
def check_budget_for_topup(statement, journal=None, amount=None):
	"""Guard for point 9: cumulative recoupment must stay inside the schedule's budget.

	Called both from the statement's button (before the journal exists) and from the journal itself."""
	schedule = frappe.db.get_value("Imprest Statement", statement, "imprest_schedule")
	if not schedule:
		return True
	if amount is None:
		amount = frappe.db.get_value("Imprest Statement", statement, "total_expenditure")
	budget, recouped = frappe.db.get_value("Imprest Schedule", schedule, "budget"), get_recouped(
		schedule, exclude=journal
	)
	if recouped + flt(amount) > flt(budget):
		frappe.throw(
			f"Imprest budget for {schedule} is {frappe.utils.fmt_money(budget, currency='INR')}, "
			f"of which {frappe.utils.fmt_money(recouped, currency='INR')} is already recouped. "
			f"A top up of {frappe.utils.fmt_money(amount, currency='INR')} would exceed it by "
			f"{frappe.utils.fmt_money(recouped + flt(amount) - flt(budget), currency='INR')}.",
			title="Imprest Budget Exceeded",
		)
	return True


def validate_topup_journal(doc, method=None):
	"""doc_events hook on Journal Entry: block a recoupment that would break the budget."""
	statement = doc.get("custom_imprest_statement")
	if not statement:
		return
	check_budget_for_topup(statement, journal=doc.name, amount=doc.total_debit)


def link_topup_journal(doc, method=None):
	"""Keep the statement pointing at its journal, and the schedule's recouped figure current."""
	statement = doc.get("custom_imprest_statement")
	if not statement:
		return
	frappe.db.set_value(
		"Imprest Statement", statement, "journal_entry", None if doc.docstatus == 2 else doc.name
	)
	schedule = frappe.db.get_value("Imprest Statement", statement, "imprest_schedule")
	update_schedule_position(schedule)


@frappe.whitelist()
def get_schedule_for_date(date):
	"""The schedule covering a date, so an indent never has to ask which pot it comes from."""
	if not date:
		return None
	fiscal_year = frappe.db.get_value(
		"Fiscal Year", {"year_start_date": ("<=", date), "year_end_date": (">=", date)}, "name"
	)
	if not fiscal_year:
		frappe.throw(f"No financial year covers {frappe.format(date, 'Date')}")
	schedules = frappe.get_all(
		"Imprest Schedule", filters={"fiscal_year": fiscal_year, "docstatus": 1}, pluck="name"
	)
	if not schedules:
		frappe.throw(f"No submitted imprest schedule exists for financial year {fiscal_year}")
	if len(schedules) > 1:
		frappe.throw(
			f"Financial year {fiscal_year} has more than one imprest schedule "
			f"({', '.join(schedules)}). Keep one so indents know which to draw on."
		)
	return schedules[0]


def get_employee_for_user(user=None):
	"""Employee record behind a login, for stamping who raised or signed a document."""
	return frappe.db.get_value(
		"Employee",
		{"user_id": user or frappe.session.user, "status": "Active"},
		["name", "employee_name", "department", "designation"],
		as_dict=True,
	)


@frappe.whitelist()
def get_logged_in_employee():
	return get_employee_for_user()
