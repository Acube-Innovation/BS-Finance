// Copyright (c) 2026, Acube and contributors
// For license information, please see license.txt

// Capital items under consumable stores / expense heads and consumable items under the Capital Store / capital heads
frappe.query_reports["Capital Consumable Reclassification"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{
			fieldname: "from_date",
			label: __("From Date (blank: from the start)"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("To Date (stock held as on)"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group",
		},
		{
			fieldname: "item",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
		},
	],
};
