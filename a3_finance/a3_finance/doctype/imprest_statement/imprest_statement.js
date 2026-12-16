// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.ui.form.on("Imprest Statement", {
	get_transactions(frm) {
		frm.call("get_transactions").then((r) => {
			frm.refresh_field("items");
			frappe.show_alert(__("{0} transaction(s) fetched", [r.message || 0]));
		});
	},

	balance_bf: set_totals,
	recoupment_made: set_totals,
	items_remove: set_totals,
});

frappe.ui.form.on("Imprest Statement Item", {
	amount: set_totals,
});

function set_totals(frm) {
	const total = (frm.doc.items || []).reduce((sum, row) => sum + flt(row.amount), 0);
	frm.set_value("total_expenditure", total);
	frm.set_value("cash_in_hand", flt(frm.doc.balance_bf) + flt(frm.doc.recoupment_made) - total);
}
