// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.ui.form.on("Cash Purchase Indent", {
	items_remove: set_total,

	check_balance(frm) {
		if (!frm.doc.imprest_schedule || !frm.doc.department || !frm.doc.posting_date) {
			frappe.msgprint(__("Set imprest schedule, division / section and date first"));
			return;
		}
		frappe.call({
			method: "a3_finance.utils.imprest.get_balance",
			args: {
				schedule: frm.doc.imprest_schedule,
				department: frm.doc.department,
				quarter: frm.doc.quarter,
				date: frm.doc.posting_date,
				exclude: frm.doc.is_new() ? null : frm.doc.name,
			},
			callback(r) {
				const b = r.message;
				if (!b || !b.rows) {
					frappe.msgprint(__("No allocation found for this department and quarter"));
					return;
				}
				frappe.msgprint({
					title: __("{0} Imprest Balance", [b.quarter]),
					message: `${__("Allocated")}: ${format_currency(b.allocated)}<br>
						${__("Already committed")}: ${format_currency(b.spent)}<br>
						<b>${__("Balance")}: ${format_currency(b.balance)}</b>`,
				});
			},
		});
	},
});

frappe.ui.form.on("Cash Purchase Indent Item", {
	approx_cost: set_total,
});

function set_total(frm) {
	frm.set_value(
		"total_cost",
		(frm.doc.items || []).reduce((sum, row) => sum + flt(row.approx_cost), 0)
	);
}
