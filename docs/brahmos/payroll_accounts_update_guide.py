"""Payroll and Accounts Updates (December 2026) – guide for the Finance team, with screenshots:

1. LIC Recovery and other recurring deductions after a month without pay
2. New employee – payroll days from the joining date
3. Income tax of a new employee
4. Journal Entry from Payroll Entry ("Value missing for Journal Entry: Series")
5. Bank Entry from Payroll Entry – its number
6. Salary Slip list – "Show Cancelled"

    python payroll_accounts_update_guide.py

The screenshots (desk pages of the local copy of the batl site) are in payroll_update_screenshots/ next to this
script. Run with a Python that has reportlab and Pillow (not the bench env).
"""

import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acube_pdf import (  # noqa: E402
	S,
	CondPageBreak,
	Doc,
	PageBreak,
	bullets,
	callout,
	image,
	mm,
	numbered,
	spacer,
	table,
)

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "payroll_update_screenshots")
OUT = os.path.join(HERE, "Payroll and Accounts Updates - Finance Team Guide.pdf")
COPY = "/home/acubeadmin/Downloads/BATL ERP - Payroll and Accounts Updates - Guide for the Finance Team.pdf"


def shot(name, caption, width_mm=None, max_height_mm=110):
	return image(os.path.join(SHOTS, name + ".png"), width_mm=width_mm, max_height_mm=max_height_mm,
		caption=caption)


def section(number, title):
	return [CondPageBreak(60 * mm), S.h1(f"{number}. {title}")]


def sub(title):
	return [CondPageBreak(35 * mm), S.h2(title)]


# --------------------------------------------------------------------------------------------------- at a glance
def at_a_glance():
	rows = [
		["Topic", "Before", "Now", "What you do"],
		["1. LIC Recovery and other recurring deductions",
			"A month without pay switched the LIC off, and it had to be switched on again by hand. A job on the 15th "
			"also switched on LICs that HR had stopped.",
			"That month's slip shows LIC 0; the LIC carries on by itself the next month. An LIC you stop stays "
			"stopped.",
			"Nothing each month. Check the four employees in 1.6 once."],
		["2. New employee – pay",
			"Paid for the full month (30 payroll days) unless the days were typed on the slip.",
			"Payroll Days are counted from the Date of Joining.",
			"Check Payroll Days on the first slip."],
		["3. New employee – income tax",
			"Too high in the first month, because it was worked out on a full month's pay.",
			"Right once the pay is right.",
			"Enter income from a previous employer, if any (3.4)."],
		["4. Journal Entry from Payroll Entry",
			"“Value missing for Journal Entry: Series”; the series had to be set again after every system update.",
			"The accrual and bank entries are made normally.",
			"Nothing."],
		["5. Bank Entry number",
			"Bank entries could get the wrong month in their number (B-JV/…/12/ for November).",
			"The month in the number is the month of the posting date.",
			"Nothing. Earlier numbers stay as they are (5.3)."],
		["6. Salary Slip list",
			"Cancelled slips were listed with the others.",
			"Cancelled slips are listed only when “Show Cancelled” is ticked.",
			"Tick it when you need them."],
	]
	return table(rows, [21, 28, 28, 23], font_size=8)


