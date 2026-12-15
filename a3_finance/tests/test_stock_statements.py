# Copyright (c) 2026, Acube and Contributors
# See license.txt
"""Item Group Wise Stock, all warehouses (consolidated), and Capital Consumable Reclassification.

bench --site batl run-tests --module a3_finance.tests.test_stock_statements

Runs on the site's own stock ledger (skipped when it is empty); it changes nothing.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, getdate, today

from a3_finance.a3_finance.report.capital_consumable_reclassification import (
	capital_consumable_reclassification as reclass,
)
from a3_finance.a3_finance.report.item_group_wise_stock.item_group_wise_stock import execute as stock_statement


def company():
	return frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name")[0]


class StockTestCase(FrappeTestCase):
	def setUp(self):
		if not frappe.db.exists("Stock Ledger Entry", {"is_cancelled": 0}):
			self.skipTest("no stock ledger entries on this site")
		self.company = company()
		self.to_date = getdate(today())
		self.from_date = add_days(self.to_date, -120)

	def ledger(self, before=None, through=None):
		"""Stock ledger value of the company's warehouses before / through a date."""
		condition = "posting_date < %(date)s" if before else "posting_date <= %(date)s"
		return flt(
			frappe.db.sql(
				f"""select sum(stock_value_difference) from `tabStock Ledger Entry`
				where is_cancelled = 0 and company = %(company)s and {condition}""",
				{"company": self.company, "date": before or through},
			)[0][0]
		)


class TestConsolidatedStockStatement(StockTestCase):
	def run_statement(self, **extra):
		filters = frappe._dict(
			company=self.company, from_date=self.from_date, to_date=self.to_date, consolidated=1, **extra
		)
		return stock_statement(filters)[1]

	def row(self, rows, label):
		matches = [r for r in rows if r.get("indent") == 0 and (r.get("particulars") or "").startswith(label)]
		self.assertTrue(matches, f"no {label} row")
		return matches[0]

	def test_grand_total_is_the_whole_stock_ledger(self):
		total = self.row(self.run_statement(detail="Item Groups"), "Grand Total")
		self.assertAlmostEqual(flt(total["opening_value"], 2), flt(self.ledger(before=self.from_date), 2))
		self.assertAlmostEqual(flt(total["balance_value"], 2), flt(self.ledger(through=self.to_date), 2))
		self.assertAlmostEqual(
			flt(total["opening_value"] + total["in_value"] - total["out_value"], 2), flt(total["balance_value"], 2)
		)

	def test_books_and_difference(self):
		rows = self.run_statement(detail="Item Groups")
		total, books, diff = (self.row(rows, label) for label in ("Grand Total", "As per books", "Difference"))
		for field in ("opening_value", "balance_value"):
			self.assertAlmostEqual(flt(diff[field], 2), flt(total[field] - books[field], 2))

	def test_levels_of_detail(self):
		groups = self.run_statement(detail="Item Groups")
		items = self.run_statement(detail="Items")
		self.assertFalse([r for r in groups if r.get("indent", 0) >= 2])
		self.assertFalse([r for r in items if r.get("indent", 0) >= 3])
		self.assertAlmostEqual(
			flt(self.row(groups, "Grand Total")["balance_value"], 2),
			flt(self.row(items, "Grand Total")["balance_value"], 2),
		)


class TestCapitalConsumableReclassification(StockTestCase):
	def run_report(self):
		return reclass.execute(frappe._dict(company=self.company, to_date=self.to_date))[1]

	def items_under(self, root):
		lft, rgt = frappe.db.get_value("Item Group", root, ["lft", "rgt"]) or (0, 0)
		return set(
			frappe.db.sql_list(
				"""select i.name from `tabItem` i join `tabItem Group` ig on ig.name = i.item_group
				where ig.lft >= %s and ig.rgt <= %s""",
				(lft, rgt),
			)
		)

	def test_rows_are_of_the_right_class(self):
		rows = self.run_report()
		capital, consumable = self.items_under(reclass.CAPITAL), self.items_under(reclass.CONSUMABLE)
		for r in rows:
			self.assertIn(r["check"], reclass.CHECKS.values())
			expected = capital if r["check"].startswith("Capital") else consumable
			self.assertIn(r["item_code"], expected, r)

	def test_held_stock_is_in_the_wrong_store(self):
		rows = self.run_report()
		stores = reclass.get_store_classes(frappe._dict(company=self.company))
		for r in rows:
			if r["check"] == reclass.CHECKS["cap_held"]:
				self.assertEqual(stores[r["warehouse"]], "other", r)
			elif r["check"] == reclass.CHECKS["con_held"]:
				self.assertEqual(stores[r["warehouse"]], "capital", r)

	def test_held_value_matches_the_stock_ledger(self):
		rows = [r for r in self.run_report() if r["check"] == reclass.CHECKS["cap_held"]]
		for r in rows[:20]:
			value = frappe.db.sql(
				"""select sum(stock_value_difference) from `tabStock Ledger Entry`
				where is_cancelled = 0 and item_code = %s and warehouse = %s and posting_date <= %s""",
				(r["item_code"], r["warehouse"], self.to_date),
			)[0][0]
			self.assertAlmostEqual(flt(r["value"], 2), flt(value, 2))
