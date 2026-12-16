# Copyright (c) 2026, Acube and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from a3_finance.utils.imprest import get_quarter, get_quarter_dates


class TestImprestSchedule(FrappeTestCase):
	def setUp(self):
		self.fiscal_year = frappe.db.get_value(
			"Fiscal Year", {"year_start_date": ("like", "%-04-01")}, "name", order_by="year_start_date desc"
		)
		if not self.fiscal_year:
			self.skipTest("no April-starting fiscal year on this site")
		self.start = frappe.db.get_value("Fiscal Year", self.fiscal_year, "year_start_date")

	def test_quarters_tile_the_fiscal_year(self):
		from_q1, _ = get_quarter_dates(self.fiscal_year, "Q1")
		_, to_q4 = get_quarter_dates(self.fiscal_year, "Q4")
		self.assertEqual(from_q1, self.start)
		self.assertEqual(
			to_q4, frappe.utils.getdate(frappe.db.get_value("Fiscal Year", self.fiscal_year, "year_end_date"))
		)

		previous_end = None
		for quarter in ("Q1", "Q2", "Q3", "Q4"):
			from_date, to_date = get_quarter_dates(self.fiscal_year, quarter)
			self.assertLess(from_date, to_date)
			if previous_end:
				self.assertEqual(from_date, frappe.utils.add_days(previous_end, 1))
			previous_end = to_date

	def test_get_quarter_maps_dates_back(self):
		year = frappe.utils.getdate(self.start).year
		self.assertEqual(get_quarter(self.fiscal_year, f"{year}-04-01"), "Q1")
		self.assertEqual(get_quarter(self.fiscal_year, f"{year}-09-30"), "Q2")
		self.assertEqual(get_quarter(self.fiscal_year, f"{year}-12-01"), "Q3")
		self.assertEqual(get_quarter(self.fiscal_year, f"{year + 1}-03-31"), "Q4")
		self.assertIsNone(get_quarter(self.fiscal_year, f"{year + 1}-04-01"))
