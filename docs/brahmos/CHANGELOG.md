# BrahMos ERPNext – Open Action Points: change log

Points from the "BrahMos ERPNext – Open Action Points" brief (13 November 2026) and the Reports & Observations
Tracker. All changes are in the `a3_finance` app. Tested on the local copy of the `batl` site (ERPNext / Frappe
15.90.1, India Compliance 15.25.6) on 18 November 2026.

To deploy: pull the app, then `bench --site <site> migrate` (runs the patch, syncs the workflow, workflow state,
property setter and report fixtures, and adds the workspace link), `bench --site <site> clear-cache`, and restart.

Tests: `bench --site <site> run-tests --module a3_finance.tests.test_finance_points` and
`--module a3_finance.tests.test_accounts_payable_ageing` (22 tests, all passing; they use the site's own data and
roll back).

## Point 3 – Ageing, Creditors (GRN Date; Excel export)

- "GRN Date" added to Ageing Based On in Accounts Payable and Accounts Payable Summary. An invoice ages from the
  posting date of its GRN (Purchase Receipt); with several GRNs, the latest; with none, the invoice posting date.
- Excel export sent as a real `.xlsx` download. Frappe's own response had a malformed Content-Disposition, so
  browsers saved a random name with no extension. Amounts are written as numbers, dates as dates, with a bold
  frozen header.
- Moved from a3_procurement to a3_finance on 18 November 2026.
- Files:
  - `overrides/accounts_payable_ageing.py`
  - `public/js/accounts_payable_ageing.js`
  - `overrides/report_export.py`
  - `hooks.py` (app_include_js, before_request, before_job, override_whitelisted_methods)
  - `tests/test_accounts_payable_ageing.py`
- Test result: 9 tests pass.

## Point 4 – Ageing, Debtors (Excel export)

- Root cause 1, permissions: Export of Accounts Receivable needs Export on Sales Invoice. Neither Accounts User nor
  Accounts Manager had it, so the Export menu was hidden.
- Root cause 2: the same download fault as point 3.
- Fix: patch `patches/v1_1/report_export_permission.py` switches Export on for:
  - Purchase Invoice and Sales Invoice: Accounts User and Accounts Manager
  - Item: Accounts User, Stock User and Stock Manager

  It only changes the Export flag on each role's existing level-0 row.
- Accounts Receivable and its Summary are laid out for Excel (`FORMATTED_REPORTS`).
- Test result: exports with and without Group by Customer pass; a real Accounts User can export.

## Point 5 – Ageing, Stock (Excel export)

- Root cause: Export needs Export on Item. Stock User, Stock Manager and Accounts User had none. The download fault
  from point 3 also applied.
- Fix: the same patch, plus the Excel layout. Every "Age (x - y)" and "Value (x - y)" bucket is written as a number.
- Stock Ageing remains a prepared report. The export reads the user's prepared result for the same filters.
- Test result: passes.

## Point 10 – Workflow, Purchase Invoice ("Illegal Document Status for Rejected")

- Root cause: the first state, "Prepared By", was marked as a submitted state, but a new invoice is a draft in it.
  "Reject" moved a draft to "Rejected", a cancelled state, and Frappe cannot cancel a draft.
  - It was marked submitted only because Frappe's Workflow form refuses a draft state that leads to a cancelled
    state ("Cannot cancel before submitting").
- Fix, in `fixtures/workflow.json` for the Purchase Invoice, Payment Entry and Journal Entry workflows:
  - "Prepared By" is now a draft state.
  - New draft state "Returned for Correction" (Accounts User may edit it); `fixtures/workflow_state.json` and hooks
    fixtures updated.
  - Reject on a draft goes to "Returned for Correction" (condition `doc.docstatus == 0`).
  - "Approve" from "Returned for Correction" submits to "Checked By".
  - Reject after approval goes to "Rejected", as before (condition `doc.docstatus == 1`).
- Legacy documents are left as they are; Reject is no longer offered on them:
  - submitted documents still in "Prepared By" (PI 146, of which 111 are opening entries; PE 5; JE 6)
  - drafts left in "Checked By" or "Verified By" (PI 53, PE 64, JE 2)
- Test result: full path tested for PI, PE and JE (reject draft → approve → reject → amend).

## Point 11 – Workflow, Payment Entry (errors after rejection and amendment)

