// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.ui.form.on("Imprest Top Up Request", {
	imprest_schedule: fetch_spent,
	department: fetch_spent,
	quarter: fetch_spent,
});

function fetch_spent(frm) {
	if (!frm.doc.imprest_schedule || !frm.doc.department || !frm.doc.quarter) return;
	frappe.call({
		method: "a3_finance.utils.imprest.get_balance",
		args: {
			schedule: frm.doc.imprest_schedule,
			department: frm.doc.department,
			quarter: frm.doc.quarter,
		},
		callback(r) {
			if (!r.message) return;
			frm.set_value("allocated_amount", r.message.allocated);
			frm.set_value("spent_amount", r.message.spent);
			frm.set_value("balance_amount", r.message.balance);
			if (!frm.doc.requested_amount) frm.set_value("requested_amount", r.message.spent);
		},
	});
}
