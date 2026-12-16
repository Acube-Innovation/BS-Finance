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

	get_top_up_requests(frm) {
		frm.call("get_top_up_requests").then((r) => {
			frm.refresh_field("allocations");
			frappe.show_alert(__("{0} top up request(s) added", [r.message || 0]));
		});
	},
});
