// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.ui.form.on("Imprest Statement", {
	setup(frm) {
		// only approved indents of this schedule, and never one already fully claimed
		frm.set_query("cash_purchase_indent", "indents", () => ({
			filters: { imprest_schedule: frm.doc.imprest_schedule, docstatus: 1 },
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;
		if (frm.doc.journal_entry) {
			frm.add_custom_button(__("Top Up Journal Entry"), () =>
				frappe.set_route("Form", "Journal Entry", frm.doc.journal_entry)
			, __("View"));
			return;
		}
		frm.add_custom_button(__("Top Up Journal Entry"), () => make_journal_entry(frm)).addClass(
			"btn-primary"
		);
	},

	get_indent_items(frm) {
		frm.call("get_indent_items").then((r) => {
			frm.refresh_field("items");
			set_totals(frm);
			if (!r.message) {
				frappe.msgprint(__("Nothing left to fetch — every line is already on a statement."));
			} else {
				frappe.show_alert(__("{0} line(s) fetched", [r.message]));
			}
		});
	},

	balance_bf: set_totals,
	recoupment_made: set_totals,
	items_remove: set_totals,
});

frappe.ui.form.on("Imprest Statement Item", {
	actual_amount: set_totals,
});

function set_totals(frm) {
	const actual = (frm.doc.items || []).reduce((sum, row) => sum + flt(row.actual_amount), 0);
	frm.set_value("total_estimated", (frm.doc.items || []).reduce((s, r) => s + flt(r.estimated_amount), 0));
	frm.set_value("total_expenditure", actual);
	frm.set_value("cash_in_hand", flt(frm.doc.balance_bf) + flt(frm.doc.recoupment_made) - actual);
}

// accounts choose the debit and credit accounts themselves; the amount and reference are filled in
function make_journal_entry(frm) {
	frappe.call({
		method: "a3_finance.utils.imprest.check_budget_for_topup",
		args: { statement: frm.doc.name },
		callback(r) {
			if (!r.message) return;
			frappe.model.with_doctype("Journal Entry", () => {
				const je = frappe.model.get_new_doc("Journal Entry");
				je.voucher_type = "Journal Entry";
				je.company = frm.doc.company;
				je.posting_date = frappe.datetime.get_today();
				je.custom_imprest_statement = frm.doc.name;
				je.user_remark = __("Imprest recoupment against {0}", [frm.doc.name]);
				const debit = frappe.model.add_child(je, "Journal Entry Account", "accounts");
				debit.debit_in_account_currency = frm.doc.total_expenditure;
				const credit = frappe.model.add_child(je, "Journal Entry Account", "accounts");
				credit.credit_in_account_currency = frm.doc.total_expenditure;
				frappe.set_route("Form", "Journal Entry", je.name);
			});
		},
	});
}
