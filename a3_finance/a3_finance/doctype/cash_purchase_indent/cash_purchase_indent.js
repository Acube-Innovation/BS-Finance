// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.ui.form.on("Cash Purchase Indent", {
	onload(frm) {
		if (!frm.is_new()) return;
		set_schedule(frm);
		if (!frm.doc.requested_by) {
			frappe.call({
				method: "a3_finance.utils.imprest.get_logged_in_employee",
				callback(r) {
					if (!r.message) {
						frappe.msgprint(
							__("No active employee is linked to your user, so Requested By cannot be filled in.")
						);
						return;
					}
					frm.set_value("requested_by", r.message.name);
					if (!frm.doc.department) frm.set_value("department", r.message.department);
				},
			});
		}
	},

	// a schedule runs per financial year, so the date decides which pot this draws on
	posting_date: set_schedule,

	items_remove: set_total,

	check_balance(frm) {
		if (!frm.doc.imprest_schedule) {
			frappe.msgprint(__("Set the date first so the imprest schedule can be resolved"));
			return;
		}
		frappe.call({
			method: "a3_finance.utils.imprest.get_position",
			args: {
				schedule: frm.doc.imprest_schedule,
				exclude_indent: frm.is_new() ? null : frm.doc.name,
			},
			callback(r) {
				const p = r.message;
				if (!p) return;
				frappe.msgprint({
					title: __("Imprest Position"),
					message: `${__("Sanctioned")}: ${format_currency(p.imprest_amount)}<br>
						${__("Spent")}: ${format_currency(p.spent)}<br>
						${__("Recouped")}: ${format_currency(p.recouped)}<br>
						<b>${__("Available")}: ${format_currency(p.available)}</b><br><br>
						${__("Budget balance")}: ${format_currency(p.budget_balance)}`,
				});
			},
		});
	},
});

frappe.ui.form.on("Cash Purchase Indent Item", {
	approx_cost: set_total,
});

function set_schedule(frm) {
	if (!frm.doc.posting_date || frm.doc.docstatus !== 0) return;
	frappe.call({
		method: "a3_finance.utils.imprest.get_schedule_for_date",
		args: { date: frm.doc.posting_date },
		callback(r) {
			if (r.message) frm.set_value("imprest_schedule", r.message);
		},
	});
}

function set_total(frm) {
	frm.set_value(
		"total_cost",
		(frm.doc.items || []).reduce((sum, row) => sum + flt(row.approx_cost), 0)
	);
}