# ------------------------------------------------------------------------------------------------------------ LIC
def lic():
	flow = section(1, "LIC Recovery and other recurring deductions")
	flow += [
		S.p("LIC Recovery, PLI Recovery, Housing Loan, Voluntary PF and other deductions that repeat every month are "
			"set up as a recurring <b>Additional Salary</b> for the employee (Payroll ▸ Additional Salary)."),
	]
	flow += sub("1.1 What changed")
	flow += [
		table([
			["", "Before", "Now"],
			["A month without pay (full LOP, suspension, etc.)",
				"The LIC was switched off (Disabled ticked) and stayed off. Next month it was not deducted until "
				"someone switched it on again.",
				"The slip of that month shows LIC 0. The LIC record is not switched off, so next month it is "
				"deducted again."],
			["An LIC that HR stops on purpose (policy ended)",
				"A job on the 15th of every month switched every LIC and PLI back on, so it had to be stopped again "
				"before each payroll.",
				"It stays stopped. The job on the 15th has been removed."],
		], [22, 39, 39], font_size=8.5),
		spacer(2),
		callout("Example (an employee with LIC ₹5,422 and no pay in September and October): before, the LIC "
			"was switched off by the September payroll and had to be switched on again by hand in November. Now: "
			"September slip LIC 0, October slip LIC 0, November slip LIC ₹5,422 – with no change to the LIC "
			"record.", "note", title="Example"),
	]
	flow += sub("1.2 What happens in a month without pay")
	flow += [
		table([
			["Month", "Pay", "LIC on the salary slip", "LIC record (Additional Salary)"],
			["September", "No pay", "0", "Stays on"],
			["October", "No pay", "0", "Stays on"],
			["November", "Paid", "Deducted as usual", "Stays on"],
		], [18, 18, 32, 32]),
		spacer(2),
		S.p("While the slip of a month without pay is being worked out, the system holds the LIC back for that slip "
			"only. This is not visible on the LIC record and needs nothing from you."),
	]
	flow += sub("1.3 To stop an LIC deduction (policy ended, surrendered, etc.)")
	flow += [
		numbered([
			"Open <b>Payroll ▸ Additional Salary</b> and the employee's LIC Recovery record.",
			"Tick <b>Disabled</b> and click <b>Update</b>.",
			"From the next salary slip the LIC is not deducted. It stays stopped until you untick Disabled.",
		]),
		shot("additional_salary_lic", "A recurring LIC Recovery: Is Recurring ticked, From / To Date, Amount. "
			"Tick Disabled (marked) to stop it.", max_height_mm=100),
	]
	flow += sub("1.4 To start it again")
	flow += [
		numbered([
			"Open the LIC record, untick <b>Disabled</b> and click <b>Update</b>.",
			"Only <b>one</b> LIC record of an employee can be on for the same period. If the employee has an older "
			"and a newer record, switch on only one; the system refuses a second "
			"(“Additional Salary … already exist for Salary Component LIC Recovery”).",
			"Months missed while it was off are not recovered by themselves.",
		]),
	]
	flow += sub("1.5 To see which LICs are switched off")
	flow += [
		S.p("Additional Salary list ▸ filters <b>Salary Component = LIC Recovery</b> and <b>Disabled = Yes</b> "
			"(and Status = Submitted). Use PLI Recovery, Housing Loan, etc. for the others."),
		shot("additional_salary_list_off", "LIC Recovery records switched off: 147 (2 December 2026). Many are older "
			"records replaced by a newer one.", max_height_mm=70),
	]
	flow += sub("1.6 Please check once: employees with no LIC switched on")
	flow += [
		S.p("For these employees the old behaviour switched an LIC record off at least once, and today none of "
			"their LIC records is on, so no LIC is being deducted. Please confirm with each employee or the LIC "
			"schedule whether the LIC should continue."),
		table([
			["Employee", "LIC records (all switched off)", "Monthly LIC", "Last deducted"],
			["Ragini J N (22217)", "HR-ADS-25-11-00414, HR-ADS-25-12-02664", "₹1,027", "July 2026"],
			["Sunil Kumar M (13015)", "HR-ADS-25-11-00398, HR-ADS-25-12-02646", "₹308", "April 2026"],
			["Uma V (13020)", "HR-ADS-25-11-00432, HR-ADS-25-12-02556", "₹546", "September 2026"],
			["Jayadas S (22302)", "HR-ADS-25-11-00489", "₹651", "July 2025"],
		], [24, 40, 14, 22], right_cols=(2,)),
		spacer(2),
		bullets([
			"<b>LIC should continue:</b> switch on one record (1.4) and, if needed, recover the months missed.",
			"<b>LIC has ended:</b> nothing to do; it stays off.",
			"<b>Ragini J N:</b> LIC record HR-ADS-25-11-00414 was switched off by hand on 20 August, 25 September, "
			"24 October and 26 November, and switched on again each 15th by the job that has now been removed. The "
			"LIC of ₹1,027 has not been deducted from August to November (₹4,108).",
		]),
	]
	return flow


