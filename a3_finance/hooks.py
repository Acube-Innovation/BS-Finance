app_name = "a3_finance"
app_title = "A3 Finance"
app_publisher = "Acube"
app_description = "Finance System Managemnet"
app_email = "contact@acubeinnovations.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "a3_finance",
# 		"logo": "/assets/a3_finance/logo.png",
# 		"title": "A3 Finance",
# 		"route": "/a3_finance",
# 		"has_permission": "a3_finance.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/a3_finance/css/a3_finance.css"
# app_include_js = "/assets/a3_finance/js/asset_category_tree.js"
app_include_js = [
	# "GRN Date" in Ageing Based On of Accounts Payable / Accounts Payable Summary (tracker point 3)
	"/assets/a3_finance/js/accounts_payable_ageing.js",
	# an amendment starts at the first workflow state (Purchase Invoice, Payment Entry, Journal Entry; point 11)
	"/assets/a3_finance/js/workflow_amend.js",
	# Trial Balance: group accounts in bold on screen and in print (point 27)
	"/assets/a3_finance/js/trial_balance_bold_groups.js",
]

# include js, css files in header of web template
# web_include_css = "/assets/a3_finance/css/a3_finance.css"
# web_include_js = "/assets/a3_finance/js/a3_finance.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "a3_finance/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}



# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
fixtures = [
    {
        "doctype": "Document Naming Rule",
        "filters": [["document_type", "in", ["Supplier"]]]
    },
    {
        "doctype": "Print Format",
        "filters": [
            ["name", "in", [
                "Petty Cash Receipt",
                "Petty Cash Receipt Voucher",
                "Bank Payment Advice",
                "Bank Payment Voucher",
                "Credit Note Voucher",
                "Purchase Goods Voucher",
                "Cash Payment Voucher",
                "Purchase Service Voucher",
                "Bank Receipt Voucher",
                "Bank Receipt",
                "Goods Receipt Note"
            ]]
        ]
    },
    {
        "doctype": "Property Setter",
        "filters": [["doc_type", "in", ["Asset Category"]]]
    },
    {
        "doctype": "Property Setter",
        "filters": [["name", "=", "Salary Structure Assignment-income_tax_slab-allow_on_submit"]]
    },
    {
        # Stock Entry rates shown to 4 decimals, so quantity x rate = amount on screen (point 34)
        "doctype": "Property Setter",
        "filters": [["name", "in", [
            "Stock Entry Detail-basic_rate-precision",
            "Stock Entry Detail-valuation_rate-precision",
        ]]]
    },
    {
        "doctype": "Workspace",
        "filters": [["name", "in", ["PAYROLL ENTRIES"]]]
    },
    {
        "doctype": "Workflow State",
        "filters": [
            ["name", "in", [
                "Checked By",
                "Prepared By",
                "Verified By",
                "Authorized By",
                "Returned for Correction",
                # imprest approval chains
                "GM Approved & Forwarded to CMM",
                "Pending Imprest Verification",
                "Verified & Forwarded to HOD",
                "HOD Approved & Forwarded to Accounts",
                "Accounts Verified & Forwarded to CFO",
            ]]
        ]
    },
    {
        "doctype": "Workflow",
        "filters": [
            ["name", "in", [
                "Journal Entry",
                "Purchase Invoice",
                "Payment Entry",
                "Cash Purchase Indent Workflow",
                "Imprest Statement Workflow",
            ]]
        ]
    },
    {
        # roles the imprest approval chains need that the site did not already have
        "doctype": "Role",
        "filters": [["name", "in", [
            "Chief General Manager",
            "Imprest Initiator",
            "Imprest Verifier",
        ]]]
    },
    {
        "doctype": "Custom Field",
        "filters": [["name", "in", ["Journal Entry-custom_imprest_statement"]]]
    },
]

