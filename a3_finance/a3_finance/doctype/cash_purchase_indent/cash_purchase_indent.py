# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, fmt_money

from a3_finance.utils.imprest import (
	get_allocation_rows,
	get_quarter,
	get_spent,
	update_schedule_balance,
)

CASH_PURCHASE_ITEM_LIMIT = 5000


class CashPurchaseIndent(Document):
	def validate(self):
		self.total_cost = sum(flt(item.approx_cost) for item in self.items)
		self.set_quarter()
		self.validate_item_limit()
		self.validate_against_schedule()

	def set_quarter(self):
		fiscal_year = frappe.db.get_value("Imprest Schedule", self.imprest_schedule, "fiscal_year")
		self.quarter = get_quarter(fiscal_year, self.posting_date)
		if not self.quarter:
			frappe.throw(
				f"{frappe.format(self.posting_date, 'Date')} falls outside financial year {fiscal_year} "
				f"of imprest schedule {self.imprest_schedule}"
			)

	def validate_item_limit(self):
		for item in self.items:
			if flt(item.approx_cost) > CASH_PURCHASE_ITEM_LIMIT:
				frappe.throw(
					f"Row {item.idx}: items costing more than "
					f"{fmt_money(CASH_PURCHASE_ITEM_LIMIT, currency='INR')} are not to be requested for cash purchase"
				)

	def validate_against_schedule(self):
		rows = get_allocation_rows(self.imprest_schedule, self.department, self.quarter)
		if not rows:
			frappe.throw(
				f"Imprest schedule {self.imprest_schedule} has no {self.quarter} allocation for {self.department}"
			)

		allocated = sum(flt(row.imprest_amount) for row in rows)
		# earlier indents of the same quarter count against the same allocation
		spent = get_spent(self.imprest_schedule, self.department, self.quarter, exclude=self.name)
		if spent + flt(self.total_cost) > allocated:
			frappe.throw(
				f"{self.quarter} imprest for {self.department} is "
				f"{fmt_money(allocated, currency='INR')}, of which "
				f"{fmt_money(spent, currency='INR')} is already committed. "
				f"This indent of {fmt_money(self.total_cost, currency='INR')} exceeds the balance of "
				f"{fmt_money(allocated - spent, currency='INR')}."
			)

	def on_submit(self):
		update_schedule_balance(self.imprest_schedule, self.department, self.quarter)

	def on_cancel(self):
		update_schedule_balance(self.imprest_schedule, self.department, self.quarter)