# -------------------------------------------------------------------------------------------------- new employee
def new_employee():
	flow = section(2, "New employee – payroll days from the joining date")
	flow += sub("2.1 How the month's pay is worked out")
	flow += [
		S.p("BATL pays on a 30-day month. Each earning is worked out from the slip's <b>Payroll Days</b> "
			"(tab <b>Payment Days</b>): for example <b>Basic Pay = Basic × Payroll Days ÷ 30</b>; HRA, DA and the "
			"allowances follow Basic. Payroll Days is 30 for a full month."),
		S.p("Before, Payroll Days was always 30 when a slip was made, so a new employee was paid for the whole "
			"month unless the days were typed on the slip by hand."),
	]
	flow += sub("2.2 The rule now")
	flow += [
		S.p("For a Worker or Officer who joins after the 1st of the month, the first slip takes the days from the "
			"<b>Date of Joining</b> to the 30th, both included:"),
		callout("Payroll Days = 30 − joining day + 1     (a joining on the 31st counts as the 30th)", "key",
			title="Rule"),
		table([
			["Date of Joining", "Payroll Days", "Basic paid (Basic ₹3,00,000)"],
			["1st of the month", "30 (full month)", "₹3,00,000"],
			["9th", "22", "₹2,20,000"],
			["19th", "12", "₹1,20,000"],
			["30th", "1", "₹10,000"],
			["31st", "1", "₹10,000"],
		], [30, 30, 40], right_cols=(1, 2)),
		spacer(2),
		S.small("The same in every month, February included, because the month is counted as 30 days. Apprentices "
			"have their own rule, which is unchanged."),
	]
	flow += sub("2.3 Steps for a new employee")
	flow += [
		numbered([
			"<b>Employee</b>: Date of Joining, Employment Type (Workers / Officers), Status <b>Active</b>.",
			"<b>Salary Structure Assignment</b>: From Date = the Date of Joining, Base = monthly Basic; submit.",
			"Make the slips as usual from the <b>Payroll Entry</b> (or one Salary Slip for the employee).",
			"Open the new employee's slip and check <b>Payment Days ▸ Payroll Days</b>, then the amounts in "
			"<b>Earnings &amp; Deductions</b>.",
		]),
		shot("slip_details", "Example: a test employee X (14500), Officer, Date of Joining 19 November 2026 – the "
			"November slip", max_height_mm=80),
		shot("slip_payment_days", "Payment Days tab: Payroll Days 12 (19 to 30 November)", max_height_mm=55),
		shot("slip_earnings_deductions", "Earnings & Deductions: Basic Pay ₹1,20,000 (Actual ₹3,00,000 × 12 ÷ 30), "
			"Income Tax ₹29,425 (section 3); LIC Recovery 0 as X has none", max_height_mm=95),
	]
	flow += sub("2.4 Changing the days by hand")
	flow += [
		bullets([
			"Type the number in <b>Payroll Days</b> and save. A number you type is kept when the slip is saved "
			"again or submitted.",
			"Slips made <b>before</b> this update still show 30 for a new employee. Delete the draft and make it "
			"again, or cancel and amend a submitted one (the amended slip takes the days from the joining date), or "
			"type the days.",
			"An employee who <b>leaves</b> in the middle of the month is not covered yet: type the Payroll Days on "
			"the last slip.",
			"Please check Dr. M. Arumugam (11548), who joined on 9 July 2026: the July slip was paid for 21 days; the "
			"rule gives 22.",
		]),
	]
	return flow