doctype_js = {
    # "Asset Category" : "public/js/asset_category.js",
    "Item" : "public/js/item.js",
    "Supplier" : "public/js/supplier.js",
    "Salary Slip" : "public/js/salary_slip.js",
    "Payroll Entry" : "public/js/payroll_entry.js",
    "Asset Physical Verification": "public/js/asset_physical_verification.js",
    "Employee": "public/js/employee.js",
    "Purchase Order": "public/js/purchase_order.js",
    "Purchase Invoice": "public/js/purchase_invoice.js",
    "Purchase Receipt": "public/js/purchase_receipt.js",
    "Journal Entry": "public/js/journal_entry.js"
    }
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# Salary Slip list: cancelled slips only with "Show Cancelled" ticked
doctype_list_js = {"Salary Slip": "public/js/salary_slip_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "a3_finance/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------
treeviews = ["Asset Category"]
# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		# Payment Entry print formats
		"a3_finance.payment_entry_print.get_payment_party",
		"a3_finance.payment_entry_print.get_receipt_breakup",
		"a3_finance.payment_entry_print.get_payment_advice_lines",
	],
}

# Installation
# ------------

# before_install = "a3_finance.install.before_install"
# after_install = "a3_finance.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "a3_finance.uninstall.before_uninstall"
# after_uninstall = "a3_finance.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "a3_finance.utils.before_app_install"
# after_app_install = "a3_finance.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "a3_finance.utils.before_app_uninstall"
# after_app_uninstall = "a3_finance.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "a3_finance.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }




override_doctype_class = {
    "Payroll Entry": "a3_finance.a3_finance.doc_events.payroll_entry.CustomPayrollEntry",
     "Purchase Receipt": "a3_finance.overrides.status_override.CustomPurchaseReceipt",


}
# scheduler_events = {
#     "daily": [
#         # "a3_finance.overrides.employee_updates.update_years_of_service_for_all_employees",
#         "a3_finance.overrides.account_validity.update_account_status",
#         "a3_finance.scheduler.update_employee_total_service.update_total_service_for_all_employees"
#     ],
#     "cron": {
#         "0 0 15 * *": [  # Run at midnight on 15th
#             "a3_finance.overrides.additional_salary.reactivate_disabled_add_salaries"
#         ]
#     }
# }





# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }
doc_events = {
    # an amendment starts at the first state of its workflow, not at the cancelled document's (Rejected ...)
    "*": {
        "before_validate": "a3_finance.overrides.workflow_amend.reset_amended_workflow_state",
    },
    "Salary Slip": {
        "validate": [
            "a3_finance.overrides.salary_slip.pull_values_from_payroll_master",
            "a3_finance.overrides.salary_slip.set_final_exgratia",
            "a3_finance.overrides.salary_slip.set_conveyance_allowance",
            "a3_finance.overrides.salary_slip.set_overtime_wages",
            "a3_finance.overrides.salary_slip.apprentice_working_days",
            "a3_finance.overrides.salary_slip.set_weekly_present_days_from_canteen",
            # "a3_finance.overrides.salary_slip.set_lop_summary",
            # "a3_finance.overrides.salary_slip.set_shoe_allowance_based_on_month",
            # "a3_finance.overrides.salary_slip.set_custom_payroll_days_for_suspended",
            "a3_finance.overrides.salary_slip.set_employee_reimbursement_wages",
            "a3_finance.overrides.salary_slip.set_lop_in_hours_deduction",
            "a3_finance.overrides.salary_slip.set_basic_pay",
            "a3_finance.overrides.salary_slip.set_medical_allowance_from_slabs",
            "a3_finance.overrides.salary_slip.calculate_exgratia",
            "a3_finance.overrides.salary_slip.set_actual_amounts",
            # "a3_finance.overrides.salary_slip.set_professional_tax",
            "a3_finance.overrides.salary_slip.set_pending_benevolent_fund",
            "a3_finance.overrides.salary_slip.final_calculation",
            "a3_finance.overrides.salary_slip.add_society_deduction",
            "a3_finance.overrides.salary_slip.set_subsistence_allowance",
            "a3_finance.overrides.salary_slip.validate_additional_salaries",
            "a3_finance.overrides.salary_slip.festival_advance_recovery_validate",
            "a3_finance.overrides.salary_slip.set_actual_amounts",
            "a3_finance.overrides.salary_slip.update_tax_on_salary_slip",
            "a3_finance.overrides.salary_slip.apply_society_deduction_cap",
            "a3_finance.overrides.salary_slip.set_professional_tax",
            "a3_finance.overrides.salary_slip.warn_yearly_components",
            # last: one row per component (an arrear Additional Salary is added to the month's row)
            "a3_finance.overrides.salary_slip_rows.merge_same_component_rows",
        
            # "a3_finance.overrides.salary_slip.calculate_cea"
            
            
        ],
        "before_save":["a3_finance.overrides.salary_slip.set_professional_tax",
                        # "a3_finance.overrides.salary_slip.apply_society_deduction_cap",
                        # "a3_finance.overrides.salary_slip.add_society_deduction",
                       "a3_finance.overrides.salary_slip.fetch_relation",
                       # last (set_professional_tax above recalculates the slip): one row per component
                       "a3_finance.overrides.salary_slip_rows.merge_same_component_rows"],
        # recurring Additional Salaries switched off while the slip was worked out are switched on again
        "on_update": ["a3_finance.overrides.salary_slip.reenable_additional_salaries"],
        "on_submit":[
            "a3_finance.overrides.salary_slip.update_employee_payroll_details",
            "a3_finance.overrides.salary_slip.create_benevolent_fund_log",
            "a3_finance.overrides.salary_slip.festival_advance_recovery_on_submit",
            "a3_finance.overrides.salary_slip.mark_paid_benevolent_logs",
            "a3_finance.overrides.salary_slip.create_pf_detailed_summary",
            "a3_finance.overrides.salary_slip.update_ex_gratia_in_employee",
            "a3_finance.overrides.salary_slip.reactivate_add_sal",
             "a3_finance.overrides.salary_slip.create_festival_recovery"
            
        ],
        "on_cancel":[
            "a3_finance.overrides.salary_slip.reset_benevolent_logs_on_cancel"
        ]
    },
    "Additional Salary": {
        "validate": [
            "a3_finance.overrides.additional_salary.calculate_lop_refund",
            "a3_finance.overrides.additional_salary.custom_validate",
            "a3_finance.overrides.additional_salary.process_lop_hour_refund",
            "a3_finance.overrides.additional_salary.process_overtime_amount",
            # "a3_finance.overrides.additional_salary.society_deduction_processing"
        ],
        "on_submit": [
            "a3_finance.overrides.additional_salary.create_festival_advance"
        ],
    },
    "Employee": {
        "autoname": "a3_finance.overrides.employee_updates.autoname",
        "validate": [
            "a3_finance.a3_finance.doc_events.employee.set_apprentice_doe",
            "a3_finance.a3_finance.doc_events.employee.update_total_service",
            "a3_finance.overrides.employee_updates.create_suspension",
            "a3_finance.a3_finance.doc_events.employee.validate"],
        # CEA changed from a month already paid: arrears through an Additional Salary
        "on_update": "a3_finance.a3_finance.doc_events.cea_arrear.on_update"
    },
    "Salary Structure Assignment":{
        "on_submit":[
            "a3_finance.a3_finance.doc_events.salary_structure_assignment.create_payroll_summary",
            "a3_finance.a3_finance.doc_events.salary_structure_assignment.update_in_employee",
            "a3_finance.a3_finance.doc_events.salary_structure_assignment.create_arrear_details_log"]
    },
    "Income Tax Slab":{
        "validate":"a3_finance.overrides.income_tax_slab.validate_duplicate"
    },
    "Employee Promotion":{
        "on_submit":"a3_finance.a3_finance.doc_events.employee_promotion.create_sal_str_assignment",
    },
    "Asset Physical Verification": {
        "on_submit": "a3_finance.a3_finance.doctype.asset_physical_verification.asset_physical_verification.on_submit"
    },
    # transfers: rounding differences to Stock Adjustment, not to a consumption ledger (points 33, 34);
    # Material Issue / Receipt lines need a department Cost Center (point 26)
    "Stock Entry": {
        "validate": [
            "a3_finance.overrides.stock_entry_transfer.set_transfer_difference_account",
            "a3_finance.overrides.cost_center_mandatory.validate_cost_center",
        ],
    },
    # income / expense lines need a Cost Center other than the company default "Main - BATL" (point 26)
    "Purchase Invoice": {"validate": "a3_finance.overrides.cost_center_mandatory.validate_cost_center"},
    "Sales Invoice": {"validate": "a3_finance.overrides.cost_center_mandatory.validate_cost_center"},
    "Journal Entry": {
        "validate": [
            "a3_finance.overrides.cost_center_mandatory.validate_cost_center",
            "a3_finance.utils.imprest.validate_topup_journal",
        ],
        "on_submit": "a3_finance.utils.imprest.link_topup_journal",
        "on_cancel": "a3_finance.utils.imprest.link_topup_journal",
    },
    "Payment Entry": {"validate": "a3_finance.overrides.cost_center_mandatory.validate_cost_center"},
    "Expense Claim": {"validate": "a3_finance.overrides.cost_center_mandatory.validate_cost_center"},
    "Purchase Order": {"validate": "a3_finance.overrides.cost_center_mandatory.validate_cost_center"},
    "Material Request": {"validate": "a3_finance.overrides.cost_center_mandatory.validate_cost_center"},
    "Supplier":{
        "before_insert":"a3_finance.a3_finance.doc_events.supplier.before_insert",
        "before_save":"a3_finance.overrides.supplier.update_search_key"

    },
  
}