- Root cause: Amend copied the state "Rejected" onto the new document. Frappe allows a new document only in the
  first state, hence "Workflow State transition not allowed from Prepared By to Rejected". "Rejected" is editable
  only by the Chief Finance Officer, so other users had no Save.
- Fix:
  - `overrides/workflow_amend.py` (doc_events "*" before_validate) puts a new amendment in the first state.
  - `public/js/workflow_amend.js` does the same in the form.
  - The point 10 workflow change applies to Payment Entry too.
  - Moved from a3_procurement to a3_finance.
- Test result: passes; an amended PE opens in "Prepared By" with Save.

## Point 26 – Cost Center ("Main - BATL")

- Finding: since 1 April 2026, 407 of 486 income/expense ledger lines (₹25.23 crore) carry "Main - BATL".
- Part A, `overrides/cost_center_mandatory.py`: an income or expense line entered by a user needs a Cost Center
  other than the company default.
  - Blocked: Purchase Invoice items, Sales Invoice items, Journal Entry lines, Payment Entry deductions, Stock Entry
    lines (Material Issue / Receipt), Expense Claim lines.
  - Warned only: Purchase Order and Material Request (they are created from Indents automatically).
  - Not checked: documents made by the system or by other documents (payroll, petty labour and ION journals, exchange
    gain/loss, revaluation, depreciation, imports, jobs) and returns.
- Part B: the Company default is kept. ERPNext uses it for exchange gain/loss and revaluation journals, payment
  reconciliation and advance journals, TDS rows, and a Payment Entry without a cost center; removing it would make
  those fail. The rule above removes it from user entry instead.