# ------------------------------------------------------------------------------------------------------------ tax
def tax():
	flow = section(3, "Income tax of a new employee")
	flow += [
		S.p("The tax was not wrong in itself: it is worked out from the month's pay. With 30 payroll days instead "
			"of 12, the new employee's first-month pay, and so the yearly income and the monthly tax, were too high. "
			"With the right payroll days the tax is right."),
	]
	flow += sub("3.1 How the monthly income tax (TDS) is worked out")
	flow += [
		numbered([
			"This month's taxable pay: the slip's gross pay (less LOP-hours deduction, ex-gratia and non-taxable "
			"earnings).",
			"Plus a full month's pay for each month left until March (Basic, DA, HRA and the allowances from the "
			"salary structure and the Payroll Master Setting).",
			"Plus the taxable pay of the earlier months of the year at BATL (none for a new employee).",
			"Plus ex-gratia, only for an employee who worked the whole previous year (not for a new employee), and "
			"the employee's “Additional Salary for Tax”, if any.",
			"Less the standard deduction of ₹75,000 = <b>taxable income</b>.",
			"Tax by the slabs (3.3), less marginal relief, plus 4% cess = <b>tax for the year</b>.",
			"Less the tax already deducted this year, divided by the months left including this one = "
			"<b>this month's Income Tax</b>.",
		]),
	]
	flow += sub("3.2 Example: employee X, joined 19 November 2026, Basic ₹3,00,000")
	flow += [
		table([
			["Step", "Amount"],
			["November pay (12 payroll days)", "₹1,62,168"],
			["December to March: 4 × full month ₹4,05,041", "₹16,20,164"],
			["Income for the year (slip: Gross Salary)", "₹17,82,332"],
			["Less standard deduction", "− ₹75,000"],
			["Taxable income", "₹17,07,332"],
			["Tax: 5% of 4–8 lakh ₹20,000 + 10% of 8–12 lakh ₹40,000 + 15% of 12–16 lakh ₹60,000 + 20% of "
				"₹1,07,332 ₹21,466", "₹1,41,466"],
			["Cess 4%", "₹5,659"],
			["Tax for the year (slip: Total Income Tax)", "₹1,47,125"],
			["November to March: 5 months → this month's Income Tax", "₹29,425"],
		], [78, 22], right_cols=(1,), bold_rows=(3, 5, 8, 9)),
		spacer(2),
		callout("With the old 30 days the same slip showed gross ₹4,04,568, income for the year ₹20,24,732, tax for "
			"the year ₹1,97,544 and Income Tax ₹39,509 for November – ₹10,084 too much.", "warn",
			title="Before the change"),
		shot("slip_income_tax", "Payroll Master Settings tab ▸ Income Tax Details (open the section): Gross Salary "
			"is the income for the year, Total Income Tax the tax for the year, Income Tax this month's deduction",
			max_height_mm=60),
	]
	flow += sub("3.3 Tax slabs used (Income Tax Slab “TDS Salary”, new regime)")
	flow += [
		table([
			["Taxable income", "Rate"],
			["Up to ₹4,00,000", "Nil"],
			["₹4,00,001 – ₹8,00,000", "5%"],
			["₹8,00,001 – ₹12,00,000", "10%"],
			["₹12,00,001 – ₹16,00,000", "15%"],
			["₹16,00,001 – ₹20,00,000", "20%"],
			["₹20,00,001 – ₹24,00,000", "25%"],
			["Above ₹24,00,000", "30%"],
		], [60, 40], right_cols=(1,)),
		spacer(2),
		S.small("Income up to ₹12,00,000 pays no tax (rebate), with marginal relief up to ₹12,75,000. Cess 4%."),
	]
	flow += sub("3.4 Points to know for a new employee")
	flow += [
		bullets([
			"<b>Income from a previous employer this year</b> is not known to the system. Enter it on the Employee "
			"in <b>Additional Salary for Tax</b>; it is added to the taxable income.",
			"<b>Tax already deducted by the previous employer</b> is not subtracted. Until this is added, set the "
			"month's tax by hand (next point) after working it out.",
			"<b>To set a month's tax by hand:</b> make an Additional Salary for the employee with Salary Component "
			"<b>Income Tax</b>, Payroll Date = the last day of the month, Amount = the tax. The slip of that month "
			"uses this amount.",
			"The tax is never more than what the month's pay can cover; anything short is spread over the "
			"following months.",
		]),
	]
	return flow


