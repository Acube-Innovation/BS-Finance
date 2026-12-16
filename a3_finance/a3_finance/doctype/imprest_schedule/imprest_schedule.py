# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from a3_finance.utils.imprest import get_quarter_dates, update_schedule_balance


class ImprestSchedule(Document):
	def validate(self):
		for row in self.allocations:
			row.from_date, row.to_date = get_quarter_dates(self.fiscal_year, row.quarter)

	def on_update(self):
		for group in {(row.department, row.quarter) for row in self.allocations}:
			update_schedule_balance(self.name, *group)

	@frappe.whitelist()
	def get_top_up_requests(self):
		"""Each approved top up becomes an extra allocation row for its quarter, raising the balance again."""
		taken = {row.top_up_request for row in self.allocations if row.top_up_request}
		requests = frappe.get_all(
			"Imprest Top Up Request",
			filters={"imprest_schedule": self.name, "docstatus": 1, "name": ("not in", list(taken) or [""])},
			fields=["name", "department", "quarter", "requested_amount"],
		)
		for request in requests:
			self.append(
				"allocations",
				{
					"department": request.department,
					"quarter": request.quarter,
					"imprest_amount": request.requested_amount,
					"top_up_request": request.name,
				},
			)
		return len(requests)