- Part C: new report "Cost Center Budget vs Actual"
  (`a3_finance/report/cost_center_budget_vs_actual`).
  - Cost Center → Account → Voucher tree: Annual Budget, Budget to Date (monthly distribution or twelfths, as
    ERPNext's budget check), Actual, Variance, Utilised % and Balance.
  - Each amount opens the General Ledger.
  - Linked on Accounting › Cost Center and Budgeting (`workspace_links.py`, after_migrate).
- Test result: rule and report tests pass; saving a JE on Main - BATL is refused with the row and account named.

## Point 27 – Trial Balance, group ledgers in bold

- `public/js/trial_balance_bold_groups.js` bolds every group account (a row other rows have as parent) on screen and
  in Print/PDF, by adjusting ERPNext's print row class; ledgers stay normal.
- The Excel export bolds group accounts (`Account.is_group`), the top-level heads and the total.
- Amount columns are sized to their largest number, so Excel shows no ###.
- Test result: passes; checked on screen, in the print template and in the exported file.

## Point 29 – TDS user guide

- `docs/brahmos/tds_in_erpnext.py` → "TDS in ERPNext - User Guide.pdf" (8 pages).
- Checked against ERPNext 15.90.1 / India Compliance 15.25.6. The differences found are listed in the guide; for
  example, India Compliance 15.27.1 or later carries the Income Tax Act 2025 codes and FY 2026-27 rates.

## Points 33 and 34 – MAT-STE-01139 (₹0.01 and amount vs Grand Total)

- Root cause: a 1-paisa rounding difference. Moving average 4,058.4375. 50 units left the source at
  ₹2,02,921.87 (₹4,05,843.75 − ₹2,02,921.88) and entered the target at 50 × 4,058.4375 = ₹2,02,921.875 →
  ₹2,02,921.88.
  - Both warehouses map to Stock In Hand, so the stock account moved by ₹0.01, balanced against the row's Difference
    Account. That account was Consumption of Tools & General Stores, from the Item Group default.
  - The screen showed the rate rounded to ₹4,058.44, so 50 × rate looked like ₹2,02,922.00. The stored amount and the
    Grand Total (₹2,02,921.88) are correct.
- Preventive fix:
  - `overrides/stock_entry_transfer.py` sets the Difference Account of transfer rows to the company's Stock
    Adjustment Account.
  - Stock Entry rates are shown to 4 decimals (property setters on basic_rate and valuation_rate).
- Same pattern found, not corrected (needs approval):
  - MAT-STE-00493 and MAT-STE-00902 (₹0.01 each, Repairs & Maintenance)
  - MAT-STE-01177: ₹13,580 to Stock Adjustment. This is a different cause: the target rate of ₹1,358 is half the
    source valuation of ₹2,716. It needs review.
- Test result: passes.

## Point 35 – Same item in two item groups

- `docs/brahmos/same_item_two_item_groups.py` → "Same Item in Two Item Groups - Options.pdf" (6 pages), covering:
  - Option 1: single item code
  - Option 2: Repack with Additional Costs
  - Option 3: subcontracting
  - a comparison and a decision guide

## Point 8 – Payment advice: the fix made permanent (found 18 November 2026)

- a3_finance exports its print formats as fixtures (`fixtures/print_format.json`), which are re-imported on every
  migrate after the module files are synced. The fixture still held the August 2025 copies of "Bank Payment Advice"
  and "Goods Receipt Note", so their fixes (12 November and 6 October 2026) were reverted on each migrate.
- Fix: the fixture entries were made identical to the fixed module JSON (`modified` 2026-11-18 12:00). Verified on
  batl after migrate: one line per invoice and a single Total on the payment advice.

## Also changed in a3_procurement

- `report/msme_ageing/msme_ageing.py`: MSME Ageing has its own GRN-date lookup. It used to import it from
  `a3_procurement.accounts_payable_ageing`, which moved to a3_finance.

## Shared

- `docs/brahmos/acube_pdf.py`: A4 reportlab layout for the client documents (Acube navy/teal, DejaVu Sans, cover,
  header, footer, page numbers).
- `docs/brahmos/finance_testing_guide.py` → "Finance Testing Guide.pdf" (44 pages): every tracker point (Sl 1 – 35) with
  your point, the action taken, how it was done, how to check it, and screenshots; plus an appendix of decisions.

## Payroll – EPF Wages of FTC employees follow the wage ceiling (18 November 2026)

- Raised by Finance on the November-2026 ECR. With a Statutory Wage Ceiling of 25,000, the FTC employees (schemes
  EPS-1250 ER-550 and EPS-0 ER-1800) showed EPF Wages 15,000 while their PF was worked out on 25,000 (EPS 2,083 +
  ER 917, or ER 3,000).
- `a3_finance/doctype/pf_detailed_log/pf_detailed_log.py`: the EPF Wages of these two schemes are capped at the
  month's ceiling, not at a fixed 15,000. The 1.16% additional EPS stays on the wages above 15,000.
- Tests: `tests/test_pf_wage_ceiling.py` (2 tests pass; ceilings 15,000 and 25,000).
- After deploying, re-save the November-2026 PF Detailed Logs (payroll_month "11", payroll_year "2026").
- The Payroll Guide (3 / 11 November) still says EPF Wages stay at 15,000 at most for these schemes; to be
  corrected.

## Payment Entry print formats – hard-coded text replaced by document data (25 November 2026)

- Bank Receipt
  - "Received with thanks from" is the party of the payment, with its address: the Customer Address on the
    payment, else the party's primary address. It was fixed text for BrahMos Aerospace Pvt Ltd, Hyderabad.
  - Remarks print the payment's Remarks field. They were a fixed sentence about BAPL, Hyderabad.
- Cash Payment Voucher
  - Account is the party (or, with no party, the account paid to). It was always "Labour Charges".
  - "On Account of" prints the Remarks field. It was a fixed sentence about casual labourers.
- Petty Cash Receipt Voucher
  - The ledgers are taken from the Sales Invoice the receipt is allocated to: its income account, each tax with its
    rate, and round off. Each is the receipt's share of the invoice. An advance or on-account amount is shown
    against the party.
  - Before, every receipt was split as total ÷ 1.19 into CGST 9%, SGST 9% and TCS 1%. That was wrong for
    RT/2026-2027/11/002, whose invoice has CGST 6% and SGST 6% and no TCS.
- Bank Payment Advice
  - "Ref :" is the payment number, as before.
  - The invoice table (a3_finance.payment_entry_print.get_payment_advice_lines):
    - Your Invoice is the supplier's invoice number (Supplier Invoice No of the Purchase Invoice; the invoice
      number when it has none), and Date the supplier's invoice date.
    - Invoice/Bill Amount is the invoice's value before deductions; Deductions what was deducted on the invoice
      (e.g. TDS) and Reasons its ledgers. Before, Deductions was always 0.00 and Reasons empty: the format read
      fields the payment's invoice rows do not have.
    - Deductions made in the payment itself (its Deductions table, e.g. LD) are listed as their own lines; the
      Amount paid total is the amount of the cheque.
    - Long tables: the column headings repeat on each page and a row is not split between pages.
  - The bank branch comes from the Bank Account's Branch Address. While that is empty, the old text is kept.
  - The closing line is the company name.