# ---------------------------------------------------------------------------------------------- journal entries
def journal_entry():
	flow = section(4, "Journal Entry from Payroll Entry – “Value missing for Journal Entry: Series”")
	flow += [
		shot("je_series_error", "What was seen: Make Bank Entry on Payroll Entry HR-PRUN-2026-00034", max_height_mm=60),
	]
	flow += sub("4.1 Why it happened")
	flow += [
		S.p("Every Journal Entry needs a <b>Series</b>. The Journal Entry series had been set so that the user must "
			"choose it each time. A person choosing in the form can do that, but the entries the system makes by "
			"itself – the payroll accrual entry when the salary slips are submitted, and the bank entry from "
			"<b>Make Bank Entry</b> – have no one to choose, so they stopped with this message."),
		S.p("The setting was put back by every system update, so a correction made by hand did not last: the November "
			"accrual entry JV/2026-2027/11/001 was made on 27 November in the morning, and the series was blank again "
			"that afternoon."),
	]
	flow += sub("4.2 Now")
	flow += [
		bullets([
			"The Journal Entry series is always <b>JV/.###./.MM./.FY.</b> and is filled in by itself, also after "
			"system updates.",
			"Journal Entry numbers still come from the numbering rules: JV/2026-2027/11/001 for a journal entry "
			"of November, B-JV/2026-2027/11/001 for a bank entry (section 5).",
			"Nothing to do. Please do not change the Journal Entry series in Document Naming Settings; if the "
			"message ever comes back, inform IT.",
		]),
	]
	return flow


def bank_entry():
	flow = section(5, "Bank Entry from Payroll Entry")
	flow += sub("5.1 Steps")
	flow += [
		numbered([
			"Open the submitted <b>Payroll Entry</b> of the month (its salary slips submitted).",
			"Click <b>Make Bank Entry</b>. The button is shown until a bank entry has been made for the payroll "
			"entry.",
			"The bank entry opens as a draft, numbered B-JV/&lt;year&gt;/&lt;month&gt;/&lt;number&gt;. Check the "
			"accounts and amounts, then send it through the approval as usual.",
		]),
		shot("payroll_entry_bank_button", "Payroll Entry (here October, HR-PRUN-2026-00033): Make Bank Entry",
			max_height_mm=60),
		shot("bank_entry_made", "The bank entry made from the November payroll entry: B-JV/2026-2027/11/001, Entry "
			"Type Bank Entry, Posting Date 27-11-2026 (the payroll entry's posting date)", max_height_mm=70),
	]
	flow += sub("5.2 The number")
	flow += [
		S.p("A bank entry is numbered <b>B-JV/&lt;financial year&gt;/&lt;month&gt;/&lt;number&gt;</b>, the month being "
			"the month of its <b>posting date</b>, from the numbering rule of that month (Document Naming Rule)."),
		S.p("The bank entry rules had their dates saved in a way the system read wrongly (01-12-2026 as 12 January), "
			"so the rules overlapped and a bank entry could take another month's number: the November payroll bank "
			"entry was going to be B-JV/2026-2027/12/004. The dates are corrected; each bank entry now takes its "
			"own month."),
		shot("naming_rule_november", "Numbering rule for November bank entries: Entry Type = Bank Entry and Posting "
			"Date from 2026-11-01 to 2026-11-30, prefix B-JV/.FY./11/", max_height_mm=78),
	]
	flow += sub("5.3 Bank entries already numbered with another month")
	flow += [
		S.p("These keep their numbers (a number cannot be changed once given). A <b>draft</b> can be deleted and "
			"made again to get the right number."),
		table([
			["Bank entry", "Posting date", "State"],
			["B-JV/2026-2027/05/003", "11-04-2026", "Submitted"],
			["B-JV/2026-2027/05/004", "11-04-2026", "Submitted"],
			["B-JV/2026-2027/05/005", "21-04-2026", "Submitted"],
			["B-JV/2026-2027/05/006", "28-04-2026", "Submitted"],
			["B-JV/2026-2027/05/007", "30-04-2026", "Draft"],
			["B-JV/2026-2027/12/001", "22-04-2026", "Submitted"],
			["B-JV/2026-2027/12/002", "20-11-2026", "Submitted"],
			["B-JV/2026-2027/12/003", "28-11-2026", "Draft"],
		], [40, 30, 30]),
		spacer(2),
		S.small("As on 2 December 2026."),
		callout("The bank entry numbering rules cover April 2026 to March 2027 only. Rules for April 2027 onwards must "
			"be added before then (IT can do this).", "warn"),
	]
	return flow


