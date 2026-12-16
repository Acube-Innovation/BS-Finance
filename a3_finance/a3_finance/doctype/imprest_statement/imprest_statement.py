# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from a3_finance.utils.imprest import get_allocation_rows


class ImprestStatement(Document):
	def validate(self):
		self.total_expenditure = sum(flt(row.amount) for row in self.items)
		self.cash_in_hand = flt(self.balance_bf) + flt(self.recoupment_made) - flt(self.total_expenditure)
		self.allowable_recoupment = sum(
			flt(row.imprest_amount)
			for row in get_allocation_rows(self.imprest_schedule, self.department, self.quarter)
		)
		self.set_cumulative_expenditure()

	def set_cumulative_expenditure(self):
		earlier = frappe.get_all(
			"Imprest Statement",
			filters={
				"fiscal_year": self.fiscal_year,
				"department": self.department,
				"docstatus": 1,
				"name": ("!=", self.name),
			},
			fields=["sum(total_expenditure) as total"],
		)[0].total
		self.cumulative_expenditure = flt(earlier) + flt(self.total_expenditure)

	@frappe.whitelist()
	def get_transactions(self):
		"""One row per indent line, which is how the printed statement lists expenditure."""
		self.items = []
		indents = frappe.get_all(
			"Cash Purchase Indent",
			filters={
				"imprest_schedule": self.imprest_schedule,
				"department": self.department,
				"quarter": self.quarter,
				"docstatus": 1,
			},
			fields=["name", "posting_date", "purpose"],
			order_by="posting_date, name",
		)
		for indent in indents:
			for item in frappe.get_all(
				"Cash Purchase Indent Item",
				filters={"parent": indent.name},
				fields=["description", "qty", "approx_cost"],
				order_by="idx",
			):
				self.append(
					"items",
					{
						"bill_no": indent.name,
						"bill_date": indent.posting_date,
						"expenditure_details": item.description,
						"qty": item.qty and str(item.qty) or None,
						"amount": item.approx_cost,
						"remarks": indent.purpose,
						"cash_purchase_indent": indent.name,
					},
				)
		return len(self.items)
