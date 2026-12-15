# Copyright (c) 2026, Acube and Contributors
# See license.txt
"""General Ledger in a foreign currency: entries at their own amount in that currency.

bench --site batl run-tests --module a3_finance.tests.test_ledger_currency

Runs on the site's own submitted foreign-currency Purchase Invoices (skipped when there are none); the exchange rate
it adds is rolled back.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, getdate, today

from a3_finance.overrides.ledger_currency import apply, own_currency_amounts


def run_ledger(**filters):
	from erpnext.accounts.report.general_ledger import general_ledger

	report_filters = frappe._dict(
		categorize_by="Categorize by Voucher (Consolidated)",
		include_default_book_entries=1,
	)
	report_filters.update(filters)
	return general_ledger.execute(report_filters)[1]


def clear_rate_memo():
	from erpnext.accounts.report import utils

	getattr(utils, "__exchange_rates").clear()


class TestLedgerOwnCurrency(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		apply()
		cls.invoice = frappe.db.sql(
			"""
			select pi.name, pi.company, pi.supplier, pi.currency, pi.conversion_rate, pi.posting_date,
				pi.grand_total, pi.base_grand_total
			from `tabPurchase Invoice` pi
			join `tabCompany` c on c.name = pi.company
			where pi.docstatus = 1 and pi.currency != c.default_currency and pi.grand_total > 0
				and pi.conversion_rate > 0
			order by pi.posting_date desc limit 1
			""",
			as_dict=True,
		)

	def setUp(self):
		if not self.invoice:
			self.skipTest("no submitted foreign-currency Purchase Invoice on this site")
		self.pi = self.invoice[0]
		company_currency = frappe.get_cached_value("Company", self.pi.company, "default_currency")
		# a rate on the To Date other than the invoice's, as with the USD invoice booked at 86.75 against the
		# 85.5814 in Currency Exchange
		self.report_rate = flt(self.pi.conversion_rate) * 1.05
		frappe.get_doc(
			{
				"doctype": "Currency Exchange",
				"date": today(),
				"from_currency": self.pi.currency,
				"to_currency": company_currency,
				"exchange_rate": self.report_rate,
				"for_buying": 1,
				"for_selling": 1,
			}
		).insert(ignore_if_duplicate=True)
		clear_rate_memo()
		self.addCleanup(clear_rate_memo)

	def ledger(self, currency, to_date=None):
		"""The supplier's ledger of the invoice alone, in `currency`."""
		return run_ledger(
			company=self.pi.company,
			from_date=self.pi.posting_date,
			to_date=to_date or max(getdate(today()), getdate(self.pi.posting_date)),
			party_type="Supplier",
			party=[self.pi.supplier],
			voucher_no=self.pi.name,
			presentation_currency=currency,
		)

	def invoice_credit(self, rows):
		"""The invoice's credit to the supplier: the Closing row (an opening invoice is in the Opening row)."""
		closing = [r for r in rows if isinstance(r, dict) and "Closing" in (r.get("account") or "")]
		self.assertTrue(closing, "the ledger has no Closing row")
		return flt(closing[0].get("credit"), 2)

	def test_invoice_at_its_own_amount(self):
		self.assertAlmostEqual(self.invoice_credit(self.ledger(self.pi.currency)), flt(self.pi.grand_total, 2))

	def test_erpnext_converts_at_the_to_date_rate(self):
		"""The fix is what makes the difference: unwrapped, the invoice is converted at the To Date's rate."""
		from erpnext.accounts.report.general_ledger import general_ledger

		wrapped = general_ledger.convert_to_presentation_currency
		general_ledger.convert_to_presentation_currency = wrapped.__wrapped__
		try:
			credit = self.invoice_credit(self.ledger(self.pi.currency))
		finally:
			general_ledger.convert_to_presentation_currency = wrapped
		self.assertAlmostEqual(credit, flt(flt(self.pi.base_grand_total) / self.report_rate, 2))
		self.assertNotAlmostEqual(credit, flt(self.pi.grand_total, 2))

	def test_ledger_in_company_currency_unchanged(self):
		company_currency = frappe.get_cached_value("Company", self.pi.company, "default_currency")
		rows = self.ledger(company_currency, to_date=add_days(self.pi.posting_date, 1))
		self.assertAlmostEqual(self.invoice_credit(rows), flt(self.pi.base_grand_total, 2))


class TestOwnCurrencyAmounts(FrappeTestCase):
	def test_which_amount_an_entry_shows(self):
		entries = [
			# on a USD account: the account's own amount
			frappe._dict(
				account_currency="USD", debit=8675, credit=0, debit_in_account_currency=100, credit_in_account_currency=0
			),
			# a USD voucher on an INR account: the voucher's USD amount
			frappe._dict(
				account_currency="INR",
				debit=0,
				credit=8675,
				transaction_currency="USD",
				debit_in_transaction_currency=0,
				credit_in_transaction_currency=100,
			),
			# made in INR: converted as in ERPNext
			frappe._dict(
				account_currency="INR",
				debit=5000,
				credit=0,
				transaction_currency="INR",
				debit_in_transaction_currency=5000,
				credit_in_transaction_currency=0,
			),
			# a USD voucher without its USD amount (older data): converted as in ERPNext
			frappe._dict(
				account_currency="INR",
				debit=0,
				credit=8675,
				transaction_currency="USD",
				debit_in_transaction_currency=0,
				credit_in_transaction_currency=0,
			),
		]
		self.assertEqual(own_currency_amounts(entries, "USD"), [(100, 0), (0, 100), None, None])