# ---------------------------------------------------------------------------------------------- show cancelled
def show_cancelled():
	flow = section(6, "Salary Slip list – “Show Cancelled”")
	flow += [
		S.p("The Salary Slip list has a <b>Show Cancelled</b> check box beside the filters."),
		bullets([
			"<b>Unticked</b> (every time the list is opened): cancelled slips are not listed, and the count at the "
			"top leaves them out.",
			"<b>Ticked</b>: cancelled slips are listed with the others.",
			"A filter <b>Status = Cancelled</b> still shows the cancelled slips, ticked or not.",
			"The Report view is not changed.",
		]),
		shot("slip_list_unticked", "Unticked: employee 11548 – 5 slips", max_height_mm=70),
		shot("slip_list_ticked", "Ticked: the cancelled July slip is listed too – 6 slips", max_height_mm=75),
	]
	return flow


def checklist():
	flow = section(7, "Checklist")
	flow += [
		table([
			["#", "Check", "Done"],
			["1", "Confirm the LIC of the four employees in 1.6 (switch on, or leave off).", ""],
			["2", "Ragini J N: decide on the LIC of August to November (₹4,108).", ""],
			["3", "On each new employee's first slip: Payroll Days from the Date of Joining (2.3).", ""],
			["4", "New employee with a previous employer this year: Additional Salary for Tax / tax by hand (3.4).", ""],
			["5", "Dr. M. Arumugam (11548), July 2026: 21 or 22 payroll days (2.4).", ""],
			["6", "Each payroll: Make Bank Entry, check the bank entry, send for approval (5.1).", ""],
			["7", "Draft bank entries B-JV/2026-2027/05/007 and 12/003: delete and make again, or keep (5.3).", ""],
		], [6, 80, 14], zebra=False),
	]
	return flow


def build():
	doc = Doc(OUT, title="Payroll and Accounts Updates – December 2026",
		short_title="Payroll and Accounts Updates – Finance Team Guide",
		audience_line="For the Finance team: Payroll and Accounts users of ERPNext (batl).")
	story = doc.cover(
		"Payroll and Accounts Updates",
		"LIC and other recurring deductions · New employees' pay and tax · Journal and Bank Entries from Payroll "
		"Entry · Show Cancelled in the Salary Slip list",
		details=[
			("Prepared for", "Finance &amp; Accounts team – Payroll and Accounts users"),
			("System", "ERPNext, site batl"),
			("Available", "Once IT has installed the December 2026 update on the server"),
		],
		key_message="Most of these changes work by themselves. Two need a one-time check by you: the LIC of four "
			"employees (1.6) and the first slip of each new employee (2.3).",
		contents=[
			"At a glance",
			"LIC Recovery and other recurring deductions",
			"New employee – payroll days from the joining date",
			"Income tax of a new employee",
			"Journal Entry from Payroll Entry – “Value missing for Journal Entry: Series”",
			"Bank Entry from Payroll Entry",
			"Salary Slip list – “Show Cancelled”",
			"Checklist",
		],
		note="Screenshots are from a copy of the batl site; employee X (14500) is a test employee.",
	)
	story += [S.h1("At a glance"), at_a_glance(), PageBreak()]
	story += lic() + new_employee() + tax() + journal_entry() + bank_entry() + show_cancelled() + checklist()
	doc.build(story)
	shutil.copyfile(OUT, COPY)
	print(OUT)
	print(COPY)


if __name__ == "__main__":
	build()