- Bank Receipt, Cash Payment Voucher and Petty Cash Receipt Voucher
  - The company address at the top is the company's primary address.
  - Before, the first address linked to the company was taken: "Jaya Springs-Billing", a supplier address
    (Coimbatore) that is linked to the company by mistake.
- NEFT (a3_procurement, `neft_print.py`): the date on the form is the day it is printed, not the posting date.
- Files:
  - `payment_entry_print.py` (Jinja methods `get_payment_party`, `get_receipt_breakup`)
  - `hooks.py` (jinja)
  - the four print formats, in both their module JSON and `fixtures/print_format.json`
- To deploy: `bench --site <site> migrate`, then clear-cache and restart.

## Salary Slip – one row per component (CEA arrear, 27 November 2026)

- Raised on the November-2026 slip of 13397: Children Education Allowance showed twice, 800 (the month's, from the
  salary structure) and 4,000 (the CEA arrear), each with its own YTD, and the pay slip's Amount column counted the
  month's 800 twice.
- Cause: the CEA arrear (`doc_events/cea_arrear.py`) is an Additional Salary that does not overwrite the structure
  amount, and HRMS puts such an Additional Salary in a row of its own.
- Fix: `overrides/salary_slip_rows.py` (`merge_same_component_rows`), the last Salary Slip validate and before_save
  hook: the rows of a component are made one row (Amount, default / additional amounts and YTD added up) and the pay
  slip's actual amounts set again. Gross and net pay do not change; the income tax is still worked out with the
  arrear on its own (HRMS recalculates the rows before the merge).
- Tested on a copy of 13397's November slip (rolled back): one row of 4,800, YTD 6,400; Amount-column total 73,490
  instead of 74,290; gross 75,792 and net 68,447 unchanged; stable on save and submit.
- Slips already made for the month: save the draft again (or cancel and amend a submitted one) to merge its rows.

## Recurring Additional Salaries (LIC / PLI) after a no-pay month (3 December 2026)

- Raised: when an employee has no pay for a month, LIC Recovery (and similar recurring deductions) was switched
  off and had to be switched on again by hand. Example: Jayaraj MK (13143), no pay in September and October 2026;
  his LIC (HR-ADS-25-12-02558) was switched off by those payrolls and switched on by hand on 26 November.
- Already fixed in the code since 3 November 2026 (`overrides/salary_slip.py`): `validate_additional_salaries` sets
  the rows to 0 on the no-pay slip and switches the Additional Salary off only while that slip is worked out;
  `reenable_additional_salaries` (on_update, and on_submit via `reactivate_add_sal`) switches it on again when the
  slip is saved. The September and October payrolls ran on the earlier code, which left it switched off.
- Tested on 13143's October slip (no pay, rolled back): LIC row 0, the Additional Salary still on after save and
  submit; his November slip then deducts LIC 5,422 again.
- Stopped: the 15th-of-month job `additional_salary.reactivate_disabled_add_salaries` (hooks.py
  `scheduler_events`). It switched on every disabled LIC / PLI Recovery, including the ones HR had stopped on
  purpose, and failed each month after the first one or two (HRMS refuses to switch one on while the employee has
  another LIC on for the same period). Example: Ragini J N (22217), HR-ADS-25-11-00414, switched off by HR on
  20 Aug, 25 Sep, 24 Oct and 26 Nov, and switched on again by the job on 15 Sep, 15 Oct and 15 Nov.
- To deploy: `bench --site <site> migrate` (removes the scheduled job), clear-cache and restart.

## Salary Slip – payroll days of a new employee from the joining date (3 December 2026)

- Raised: employee X (14500), joined 19 November 2026; the November slip took a full month (payroll days 30,
  Basic 3,00,000) and so too much income tax (39,509 for the month).
