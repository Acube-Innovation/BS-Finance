# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from a3_finance.utils.imprest import (
	get_claimed_qty,
	get_employee_for_user,
	update_schedule_position,
)

# The signatory each approval step produces: the state a transition lands on, and the field stamped
# with the employee of whoever performed it. Mirrors the Imprest Statement Workflow.
SIGNATORY_ON_STATE = {
	"Verified & Forwarded to HOD": "verified_by",              # Imprest Verifier
	"HOD Approved & Forwarded to Accounts": "recommended_by",  # HOD
	"Accounts Verified & Forwarded to CFO": "fin_verification",  # Accounts User
	"CFO Approved & Forwarded to CGM": "finance_recommendation",  # CFO
	"CGM Approved & Forwarded to MD": "approval_recommendation",  # CGM
	"Approved": "approved_by",                                 # MD
}

# fetch_from only fires for a value the client set, so the paired name field is filled here too
SIGNATORY_NAME_FIELD = {
	"initiator": "initiator_name",
	"verified_by": "verified_b",
	"recommended_by": "recommended_b",
	"fin_verification": "finance_verification_by",
	"finance_recommendation": "finance_recommendation_by",
	"approval_recommendation": "approval_recommendation_by",
	"approved_by": "approved_b",
}


class ImprestStatement(Document):
	def validate(self):
		self.total_estimated = sum(flt(row.estimated_amount) for row in self.items)
		self.total_expenditure = sum(flt(row.actual_amount) for row in self.items)
		self.cash_in_hand = flt(self.balance_bf) + flt(self.recoupment_made) - flt(self.total_expenditure)
		self.allowable_recoupment = frappe.db.get_value(
			"Imprest Schedule", self.imprest_schedule, "imprest_amount"
		)
		self.stamp_signatories()
		self.set_printed_heading()
		self.validate_quantities()
		self.set_cumulative_expenditure()

	def stamp_signatories(self):
		"""Signatories are recorded, not typed: each is the person who actually performed that step."""
		if not self.initiator:
			self.set_signatory("initiator", get_employee_for_user(self.owner or frappe.session.user))

		previous = self.get_doc_before_save()
		if previous and previous.workflow_state == self.workflow_state:
			return
		field = SIGNATORY_ON_STATE.get(self.workflow_state)
		if field:
			# missing HR data must not block an approval, so an unlinked user just leaves it blank
			self.set_signatory(field, get_employee_for_user())

	def set_signatory(self, field, employee):
		if not employee:
			return
		self.set(field, employee.name)
		self.set(SIGNATORY_NAME_FIELD[field], employee.employee_name)

	def set_printed_heading(self):
		"""Defaults for the three values that only exist on the printed statement."""
		if not self.statement_no:
			last = frappe.get_all(
				"Imprest Statement",
				filters={"imprest_schedule": self.imprest_schedule, "docstatus": ("<", 2),
						 "name": ("!=", self.name)},
				fields=["max(statement_no) as no"],
			)[0].no
			self.statement_no = (last or 0) + 1
		if not self.department_title:
			self.department_title = frappe.db.get_value("Department", self.department, "department_name")
		if not self.cash_in_hand_date:
			self.cash_in_hand_date = self.statement_date

	def validate_quantities(self):
		"""An indent line may be split across statements, but never over-claimed in total."""
		claimed = get_claimed_qty([row.indent_item for row in self.items if row.indent_item], self.name)
		ordered = {
			row.name: flt(row.qty)
			for row in frappe.get_all(
				"Cash Purchase Indent Item",
				filters={"name": ("in", [r.indent_item for r in self.items if r.indent_item] or [""])},
				fields=["name", "qty"],
			)
		}
		for row in self.items:
			if flt(row.actual_qty) <= 0:
				frappe.throw(f"Row {row.idx}: Actual Qty must be greater than zero")
			if flt(row.actual_amount) <= 0:
				frappe.throw(f"Row {row.idx}: Actual Amount must be greater than zero")
			if not row.indent_item:
				continue
			available = flt(ordered.get(row.indent_item)) - flt(claimed.get(row.indent_item))
			if flt(row.actual_qty) > available:
				frappe.throw(
					f"Row {row.idx}: only {available} of {row.expenditure_details} is left unclaimed "
					f"on indent {row.cash_purchase_indent}, but {row.actual_qty} is entered"
				)

	def set_cumulative_expenditure(self):
		earlier = frappe.get_all(
			"Imprest Statement",
			filters={
				"fiscal_year": self.fiscal_year,
				"imprest_schedule": self.imprest_schedule,
				"docstatus": 1,
				"name": ("!=", self.name),
			},
			fields=["sum(total_expenditure) as total"],
		)[0].total
		self.cumulative_expenditure = flt(earlier) + flt(self.total_expenditure)

	@frappe.whitelist()
	def get_indent_items(self):
		"""Pull the outstanding lines of the chosen indents, skipping whatever a statement already claimed."""
		indents = [row.cash_purchase_indent for row in self.indents if row.cash_purchase_indent]
		if not indents:
			frappe.throw("Add at least one cash purchase indent first")

		lines = frappe.get_all(
			"Cash Purchase Indent Item",
			filters={"parent": ("in", indents)},
			fields=["name", "parent", "item_code", "description", "supplier", "qty", "uom", "approx_cost"],
			order_by="parent, idx",
		)
		claimed = get_claimed_qty([line.name for line in lines], self.name)
		already = {row.indent_item for row in self.items if row.indent_item}

		purposes = {
			d.name: d.purpose
			for d in frappe.get_all("Cash Purchase Indent", filters={"name": ("in", indents)}, fields=["name", "purpose"])
		}
		added = 0
		for line in lines:
			if line.name in already:
				continue
			remaining = flt(line.qty) - flt(claimed.get(line.name))
			if remaining <= 0:
				continue
			# value the part still outstanding, so a split line carries a fair estimate
			estimate = flt(line.approx_cost) * remaining / flt(line.qty) if flt(line.qty) else flt(line.approx_cost)
			self.append(
				"items",
				{
					"cash_purchase_indent": line.parent,
					"indent_item": line.name,
					"item_code": line.item_code,
					"expenditure_details": line.description,
					"supplier": line.supplier,
					"uom": line.uom,
					"estimated_qty": remaining,
					"estimated_amount": estimate,
					"actual_qty": remaining,
					"actual_amount": estimate,
					"remarks": purposes.get(line.parent),
				},
			)
			added += 1
		return added

	def on_submit(self):
		update_schedule_position(self.imprest_schedule)

	def on_cancel(self):
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1:
			frappe.throw(
				f"Cancel the top up journal entry {self.journal_entry} before cancelling this statement"
			)
		update_schedule_position(self.imprest_schedule)
