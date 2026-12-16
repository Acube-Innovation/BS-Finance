# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from a3_finance.utils.imprest import get_balance


class ImprestTopUpRequest(Document):
	def validate(self):
		balance = get_balance(self.imprest_schedule, self.department, self.quarter)
		self.allocated_amount = balance["allocated"]
		self.spent_amount = balance["spent"]
		self.balance_amount = balance["balance"]
		if not flt(self.requested_amount):
			self.requested_amount = self.spent_amount
		if flt(self.requested_amount) <= 0:
			frappe.throw("Nothing has been spent in this quarter, so there is nothing to top up")