- Cause: the salary structure pays on `custom_payroll_days` (Basic = base x payroll days / 30), not on HRMS's
  payment days. The field has a default of 30 and nothing set it from the joining date, so a new employee was paid
  the full month unless HR typed the days by hand (X's first slip: 12; Dr. M. Arumugam, 11548, July: 21).
- Fix (`overrides/salary_slip.py`, `get_joining_month_payroll_days`, used in `pull_values_from_payroll_master`):
  when a Workers / Officers slip is made or amended with payroll days 30 (the default) and the employee joined
  after the 1st of the slip's month, the payroll days are the days from the joining day to the 30th, both included,
  on the fixed 30-day month (joining on the 19th: 12; on the 31st: 1). HR can still change them on the slip; a
  value typed by hand is kept on later saves.
- Income tax: no change needed. It is worked out from the month's gross (plus a full month for each month left to
  March), so it is right once the payroll days are. X, November: payroll days 12, gross 1,62,168, projected income
  17,82,332, tax for the year 1,47,125, this month 29,425 (was 30 days, 4,04,568, 39,509).
- Tested (rolled back): X joined 19 Nov: 12 days, stable on save and submit, 11 typed by hand kept; joined 1 Nov:
  30; an existing employee (13143): 30, slip unchanged; 11548 joined 9 Jul: 22.
- Slips already made for a new employee: delete and make again, or cancel and amend (the amended slip takes the
  joining days), or type the payroll days on the slip.

## Journal Entry naming from Payroll Entry (3 December 2026)

- Raised: Payroll Entry HR-PRUN-2026-00034, Make Bank Entry failed with "Value missing for Journal Entry: Series"
  (`MandatoryError ... naming_series`); the series had to be set again by hand.
- Cause 1: the Journal Entry customization files of both apps (`a3_finance/custom/journal_entry.json`,
  `a3_procurement/custom/journal_entry.json`, sync_on_migrate) set the naming series options to a blank line plus
  `JV/.###./.MM./.FY.` and the default to blank ("user must always select"). Journal Entries the system makes
  (Payroll Entry accrual and bank entries) set no series, so they failed; every migrate put the blank default back
  (last on 27 November 15:51, after the November accrual entry JV/2026-2027/11/001 had been made).
  Fix: both files: options and default `JV/.###./.MM./.FY.` (the names still come from the Document Naming Rules).
- Cause 2: the Bank Entry naming rules (B-JV/.FY./MM/) had their date conditions saved as 01-12-2026, which Frappe
  reads month-first (12 January), so the rules overlapped and bank entries took a wrong month: the November payroll
  bank entry B-JV/2026-2027/12/004, April entries /05/ and /12/. Fix: patch
  `patches/v1_1/naming_rule_condition_dates.py` rewrites day-month-year values of naming rule conditions on date
  fields as 2026-12-01. Names already given are not changed.
- Also: `public/js/payroll_entry.js` called `frm.page.clear_custom_buttons()` (no such method) on submitted entries,
  an error on every refresh; the call is removed (Frappe clears custom buttons itself at each refresh).
- Tested (rolled back): Make Bank Entry on HR-PRUN-2026-00034 makes B-JV/2026-2027/11/001 with the series set;
  Bank Entry 15-04-2026: B-JV/.../04/, 02-12-2026: /12/, 31-01-2027: /01/; Journal Entry 27-11-2026: JV/.../11/.
- To deploy: `bench --site <site> migrate` (applies the series and runs the patch), clear-cache and restart.

## Salary Slip list – "Show Cancelled" (3 December 2026)

- Asked: cancelled salary slips are listed only when a "Show Cancelled" check box is ticked; unticked by default.
- `public/js/salary_slip_list.js` (hooks.py `doctype_list_js`), added to HRMS's Salary Slip list settings: a
  "Show Cancelled" check box beside the standard filters, unticked each time the list is opened. Unticked, the list,
  its count and the sidebar counts leave out cancelled slips (docstatus 2); ticked, they are included. It is not a
  filter, so it is not saved in the URL or the user's list settings; a filter of the user's own on Status =
  Cancelled (or on docstatus) still shows them.
- Tested in the browser on the local site: 7,518 of 7,526 slips unticked, 7,526 ticked (8 cancelled); employee
  11548: 5 slips unticked, 6 ticked with the cancelled one; Status = Cancelled filter unticked: 8; no script errors.
- To deploy: clear-cache (hooks.py changed) and restart.
