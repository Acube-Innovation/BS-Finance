# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, fmt_money

from a3_finance.utils.imprest import (
	get_logged_in_employee,
	get_position,
	get_schedule_for_date,
	update_schedule_position,
)


class CashPurchaseIndent(Document):
	def validate(self):
		self.set_defaults()
		self.total_cost = sum(flt(item.approx_cost) for item in self.items)
		if flt(self.total_cost) <= 0:
			frappe.throw("Total App. Cost must be greater than zero")
		self.validate_against_schedule()

	def set_defaults(self):
		"""The indent asks for neither the schedule nor who is raising it: both follow from context."""
		if not self.imprest_schedule:
			self.imprest_schedule = get_schedule_for_date(self.posting_date)
		if not self.requested_by:
			employee = get_logged_in_employee()
			if not employee:
				frappe.throw(
					f"No active employee is linked to {frappe.session.user}, "
					f"so Requested By cannot be filled in automatically"
				)
			self.requested_by = employee.name
			# fetch_from only runs for a value the client set, so fill the name here too
			self.requested_by_name = employee.employee_name
			if not self.department:
				self.department = employee.department

	def validate_against_schedule(self):
		position = get_position(self.imprest_schedule, exclude_indent=self.name)
		if flt(self.total_cost) > position["available"]:
			frappe.throw(
				f"Imprest {self.imprest_schedule} has "
				f"{fmt_money(position['available'], currency='INR')} available "
				f"({fmt_money(position['imprest_amount'], currency='INR')} sanctioned, "
				f"{fmt_money(position['spent'], currency='INR')} spent, "
				f"{fmt_money(position['recouped'], currency='INR')} recouped). "
				f"This indent of {fmt_money(self.total_cost, currency='INR')} exceeds it."
			)

	def on_submit(self):
		update_schedule_position(self.imprest_schedule)

	def on_cancel(self):
		update_schedule_position(self.imprest_schedule)
