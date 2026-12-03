// Salary Slip list: cancelled slips are listed only when "Show Cancelled" (next to the standard filters) is ticked.
// It is unticked when the list is opened. The rule is applied to the list, its count and the sidebar counts, not
// added as a filter (so it is not saved in the URL or the user's list settings); a filter of the user's own on
// docstatus or on Status = Cancelled is left to work as it is.
(() => {
	const settings = (frappe.listview_settings["Salary Slip"] = frappe.listview_settings["Salary Slip"] || {});
	const hrms_onload = settings.onload;

	settings.onload = function (listview) {
		if (hrms_onload) hrms_onload.apply(this, arguments);
		a3_setup_show_cancelled(listview);
	};

	function a3_setup_show_cancelled(listview) {
		if (listview.__a3_show_cancelled_field) return;
		listview.__a3_show_cancelled = 0;
		listview.__a3_show_cancelled_field = listview.page.add_field(
			{
				fieldtype: "Check",
				fieldname: "a3_show_cancelled",
				label: __("Show Cancelled"),
				change() {
					listview.__a3_show_cancelled = this.get_value() ? 1 : 0;
					listview.start = 0;
					listview.refresh();
				},
			},
			listview.filter_area && listview.filter_area.standard_filters_wrapper
		);
		// every field in page.fields_dict is sent as a standard filter (FilterArea.get_standard_filters)
		delete listview.page.fields_dict.a3_show_cancelled;

		const base_filters = listview.get_filters_for_args.bind(listview);
		listview.get_filters_for_args = function () {
			const filters = base_filters();
			if (listview.__a3_show_cancelled || listview.__a3_in_url || asks_for_cancelled(filters)) {
				return filters;
			}
			return filters.concat([[listview.doctype, "docstatus", "!=", 2]]);
		};

		// the page URL (and a switch to another view) keeps the user's own filters only
		const base_search_params = listview.get_search_params.bind(listview);
		listview.get_search_params = function () {
			listview.__a3_in_url = true;
			try {
				return base_search_params();
			} finally {
				listview.__a3_in_url = false;
			}
		};
	}

	function asks_for_cancelled(filters) {
		return filters.some(
			([, fieldname, , value]) =>
				fieldname === "docstatus" ||
				(fieldname === "status" && [].concat(value == null ? [] : value).join(",").includes("Cancelled"))
		);
	}
})();
