// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

frappe.query_reports["Imprest Report"] = {
	filters: [
		{
			fieldname: "fiscal_year",
			label: __("Financial Year"),
			fieldtype: "Link",
			options: "Fiscal Year",
			reqd: 1,
			default: frappe.defaults.get_user_default("fiscal_year"),
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		},
		{
			fieldname: "quarter",
			label: __("Quarter"),
			fieldtype: "Select",
			options: ["", "Q1", "Q2", "Q3", "Q4"],
		},
		{
			fieldname: "show_indents",
			label: __("Show Indents"),
			fieldtype: "Check",
		},
	],
};