override_whitelisted_methods = {
    "frappe.desk.reportview.get": "a3_finance.overrides.supplier.get",
    # report Export sent as a proper .xlsx / .csv download; ageing reports laid out for Excel (points 3, 4, 5)
    "frappe.desk.query_report.export_query": "a3_finance.overrides.report_export.export_query",
}



# Scheduled Tasks
# ---------------

scheduler_events = {
	# "all": [
	# 	"a3_finance.tasks.all"
	# ],
	"daily": [
		"a3_finance.a3_finance.doc_events.supplier.change_supplier_status",
        # "a3_finance.overrides.employee_updates.update_years_of_service_for_all_employees",
        "a3_finance.overrides.account_validity.update_account_status",
        "a3_finance.scheduler.update_employee_total_service.update_total_service_for_all_employees"
    ],
    # The 15th-of-month job that switched on every disabled LIC / PLI Recovery is stopped: the Salary Slip switches
    # a recurring Additional Salary off only while a no-pay slip is worked out and on again when it is saved
    # (salary_slip.validate_additional_salaries / reenable_additional_salaries), so it carries on the next month
    # by itself. The job also switched on the ones HR had stopped on purpose, and failed after the first one or two
    # each month (an employee with another LIC already on for the period).
    # "cron": {
    #     "0 0 15 * *": [  # Run at midnight on 15th
    #         "a3_finance.overrides.additional_salary.reactivate_disabled_add_salaries"
    #     ]
    # }
	# "hourly": [
	# 	"a3_finance.tasks.hourly"
	# ],
	# "weekly": [
	# 	"a3_finance.tasks.weekly"
	# ],
	# "monthly": [
	# 	"a3_finance.tasks.monthly"
	# ],
}

# Testing
# -------

# before_tests = "a3_finance.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "a3_finance.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "a3_finance.task.get_dashboard_data"
# }
override_doctype_dashboards = {
    "Employee": "a3_finance.dashboard.dashboard.get_dashboard_employee_links"
}
# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# links of a3_finance reports on ERPNext's workspaces (Cost Center Budget vs Actual on Accounting)
after_migrate = ["a3_finance.workspace_links.add_links"]

# before_request = ["a3_finance.utils.before_request"]
# after_request = ["a3_finance.utils.after_request"]
# "GRN Date" ageing of Accounts Payable / Accounts Payable Summary (wraps ERPNext's set_ageing once per process);
# General Ledger in a foreign currency: entries at their own amount in that currency, not re-converted at the
# To Date's rate (wraps convert_to_presentation_currency once per process)
before_request = [
	"a3_finance.overrides.accounts_payable_ageing.apply",
	"a3_finance.overrides.ledger_currency.apply",
]

# Job Events
# ----------
# before_job = ["a3_finance.utils.before_job"]
# after_job = ["a3_finance.utils.after_job"]
# also for prepared reports and background exports
before_job = [
	"a3_finance.overrides.accounts_payable_ageing.apply",
	"a3_finance.overrides.ledger_currency.apply",
]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"a3_finance.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }
