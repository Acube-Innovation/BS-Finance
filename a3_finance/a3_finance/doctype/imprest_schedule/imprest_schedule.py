# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, fmt_money

from a3_finance.utils.imprest import get_recouped, update_schedule_position


class ImprestSchedule(Document):
	def validate(self):
		if flt(self.imprest_amount) <= 0:
			frappe.throw("Imprest Amount must be greater than zero")
		if flt(self.budget) < flt(self.imprest_amount):
			frappe.throw("Budget cannot be less than the Imprest Amount")

	def on_update(self):
		update_schedule_position(self.name)

	# the position keeps moving after submission, as indents and top up journals land
	on_update_after_submit = on_update
	on_submit = on_update
	on_cancel = on_update

	@frappe.whitelist()
	def update_budget(self, new_budget, reason=None):
		"""Extend (or correct) the year's recoupment ceiling, leaving a trail of who and why."""
		if self.docstatus == 2:
			frappe.throw("This imprest schedule is cancelled")
		new_budget = flt(new_budget)
		already = get_recouped(self.name)
		if new_budget < already:
			frappe.throw(
				f"{fmt_money(already, currency='INR')} has already been recouped, "
				f"so the budget cannot be set below that."
			)
		if new_budget < flt(self.imprest_amount):
			frappe.throw("Budget cannot be less than the Imprest Amount")

		old = flt(self.budget)
		if new_budget == old:
			frappe.throw("The budget is already " + fmt_money(old, currency="INR"))

		self.budget = new_budget
		self.save()
		self.add_comment(
			"Comment",
			f"Budget changed from {fmt_money(old, currency='INR')} to "
			f"{fmt_money(new_budget, currency='INR')}"
			+ (f" — {reason}" if reason else ""),
		)
		return {"budget": new_budget, "budget_balance": new_budget - already}
