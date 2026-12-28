// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.ui.form.on("Imprest Schedule", {
	setup(frm) {
		frm.set_query("imprest_officer", () => ({
			filters: { designation: frm.doc.designation, status: "Active" },
		}));
	},

	designation(frm) {
		frm.set_value("imprest_officer", null);
	},

	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Update Budget"), () => update_budget(frm)).addClass("btn-primary");
		}
		frm.add_custom_button(__("Cash Purchase Indents"), () =>
			frappe.set_route("List", "Cash Purchase Indent", { imprest_schedule: frm.doc.name })
		, __("View"));
		frm.add_custom_button(__("Imprest Statements"), () =>
			frappe.set_route("List", "Imprest Statement", { imprest_schedule: frm.doc.name })
		, __("View"));
	},
});

function update_budget(frm) {
	frappe.prompt(
		[
			{
				fieldname: "current",
				label: __("Current Budget"),
				fieldtype: "Currency",
				default: frm.doc.budget,
				read_only: 1,
			},
			{
				fieldname: "recouped",
				label: __("Already Recouped"),
				fieldtype: "Currency",
				default: frm.doc.total_recouped,
				read_only: 1,
			},
			{
				fieldname: "new_budget",
				label: __("New Budget"),
				fieldtype: "Currency",
				reqd: 1,
				default: frm.doc.budget,
			},
			{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 },
		],
		(values) => {
			frm.call("update_budget", { new_budget: values.new_budget, reason: values.reason }).then((r) => {
				if (!r.message) return;
				frm.reload_doc();
				frappe.show_alert({
					message: __("Budget updated to {0}", [format_currency(r.message.budget)]),
					indicator: "green",
				});
			});
		},
		__("Update Imprest Budget"),
		__("Update")
	);
}
