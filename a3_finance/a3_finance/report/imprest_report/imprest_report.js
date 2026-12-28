// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.query_reports["Imprest Report"] = {
	filters: [
		{ fieldname: "fiscal_year", label: __("Financial Year"), fieldtype: "Link", options: "Fiscal Year",
		  default: frappe.defaults.get_user_default("fiscal_year") },
		{ fieldname: "imprest_schedule", label: __("Imprest Schedule"), fieldtype: "Link",
		  options: "Imprest Schedule" },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "show_indents", label: __("Show Indents"), fieldtype: "Check", default: 1 },
	],
};
