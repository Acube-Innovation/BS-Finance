"""General Ledger in a foreign currency: an entry with an amount in that currency shows that amount.

BrahMos Accounts, "Foreign Currency Ledger Discrepancy": the ledger of a USD supplier, Currency USD, showed Purchase
Invoice PJ-G/295/12/2026-2027 (USD 10,26,252.00 at 86.75 = INR 8,90,27,361.00) as USD 10,40,265.30.

With a Currency picked that is not the account's own, ERPNext's General Ledger converts the INR amount of every entry
at one rate, the rate on the report's To Date (Currency Exchange, else the exchange-rate service):
convert_to_presentation_currency in erpnext/accounts/report/utils.py. A voucher booked at its own rate is shown at that
other rate - 8,90,27,361.00 / 85.5814 (the only USD rate in Currency Exchange, 31-03-2025) = 10,40,265.30 - so the
ledger does not show the voucher's amount, and the opening and closing balances move with the To Date.

Here, with a Currency picked (other than the company currency), an entry shows, in that currency:
    the account's own amount, when the account is in that currency (as ERPNext does when all the entries are on
        such accounts; here also when they are mixed with INR accounts);
    else the amount the voucher recorded in that currency (the entry's debit / credit in transaction currency), when
        the voucher was made in it - Purchase / Sales Invoices, Purchase Receipts, Payment Entries from or to a bank
        account in that currency ...: the invoice above shows USD 10,26,252.00;
    else - an entry made in INR only, such as a payment from an INR bank account or a Journal Entry - the INR amount
        converted as ERPNext does (at the rate on the To Date), as it has no amount in that currency.
Opening, totals and balances add up these amounts, as before.

apply() wraps the conversion once per process in the General Ledger and the Custom General Ledger reports only (the
Trial Balance and the financial statements translate balances at the closing rate, as before); it is called by the
before_request and before_job hooks, so it is in place for the reports, prepared reports and background exports.
"""

import frappe
from frappe.utils import flt

REPORT_MODULES = (
	"erpnext.accounts.report.general_ledger.general_ledger",
	"a3_finance.a3_finance.report.custom_general_ledger.custom_general_ledger",
)
CHUNK = 5000

_unavailable = set()


def apply():
	"""Wrap convert_to_presentation_currency (once) in each ledger report module. Should an update rename it, that
	report works as before and the error is logged once."""
	for module_name in REPORT_MODULES:
		if module_name in _unavailable:
			continue
		try:
			module = frappe.get_module(module_name)
			original = module.convert_to_presentation_currency
		except (ImportError, AttributeError):
			_unavailable.add(module_name)
			frappe.log_error(title=f"Ledger own-currency amounts not applied ({module_name} changed)")
			continue
		if getattr(original, "a3_own_currency", False):
			continue
		module.convert_to_presentation_currency = wrap(original)


def wrap(original):
	def convert_to_presentation_currency(gl_entries, currency_info, *args, **kwargs):
		currency = currency_info.get("presentation_currency")
		own = []
		if currency and currency != currency_info.get("company_currency"):
			own = own_currency_amounts(gl_entries, currency)
		converted = original(gl_entries, currency_info, *args, **kwargs)
		for entry, amounts in zip(converted, own):
			if amounts:
				entry["debit"], entry["credit"] = amounts
		return converted

	convert_to_presentation_currency.a3_own_currency = True
	convert_to_presentation_currency.__wrapped__ = original
	return convert_to_presentation_currency


def own_currency_amounts(gl_entries, currency):
	"""[(debit, credit) in `currency`, or None] for each entry, in order: the account's amounts when the account is
	in `currency`, else the voucher's amounts in `currency` when it was made in it, else None (converted as in
	ERPNext)."""
	in_transaction = {}
	to_fetch = [
		e.get("gl_entry")
		for e in gl_entries
		if e.get("account_currency") != currency and "transaction_currency" not in e and e.get("gl_entry")
	]
	if to_fetch:
		in_transaction = get_transaction_amounts(to_fetch, currency)

	amounts = []
	for e in gl_entries:
		if e.get("account_currency") == currency:
			amounts.append((flt(e.get("debit_in_account_currency")), flt(e.get("credit_in_account_currency"))))
			continue
		if "transaction_currency" in e:
			own = (
				(flt(e.get("debit_in_transaction_currency")), flt(e.get("credit_in_transaction_currency")))
				if e.get("transaction_currency") == currency
				else None
			)
		else:
			own = in_transaction.get(e.get("gl_entry"))
		# an entry without its amount in the currency (older data) is converted as in ERPNext
		if own and not (own[0] or own[1]) and (flt(e.get("debit")) or flt(e.get("credit"))):
			own = None
		amounts.append(own)
	return amounts


def get_transaction_amounts(names, currency):
	"""{GL Entry: (debit, credit) in transaction currency} for those of `names` made in `currency`."""
	amounts = {}
	for start in range(0, len(names), CHUNK):
		for name, debit, credit in frappe.db.sql(
			"""
			select name, debit_in_transaction_currency, credit_in_transaction_currency
			from `tabGL Entry`
			where name in %(names)s and transaction_currency = %(currency)s
			""",
			{"names": tuple(names[start : start + CHUNK]), "currency": currency},
		):
			amounts[name] = (flt(debit), flt(credit))
	return amounts
