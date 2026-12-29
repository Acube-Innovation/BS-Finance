import frappe
from datetime import date
from frappe.utils import getdate, flt
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from decimal import Decimal, InvalidOperation
from calendar import month_name
from frappe.utils import getdate, flt, cint, nowdate, rounded,get_last_day
from a3_finance.utils.math_utils import round_half_up
from a3_finance.utils.payroll_master import get_previous_payroll_master_setting
from a3_finance.utils.math_utils import _days360
from erpnext.accounts.utils import get_fiscal_year

deduction_cap = 0
actual_base =0
actual_da=0
lop_diff=0
da_diff=0
lop_days =0 
def pull_values_from_payroll_master(doc, method):
    doc.get_emp_and_working_day_details()
    doc.calculate_component_amounts("deductions")
    is_current = 0

    if not doc.start_date:
        frappe.throw("Start Date is required to pull Payroll Master Setting.")

    start = getdate(doc.start_date)
    month_number = start.month
    year = start.year

    # Get the best matching Payroll Master Setting
    setting = get_previous_payroll_master_settings(year, month_number)
    if not setting:
        frappe.throw("No applicable Payroll Master Setting found for the given start date.")
    # if setting.payroll_year == year and setting.payroll_month_number == month_number:
    #     is_current = 1

    # Map values from setting to Salary Slip custom fields
    doc.custom_dearness_allowence_percentage          = setting.dearness_allowance_
    doc.custom_yearly_increment                       = setting.yearly_increment
    doc.custom_canteen_subsidy                        = setting.canteen_subsidy
    doc.custom_washing_allowance                      = setting.washing_allowance
    doc.custom_book_allowance                         = setting.book_allowance
    doc.custom_stitching_allowance                    = setting.stitching_allowance 
    doc.custom_shoe_allowance                         = setting.shoe_allowance 
    doc.custom_spectacle_allowance                    = setting.spectacle_allowance 
    doc.custom_ex_gratia                              = setting.ex_gratia
    doc.custom_arrear                                 = setting.arrear
    doc.custom_festival_advance                       = setting.festival_advance
    global deduction_cap
    deduction_cap                                     = get_deduction_cap(doc)
    # doc.custom_festival_advance_recovery              = setting.festival_advance_recovery
    doc.custom_labour_welfare_fund                    = setting.labour_welfare_fund
    doc.custom_brahmos_recreation_club_contribution   = setting.brahmos_recreation_club_contribution if setting.brahmos_recreation_club_contribution else 20
    doc.custom_benevolent_fund                        = setting.benevolent_fund
    print("@@@@@@@@@@@@@@@@@@@@",doc.custom_benevolent_fund)
    print("####################",setting.benevolent_fund)

    doc.custom_canteen_recovery                       = setting.canteen_recovery
    # doc.custom_conveyance_allowances                  = setting.conveyance_allowances
    doc.custom_overtime_wages                         = setting.overtime_wages
    doc.custom_hra                                    = setting.hra_
    doc.custom_deputation_allowance                   = setting.deputation_allowance
    doc.custom_other                                  = setting.others
    current_month = getdate(doc.start_date).month
    doc.custom_shoe_allowance_month = current_month if current_month <= 12 else 12
    doc.custom_spectacle_allowances_month = current_month if current_month <= 12 else 12
    print(doc.custom_shoe_allowance_month,"shoe allowance")
    if doc.custom_employment_type in ["Workers", "Officers","Canteen Employee"]:
        # Calculate days between start_date and end_date (inclusive)
        start = getdate(doc.start_date)
        print(start,"lll")
        end = getdate(doc.end_date)
        doc.custom_weekly_payment_days = (end - start).days + 1
    # joining month: when the slip is made (or amended) with the field's default of 30, the days from the joining
    # date are taken; HR can still change them on the slip afterwards
    joining_days = (
        get_joining_month_payroll_days(doc)
        if doc.custom_employment_type in ["Workers", "Officers"]
        and doc.flags.in_insert
        and flt(doc.custom_payroll_days) in (0, 30)
        else None
    )
    if joining_days is not None:
        doc.custom_payroll_days = joining_days
    elif (not doc.custom_payroll_days and doc.custom_employment_type in ["Workers", "Officers"] ):
        doc.custom_payroll_days = setting.payroll_days if setting.payroll_days else 30
    elif doc.custom_employment_type == "Canteen Employee":
        doc.custom_payroll_days = 7
        doc.custom_weekly_payment_days = (end - start).days + 1
    # elif doc.custom_employee_status == "Suspended":
    #     doc.custom_payroll_days = 10

    """Set slip.custom_arrear from 'Arrear Breakup Log' for this employee/month/year."""
    # month name (e.g., "August") and year from slip.start_date
    d = getdate(doc.start_date)
    month_name = d.strftime("%B")
    year = d.year

    rows = frappe.get_all(
        "Arrear Breakup Log",
        filters={
            "employee": doc.employee,
            "payroll_month": month_name,   # month stored as words
            "payroll_year": year
        },
        fields=["gross_pay","pf_wages"],
 
    )

    # doc.custom_arrear = flt(row[0].net_pay) if row else 0.0
    doc.custom_arrear = sum(flt(r.gross_pay) for r in rows) if rows else 0.0
    doc.custom_pf_on_arrears = sum(flt(r.pf_wages) for r in rows) if rows else 0.0
    basic_pay = frappe.get_value(
        "Employee",
        doc.employee,
        "custom_basic_pay"
    )

    doc.custom_current_basic_pay_ = basic_pay or 0




def get_joining_month_payroll_days(doc):
    """Payroll days of the month the employee joins in, or None when the employee did not join in this slip's period.

    The days are the calendar days actually served: from the joining day to the last day of that month, both
    included (joining on the 19th: 13 days in a 31-day month, 12 in a 30-day month; joining on the last day: 1).
    February is counted as 30 days, so joining on the 19th of February gives 12 days, not 10.
    The salary structure still pays them on a fixed 30-day month (Basic = base x payroll days / 30). HRMS's own
    payment days (working days from the joining date) are not used by the structure.
    """
    doj = frappe.db.get_value("Employee", doc.employee, "date_of_joining")
    if not doj or not doc.start_date or not doc.end_date:
        return None
    doj = getdate(doj)
    if not (getdate(doc.start_date) < doj <= getdate(doc.end_date)):
        return None
    return max(getdate(get_last_day(doj)).day, 30) - doj.day + 1


def get_previous_payroll_master_settings(year, month_number):
    years_to_consider = [year, year - 1]

    settings = frappe.get_all(
        "Payroll Master Setting",
        filters={"payroll_year": ["in", years_to_consider]},
        fields=["name", "payroll_year", "payroll_month_number"] + [
            "dearness_allowance_", "yearly_increment", "canteen_subsidy", "washing_allowance",
            "book_allowance", "stitching_allowance", "shoe_allowance", "spectacle_allowance",
            "ex_gratia", "arrear", "festival_advance", "festival_advance_recovery",
            "labour_welfare_fund", "brahmos_recreation_club_contribution", "benevolent_fund",
            "canteen_recovery", "conveyance_allowances", "overtime_wages", "hra_", "deduction_cap"
        ],
        order_by="payroll_year desc, payroll_month_number desc",
        limit=20
    )

    for record in settings:
        ry, rm = int(record["payroll_year"]), int(record["payroll_month_number"])
        if ry < year or (ry == year and rm <= month_number):
            return frappe._dict(record)

    return None




    # # --- 🧮 Service Weightage Allowance Calculation ---
    # if doc.employee:
    #     years = frappe.db.get_value("Employee", doc.employee, "custom_years_of_service") or 0
    #     rate = settings.service_weightage
    #     completed_blocks = (years - 5) // 5 + 1 if years > 5 else 0
    #     payout = completed_blocks * rate * 5

    #     # Update if component exists, else append
    #     found = False
    #     for e in doc.earnings:
    #         if e.salary_component == "Service Weightage":
    #             e.amount = payout
    #             e.default_amount = payout
    #             found = True
    #             break

    #     if not found and payout > 0:
    #         doc.append("earnings", {
    #             "salary_component": "Service Weightage",
    #             "amount": payout,
    #             "default_amount": payout,
    #         })


def calculate_exgratia(doc, method):
    if not doc.custom_ex_gratia:
        return  # Skip if no bonus set

    employee = doc.employee
    bonus_amount = float(doc.custom_ex_gratia)

    # Determine previous financial year
    doc_date = getdate(doc.start_date)
    if doc_date.month >= 4:
        prev_fy_start = f"{doc_date.year - 1}-04-01"
        prev_fy_end = f"{doc_date.year}-03-31"
    else:
        prev_fy_start = f"{doc_date.year - 2}-04-01"
        prev_fy_end = f"{doc_date.year - 1}-03-31"

    # Fetch total LOP days from LOP per Request within prev FY
    total_lop = frappe.db.sql("""
        SELECT SUM(no__of_days) FROM `tabLop Per Request`
        WHERE employee_id= %s
          AND start_date BETWEEN %s AND %s
    """, (employee, prev_fy_start, prev_fy_end))[0][0] or 0

    # Set total LOP days in field
    doc.custom_total_lop_previous_year = total_lop

    total_refund_days = frappe.db.sql("""
        SELECT SUM(custom_lop_refund_days)
        FROM `tabSalary Slip`
        WHERE employee = %s
          AND start_date BETWEEN %s AND %s
          AND docstatus = 1
    """, (employee, prev_fy_start, prev_fy_end))[0][0] or 0

    doc.custom_total_lop_refund_previous_year_for_exgratia = total_refund_days


    # Calculate Ex-Gratia
    # exgratia = (bonus_amount / 360.0) * (360.0 - total_lop)
    # doc.custom_ex_gratia = round(exgratia)

    print(f"[DEBUG] Bonus: {bonus_amount}, LOP: {total_lop}, ExGratia: {doc.custom_ex_gratia}")






MONTH_FIELD_MAP = {
    1: "january", 2: "february", 3: "march", 4: "april",
    5: "may", 6: "june", 7: "july", 8: "august",
    9: "september", 10: "october", 11: "november", 12: "december",
}


def set_professional_tax(doc, method):
    doc.set_totals()
    salary_month = getdate(doc.start_date).month
    salary_year = getdate(doc.start_date).year

    # if salary_month not in [1, 7]:
    #     return  # Apply tax only in Jan or July


    # Fetch active Profession Tax
    profession_tax = frappe.get_value("Profession Tax", {"is_active": 1}, "name")
    if not profession_tax:
        return

    profession_tax_doc = frappe.get_doc("Profession Tax", profession_tax)

    # Check if tax is applicable for this month
    month_field = MONTH_FIELD_MAP.get(salary_month)

    if not getattr(profession_tax_doc, month_field, 0):
        return


    if not doc.employee:
        return




    if 4 <= salary_month <= 9:
        # Apr → Sep
        start = datetime(salary_year, 4, 1)
        end = datetime(salary_year, 9, 30)
    else:
        # Oct → Mar (cross-year)
        if salary_month <= 3:
            start = datetime(salary_year - 1, 10, 1)
            end = datetime(salary_year, 3, 31)
        else:
            start = datetime(salary_year, 10, 1)
            end = datetime(salary_year + 1, 3, 31)

    # # Define financial year range for the current tax window
    # if salary_month == 7:
    #     # July → Apr to Sep of same financial year
    #     start = datetime(salary_year, 4, 1)
    #     end = datetime(salary_year, 9, 30)
    # else:  # January
    #     # Jan → Oct to Mar (spans two calendar years)
    #     if salary_month == 1:
    #         start = datetime(salary_year - 1, 10, 1)
    #         end = datetime(salary_year, 3, 31)

    # Sum gross pay for eligible months
    gross_total = frappe.db.sql("""
    SELECT SUM(sd.amount) as total
    FROM `tabSalary Detail` sd
    INNER JOIN `tabSalary Slip` ss ON ss.name = sd.parent
    WHERE ss.employee = %s
      AND ss.posting_date BETWEEN %s AND %s
      AND sd.parentfield = 'earnings'
      AND sd.salary_component IN ('Basic Pay', 'Variable DA')
    """, (doc.employee, start, end), as_dict=True)[0]["total"] or 0


    # Fetch active Profession Tax
    # profession_tax = frappe.get_value("Profession Tax", {"is_active": 1}, "name")
    # if not profession_tax:
    #     frappe.log_error("No active Profession Tax document found", "Professional Tax Calculation")
    #     return

    # profession_tax_doc = frappe.get_doc("Profession Tax", profession_tax)


    basic_pay = frappe.db.get_value(
    "Salary Detail",
    {
        "parent": doc.name,
        "parentfield": "earnings",
        "salary_component": "Basic Pay"
    },
    "custom_actual_amount"
) or 0

    row = frappe.get_all(
    "Salary Detail",
    filters={
        "parent": doc.name,
        "parentfield": "earnings",
        "salary_component": "Basic Pay"
    },
    fields=["salary_component", "amount", "custom_actual_amount"]
)
    # frappe.msgprint(str(row))

    actual_basic_pay = frappe.db.get_value(
    "Salary Detail",
    {
        "parent": doc.name,
        "parentfield": "earnings",
        "salary_component": "Basic Pay"
    },
    "amount"
) or 0

    variable_da = frappe.db.get_value(
        "Salary Detail",
        {
            "parent": doc.name,
            "parentfield": "earnings",
            "salary_component": "Variable DA"
        },
        "custom_actual_amount"
    ) or 0
    actual_variable_da = frappe.db.get_value(
        "Salary Detail",
        {
            "parent": doc.name,
            "parentfield": "earnings",
            "salary_component": "Variable DA"
        },
        "amount"
    ) or 0
    print("Professional Tax:                  ",gross_total,basic_pay,variable_da,actual_variable_da)
    print("Grosssssssssss Payyyyyyyyyyyyyyyyyyyyyyyyyyyyyy", gross_total)
    gross_total += (actual_base*2 )+ (actual_da*2 ) + 65000
    # gross_total += (flt(doc.custom_gross_actual_amount) * 2)
    # print("Grosssssssssss Payyyyyyyyyyyyyyyyyyyyyyyyyyyyyy after adding custom gross", doc.custom_gross_actual_amount)
    # Match slab based on gross total
    print("Grosssssssssss Payyyyyyyyyyyyyyyyyyyyyyyyyyyyyy", gross_total,actual_base,actual_da)
    for slab in profession_tax_doc.profession__tax_slab:
        if slab.from_gross_salary <= gross_total <= slab.to_gross_salary:
            doc.custom_professional_tax = slab.tax_amount
            frappe.db.set_value("Salary Slip", doc.name, "custom_professional_tax", slab.tax_amount)
            frappe.logger().info(f"[Professional Tax] Applied ₹{slab.tax_amount} for cumulative gross ₹{gross_total}")
            break

    doc.calculate_net_pay()




def set_conveyance_allowance(slip, method):
    # Convert start_date to a datetime object
    start_date = getdate(slip.start_date)

    # Extract month name and year
    month = start_date.strftime("%B")
    year = start_date.strftime("%Y")

    # Use SQL to calculate SUM of pro_rata_charges
    result = frappe.db.sql("""
        SELECT SUM(pro_rata_charges) AS total,
        SUM(present_days) AS days
        FROM `tabEmployee Conveyance Days`
        WHERE employee = %s
        AND payroll_year = %s
        AND payroll_date = %s
    """, (slip.employee, year, month), as_dict=True)

    total = flt(result[0].total) if result and result[0].total else 0

    # Set the custom field
    slip.custom_conveyance_allowances = total
    slip.custom_conveyance_days = flt(result[0].days)

  


def set_overtime_wages(slip, method):
    from frappe.utils import getdate
    import math

    # Extract month and year from salary slip start_date
    start_date = getdate(slip.start_date)
    year = start_date.strftime("%Y")
    month = start_date.strftime("%B")

    # Fetch and sum all matching overtime wage entries
    total_overtime_amount = frappe.db.sql("""
        SELECT SUM(total_amount) FROM `tabEmployee Overtime Wages`
        WHERE employee_id = %s AND payroll_year = %s AND payroll_month = %s
    """, (slip.employee, year, month))[0][0] or 0
    total_overtime_hrs = frappe.db.sql("""
        SELECT SUM(overtime_hours) FROM `tabEmployee Overtime Wages`
        WHERE employee_id = %s AND payroll_year = %s AND payroll_month = %s
    """, (slip.employee, year, month))[0][0] or 0

    # Round and assign
    if total_overtime_amount:
        slip.custom_overtime_wages = round_half_up(total_overtime_amount)  # Rounded to nearest rupee
        slip.custom_ot_hrs = total_overtime_hrs



def set_employee_reimbursement_wages(slip, method):
    from frappe.utils import getdate, flt

    start_date = getdate(slip.start_date)
    month = start_date.strftime("%B")
    year = start_date.strftime("%Y")

    # Sum both reimbursement_hra and lop_refund_amount for the employee/month/year
    result = frappe.db.sql("""
        SELECT 
            SUM(reimbursement_hra) AS total_hra,
            SUM(lop_refund_amount) AS total_lop_refund,
            SUM(reimbursement_basic_pay) AS reimbursement_basic_pay,
            SUM(reimbursement_service_weightage) AS reimbursement_service_weightage_pay,
            SUM(reimbursement_da) AS reimbursement_da,
            SUM(no_of_days) AS refund_days,
            SUM(tl_hours) AS refund_hrs
        FROM `tabEmployee Reimbursement Wages`
        WHERE employee_id = %s AND reimbursement_month = %s AND reimbursement_year = %s
    """, (slip.employee, month, year), as_dict=True)
    
    if result and result[0]:
        hra_sum = flt(result[0].total_hra or 0)
        lop_sum = flt(result[0].total_lop_refund or 0)
        bp_sum = flt(result[0].reimbursement_basic_pay or 0)
        sw_sum = flt(result[0].reimbursement_service_weightage_pay or 0)
        da_sum = flt(result[0].reimbursement_da or 0)
        total_reimbursement = hra_sum + lop_sum

        slip.custom_employee_reimbursement_wages = round_half_up(lop_sum)
        slip.custom_reimbursement_hra_amount = round_half_up(hra_sum)
        slip.custom_total_reimbursement = round_half_up(total_reimbursement)
        slip.custom_lop_refund_days = flt(result[0].refund_days or 0)
        slip.custom_lop_refund_hrs = flt(result[0].refund_hrs or 0)
        slip.custom_reimbursement_basic_pay = round_half_up(bp_sum)
        slip.custom_reimbursement_service_weightage = round_half_up(sw_sum)
        slip.custom_reimbursement_da = round_half_up(da_sum)
        

        print(f"HRA Sum: {hra_sum}, LOP Refund Sum: {lop_sum}, Total: {total_reimbursement}")




def set_lop_in_hours_deduction(slip, method):
    if slip.custom_employment_type in ["Workers", "Officers", "Apprentice"]:
        start_date = getdate(slip.start_date)

        month = start_date.strftime("%B")
        year = start_date.strftime("%Y")

        # Single SQL query for all sums
        result = frappe.db.sql("""
            SELECT 
                COALESCE(SUM(time_loss_amount), 0) AS total_time_loss,
                COALESCE(SUM(time_loss_hours), 0) AS total_hours,
                COALESCE(SUM(basic_pay_time_loss), 0) AS tl_basic,
                COALESCE(SUM(sw_time_loss), 0) AS tl_sw,
                COALESCE(SUM(vda_time_loss), 0) AS tl_vda
            FROM `tabEmployee Time Loss`
            WHERE employee_id = %s
              AND payroll_year = %s
              AND payroll_month = %s
        """, (slip.employee, year, month), as_dict=True)[0]

        # Assign values to slip fields
        slip.custom_time_loss_in_hours_deduction = round_half_up(result.total_time_loss)
        slip.custom_lop_hrs = result.total_hours

        slip.custom_time_loss_in_basic_pay = round_half_up(result.tl_basic)
        slip.custom_time_loss_in_sw = round_half_up(result.tl_sw)
        slip.custom_time_loss_in_vda = round_half_up(result.tl_vda)





# def set_lop_in_hours_deduction(slip, method):
#     if slip.custom_employment_type in ["Workers", "Officers", "Apprentice"]:
#         start_date = getdate(slip.start_date)

#         # Extract month name and year from start date
#         month = start_date.strftime("%B")     # e.g., "June"
#         year = start_date.strftime("%Y")      # e.g., "2025"

#         # Get sum of time_loss_amount (will retain decimals)
#         total_time_loss = frappe.db.sql("""
#             SELECT SUM(time_loss_amount) 
#             FROM `tabEmployee Time Loss`
#             WHERE employee_id = %s AND payroll_year = %s AND payroll_month = %s
#         """, (slip.employee, year, month))[0][0] or 0
#         time_loss_hours = frappe.db.sql("""
#             SELECT SUM(time_loss_hours)
#             FROM `tabEmployee Time Loss`
#             WHERE employee_id = %s AND payroll_year = %s AND payroll_month = %s
#         """, (slip.employee, year, month))[0][0] or 0

#         slip.custom_time_loss_in_hours_deduction = round_half_up(total_time_loss)
#         slip.custom_lop_hrs = time_loss_hours


# LOP Days Summary for taking leave
def set_lop_summary(slip, method):
    from frappe.utils import getdate

    start_date = getdate(slip.start_date)

    # Extract month name and year from start date
    month = start_date.strftime("%B")     # e.g., "June"
    year = start_date.strftime("%Y")      # e.g., "2025"

    
    row = frappe.db.get_value(
        "Lop Summary",
        {
            "employee_id": slip.employee,
            "payroll_year": year,
            "payroll_month": month
        },
        ["no__of_days"],
        as_dict=True
    )

    if row and row.no__of_days:
        slip.custom_uploaded_leave_without_pay = row.no__of_days

    # # ✅ Fetch total LOP days from Lop Summary
    # lop_total = frappe.db.sql("""
    #     SELECT SUM(no__of_days) as total_days
    #     FROM `tabLop Days Summary`
    #     WHERE employee_id = %s AND payroll_month = %s AND payroll_year = %s
    # """, (slip.employee, month, year), as_dict=True)

    # if lop_total and lop_total[0].total_days:
    #     slip.custom_uploaded_leave_without_pay = round(lop_total[0].total_days, 2)
    # else:
    #     slip.custom_uploaded_leave_without_pay = 0.0


# def set_shoe_allowance_based_on_month(doc, method):
#     if doc.start_date:
#         start_month = getdate(doc.start_date).strftime("%m")  # Gets month as "01", "02", ..., "12"
#         doc.custom_shoe_allowance = int(start_month)
#         doc.custom_spectacle_allowances_month = int(start_month)


def set_basic_pay(doc, method):
    if not doc.start_date:
        return

    start_date = getdate(doc.start_date)
    start_month = start_date.strftime("%B")
    start_year = start_date.strftime("%Y")

    # === 1. Get LOP Values from Lop Per Request ===
    final_lop = frappe.db.get_value(
        "Lop Per Request",
        filters={
            "employee_id": doc.employee,
            "payroll_month": start_month,
            "payroll_year": start_year
        },
        fieldname="SUM(lop_amount)"
    ) or 0
    doc.custom_uploaded_lop_loss_amount = final_lop
    global lop_diff
    lop_diff = final_lop

    no__of_days = frappe.db.get_value(
        "Lop Per Request",
        filters={
            "employee_id": doc.employee,
            "payroll_month": start_month,
            "payroll_year": start_year
        },
        fieldname="SUM(no__of_days)"
    ) or 0
    global lop_days
    lop_days = no__of_days
    doc.custom_uploaded_leave_without_pay = no__of_days

    sw_loss = frappe.db.get_value(
    "Lop Per Request",
    filters={
        "employee_id": doc.employee,
        "payroll_month": start_month,
        "payroll_year": start_year
    },
    fieldname="SUM(employee_service_weightage_loss)"
) or 0
    
    print(f"ssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss{sw_loss}")

    da_loss = frappe.db.get_value(
        "Lop Per Request",
        filters={
            "employee_id": doc.employee,
            "payroll_month": start_month,
            "payroll_year": start_year
        },
        fieldname="SUM(employee_da_loss_for_payroll_period)"
    ) or 0
    doc.custom_dearness_allowance_ = da_loss if da_loss > 0 else 0
    global da_diff
    da_diff = da_loss

    # === 2. Fetch full original service weightage for that month/year ===
    sw_row = frappe.db.get_value(
        "Employee",
        {
            "employee": doc.employee,
        },
        "custom_service_weightage_emp",
        as_dict=True
    )

    doc.custom_actual_sw = float(sw_row.custom_service_weightage_emp or 0) if sw_row else 0
    # adjusted_sw = doc.custom_actual_sw - round( sw_loss)
    # doc.custom_service_weightage= round(adjusted_sw, 2)  #reused an unused field (custom_basic_pay)
    adjusted_sw = (float(sw_loss))
    doc.custom_service_weightage = (adjusted_sw) if adjusted_sw > 0 else 0





def worked_full_previous_fy(employee, fy_start):
    """True when the employee has a salary slip for every month of the previous FY.

    fy_start is the 1st of April of the current financial year, so the window checked
    is 1-Apr of the year before it through 31-Mar of fy_start's year. Only submitted
    slips count -- drafts and cancelled ones do not.
    """
    prev_fy_start = date(fy_start.year - 1, 4, 1)
    prev_fy_end = date(fy_start.year, 3, 31)

    months = frappe.db.sql(
        """
        SELECT COUNT(DISTINCT YEAR(start_date), MONTH(start_date))
        FROM `tabSalary Slip`
        WHERE employee = %s
          AND docstatus = 1
          AND start_date >= %s
          AND end_date <= %s
        """,
        (employee, prev_fy_start, prev_fy_end),
    )

    return cint(months[0][0]) >= 12 if months else False


@frappe.whitelist()
def update_tax_on_salary_slip(slip, method):
    slip.calculate_net_pay()
    
    if isinstance(slip, str):
        slip = frappe.get_doc("Salary Slip", slip)

    print(f"\n--- Updating Tax for Salary Slip: {slip.name} ---")

    employee = slip.employee
    start_date = getdate(slip.start_date)
    month = start_date.strftime("%B")
    month_number = start_date.month
    year = start_date.year
    base_salary = flt(get_ssa_base_for_slip(slip))

    service_weightage = flt(frappe.db.get_value("Employee", employee, "custom_service_weightage_emp")) or 0
    employment_type = frappe.db.get_value("Employee", employee, "employment_type") or ""
    has_washing = frappe.db.get_value("Employee", employee, "custom_has_uniform") or "0"
    no_of_children = cint(frappe.db.get_value("Employee", employee, "custom_no_of_children_eligible_for_cea") or 0)
    vehicle_type = frappe.db.get_value("Employee", employee, "custom_vehicle_type")
    extra_taxable= flt(frappe.db.get_value("Employee", employee, "custom_additional_salary_for_tax") or 0)
    actual_exgratia_amount = flt(frappe.db.get_value("Employee", employee, "custom_actual_earnings") or 0)

    start_date = getdate(slip.start_date)
    month_number = start_date.month
    year = start_date.year

    # FY runs April → March
    if month_number >= 4:
        fy_start_year = year
        fy_end_year = year + 1
    else:
        fy_start_year = year - 1
        fy_end_year = year

    # FY start and end dates
    fy_start = date(fy_start_year, 4, 1)
    fy_end = date(fy_end_year, 3, 31)   

    ex_gratia_frm_ss = None

    exgratia_list = frappe.get_all(
        "Additional Salary",
        filters={
            "employee": slip.employee,
            "salary_component": "Exgratia",

            # Only current Financial Year
            "payroll_date": ["between", [fy_start, fy_end]]
        },
        fields=["name", "amount", "payroll_date"],
        order_by="payroll_date desc",
        limit=1
    )

    if exgratia_list:
        ex_gratia_frm_ss = frappe.get_doc(
            "Additional Salary",
            exgratia_list[0].name
        )
    print("exxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",ex_gratia_frm_ss)

    pms_name = frappe.get_value("Payroll Master Setting", {"payroll_month": month, "payroll_year": str(year)}, "name")
    if not pms_name:
        frappe.throw("Payroll Master Setting not found for the given month and year.")
    pms = frappe.get_doc("Payroll Master Setting", pms_name)

    da_amt = round_half_up((base_salary + service_weightage) * flt(pms.get("dearness_allowance_", 0)))
    hra_amt = round_half_up((base_salary + service_weightage) * flt(pms.get("hra_", 0)))
    canteen_subsidy = flt(pms.get("canteen_subsidy", 0))

    medical_allowance = 0
    for row in pms.get("medical_allowance", []):
        if flt(row.from_base_pay) <= base_salary <= flt(row.to_base_pay):
            medical_allowance = flt(row.amount)
            break

    washing_allowance = flt(pms.get("washing_allowance", 0)) if employment_type.lower() == "workers" and has_washing == 1 else 0
    book_allowance = flt(pms.get("book_allowance", 0)) if employment_type.lower() == "officers" else 0

    conveyance_allowance = 0
    for row in pms.get("conveyance_allowance", []):
        if row.type_of_vehicles == vehicle_type:
            conveyance_allowance = flt(row.amount_per_month)
            break

    children_education_allowance = 0
    for row in pms.get("children_education_allowance", []):
        if cint(row.child_details) == no_of_children:
            children_education_allowance = flt(row.amount)
            break

    monthly_earning = (
        base_salary + service_weightage + da_amt + hra_amt + medical_allowance +
        washing_allowance + book_allowance + conveyance_allowance +
        children_education_allowance + canteen_subsidy
    )
    print(f"Monthly Earning: {monthly_earning}")
    retirement_date = frappe.db.get_value("Employee", employee, "date_of_retirement")
    retirement_date = getdate(retirement_date) if retirement_date else None
    print(retirement_date,"retirement_date")
   

    month_number = start_date.month
    year = start_date.year

    fy_start_year = year if month_number >= 4 else year - 1



    # # Fiscal months from April to previous month
    # if month_number >= 4:
    #     fiscal_months = list(month_name)[4:month_number]
    # else:
    #     fiscal_months = list(month_name)[4:13] + list(month_name)[1:month_number]

    # print("Fiscal months:", fiscal_months)

    # filters = {
    #     "employee": employee,
    #     "payroll_year": str(fy_start_year)   # IMPORTANT
    # }

    # if fiscal_months:
    #     filters["payroll_month"] = ["in", fiscal_months]

    # past_details = frappe.get_list(
    #     "Employee Payroll Details",
    #     filters=filters,
    #     fields=["gross_pay", "lop_hrs", "tax_paid"],
    #     order_by="payroll_month desc"
    # )
    # Get past records ONLY within current Financial Year
    past_details = frappe.get_list(
        "Employee Payroll Details",
        filters={
            "employee": employee,

            # Inside Financial Year
            "start_date": [">=", fy_start],

            # Before current month
            "end_date": ["<", slip.start_date]
        },
        fields=[
            "gross_pay",
            "lop_hrs",
            "tax_paid",
            "start_date",
            "end_date"
        ],
        order_by="start_date desc"
    )

    print("FY Start:", fy_start)
    print("Slip Start:", slip.start_date)
    print("Filtered Past Rows:", len(past_details))


    # fy_start_year = year if month_number >= 4 else year - 1

    # month_number = start_date.month

    # if month_number >= 4:
    #     # April to previous month in current calendar year
    #     fiscal_months = list(month_name)[4:month_number]
    # else:
    #     # January–March: include Apr–Dec from previous year and Jan to previous month
    #     fiscal_months = list(month_name)[4:13] + list(month_name)[1:month_number]
        


    # # fiscal_months = list(month_name)[4:month_number] if month_number > 4 else []
    # print(fiscal_months,"fiss")
    # past_details = frappe.get_list(
    #     "Employee Payroll Details",
    #     filters={
    #         "employee": employee,
    #         # "payroll_year": str(fy_start_year),
    #         "payroll_month": ["in", fiscal_months] if fiscal_months else ""
    #     },
    #     fields=["gross_pay", "lop_hrs", "tax_paid"],
    #     order_by="payroll_month desc"
    # ) if fiscal_months else []
 

    total_tax_paid = sum(flt(row.tax_paid) for row in past_details)
    print(total_tax_paid,"total_tax_paid")
    slip.custom_current_total_tax_paid = total_tax_paid
    total_past_taxable = sum(flt(row.gross_pay) - flt(row.lop_hrs) for row in past_details)
    print(total_past_taxable,"total_past_taxable")
    # for row in slip.earnings:
    #     if row.salary_component == "Other Earnings(Non- Taxable)":
    #         non_tax = flt(row.amount)
    #         print("Non-Taxable Earnings: ....................................", non_tax)
    #         break
    addl_sal = frappe.get_all(
        "Additional Salary",
        filters={
            "employee": slip.employee,
            "payroll_date": slip.end_date,
            "salary_component": "Others Earnings"
        },
        fields=["amount"]
    )
    non_tax = addl_sal[0].amount if addl_sal else 0
    print(f"Non-Taxable Earnings: {non_tax}")
    current_gross = flt(slip.gross_pay)
    current_lop = round(flt(slip.custom_time_loss_in_hours_deduction))
    ex = ex_gratia_frm_ss.amount if ex_gratia_frm_ss else 0
    current_taxable = current_gross - current_lop - ex - non_tax
    print(f"Current Taxable Income: {current_taxable}")

   

    # Determine projection end date
    projection_end = fy_end
    if retirement_date and retirement_date < fy_end:
        projection_end = retirement_date

    # months_left = (
    #     (projection_end.year - start_date.year) * 12
    #     + (projection_end.month - start_date.month)
    # )

    # months_left = max(months_left , 0)
    # Months remaining AFTER current month
    future_months = (
    (projection_end.year - start_date.year) * 12
    + (projection_end.month - start_date.month)
    )

    future_months = max(future_months, 0)

    # Months remaining INCLUDING current month (TDS recovery months)
    months_left = future_months 


    # # Months left AFTER current month
    # months_left = (fy_end.year - start_date.year) * 12 + (fy_end.month - start_date.month)
    # months_left = max(months_left, 0)   

    # months_left = 15 - month_number if month_number >= 4 else 3 - month_number + 1
    # months_left = max(months_left, 1)
    slab_candidates = frappe.get_all(
            "Income Tax Slab",
            filters={"disabled": 0, "docstatus": 1},
            fields=["name", "effective_from"]
        )
    slab_doc=""
    if slab_candidates:
        today = getdate(nowdate())
        valid_slabs = [doc for doc in slab_candidates if getdate(doc.effective_from) <= today]
        latest_slab_doc = max(valid_slabs, key=lambda d: getdate(d.effective_from))
        slab_doc = frappe.get_doc("Income Tax Slab", latest_slab_doc.name)
    else:
        frappe.msgprint("Please Set Up the income tax Slabs")
    slip.calculate_component_amounts("deductions")
    # slip.calculate_component_amounts("Exgratia")
    
    slip.calculate_component_amounts("deductions")
    if ex_gratia_frm_ss:
        ex_gratia= ex_gratia_frm_ss.amount
    elif actual_exgratia_amount !=0 :
        ex_gratia = actual_exgratia_amount
    elif not worked_full_previous_fy(employee, fy_start):
        # Estimated ex-gratia is only projected for employees who completed the whole
        # previous financial year. Mid-year joiners are not eligible, so nothing is
        # added to their taxable income.
        ex_gratia = 0
    elif slab_doc.custom_ex_gratia:
        ex_gratia = slab_doc.custom_ex_gratia
    else:
        ex_gratia = 65000

    print(f"Ex-Gratia: {ex_gratia}")
    std_exemption = slab_doc.marginal_relief_limit - slab_doc.tax_relief_limit if slab_doc.marginal_relief_limit and slab_doc.tax_relief_limit else 75000
 

            
    estimated_total_taxable_income = (
        (monthly_earning * months_left) + total_past_taxable + current_taxable  + ex_gratia - std_exemption + extra_taxable
    )

    slip.custom_current_net_total_earnings = estimated_total_taxable_income + std_exemption 
    
    if estimated_total_taxable_income >= slab_doc.tax_relief_limit:
        net_taxable_income = estimated_total_taxable_income
        print(f"Net Taxable Income: {net_taxable_income}")

        # slab_candidates = frappe.get_all(
        #     "Income Tax Slab",
        #     filters={"disabled": 0, "docstatus": 1},
        #     fields=["name", "effective_from"]
        # )
        # today = getdate(nowdate())

        # valid_slabs = [doc for doc in slab_candidates if getdate(doc.effective_from) <= today]
        if not valid_slabs:
            frappe.throw("No active Income Tax Slab is currently applicable.")
        # latest_slab_doc = max(valid_slabs, key=lambda d: getdate(d.effective_from))
        # slab_doc = frappe.get_doc("Income Tax Slab", latest_slab_doc.name)

        relief_threshold = flt(slab_doc.tax_relief_limit or 1200000)
        marginal_threshold = flt(slab_doc.marginal_relief_limit or 1275000)
        print(f"Using Tax Slab: {slab_doc.name}, Relief Threshold: {relief_threshold}, Marginal Threshold: {marginal_threshold}")

        # slabs = []
        # for row in slab_doc.slabs:
        #     from_amt = flt(row.from_amount or 0)
        #     to_amt = flt(row.to_amount or 0)
        #     rate = flt(row.percent_deduction or 0) / 100
        #     slab_range = to_amt - from_amt if to_amt else 40000000
        #     slabs.append((slab_range, rate))
        slabs = []

        for row in slab_doc.slabs:
            from_amt = flt(row.from_amount or 0)
            to_amt = flt(row.to_amount or 0)
            rate = flt(row.percent_deduction or 0) / 100

            if to_amt:
               
                slab_range = flt(to_amt - from_amt)
            else:
                slab_range = flt(40000000)  # for last open slab

            slabs.append((slab_range, rate))

        print(f"Defined Slabs: {slabs}")
        tax = 0
        remaining = flt(net_taxable_income)

        for slab_amt, rate in slabs:
            slab_amt = flt(slab_amt)        # ensure clean float, removes tiny decimals
            rate = flt(rate)

            # limit slab_amt to avoid tiny float drift
            slab_amt = round(slab_amt, 2)
            print(f"Processing Slab: Amount={slab_amt}, Rate={rate}, Remaining={remaining}")

            if remaining > slab_amt:
                tax += slab_amt * rate
                remaining -= slab_amt
            else:
                tax += remaining * rate
                remaining = 0
                break

        tax = flt(tax)     # normalize float AGAIN


        # tax = 0
        # remaining = net_taxable_income
        # for slab_amt, rate in slabs:
        #     if remaining > slab_amt:
        #         tax += slab_amt * rate
        #         remaining -= slab_amt
        #     else:
        #         tax += remaining * rate
        #         remaining = 0
        #         break
        print(f"Tax Before Marginal Relief: {round_half_up(tax)}")
        print(f"Tax Before Marginal Relief222222222222222222: {tax}")
        slip.custom_tax = round_half_up(tax)
        

        if (
            net_taxable_income > relief_threshold and
            net_taxable_income <= marginal_threshold and
            tax > (net_taxable_income - relief_threshold)
        ):
            marginal_relief = tax - (net_taxable_income - relief_threshold)
            print(f"Marginal Relief Applied: {marginal_relief}")
            slip.custom_marginal_relief = round_half_up(marginal_relief) if marginal_relief > 0 else 0
            tax = round_half_up(net_taxable_income - relief_threshold)

        print(f"Tax After Marginal Relief (Before Cess): {round_half_up(tax)}")
        cess_rate = slab_doc.custom_cess_rate if slab_doc.custom_cess_rate else 4
        slip.custom_cess = round_half_up(tax * (cess_rate / 100))
        cess = 1+ (cess_rate/100)
        tax_with_cess = round_half_up(round_half_up(tax) * cess)
        print(f"Tax After Cess: {tax_with_cess}")

        rebate_limit = flt(slab_doc.standard_tax_exemption_amount or 60000)
        rebate_income_limit = 700000
        if net_taxable_income <= rebate_income_limit and tax_with_cess <= rebate_limit:
            print(f"Rebate Applied: {tax_with_cess}")
            tax_with_cess = 0

        final_tax = tax_with_cess - total_tax_paid
        slip.custom_deputation_allowance = tax_with_cess
        print(months_left)
     

        monthly_tax = round_half_up(final_tax / (months_left + 1)) if final_tax > 0 else 0
        print(f"Final Tax: {final_tax}, Monthly Tax: {monthly_tax}")



        # 🔍 Check if manual Income Tax is given via Additional Salary
        income_tax_override = frappe.get_all(
            "Additional Salary",
            filters={
                "employee": slip.employee,
                "salary_component": "Income Tax",
                "payroll_date": slip.end_date
            },
            fields=["amount"],
            limit=1
        )

        if income_tax_override:
            override_tax = flt(income_tax_override[0].amount)
            print(f"Manual Income Tax Override Found: {override_tax}")
            slip.custom_income_tax = override_tax
        else:
            monthly_tax = round_half_up(final_tax / (months_left + 1)) if final_tax > 0 else 0
            # Don't deduct more TDS than the month's pay can cover (e.g. full LOP).
            # The shortfall is recovered in later months since tax_paid stays lower.
            # Society is excluded: apply_society_deduction_cap trims it after tax.
            other_deductions = sum(
                flt(d.amount) for d in slip.deductions
                if d.salary_component not in ("Income Tax", "Society")
            )
            monthly_tax = min(monthly_tax, max(flt(slip.gross_pay) - other_deductions, 0))
            print(f"Final Tax: {final_tax}, Monthly Tax: {monthly_tax}")
            slip.custom_income_tax = monthly_tax


        # slip.custom_income_tax = monthly_tax
        if monthly_tax !=0:
            slip.custom_std_deduction = marginal_threshold - relief_threshold

        row = next((d for d in slip.deductions if d.salary_component == "Income Tax"), None)
        if row:
            row.amount = monthly_tax
            print("Updated existing Income Tax deduction row.")
        else:
            slip.append("deductions", {
                "salary_component": "Income Tax",
                "amount": monthly_tax
            })
            print("Appended new Income Tax deduction row.")

        slip.calculate_net_pay()
        print(f"--- Completed Tax Update for {slip.name} ---\n")
    slip.calculate_net_pay()
    

def update_employee_payroll_details(slip, method):
    from frappe.utils import getdate, flt

    employee = slip.employee
    start_date = getdate(slip.start_date)
    payroll_month = start_date.strftime("%B")
    payroll_year = start_date.strftime("%Y")
    payroll_month_number = start_date.month

    # Extract only what’s needed
    gross_pay = flt(slip.gross_pay)
    print(gross_pay,"ll")
    lop_hrs = flt(slip.custom_time_loss_in_hours_deduction)

    # Use next() with generator for faster lookup
    tax_paid = flt(next(
        (row.amount for row in slip.deductions if row.salary_component == "Income Tax"),
        0
    ))

    # Get or create the document
    doc = frappe.get_doc("Employee Payroll Details", frappe.db.get_value(
        "Employee Payroll Details",
        {
            "employee": employee,
            "payroll_month": payroll_month,
            "payroll_year": payroll_year
        },
        "name"
    )) if frappe.db.exists("Employee Payroll Details", {
        "employee": employee,
        "payroll_month": payroll_month,
        "payroll_year": payroll_year
    }) else frappe.new_doc("Employee Payroll Details")

    # Assign fields
    doc.update({
        "start_date":slip.start_date,
        "end_date":slip.end_date,
        "employee": employee,
        "da":slip.custom_dearness_allowence_percentage,
        "hra":slip.custom_hra,
        "payroll_month": payroll_month,
        "payroll_year": payroll_year,
        "payroll_month_number": payroll_month_number,
        "gross_pay": gross_pay,
        "lop_hrs": lop_hrs,
        "net_pay" : gross_pay - lop_hrs,
        "tax_paid": tax_paid
    })

    doc.save(ignore_permissions=True)

def enforce_society_deduction_limit(doc, method):
    doc.calculate_net_pay()
    total_earnings = sum([row.amount for row in doc.earnings])
    total_deductions = sum([row.amount for row in doc.deductions])
    net_salary = total_earnings - total_deductions

    for row in doc.deductions:
        if row.salary_component == "Society":
            if row.amount > 0.75 * net_salary:
                row.amount = 0
                # frappe.msgprint("Society deduction exceeds 75% of net salary and has been set to 0.")



def create_benevolent_fund_log(doc, method):
    if not doc.employee:
        return

    # Check if employee is eligible
    is_beneficiary = frappe.db.get_value('Employee', doc.employee, 'custom_has_benevolent_fund_contribution')
    if not is_beneficiary:
        return

    # Check if Benevolent Fund component is present and its amount is 0
    fund_amount = 0
    for row in doc.deductions:
        if row.salary_component == "Benevolent  Fund":
            fund_amount = row.amount or 0
            break

    if fund_amount == 0:
        start_date = getdate(doc.start_date)
        payroll_month = start_date.strftime("%m")
        payroll_year = start_date.strftime("%Y")

        # Avoid duplicate logs (e.g. when an amended slip is re-submitted)
        exists = frappe.db.exists("Benevolent Fund Log", {
            "employee_id": doc.employee,
            "payroll_month": payroll_month,
            "payroll_year":payroll_year
        })
        if not exists:
            frappe.get_doc({
                "doctype": "Benevolent Fund Log",
                "employee_id": doc.employee,
                "payroll_month": payroll_month,
                "payroll_year":payroll_year
            }).insert(ignore_permissions=True)



from frappe.utils import getdate

def set_pending_benevolent_fund(doc, method):
    start = getdate(doc.start_date)
    month_number = start.month
    year = start.year

    # Get the best matching Payroll Master Setting
    setting = get_previous_payroll_master_settings(year, month_number)
    if not doc.employee:
        return
    MONTHLY_AMOUNT = setting.benevolent_fund
    # Check eligibility
    is_beneficiary = frappe.db.get_value("Employee", doc.employee, "custom_has_benevolent_fund_contribution")
    if not is_beneficiary:
        doc.custom_benevolent_fund = 0
        return

    
    gross = doc.gross_pay or 0
    to_deduct = 0

    # Get unpaid logs in oldest-to-newest order
    unpaid_logs = frappe.get_all("Benevolent Fund Log",
        filters={"employee_id": doc.employee, "status": "Unpaid"},
        fields=["name", "amount"],
        order_by="payroll_year asc, payroll_month asc"
    )

    remaining_gross = gross
    for log in unpaid_logs:
        amt = log.amount or MONTHLY_AMOUNT
        if remaining_gross >= amt:
            to_deduct += amt
            remaining_gross -= amt
        else:
            break

    # Now check if current month can be included
    if remaining_gross >= MONTHLY_AMOUNT:
        to_deduct += MONTHLY_AMOUNT

    doc.custom_benevolent_fund = to_deduct

def mark_paid_benevolent_logs(doc, method):
    if not doc.employee:
        return

    is_beneficiary = frappe.db.get_value("Employee", doc.employee, "custom_has_benevolent_fund_contribution")
    if not is_beneficiary:
        return

    # Use what was actually deducted, not custom_benevolent_fund: the structure skips the
    # deduction when BP is 0 (full LOP), and a month that paid nothing must not clear logs.
    remaining_amount = sum(
        flt(row.amount) for row in doc.deductions if row.salary_component == "Benevolent  Fund"
    )
    if not remaining_amount:
        return

    start = getdate(doc.start_date)
    setting = get_previous_payroll_master_settings(start.year, start.month)
    monthly_amount = flt(setting.benevolent_fund) if setting else 0

    # Fetch unpaid logs in chronological order
    unpaid_logs = frappe.get_all("Benevolent Fund Log",
        filters={"employee_id": doc.employee, "status": "Unpaid"},
        fields=["name", "amount"],
        order_by="payroll_year asc, payroll_month asc"
    )

    for log in unpaid_logs:
        # Same per-month amount set_pending_benevolent_fund used to build the deduction
        amt = flt(log.amount) or monthly_amount
        if remaining_amount >= amt:
            frappe.db.set_value("Benevolent Fund Log", log.name, {
                "status": "Paid",
                "salary_slip":doc.name
            })
            remaining_amount -= amt
        else:
            break

def reset_benevolent_logs_on_cancel(doc, method):
    if not doc.employee:
        return

    # Bulk update logs where salary slip is linked to this one
    frappe.db.sql("""
        UPDATE `tabBenevolent Fund Log`
        SET status = 'Unpaid', salary_slip = NULL
        WHERE employee_id = %s AND salary_slip = %s AND status = 'Paid'
    """, (doc.employee, doc.name))


def create_pf_detailed_summary(doc, method):
    from frappe.utils import getdate

    # If employment type is Apprentice, do nothing
    if doc.custom_employment_type == "Apprentice":
        return

    if not doc.start_date or not doc.employee:
        return

    # Extract year and month from start_date
    start_date = getdate(doc.start_date)
    payroll_month = start_date.strftime("%m")
    payroll_year = start_date.strftime("%Y")

    # Get LOP Deduction and LOP Refund from salary components
    lop_in_hours = 0
    lop_refund = 0
    pf = 0
    voluntary_pf = 0

    # if doc.custom_time_loss_in_hours_deduction:
    #     lop_in_hours = doc.custom_time_loss_in_hours_deduction
    # elif doc.custom_employee_reimbursement_wages:
    #     lop_refund = doc.custom_employee_reimbursement_wages
    
    # for comp in doc.deductions:
    #     if comp.salary_component in ["Employee PF", "PF Deduction"]:
    #         pf = comp.amount
    for comp in doc.earnings:
        if comp.salary_component == "LOP Refund":
            lop_refund = comp.amount

    for comp in doc.deductions:

        if comp.salary_component == "LOP (in Hours) Deduction":
            lop_in_hours = comp.amount
        
        elif comp.salary_component in ["Employee PF", "PF Deduction"]:
            pf = comp.amount
        elif comp.salary_component == "Voluntary PF":
            voluntary_pf = comp.amount

    # Check if record exists
    existing = frappe.db.exists("PF Detailed Log", {
        "employee": doc.employee,
        "payroll_month": payroll_month,
        "payroll_year": payroll_year
    })
    
    values = {
        "employee": doc.employee,
        "payroll_month": payroll_month,
        "total_earnings":doc.gross_pay,
        "payroll_year": payroll_year,
        "da_percentage": doc.custom_dearness_allowence_percentage,
        "lop_in_hours": lop_in_hours,
        "lop_refund": lop_refund,
        "reimbursement_hra": doc.custom_reimbursement_hra_amount,
        "pf":pf,
        "voluntary_pf":voluntary_pf,
        "salary_slip": doc.name,
        "return_days": doc.custom_uploaded_leave_without_pay,
        # "lop_days": doc.custom_uploaded_leave_without_pay

    }

    if existing:
        pf_doc = frappe.get_doc("PF Detailed Log", existing)
        pf_doc.update(values)
        pf_doc.save(ignore_permissions=True)
    else:
        frappe.get_doc({
            "doctype": "PF Detailed Log",
            **values
        }).insert(ignore_permissions=True)

from frappe.utils import getdate

def final_calculation(doc, method):
    doc.compute_component_wise_year_to_date()

    # Determine fiscal year start (April 1 of the year of start_date)
    fiscal_year_start = getdate(doc.start_date).replace(month=4, day=1)
    start_date = getdate(doc.start_date)
    if start_date.month < 4:
        fiscal_year_start = start_date.replace(year=start_date.year - 1, month=4, day=1)
    else:
        fiscal_year_start = start_date.replace(month=4, day=1)


    for row in doc.deductions:
        if row.salary_component == "Society":
            society_ytd = frappe.db.sql(
                """
                SELECT COALESCE(SUM(sd.amount), 0)
                FROM `tabSalary Slip` ss
                JOIN `tabSalary Detail` sd ON sd.parent = ss.name
                WHERE ss.docstatus IN (0, 1)
                  AND ss.employee = %s
                  AND sd.salary_component = %s
                  AND ss.start_date >= %s
                  AND ss.end_date <= %s
                """,
                (doc.employee, "Society", fiscal_year_start, doc.end_date),
            )[0][0] or 0

            # society_ytd += row.amount
            row.year_to_date = society_ytd

    doc.calculate_net_pay()
    doc.set_net_pay()




# def apprentice_working_days(doc, method):
#     end_date = getdate(doc.end_date)
#     start_date = getdate(doc.start_date)
#     if doc.custom_employment_type == "Apprentice":
#         # Get apprentice contract end date
#         app_end_date = getdate(frappe.db.get_value('Employee', doc.employee, 'contract_end_date'))
#         doj = getdate(frappe.db.get_value('Employee', doc.employee, 'date_of_joining'))
        

#         # frappe.msgprint(f"Apprentice End Date: {app_end_date}, Salary Slip End Date: {end_date}")

#         if app_end_date and app_end_date < end_date :
#             print("rrrrrrrrrrrrrrrrrrrrrrrrr")
#             # Calculate number of working days after apprentice contract ends
#             total_working_days = (app_end_date - start_date).days + 1
#             # frappe.msgprint(f"Total working days after apprentice contract end: {total_working_days}")
#             doc.custom_weekly_payment_days = total_working_days
#         elif doj > start_date and doj <= end_date:
#             print("hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh")
#             # Calculate number of working days from date of joining to end date
#             total_working_days = (end_date - doj).days + 1
#             frappe.msgprint(f"Total working days from date of joining: {total_working_days}")
#             doc.custom_weekly_payment_days = total_working_days
#         else:
#             print("dddddddddddddddddddddddddddddddddddddd")
#             doc.custom_weekly_payment_days = 30
#     elif doc.custom_employment_type in ["Worker", "Officer"]:
#         doc.custom_weekly_payment_days = (end_date - start_date).days + 1




from frappe.utils import getdate


def apprentice_working_days(doc, method):
    start_date = getdate(doc.start_date)
    end_date = getdate(doc.end_date)

    # Default value
    doc.custom_weekly_payment_days = 0

    # Fetch employee dates once
    employee = frappe.db.get_value(
        "Employee",
        doc.employee,
        ["date_of_joining", "contract_end_date"],
        as_dict=True
    )

    doj = getdate(employee.date_of_joining) if employee and employee.date_of_joining else None
    app_end_date = getdate(employee.contract_end_date) if employee and employee.contract_end_date else None

    # -------------------------------
    # APPRENTICE LOGIC
    # -------------------------------
    if doc.custom_employment_type == "Apprentice":

        # RULE 1: Apprentice joining on 31st → No salary for that month
        if (
            doj
            and doj.day == 31
            and doj.month == start_date.month
            and doj.year == start_date.year
        ):
            doc.custom_weekly_payment_days = 0
            return

        # RULE 2: Apprentice contract ends within salary period
        if app_end_date and start_date <= app_end_date < end_date:
            doc.custom_weekly_payment_days = (app_end_date - start_date).days + 1
            return

        # RULE 3: Apprentice joins mid-period (not on 31st)
        if doj and start_date < doj <= end_date:
            doc.custom_weekly_payment_days = (end_date - doj).days + 1
            return

        # RULE 4: Apprentice active for full period
        doc.custom_weekly_payment_days = (end_date - start_date).days + 1
        return

    # -------------------------------
    # WORKER / OFFICER LOGIC
    # -------------------------------
    if doc.custom_employment_type in ["Workers", "Officers","Canteen Employee"]:
        doc.custom_weekly_payment_days = (end_date - start_date).days + 1



# from frappe.utils import getdate, add_days


# def apprentice_working_days(doc, method):
#     """
#     Fixed 30-day payroll with strict 12-month (360-day) cap.

#     Rules:
#     - Fixed 30-day month
#     - Apprentice joining on 31st → no salary for joining month
#     - Joining on 30th → salary allowed
#     - Contract end = DOJ + 1 year - 1 day
#     - Total payable days never exceed 360
#     """

#     start_date = getdate(doc.start_date)
#     end_date = getdate(doc.end_date)

#     if not start_date or not end_date or start_date > end_date:
#         doc.custom_weekly_payment_days = 0
#         return

#     # =======================
#     # APPRENTICE
#     # =======================
#     if doc.custom_employment_type == "Apprentice":

#         employee = frappe.get_doc("Employee", doc.employee)
#         doj = getdate(employee.date_of_joining)

#         # Enforce contract end = DOJ + 1 year - 1 day
#         contract_end = add_days(doj.replace(year=doj.year + 1), -1)

#         # Check joining month
#         is_joining_month = (
#             doj.year == start_date.year
#             and doj.month == start_date.month
#         )

#         # SPECIAL RULE: Joining on 31st → NO salary for that month
#         if is_joining_month and doj.day == 31:
#             doc.custom_weekly_payment_days = 0
#             return

#         # Determine effective period
#         effective_start = max(start_date, doj)
#         effective_end = min(end_date, contract_end)

#         if effective_start > effective_end:
#             doc.custom_weekly_payment_days = 0
#             return

#         # -----------------------
#         # FIXED 30-DAY CALCULATION
#         # -----------------------
#         start_day = min(effective_start.day, 30)
#         end_day = min(effective_end.day, 30)

#         payable_days = end_day - start_day + 1

#         # Safety: never allow negative or single-day salary
#         if payable_days <= 0:
#             doc.custom_weekly_payment_days = 0
#         else:
#             doc.custom_weekly_payment_days = payable_days

#     # =======================
#     # WORKER / OFFICER
#     # =======================
#     elif doc.custom_employment_type in ("Worker", "Officer"):
#         doc.custom_weekly_payment_days = 30

#     else:
#         doc.custom_weekly_payment_days = 0


# from frappe.utils import getdate

# def apprentice_working_days(doc, method):
#     end_date = getdate(doc.end_date)
#     start_date = getdate(doc.start_date)

#     if doc.custom_employment_type == "Apprentice":
#         app_end_date = getdate(
#             frappe.db.get_value("Employee", doc.employee, "contract_end_date")
#         )
#         doj = getdate(
#             frappe.db.get_value("Employee", doc.employee, "date_of_joining")
#         )

#         payroll_month = start_date.month
#         payroll_year = start_date.year

#         # ✅ Case 1: Contract ends within payroll month
#         if (
#             app_end_date
#             and app_end_date.month == payroll_month
#             and app_end_date.year == payroll_year
#         ):
#             print("rrrrrrrrrrrrrrrrrrrrrrrrr")
#             end_day = min(app_end_date.day, 30)
#             doc.custom_weekly_payment_days = end_day

#         # ✅ Case 2: Joined within payroll month
#         elif (
#             doj.month == payroll_month
#             and doj.year == payroll_year
#         ):
#             print("hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh")
#             join_day = min(doj.day, 30)
#             doc.custom_weekly_payment_days = 30 - join_day + 1

#         # ✅ Case 3: Full month active
#         else:
#             print("dddddddddddddddddddddddddddddddddddddd")
#             doc.custom_weekly_payment_days = 30

#     elif doc.custom_employment_type in ["Worker", "Officer"]:
#         doc.custom_weekly_payment_days = (end_date - start_date).days + 1



def get_ssa_base_for_slip(doc):
    """Base pay from the Salary Structure Assignment applicable to this salary slip.

    Prefer the SSA in force on the 1st of the payroll month. Employees who join
    mid-month have no SSA on the 1st, so fall back to the one effective from their
    joining date (doc.actual_start_date) -- the same date HRMS itself uses to price
    the salary components.

    Returns None when the employee has no submitted SSA at all.
    """
    for as_on in (doc.start_date, getattr(doc, "actual_start_date", None)):
        if not as_on:
            continue

        base = frappe.db.get_value(
            "Salary Structure Assignment",
            filters={
                "employee": doc.employee,
                "from_date": ["<=", getdate(as_on)],
                "docstatus": 1
            },
            fieldname="base",
            order_by="from_date desc"
        )

        if base is not None:
            return flt(base)

    return None


def set_actual_amounts(doc, method):
    total = 0
    total_ytd =0
    # Fetch related values only once
    ssa = get_ssa_base_for_slip(doc)

    base_salary = flt(ssa) if ssa is not None else 0


    emp = frappe.db.get_value(
        "Employee",
        doc.employee,
        [
            "custom_service_weightage_emp",
            "custom_vehicle_type",
            "custom_no_of_children_eligible_for_cea",
            "employment_type",
            "custom_has_uniform"
        ],
        as_dict=True
    )

    for row in doc.earnings:
        if row.abbr in ["BP","B"]:
            row.custom_actual_amount = base_salary if ssa is not None else 0
            global actual_base
            actual_base = row.custom_actual_amount
            total += row.custom_actual_amount

        elif row.abbr == "SW":
            row.custom_actual_amount = emp.custom_service_weightage_emp if emp else 0
            total += row.custom_actual_amount

        elif row.abbr == "VDA":
            row.custom_actual_amount = round_half_up((base_salary+emp.custom_service_weightage_emp) * doc.custom_dearness_allowence_percentage )if emp else 0
            total += row.custom_actual_amount
            global actual_da
            actual_da = row.custom_actual_amount
        
        elif row.abbr == "HRA":
            row.custom_actual_amount = round_half_up ((base_salary+emp.custom_service_weightage_emp) * doc.custom_hra )if emp else 0
            total += row.custom_actual_amount
        
        elif row.abbr == "Canteen Subsidy":
            row.custom_actual_amount= doc.custom_canteen_subsidy
            total += row.custom_actual_amount
        
        elif row.abbr == "Medical Allowance":
            row.custom_actual_amount= (1400 if base_salary <= 29699 else 1700 if base_salary <= 34000 else 2000)
            total += row.custom_actual_amount
        
        elif row.abbr == "Conv. Allowance":
            row.custom_actual_amount= (1400 if emp.custom_vehicle_type == "4 Wheeler" else 750 if emp.custom_vehicle_type == "2 Wheeler" else 350 if emp.custom_vehicle_type == "Others" else 0)
            total += row.custom_actual_amount

        # elif row.abbr == "Children Education Allowance":
        #     # For other components, either copy row.amount or set to 0
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount

        elif row.abbr == "Children Education Allowance":

            no_of_children = cint(emp.custom_no_of_children_eligible_for_cea) if emp else 0

            row.custom_actual_amount = (
                800 if no_of_children > 1
                else 400 if no_of_children > 0
                else 0
            )

            total += row.custom_actual_amount

        # elif row.abbr == "Washing Allowance":
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount

        elif row.abbr == "Washing Allowance":

            if (
                emp
                and emp.employment_type == "Workers"
                and emp.custom_has_uniform == 1
            ):
                row.custom_actual_amount = doc.custom_washing_allowance
            else:
                row.custom_actual_amount = 0

            total += row.custom_actual_amount
        
        # elif row.abbr == "Book Allowance":
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount

        elif row.abbr == "Book Allowance":

            if emp and emp.employment_type == "Officers":
                row.custom_actual_amount = doc.custom_book_allowance
            else:
                row.custom_actual_amount = 0

            total += row.custom_actual_amount

        # elif row.abbr == "Spectacle Allowance":
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount

        elif row.abbr == "Spectacle Allowance":

            if (
                emp
                and emp.employment_type == "Workers"
                and getdate(doc.start_date).day == 1
            ):
                row.custom_actual_amount = doc.custom_spectacle_allowance
            else:
                row.custom_actual_amount = 0

            total += row.custom_actual_amount

        # elif row.abbr == "SA":
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount

        elif row.abbr == "SA":

            if (
                emp
                and emp.employment_type == "Workers"
                and getdate(doc.start_date).day == 1
            ):
                row.custom_actual_amount = doc.custom_spectacle_allowance
            else:
                row.custom_actual_amount = 0

            total += row.custom_actual_amount        

        # elif row.abbr == "Stitching Allowance":
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount

        
        elif row.abbr == "Stitching Allowance":

            if (
                emp
                and emp.employment_type == "Workers"
                and emp.custom_has_uniform == 1
            ):
                row.custom_actual_amount = doc.custom_stitching_allowance
            else:
                row.custom_actual_amount = 0

            total += row.custom_actual_amount

        # elif row.abbr == "Overtime Wages":
        #     row.custom_actual_amount = row.amount
        #     total += row.custom_actual_amount



    doc.custom_gross_actual_amount=total

    for row in doc.deductions:
        # Add the YTD value (if None, treat as 0)
        total_ytd += (row.year_to_date or 0)

    # Assign to your custom field
    doc.custom_gross_deduction_year_to_date = total_ytd

    # Get Financial Year based on salary slip date
    start_date = getdate(doc.start_date)

    month_number = start_date.month
    year = start_date.year

    # FY runs April → March
    if month_number >= 4:
        fy_start_year = year
        fy_end_year = year + 1
    else:
        fy_start_year = year - 1
        fy_end_year = year

    fy_start = date(fy_start_year, 4, 1)
    fy_end = date(fy_end_year, 3, 31)

    print("FY Start:", fy_start)
    print("FY End:", fy_end)

    # YTD of Days Section (WITH FY FILTER)

    # days actually paid, matching the Total Days row of the Salary Slip Final print format
    payment_days = frappe.db.sql("""
        SELECT SUM(CASE
            WHEN ss.custom_employment_type IN ('Workers', 'Officers')
                 AND IFNULL(ss.custom_payroll_days, 0) NOT IN (0, 30)
            THEN ss.custom_payroll_days
            ELSE IFNULL(ss.custom_weekly_payment_days, 0)
        END)
        FROM `tabSalary Slip` AS ss 
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
        AND ss.name != %s
    """, (doc.employee, fy_start, fy_end, doc.name or ""))

    # this slip's own days are not in the database yet (or are the stale saved ones), so they are added here
    doc.custom_payment_days_ytd = flt(payment_days[0][0] if payment_days else 0) + flt(
        doc.custom_payroll_days
        if doc.custom_employment_type in ("Workers", "Officers") and flt(doc.custom_payroll_days) not in (0, 30)
        else doc.custom_weekly_payment_days
    )


    doc.custom_conveyance_days_ytd = frappe.db.sql("""
        SELECT SUM(ss.custom_conveyance_days)
        FROM `tabSalary Slip` AS ss
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
    """, (doc.employee, fy_start, fy_end))[0][0] or 0


    custom_lop_refund_days_ytd = frappe.db.sql("""
        SELECT SUM(ss.custom_lop_refund_days)
        FROM `tabSalary Slip` AS ss
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
    """, (doc.employee, fy_start, fy_end))

    doc.custom_lop_refund_days_ytd = (
        custom_lop_refund_days_ytd[0][0] or 0
    )


    doc.custom_lop_refund_hrs_ytd = frappe.db.sql("""
        SELECT SUM(ss.custom_lop_refund_hrs)
        FROM `tabSalary Slip` AS ss
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
    """, (doc.employee, fy_start, fy_end))[0][0] or 0


    doc.custom_lop_hrs_ytd = frappe.db.sql("""
        SELECT SUM(ss.custom_lop_hrs)
        FROM `tabSalary Slip` AS ss
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
    """, (doc.employee, fy_start, fy_end))[0][0] or 0


    doc.custom_lop_days_ytd = frappe.db.sql("""
        SELECT SUM(ss.custom_uploaded_leave_without_pay)
        FROM `tabSalary Slip` AS ss
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
    """, (doc.employee, fy_start, fy_end))[0][0] or 0


    doc.custom_ot_hrs_ytd = frappe.db.sql("""
        SELECT SUM(ss.custom_ot_hrs)
        FROM `tabSalary Slip` AS ss
        WHERE ss.employee = %s
        AND ss.docstatus != 2
        AND ss.start_date >= %s
        AND ss.end_date <= %s
    """, (doc.employee, fy_start, fy_end))[0][0] or 0

def set_weekly_present_days_from_canteen(doc,method):
    self=doc
    """Set custom_weekly_present_days from Canteen Employee Attendace if a matching record exists"""
    if not (self.start_date and self.end_date and self.employee):
        return

    # Directly join parent and child tables to get present_days in one query
    present_days = frappe.db.sql(
        """
        SELECT child.present_days, child.tl_hours, child.other_deductions
        FROM `tabCanteen Employee Attendance` AS parent
        JOIN `tabUploaded Details` AS child
            ON child.parent = parent.name
        WHERE parent.from_date = %s
            AND parent.to_date = %s
            AND child.employee = %s
            AND child.parenttype = 'Canteen Employee Attendance'
            AND child.parentfield = 'employee_attendance'
        LIMIT 1
        """,
        (self.start_date, self.end_date, self.employee),
        as_dict=True,
    )
    print(f"Present Days Query Result: {present_days}",doc.custom_current_basic_pay_,"Base")

    if present_days:
        record = present_days[0]
        doc.custom_weekly_present_days = record.present_days
        doc.custom_lop_hrs = record.tl_hours
        base = _get_bp_from_ssa(doc.employee, doc.end_date)
        if base:
            doc.custom_time_loss_in_hours_deduction = round_half_up(base / 8 * doc.custom_lop_hrs)
        print(f"Setting custom_weekly_present_days to {doc.custom_lop_hrs} for {record.tl_hours}")
        doc.custom_other = record.other_deductions
# import frappecustom_other

def add_society_deduction(doc, method):
    """Add society deductions for this salary slip if payroll_date falls within the pay period."""
    doc.calculate_net_pay()
    if not (doc.employee and doc.start_date and doc.end_date):
        return

    # Prepare a set of (salary_component, amount) already in deductions
    # existing = {(d.salary_component, float(d.amount)) for d in doc.deductions}

    # Fetch matching society deductions directly using DB filter
    society_records = frappe.get_all(
        "Society Deduction",
        filters={
            "employee": doc.employee,
            "payroll_date": ["between", [doc.start_date, doc.end_date]],
        },
        fields=["salary_component", "amount"]
    )
    # if doc.custom_society_deduction == 0:
    doc.custom_society_deduction = society_records[0].amount if society_records else 0
    society_row = next((row for row in doc.deductions if row.salary_component == "Society"), None)
    print(f"Societyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy deduction: {society_row}")
    doc.calculate_net_pay()
 

DEFAULT_DEDUCTION_CAP = 75


def get_deduction_cap(doc):
    """Deduction Cap (% of earnings) of the Payroll Master Setting of the slip's month (the latest one up to that
    month); 75 when it is not set."""
    start = getdate(doc.start_date)
    setting = get_previous_payroll_master_settings(start.year, start.month)
    return flt(setting.get("deduction_cap")) if setting and flt(setting.get("deduction_cap")) else DEFAULT_DEDUCTION_CAP


def apply_society_deduction_cap(doc, method):
    """
    Cap total deductions to the Deduction Cap (% of earnings, Payroll Master Setting) by adjusting Society
    deduction. Society is no longer an additional salary, so simply overwrite amount.
    """
    # Find Society row
    society_row = next((row for row in doc.deductions if row.salary_component == "Society"), None)
    additional_salary_exists = frappe.db.exists(
        "Additional Salary",
        {
            "employee": doc.employee,
            "salary_component": "Society",
            "docstatus": 1,
            "payroll_date": ["between", [doc.start_date, doc.end_date]]
        },
    )

    if additional_salary_exists:
        frappe.logger().info(
            f"[{doc.name}] Skipping Society deduction capping (Additional Salary present)"
        )
        return  # Let Additional Salary amo
    exgratia=0
    for row in doc.earnings:
        if row.salary_component == "Exgratia":
            ex_gratia = row.amount
    if not society_row:
        return  # Nothing to adjust
    doc.calculate_net_pay()
    total_earnings = sum(e.amount for e in doc.earnings) - exgratia
    max_deductions = total_earnings * get_deduction_cap(doc) / 100
    total_deductions = sum(d.amount for d in doc.deductions) - exgratia

    print(f"Societyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy deduction cap check: Max={max_deductions}, Current={total_deductions}")

    if total_deductions <= max_deductions:
        return  # No capping needed

    excess = total_deductions - max_deductions
    print("excess:", excess)

    # Reduce the society amount by excess, not below 0
    adjusted_amount = max(society_row.amount - excess, 0)

    # Round down to nearest 1000
    adjusted_amount = (adjusted_amount // 1000) * 1000
    # adjusted_amount = round_to_client_logic(adjusted_amount)

    society_row.amount = adjusted_amount if adjusted_amount > 1000 else 0
    doc.custom_society_deduction = adjusted_amount if adjusted_amount > 1000 else 0

    # Recompute totals
    doc.total_deduction = sum(d.amount for d in doc.deductions)
    doc.net_pay = doc.gross_pay - doc.total_deduction
    doc.custom_gross_deduction_year_to_date = sum((d.year_to_date or 0) for d in doc.deductions)
    print(doc.custom_gross_deduction_year_to_date,"lllllll")
    doc.rounded_total = rounded(doc.net_pay)
    doc.compute_year_to_date()
    doc.compute_month_to_date()
 
    # doc.calculate_net_pay()

# Rounding logic as per client requirement
# def round_to_client_logic(amount):
#     """
#     Round amount to match client payroll logic:
#     - If amount ends in 1–249 → round down to nearest 500
#     - If amount ends in 250–749 → round to nearest 500
#     - If amount ends in 750–999 → round up to next 1000
#     This matches the two examples given by the client.
#     """
#     remainder = amount % 1000
    
#     if remainder <= 250:
#         return amount - remainder  # round down
#     elif remainder <= 750:
#         return amount - remainder + 500  # round to nearest 500
#     else:
#         return amount - remainder + 1000  # round up to next 1000




# def warn_yearly_components(doc, method=None):
#     employee = doc.employee
#     posting_date = getdate(doc.posting_date)

#     # Get financial year range
#     fiscal_year = get_fiscal_year(posting_date, company=doc.company)
#     fy_start, fy_end = fiscal_year[1], fiscal_year[2]
#     print(fy_start,fy_end,"llll")

#     warned_components = []

#     for row in doc.earnings:
#         component = frappe.get_cached_doc("Salary Component", row.salary_component)

#         if component.custom_is_annual_payout:
#             already_paid = frappe.db.exists(
#                 "Salary Detail",
#                 {
#                     "parenttype": "Salary Slip",
#                     "salary_component": row.salary_component,
#                     "employee": employee,
#                     "docstatus": 1,
#                     "posting_date": ["between", [fy_start, fy_end]],
#                 },
#             )

#             if already_paid:
#                 warned_components.append(row.salary_component)

#     if warned_components:
#         frappe.msgprint(
#             msg=f"""
#             <b>Warning:</b> The following yearly components were already processed in this financial year ({fiscal_year[0]}):<br>
#             <ul>
#                 {''.join(f'<li>{c}</li>' for c in warned_components)}
#             </ul>
#             """,
#             title="Yearly Component Already Processed",
#             indicator="orange"
#         )





def warn_yearly_components(doc, method=None):
    if doc.is_new():
        return  # avoid duplicate warning on draft reload

    employee = doc.employee
    posting_date = getdate(doc.posting_date)
    year = posting_date.year

    start_date = f"{year}-01-01"
    end_date = f"{year}-12-31"

    warned_components = []

    for row in doc.earnings:
        component = frappe.get_cached_doc("Salary Component", row.salary_component)

        if component.custom_is_annual_payout:

            already_paid = frappe.db.sql("""
                SELECT sd.salary_component
                FROM `tabSalary Detail` sd
                INNER JOIN `tabSalary Slip` ss ON sd.parent = ss.name
                WHERE ss.employee = %s
                AND ss.docstatus = 1
                AND ss.posting_date BETWEEN %s AND %s
                AND sd.salary_component = %s
                LIMIT 1
            """, (employee, start_date, end_date, row.salary_component))

            if already_paid:
                warned_components.append(row.salary_component)

    if warned_components:
        frappe.msgprint(
            msg=f"""
            <b>Warning:</b> The following components were already processed in {year}:<br>
            <ul>
                {''.join(f'<li>{c}</li>' for c in warned_components)}
            </ul>
            """,
            title="Yearly Component Already Processed",
            indicator="orange"
        )



def custom_skip_society(doc, method):
    """
    Remove Society components that came from Additional Salary
    so they don't appear as a separate deduction row.
    """
    # Filter deductions list: keep everything except linked Society
    new_deductions = []
    for d in doc.deductions:
        if (
            d.salary_component == "Society"
            and (d.additional_salary or getattr(d, "additional_salary", None))
        ):
            # Skip this row
            continue
        new_deductions.append(d)

    # doc.deductions = new_deductions


def set_medical_allowance_from_slabs(doc,method):
    from frappe.utils import getdate, flt

    if not (doc.employee and doc.start_date):
        return



    # Skip if Apprentice (no Medical Allowance applicable)
    emp_type = frappe.db.get_value("Employee", doc.employee, "employment_type")
    if emp_type and emp_type.lower().strip() == "apprentice":
        doc.custom_medical_allowance = 0
        frappe.log_error(f"Skipped Medical Allowance for Apprentice {doc.employee}", "Medical Allowance")
        return
    

    # Extract month/year from start_date
    payroll_month = getdate(doc.start_date).month
    payroll_year = getdate(doc.start_date).year

    # Fetch applicable Payroll Master Setting
    pms = get_previous_payroll_master_setting(doc,payroll_year, payroll_month)
    if not pms:
        frappe.throw("No applicable Payroll Master Setting found for Medical Allowance calculation.")
    
    # Ensure medical_allowance child table is not None or empty
    if not pms.medical_allowance:
        frappe.throw(f"No Medical Allowance data found in Payroll Master Setting for {payroll_month}-{payroll_year}.")
    
    # Get Base Pay from SSA (fallback to custom_base if needed)
    ssa_base = get_ssa_base_for_slip(doc)
    base = flt(ssa_base) or flt(getattr(doc, "base", 0))
    # frappe.log("Basic Pay",base)
    # if not base:
    #     frappe.throw("Unable to determine Base Pay for employee.")

    # Determine matched slab
    matched_amount = 0
    for row in pms.medical_allowance:
        from_amt = flt(row.from_base_pay or 0)
        to_amt = flt(row.to_base_pay or 0)
        if from_amt <= base <= to_amt:
            matched_amount = flt(row.amount)
            break

    if not matched_amount:
        frappe.throw(f"No matching Medical Allowance slab found for base ₹{base}.")

    # Compute prorated allowance
    uploaded_lwp = flt(getattr(doc, "custom_uploaded_leave_without_pay", 0))
    payroll_days = flt(getattr(doc, "custom_payroll_days"))
    frappe.log_error(message=f"Allowance: {payroll_days}", title="Debug Log")

    allowance=0

    if uploaded_lwp <= 10 and payroll_days == 30:
        allowance = matched_amount
    elif payroll_days != 30 and (payroll_days - uploaded_lwp) >= 20:
        # Short payroll month (mid-month joiner / relieved employee): still grant the
        # full allowance as long as more than 20 days were actually payable.
        allowance = matched_amount
    else:
        effective_days = 30 - ((30 - payroll_days) + uploaded_lwp)
        allowance = matched_amount * (effective_days / 30)
    frappe.log_error(message=f"Allowance: {allowance}", title="Debug Log")

    doc.custom_medical_allowance = round_half_up(allowance)
    


DAYS_IN_MONTH_FIXED = 30


def set_subsistence_allowance(slip, method=None):


    start = getdate(slip.start_date)
    month_number = start.month
    year = start.year
    setting = frappe.get_doc("Payroll Master Setting",{"payroll_month_number":month_number,"payroll_year":year})
    DAYS_IN_MONTH_FIXED = setting.payroll_days
    print(setting,DAYS_IN_MONTH_FIXED)
    print("\n[SA DEBUG] ---- set_subsistence_allowance ----")
    print(f"[SA DEBUG] Slip: {getattr(slip,'name',None)}  Emp: {slip.employee}")

    emp = frappe.get_doc("Employee", slip.employee)
    susp_from = emp.get("custom_payroll_effected_from")
    frappe.log_error(message=f"Allowance: {susp_from}", title="Debug Log")

    print(f"[SA DEBUG] suspension_from(raw): {susp_from}")

    if not susp_from:
        print("[SA DEBUG] No suspension_from set → SA = 0")
        slip.custom_subsistence_allowance = 0.0
        slip.custom_subsistence_hra = 0.0
        print("[SA DEBUG] ---- end set_subsistence_allowance ----\n")
        return

    susp_from = getdate(susp_from)
    susp_to = emp.get("custom_payroll_effected_to")
    susp_to = getdate(susp_to) if susp_to else None
    print(f"[SA DEBUG] suspension_from: {susp_from}  suspension_to: {susp_to}")

    # Slip period (calendar) + enforce 30 payroll days for SA
    p_start = getdate(slip.start_date)
    p_end_calendar = getdate(slip.end_date)
    p_end = min(p_end_calendar, p_start + timedelta(days=DAYS_IN_MONTH_FIXED - 1))
    print(f"[SA DEBUG] slip period (calendar): {p_start} → {p_end_calendar}")
    print(f"[SA DEBUG] slip period (30-day for SA): {p_start} → {p_end}")

    # Overlap of slip (30-day window) with suspension (cap by susp_to)
    overlap_start = max(p_start, susp_from)
    overlap_end = min(p_end, susp_to) if susp_to else p_end
    print(f"[SA DEBUG] overlap (30-day enforced): {overlap_start} → {overlap_end}")

    if overlap_end < overlap_start:
        print("[SA DEBUG] No overlap in this slip → SA = 0")
        slip.custom_subsistence_allowance = 0.0
        slip.custom_subsistence_hra = 0.0
        print("[SA DEBUG] ---- end set_subsistence_allowance ----\n")
        return

    # Monthly rates (fractions) from slip
    bp = _get_bp_from_ssa(slip.employee, p_start)
    sw = frappe.db.get_value("Employee", slip.employee, "custom_service_weightage_emp") or 0.0
    da_rate = flt(slip.get("custom_dearness_allowence_percentage") or 0.0)  # e.g., 0.106
    hra_rate = flt(slip.get("custom_hra") or 0.0)                           # e.g., 0.16

    print(f"[SA DEBUG] bp: {bp}  sw: {sw}  da_rate: {da_rate}  hra_rate: {hra_rate}")

    # Monthly amounts
    monthly_da = round_half_up((bp + sw) * da_rate)
    monthly_hra = round_half_up((bp + sw) * hra_rate)
    monthly_stack = bp + monthly_da + monthly_hra

    print(f"[SA DEBUG] monthly_da: {monthly_da}  monthly_hra: {monthly_hra}  monthly_stack(BP+DA+HRA): {monthly_stack}")

    # Per-day rates (fixed 30 days)
    daily_stack = monthly_stack / DAYS_IN_MONTH_FIXED
    daily_hra = monthly_hra / DAYS_IN_MONTH_FIXED

    print(f"[SA DEBUG] daily_stack: {daily_stack}  daily_hra: {daily_hra}")

    # SA days = pure calendar overlap length inside the enforced 30-day window (no holidays)
    sa_days = (overlap_end - overlap_start).days + 1
    print(f"[SA DEBUG] sa_days (calendar within 30-day window): {sa_days}")

    # Slab-weighted days within THIS SLIP only (indices are 1-based from suspension start)
    abs_index_start = (overlap_start - susp_from).days + 1
    abs_index_end = abs_index_start + sa_days - 1

    days_50  = _bounded_overlap(abs_index_start, abs_index_end, 1, 90)
    days_75  = _bounded_overlap(abs_index_start, abs_index_end, 91, 180)
    days_100 = _bounded_overlap(abs_index_start, abs_index_end, 181, 10**9)

    print(f"[SA DEBUG] abs_idx_start: {abs_index_start}  abs_idx_end: {abs_index_end}  sa_days: {sa_days}")
    print(f"[SA DEBUG] slab days → 50%: {days_50}  75%: {days_75}  100%: {days_100}")

    # Weighted suspended days (never exceeds 30 when all at 100%)
    weighted_days = 0.50 * days_50 + 0.75 * days_75 + 1.00 * days_100
    print(f"[SA DEBUG] weighted_days: {weighted_days}")

    # Final (per-day × weighted days)
    total_allowance = daily_stack * weighted_days
    hra_allowance = daily_hra * weighted_days

    print(f"[SA DEBUG] total_allowance(before round): {total_allowance}  hra_allowance(before round): {hra_allowance}")

    slip.custom_subsistence_allowance = round_half_up(total_allowance)
    slip.custom_subsistence_hra = round_half_up(hra_allowance)
    frappe.log_error(message=f"Allowance: {total_allowance}", title="Debug Log")
    frappe.log_error(message=f"Allowance: {hra_allowance}", title="Debug Log")

    print(f"[SA DEBUG] SET → custom_subsistence_allowance: {slip.custom_subsistence_allowance}  custom_subsistence_hra: {slip.custom_subsistence_hra}")
    print("[SA DEBUG] ---- end set_subsistence_allowance ----\n")


# ---------- helpers ----------

def _bounded_overlap(a_start, a_end, b_start, b_end):
    """Inclusive overlap count between [a_start, a_end] and [b_start, b_end]."""
    lo = max(a_start, b_start)
    hi = min(a_end, b_end)
    return max(0, hi - lo + 1)

def _get_bp_from_ssa(employee, as_of_date):
    row = frappe.get_all(
        "Salary Structure Assignment",
        filters={"employee": employee, "from_date": ["<=", as_of_date], "docstatus": 1},
        fields=["base"],
        order_by="from_date desc",
        limit=1,
    )
    return flt(row[0].base) if row else 0.0


def set_final_exgratia(slip, method=None):
    """
    Number of days the employee was in the company during the PREVIOUS FY (Apr 1–Mar 31)
    using a 30/360 day count:
      - DOJ < prev_FY_start  -> 360
      - DOJ > prev_FY_end    -> 0
      - else DAYS360_european_inclusive(DOJ, prev_FY_end)  (cap at 360)
    Stores into slip.custom_working_days_in_previous_financial_year (if present).
    """
    emp = frappe.get_doc("Employee", slip.employee)
    doj_raw = emp.get("date_of_joining")
    doj = getdate(doj_raw) if doj_raw else None

    # previous FY bounds relative to the slip period
    ref = getdate(slip.start_date)
    if ref.month >= 4:
        prev_start = ref.replace(year=ref.year - 1, month=4, day=1)
        prev_end   = ref.replace(month=3, day=31)
    else:
        prev_start = ref.replace(year=ref.year - 2, month=4, day=1)
        prev_end   = ref.replace(year=ref.year - 1, month=3, day=31)

    if not doj:
        days = 360
    elif doj < prev_start:
        days = 360
    elif doj > prev_end:
        days = 0
    else:
        # DAYS360 (European) is start-exclusive -> add +1 for inclusive count
        base = _days360(doj, prev_end, european=True)
        days = min(360, max(0, base + 1))

    if hasattr(slip, "custom_working_days_in_previous_financial_year"):
        slip.custom_working_days_in_previous_financial_year = int(days)
    # return int(days)
    
    # print(f"[EXGRATIA DAYS360] DOJ={doj}, LastFYEnd={last_fy_end}, Days360={days_360}")



def update_ex_gratia_in_employee(self, method):
    """
    This function will be triggered after a salary slip is submitted. It will check if Ex Gratia is part of the earnings
    and update the `custom_actual_earnings` field in the Employee record.
    """
    # Check if the salary slip has Ex Gratia in the earnings child table
    ex_gratia_amount = 0
    for earning in self.earnings:
        if earning.salary_component == "Exgratia":
            ex_gratia_amount = earning.amount
            break
    if ex_gratia_amount > 0:
        frappe.db.set_value(
            "Employee",
            self.employee,
            "custom_actual_earnings",
            ex_gratia_amount
        )
        print(f"Updated Ex Gratia for Employee {self.employee}: {ex_gratia_amount}")


def set_custom_payroll_days_for_suspended(slip, method=None):
    """
    For Suspended employees:
      custom_payroll_days = count of WORKED days in a fixed 30-day payroll window
                            [start_date, start_date+29], excluding holidays and
                            excluding suspension-overlap days.
    If suspension covers the entire 30-day window => result is 0.
    """
    emp = frappe.get_doc("Employee", slip.employee)
    if emp.custom_payroll_effected_from:
        # Fixed payroll window (monthly)
        p_start = getdate(slip.start_date)
        p_end = get_last_day(p_start)

        # Suspension window (may be open-ended)
        susp_from = emp.get("custom_payroll_effected_from")
        susp_to = emp.get("custom_payroll_effected_to")
        susp_from = getdate(susp_from) if susp_from else None
        susp_to = getdate(susp_to) if susp_to else None

        # If suspension covers entire month, return 0
        if susp_from and susp_from <= p_start and (susp_to is None or susp_to >= p_end):
            slip.custom_payroll_days = 0
            return

        # Get all dates in the payroll period
        def _daterange(d1, d2):
            for i in range((d2 - d1).days + 1):
                yield d1 + timedelta(days=i)
        
        window_dates = set(_daterange(p_start, p_end))
        
        # Get holiday dates
        holiday_dates = get_holiday_dates_for_employee(slip.employee, p_start, p_end)
        
        # Calculate suspended dates within the payroll window
        suspended_dates = set()
        if susp_from:
            # If suspension starts before payroll period, adjust start
            ov_start = max(p_start, susp_from)
            # If suspension has no end date, it continues to payroll end
            ov_end = min(p_end, susp_to) if susp_to else p_end
            
            if ov_start <= ov_end:
                suspended_dates = set(_daterange(ov_start, ov_end))
                print("sssssssssssssssssssssssssssssssssss",ov_start,ov_end,len(suspended_dates))
        
        # Worked days = all window dates minus holidays minus suspended dates
        worked_dates = len(suspended_dates)
        print("fffffffffffffffffffffffffff",len(window_dates),suspended_dates)
        worked_days = 30 - worked_dates

        slip.custom_payroll_days = max(0, worked_days)

def get_holiday_dates_for_employee(employee, start_date, end_date):
    """
    Returns a set of holiday dates between start_date and end_date
    for the employee's holiday list
    
    Args:
        employee (str): Employee ID
        start_date (date): Start date of the range
        end_date (date): End date of the range
    
    Returns:
        set: Set of holiday dates in the date range
    """
    start_date = getdate(start_date)
    end_date = getdate(end_date)
    
    # Get employee's holiday list
    holiday_list = frappe.db.get_value("Employee", employee, "holiday_list")
    
    if not holiday_list:
        return set()
    
    # Get all holidays in the date range
    holidays = frappe.get_all(
        "Holiday",
        filters={
            "parent": holiday_list, 
            "holiday_date": ["between", [start_date, end_date]]
        },
        pluck="holiday_date",
    )
    
    # Convert to date objects
    holiday_dates = {getdate(d) for d in (holidays or [])}
    return holiday_dates

# Alternative: Get holiday list from Company (if employee doesn't have one)
def get_holiday_dates_for_company(company, start_date, end_date):
    """
    Returns a set of holiday dates between start_date and end_date
    for the company's default holiday list
    """
    start_date = getdate(start_date)
    end_date = getdate(end_date)
    
    # Get company's default holiday list
    holiday_list = frappe.db.get_value("Company", company, "default_holiday_list")
    
    if not holiday_list:
        return set()
    
    # Get all holidays in the date range
    holidays = frappe.get_all(
        "Holiday",
        filters={
            "parent": holiday_list, 
            "holiday_date": ["between", [start_date, end_date]]
        },
        pluck="holiday_date",
    )
    
    # Convert to date objects
    holiday_dates = {getdate(d) for d in (holidays or [])}
    return holiday_dates

# If you need to use company's holiday list instead:
def get_holiday_dates_any_method(start_date, end_date, employee=None, company=None):
    """
    Flexible function to get holiday dates using either employee or company
    """
    if employee:
        return get_holiday_dates_for_employee(employee, start_date, end_date)
    elif company:
        return get_holiday_dates_for_company(company, start_date, end_date)
    else:
        return set()

DEDUCTION_COMPONENT = "Festival Advance Recovery"
MIRROR_FIELD = "custom_festival_advance_recovery"   # amount mirrored on slip
PERSIST_IDS_FIELD = "custom_fa_rows_to_mark"        # hidden Data/Small Text field

# ---------------- Validate: pick rows & set deduction ----------------

def festival_advance_recovery_validate(slip, method=None):
    cutoff = getdate(slip.start_date)

    gross = flt(slip.gross_pay) or 0.0
    other_deds = _sum_other_deductions(slip)              # exclude FA row
    available = max(0.0, gross - other_deds)              # cap so net never negative

    if available <= 0:
        _upsert_fa_deduction(slip, 0.0, [])
        return

    # Pending installments up to this period, oldest first
    rows = frappe.db.sql(
        """
        SELECT far.name, far.recovery_amount
        FROM `tabFestival Advance Recovery` far
        JOIN `tabFestival Advance Disbursement` fad ON far.parent = fad.name
        WHERE fad.employee = %s
          AND fad.docstatus = 1
          AND far.recovery_deducted = 0
          AND far.payroll_date <= %s
        ORDER BY far.payroll_date ASC, far.idx ASC
        """,
        (slip.employee, cutoff),
        as_dict=True,
    ) or []

    if not rows:
        _upsert_fa_deduction(slip, 0.0, [])
        return

    # Greedy pick without exceeding available (no partials)
    total = 0.0
    picked_ids = []
    for r in rows:
        amt = flt(r.recovery_amount)
        if total + amt <= available:
            total += amt
            picked_ids.append(r.name)
        if total >= available:
            break

    _upsert_fa_deduction(slip, total, picked_ids)


# ---------------- Submit: mark picked rows as recovered ----------------
# ---------------- Helpers ----------------

def _sum_other_deductions(slip):
    total = 0.0
    for row in (slip.get("deductions") or []):
        if (row.get("salary_component") or "") != DEDUCTION_COMPONENT:
            total += flt(row.get("amount"))
    return total

def _fa_amount_on_slip(slip):
    # prefer the actual deduction row; fallback to mirror field
    for d in (slip.get("deductions") or []):
        if (d.get("salary_component") or "") == DEDUCTION_COMPONENT:
            return flt(d.get("amount"))
    return flt(getattr(slip, MIRROR_FIELD, 0.0) or 0.0)

def _upsert_fa_deduction(slip, amount, picked_ids):
    amount = round(flt(amount), 2)

    # mirror amount
    if hasattr(slip, MIRROR_FIELD):
        setattr(slip, MIRROR_FIELD, amount)

    # persist picked row ids for submit
    if hasattr(slip, PERSIST_IDS_FIELD):
        setattr(slip, PERSIST_IDS_FIELD, ",".join(picked_ids))

    # upsert a single deduction row
    existing = None
    for row in (slip.get("deductions") or []):
        if (row.get("salary_component") or "") == DEDUCTION_COMPONENT:
            existing = row
            break

    if amount <= 0:
        if existing:
            (slip.get("deductions") or []).remove(existing)
        if hasattr(slip, "set_totals"): slip.set_totals()
        if hasattr(slip, "calculate_net_pay"): slip.calculate_net_pay()
        return

    if existing:
        existing.amount = amount
        existing.depends_on_payment_days = 0
    else:
        slip.append("deductions", {
            "salary_component": DEDUCTION_COMPONENT,
            "amount": amount,
            "depends_on_payment_days": 0,
        })

    if hasattr(slip, "set_totals"): slip.set_totals()
    if hasattr(slip, "calculate_net_pay"): slip.calculate_net_pay()



def create_festival_recovery(doc, method=None):
    """
    Auto-create Festival Advance Disbursement when Festival Advance is paid.
    disbursement_month = payroll month (YYYY-MM)
    Trigger: Salary Slip on_submit
    """

    festival_amount = 0

  
    for row in doc.earnings:
        if row.salary_component == "Festival Advance" and row.amount > 0:
            festival_amount = row.amount
            break

    if not festival_amount:
        return

 
    payroll_month = doc.start_date

 
    if frappe.db.exists("Festival Advance Disbursement", {
        "employee": doc.employee,
        "disbursement_month": payroll_month
    }):
        return

 
    disbursement = frappe.new_doc("Festival Advance Disbursement")
    disbursement.employee = doc.employee
    disbursement.employee_name = doc.employee_name
    disbursement.disbursement_month = payroll_month
    disbursement.festival_advance_amount = festival_amount
    disbursement.salary_slip = doc.name

    disbursement.insert(ignore_permissions=True)
    disbursement.submit()

    frappe.msgprint(
        f"Festival Advance recorded for {doc.employee} ({payroll_month})"
    )



def festival_advance_recovery_on_submit(slip, method=None):
    cutoff = getdate(slip.start_date)

    # 1) try using the persisted selection from validate
    picked_ids = []
    if hasattr(slip, PERSIST_IDS_FIELD):
        raw = (getattr(slip, PERSIST_IDS_FIELD) or "").strip()
        if raw:
            picked_ids = [x.strip() for x in raw.split(",") if x.strip()]

    # 2) if not present, recompute from final FA amount on the slip
    if not picked_ids:
        final_amt = _fa_amount_on_slip(slip)
        if final_amt <= 0:
            return

        rows = frappe.db.sql(
            """
            SELECT far.name, far.recovery_amount
            FROM `tabFestival Advance Recovery` far
            JOIN `tabFestival Advance Disbursement` fad ON far.parent = fad.name
            WHERE fad.employee = %s
              AND fad.docstatus = 1
              AND far.recovery_deducted = 0
              AND far.payroll_date <= %s
            ORDER BY far.payroll_date ASC, far.idx ASC
            """,
            (slip.employee, cutoff),
            as_dict=True,
        ) or []

        remaining = round(flt(final_amt), 2)
        for r in rows:
            amt = round(flt(r.recovery_amount), 2)
            if amt <= 0:
                continue
            if remaining >= amt:
                picked_ids.append(r.name)
                remaining = round(remaining - amt, 2)
            if remaining <= 0:
                break

    # 3) mark as recovered
    for rid in picked_ids:
        if frappe.db.exists("Festival Advance Recovery", rid):
            frappe.db.set_value("Festival Advance Recovery", rid, "recovery_deducted", 1)
            # If you add these optional fields on child, uncomment:
            # frappe.db.set_value("Festival Advance Recovery", rid, "deducted_in", slip.name)


disabled_list = []
import frappe
from frappe.utils import flt

def validate_additional_salaries(doc, method):
    """Full LOP month (or recurring Additional Salaries not less than the pay): the recurring Additional Salaries are
    not paid / recovered on this slip (their rows set to 0).

    They are switched off only while this slip is worked out, so that its recalculations (calculate_net_pay) do not
    bring them back, and switched on again when the slip is saved / submitted (reenable_additional_salaries): they
    carry on in the following months (a Housing Loan is recovered again once there is pay).
    """
    total_amount = 0

    # get recurring Additional Salaries for this employee
    add_sals = frappe.get_all(
        "Additional Salary",
        filters={"employee": doc.employee, "is_recurring": 1, "disabled": 0},
        fields=["name", "salary_component", "amount"]
    )

    if add_sals:
        for d in add_sals:
            total_amount += flt(d.amount)

    # lop_days = getattr(doc, "lop_days", 0)

    if add_sals and (lop_days == 30 or total_amount >= (actual_base - lop_diff)):
        by_component = {}
        for d in add_sals:
            by_component.setdefault(d.salary_component, []).append(d.name)
        disabled = doc.flags.setdefault("a3_disabled_additional_salaries", [])
        # zero out those components in Salary Slip; switch off their Additional Salaries for this slip only
        for row in doc.earnings + doc.deductions:
            for name in by_component.get(row.salary_component, []):
                if name not in disabled:
                    frappe.db.set_value("Additional Salary", name, "disabled", 1, update_modified=False)
                    disabled.append(name)
                row.amount = 0

    # refresh salary totals
    doc.set_totals()


def reenable_additional_salaries(doc, method=None):
    """Salary Slip (on update / on submit): switch on again the recurring Additional Salaries switched off while the
    slip was worked out (validate_additional_salaries)."""
    for name in doc.flags.get("a3_disabled_additional_salaries") or []:
        frappe.db.set_value("Additional Salary", name, "disabled", 0, update_modified=False)
    doc.flags.a3_disabled_additional_salaries = []


def reactivate_add_sal(doc,method):
    reenable_additional_salaries(doc)










import frappe
from datetime import datetime
from dateutil.relativedelta import relativedelta


def calculate_cea(employee, start_date, end_date=None):
    print("\n[CEA DEBUG] ---- calculate_cea ----")
    """
    Calculate Children Education Allowance dynamically for an employee,
    based on the previous month's Employee Details Change Log 
    and Payroll Master Setting (filtered by month/year).
    """

    # ----------------- Step 1: Parse Salary Slip period -----------------
    slip_start = datetime.strptime(start_date, "%Y-%m-%d")
    slip_end = datetime.strptime(end_date, "%Y-%m-%d")

    # Previous month period
    period_start = (slip_start - relativedelta(months=1)).replace(day=1)
    period_end = (slip_start - relativedelta(days=1))  # last day of previous month

    # ----------------- Step 2: Fetch Employee Details Change Log -----------------
    change_logs = frappe.db.get_list(
        "Employee Details Change Log",
        filters={
            "employee_id": employee,
            "component_type": "No. of Children for Eligible CEA",
            "effective_from": ("<=", period_end.strftime("%Y-%m-%d"))
        },
        fields=["value", "effective_from", "effective_to"],
        order_by="effective_from asc"
    )

    # Filter records that overlap previous month
    applicable_values = []
    for log in change_logs:
        eff_from = datetime.strptime(log["effective_from"], "%Y-%m-%d")
        eff_to = datetime.strptime(log["effective_to"], "%Y-%m-%d") if log["effective_to"] else period_end

        if eff_to >= period_start and eff_from <= period_end:
            applicable_values.append(int(log["value"] or 0))

    # ----------------- Step 3: Fallback to Employee Master -----------------
    if not applicable_values:
        emp = frappe.get_doc("Employee", employee)
        applicable_values = [int(emp.get("custom_no_of_children_eligible_for_cea") or 0)]

    # ----------------- Step 4: Fetch CEA rates from Payroll Master -----------------
    # Identify correct Payroll Master Setting for the *salary slip month*
    month_number = slip_end.month   # e.g. June → 6
    year_number = slip_end.year     # e.g. 2025

    payroll_master_name = frappe.db.get_value(
        "Payroll Master Setting",
        {
            "payroll_month_number": month_number,
            "payroll_year": year_number
        },
        "name"
    )

    if not payroll_master_name:
        frappe.throw(f"No Payroll Master Setting found for {month_number}-{year_number}")

    payroll_master = frappe.get_doc("Payroll Master Setting", payroll_master_name)
    rates = payroll_master.children_education_allowance or []
    rates_sorted = sorted(rates, key=lambda x: int(x.child_details))

    # ----------------- Step 5: Calculate CEA -----------------
    custom_children_education_allowance = 0
    for children_count in applicable_values:
        temp_amount = 0
        for rate in rates_sorted:
            if children_count >= int(rate.child_details):
                temp_amount = float(rate.amount)
        custom_children_education_allowance = max(custom_children_education_allowance, temp_amount)

    print("Custom CEA:", custom_children_education_allowance)
    return custom_children_education_allowance



def fetch_relation(doc, method):
    if not doc.employee:
        return

    employee = frappe.get_doc("Employee", doc.employee)
    if employee.get("custom_family_details"):
        first_relation = employee.custom_family_details[0]
        if not doc.custom_co:
            doc.custom_co = first_relation.name1
      


















































































































































# def calculate_deductions_totals(doc):
#     """
#     Calculate total deductions and total deductions YTD
#     from the Salary Slip deductions table.
#     """
#     total_current = sum(d.amount for d in doc.deductions)
#     total_ytd = sum(
#         getattr(d, "year_to_date", 0) or 0 for d in doc.deductions
#     )

#     return total_current, total_ytd

    
# import frappe
# from math import floor

# def apply_society_deduction_cap(doc, method):
#     """
#     1. Remove linked Society rows to avoid duplicates.
#     2. Fetch Society amount directly from Additional Salary if exists in period.
#     3. Adjust Society deduction so total deductions <= 75% of earnings.
#        If adjustment required, round down to nearest 1000.
#     """

#     # Remove all linked Society rows
#     doc.deductions = [
#         d for d in doc.deductions
#         if not (
#             d.salary_component == "Society"
#             and (getattr(d, "additional_salary", None))
#         )
#     ]

#     # Compute totals
#     total_earnings = sum(e.amount for e in doc.earnings)
#     max_deductions = total_earnings * 0.75
#     total_deductions = sum(d.amount for d in doc.deductions)

#     # If under the cap, no adjustment needed
#     if total_deductions <= max_deductions:
#         return

#     # Find Society Additional Salary for this period
#     additional_salary_amount = frappe.db.get_value(
#         "Additional Salary",
#         {
#             "employee": doc.employee,
#             "salary_component": "Society",
#             "payroll_date": ["between", [doc.start_date, doc.end_date]],
#             "docstatus": 1,
#         },
#         "amount",
#     ) or 0

#     # Excess amount over the 75% cap
#     excess = total_deductions + additional_salary_amount - max_deductions
#     if excess <= 0:
#         return  # No need to adjust

#     # Calculate final Society deduction
#     society_final = max(additional_salary_amount - excess, 0)

#     # Round down to nearest 1000
#     society_final = (society_final // 1000) * 1000

#     if society_final > 0:
#         # Append one clean Society row with adjusted value
#         doc.append("deductions", {
#             "salary_component": "Society",
#             "amount": society_final
#         })

#     # Refresh totals
#     doc.set_totals()


# # def calculate_current_actual_base(doc,method):
#     base= frappe.db.get_value('Employee',self.employee,'custom_basic_pay')
#     service_weightage=frappe.db.get_value('Employee',self.employee,'custom_service_weightage_emp')
#     other_payments=frappe.get_value(
#         "Payroll Master Setting",
#         {"payroll_month": month, "payroll_year": year},
#         ["dearness_allowance_", "house_rent_allowance", "stitching_allowance", "washing_allowance"],
#         as_dict=True
#     ) or {}



# def set_custom_medical_allowance(doc, method):
#     print("========== Setting Custom Medical Allowance ==========")


#     # 1. Get base salary from Salary Structure Assignment
#     base = frappe.db.get_value("Salary Structure Assignment", {
#         "employee": doc.employee,
#         "from_date": ["<=", doc.start_date],
#     }, "base")

#     if not base:
#         print("Base salary not found for employee.")
#         return

#     # 2. Fetch active Medical Allowance Slab
#     slab = frappe.get_all("Medical Allowance Slab", filters={"is_active": 1}, limit=1)
#     if not slab:
#         print("No active Medical Allowance Slab found.")
#         return

#     slab_doc = frappe.get_doc("Medical Allowance Slab", slab[0].name)

#     # 3. Get LOP days from Salary Slip or custom logic
#     lop_days = doc.custom_uploaded_leave_without_pay or 0
#     print(f"LOP Days: {lop_days}")

#     # 4. Check slab ranges in child table
#     for row in slab_doc.medical_allowance:
#         from_amt = row.get("from_base_pay") or 0
#         to_amt = row.get("to_base_pay")
#         allowance_amt = row.get("amount") or 0

#         print(f"Trying Slab: {from_amt} - {to_amt}, Amount: {allowance_amt}, Base: {base}")

#         # Handle open-ended slab
#         if to_amt in [0, None]:
#             if base >= from_amt:
#                 if lop_days > 10:
#                     proportionate = (allowance_amt / 30) * (30 - lop_days)
#                     doc.custom_medical_allowance = round(proportionate, 2)
#                     print(f"⚠️ LOP > 10: Proportionate Allowance: {doc.custom_medical_allowance}")
#                 else:
#                     doc.custom_medical_allowance = allowance_amt
#                     print(f"✅ Matched Open-Ended Slab: {from_amt} - ∞, Amount: {allowance_amt}")
#                 break

#         elif from_amt <= base <= to_amt:
#             if lop_days > 10:
#                 proportionate = (allowance_amt / 30) * (30 - lop_days)
#                 doc.custom_medical_allowance = round(proportionate, 2)
#                 print(f"⚠️ LOP > 10: Proportionate Allowance: {doc.custom_medical_allowance}")
#             else:
#                 doc.custom_medical_allowance = allowance_amt
#                 print(f"✅ Matched Slab: {from_amt} - {to_amt}, Amount: {allowance_amt}")
#             break
#     # doc.get_emp_and_working_day_details()
#     print("@@@@@@@@@@@@@salary slip core@@@@@@@@@@@@@@@@@@@@@@@")


# def set_custom_medical_allowance(doc, method=None):
#     # 1. Get base pay from Salary Structure Assignment
#     base = frappe.db.get_value("Salary Structure Assignment", {
#         "employee": doc.employee,
#         "from_date": ["<=", doc.start_date],
#         "docstatus": 1
#     }, "base")

#     if not base:
#         frappe.msgprint("Base salary not found in Salary Structure Assignment.")
#         return

#     # 2. Fetch medical_allowance child table from Payroll Master Settings
#     settings = frappe.get_single("Payroll Master Settings")
#     slabs = settings.get("medical_allowance") or []

#     if not slabs:
#         frappe.msgprint("No medical allowance slabs found in Payroll Master Settings.")
#         return

#     # 3. Find matching slab based on base pay
#     slab_amount = 0
#     for slab in slabs:
#         from_amt = slab.get("from_base_pay") or 0
#         to_amt = slab.get("to_base_pay") or 0
#         if from_amt <= base <= to_amt:
#             slab_amount = slab.get("amount") or 0
#             break
#         elif base > to_amt and to_amt == max(s.get("to_base_pay") or 0 for s in slabs):
#             # For open-ended final slab
#             slab_amount = slab.get("amount") or 0

#     # 4. Adjust for LOP if LOP days > 10
#     lop_days = doc.custom_uploaded_leave_without_pay or 0
#     if lop_days > 10:
#         slab_amount = round(((30 - lop_days) / 30) * slab_amount, 2)

#     # 5. Set value in custom field
#     doc.db_set("custom_medical_allowance", slab_amount)





# def set_professional_tax(doc, method):
#     print("@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@")
#     # Only apply tax in January (1) and July (7)
#     salary_month = getdate(doc.start_date).month
#     if salary_month not in [1, 7]:
#         return  # Do nothing in other months

#     if not doc.gross_pay:
#         return  # If gross pay is not available, exit
#     if doc.gross_pay ==0:
#         frappe.db.set_value("Salary Slip", doc.name, "custom_professional_tax", slab.tax_amount)
#     # Get active Profession Tax document
#     profession_tax = frappe.get_value("Profession Tax", {"is_active": 1}, "name")
#     if not profession_tax:
#         frappe.log_error("No active Profession Tax document found", "Professional Tax Calculation")
#         return

#     profession_tax_doc = frappe.get_doc("Profession Tax", profession_tax)
    
#     # Loop through tax slabs
#     for slab in profession_tax_doc.profession__tax_slab:
#         if slab.from_gross_salary <= doc.gross_pay <= slab.to_gross_salary:
#             doc.custom_professional_tax = slab.tax_amount
#             print(f"doc.gross_payyyyyyyyyyyyyyyy",{doc.gross_pay})
#             frappe.db.set_value("Salary Slip", doc.name, "custom_professional_tax", slab.tax_amount)
#             print(f"✅ [Professional Tax] Gross Pay: {doc.gross_pay} → Applied Tax: {slab.tax_amount}")
#             break  # Stop at first match
#         # else:
#         #     print(f"⚠️ [Professional Tax] No slab matched for Gross Pay: {doc.gross_pay}")
#     doc.calculate_net_pay()


# def set_overtime_wages(slip, method):
#     start_date = getdate(slip.start_date)
#     year = start_date.strftime("%Y")
#     month = start_date.strftime("%B")  # Example: 'April'

#     row = frappe.db.get_value(
#         "Employee Overtime Wages",
#         {
#             "employee_id": slip.employee,  # ✅ correct field name
#             "payroll_year": year,
#             "payroll_month": month
#         },
#         ["total_amount"],
#         as_dict=True
#     )

#     if row and row.get("total_amount"):
#         slip.custom_overtime_wages = row["total_amount"]
#         print(f"@@@@@@@@@@@@@@@@@@@@@@@@@@@@Overtime Total Amount from DB: {row['total_amount']}")
#         print(f"A##########################ssigned to Slip.custom_overtime_wages: {slip.custom_overtime_wages}")
#     else:
#         print("$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$No matching Overtime Wages entry found.")

# from frappe.utils import getdate

# def create_payroll_summary(doc,method):
#         # Create Employee Payroll Details from Salary Slip
#     if not frappe.db.exists("Employee Payroll Details", {
#         "employee": doc.employee,
#         "payroll_month": doc.payroll_month,
#         "payroll_year": doc.payroll_year
#     }):
#         epd = frappe.new_doc("Employee Payroll Details")
#         epd.employee = doc.employee
#         epd.employee_name = doc.employee_name
#         epd.payroll_month = doc.payroll_month
#         epd.payroll_year = doc.payroll_year
#         epd.start_date = doc.start_date
#         epd.end_date = doc.end_date
#         epd.base_pay = doc.base
#         epd.da = doc.custom_dearness_allowance_  # Assuming this is the field for DA
#         epd.service_weightage = doc.custom_service_weightage
#         epd.gross_pay = doc.gross_pay
#         epd.attendance_days = doc.total_working_days
#         epd.refund_hours = doc.custom_refund_hours or 0
#         epd.society_deduction = doc.custom_society_deduction or 0
#         epd.insert()
#         frappe.msgprint("✅ Employee Payroll Details created.")




# def set_custom_service_weightage(slip, method):
#     start_date = getdate(slip.start_date)

#     # Extract month name and year from start date
#     month = start_date.strftime("%B")     # e.g., "June"
#     year = start_date.strftime("%Y")      # e.g., "2025"

#     # Query for matching Employee Service Weightage
#     row = frappe.db.get_value(
#         "Employee Service Weightage",
#         {
#             "employee_id": slip.employee,
#             "payroll_year": year,
#             "payroll_month": month
#         },
#         # ["service_weightage_after_lop"],
#         as_dict=True
#     )

    # Assign only if value exists
    # if row and row.service_weightage_after_lop:
    #     slip.custom_service_weightage = row.service_weightage_after_lop

# def update_tax_after_save(doc, method):
#     # This runs after the salary slip is saved
#     frappe.logger(f"Slip saved for {doc.employee} — now running tax logic.")

# def set_income_tax_from_custom_field(slip, method):
#     tax_amount = flt(slip.custom_income_tax)

#     # Update if exists, else append
#     row = next((d for d in slip.deductions if d.salary_component == "Income Tax"), None)

#     if row:
#         row.amount = tax_amount
#     else:
#         slip.append("deductions", {
#             "salary_component": "Income Tax",
#             "amount": tax_amount
#         })


# def update_tax_on_salary_slip(slip, method):
#     # if slip.docstatus != 0:
#     #     return

#     from calendar import month_name
#     from frappe.utils import getdate, flt, cint

#     employee = slip.employee
#     start_date = getdate(slip.start_date)
#     month = start_date.strftime("%B")
#     month_number = start_date.month
#     year = start_date.year

#     print(f"\n--- Processing Tax for {employee} - {month} {year} ---")

#     base_salary = flt(frappe.db.get_value("Salary Structure Assignment", {"employee":slip.employee}, "base")) or 0
#     service_weightage = flt(frappe.db.get_value("Employee", employee, "custom_service_weightage_emp")) or 0
#     employment_type = frappe.db.get_value("Employee", employee, "employment_type") or ""
#     no_of_children = cint(frappe.db.get_value("Employee", employee, "custom_no_of_children_eligible_for_cea") or 0)
#     vehicle_type = frappe.db.get_value("Employee", employee, "custom_vehicle_type") or None

#     print(f"Base Salary: {base_salary}")
#     print(f"Service Weightage: {service_weightage}")
#     print(f"Employment Type: {employment_type}")
#     print(f"No of Children: {no_of_children}")
#     print(f"Vehicle Type: {vehicle_type}")

#     # Get full Payroll Master Setting document
#     pms_name = frappe.get_value("Payroll Master Setting", {"payroll_month": month, "payroll_year": str(year)}, "name")
#     if not pms_name:
#         frappe.throw("Payroll Master Setting not found for the given month and year.")

#     pms = frappe.get_doc("Payroll Master Setting", pms_name)

#     da_amt = round((base_salary + service_weightage) * flt(pms.get("dearness_allowance_", 0)))
#     hra_amt = round((base_salary + service_weightage) * flt(pms.get("hra_", 0)))
#     canteen_subsidy = flt(pms.get("canteen_subsidy", 0))

#     print(f"DA (%): {pms.get('dearness_allowance_', 0)}, Amount: {da_amt}")
#     print(f"HRA (%): {pms.get('hra_', 0)}, Amount: {hra_amt}")
#     print(f"Canteen Subsidy: {canteen_subsidy}")

#     medical_allowance = 1400 if base_salary <= 29699 else 1700 if base_salary <= 34000 else 2000
#     washing_allowance = 125 if employment_type.lower() == "workers" else 0
#     book_allowance= 250 if employment_type.lower() == "officers" else 0

#     print(f"Medical Allowance: {medical_allowance}")
#     print(f"Washing Allowance: {washing_allowance}")

#     # ✅ Get Conveyance Allowance from PMS child table
#     conveyance_allowance = 0
#     if vehicle_type and hasattr(pms, "conveyance_allowance"):
#         for row in pms.conveyance_allowance:
#             if row.type_of_vehicles == vehicle_type:
#                 conveyance_allowance = flt(row.amount_per_month)
#                 print(f"Matched Vehicle Type in PMS: {row.type_of_vehicles} → ₹{conveyance_allowance}")
#                 break
#     else:
#         print("No conveyance match found or conveyance_allowance table missing.")

#     # children_education_allowance = sum(
#     # flt(row.amount) for row in slip.earnings
#     # print(f"Children Education Allowance: {children_education_allowance}")
#     if no_of_children == 1:
#         children_education_allowance = 400
#     elif no_of_children >=2:
#         children_education_allowance = 800
#     else:
#         children_education_allowance=0
#     print(f"Children Education Allowance: {children_education_allowance}")
#     # Monthly earning
#     monthly_earning = (
#         base_salary + service_weightage + da_amt + hra_amt +
#         medical_allowance + washing_allowance +
#         conveyance_allowance + children_education_allowance + canteen_subsidy + book_allowance
#     )
#     print(f"Monthly Earning (Estimated): {monthly_earning}")
#     # Past payroll info
#     fy_start_year = year if month_number >= 4 else year - 1
#     fiscal_months = list(month_name)[4:month_number] if month_number > 4 else []

#     print(f"Fiscal Year Start: {fy_start_year}")
#     print(f"Past Months Considered: {fiscal_months}")

#     past_details = frappe.get_list(
#         "Employee Payroll Details",
#         filters={
#             "employee": employee,
#             "payroll_year": str(fy_start_year),
#             "payroll_month": ["in", fiscal_months] if fiscal_months else ""
#         },
#         fields=["actual_earning","gross_pay", "lop_hrs", "tax_paid"],
#         order_by="payroll_month asc" if fiscal_months else None
#     ) if fiscal_months else []

#     total_tax_paid = sum(flt(row.tax_paid) for row in past_details)
#     total_past_taxable = sum(flt(row.gross_pay) - flt(row.lop_hrs) for row in past_details)

#     print(f"Total Tax Paid So Far: {total_tax_paid}")
#     print(f"Total Past Taxable Income: {total_past_taxable}")
#     # monthly_earning = flt(frappe.db.get_value("Employee", employee, "custom_actual_earnings")) or 0
#     current_gross = flt(slip.gross_pay)
#     current_lop = round(flt(slip.custom_time_loss_in_hours_deduction))
#     current_taxable = current_gross - current_lop

#     print(f"Current Gross Pay: {current_gross}")
#     print(f"Current LOP: {current_lop}")
#     print(f"Current Taxable Income: {current_taxable}")

#     if month_number >= 4:
#         months_left = 15 - month_number
#     else:
#         months_left = 3 - month_number + 1

#     print(f"Months Left in FY: {months_left}")

#     estimated_total_taxable_income = (
#         (monthly_earning * months_left) +
#         total_past_taxable + current_taxable + 65000 - 75000
#     )
#     # estimated_total_taxable_income = (
#     #     (monthly_earning * months_left) +
#     #     total_past_taxable + current_taxable + 65000 - 75000
#     # )

#     print(f"Months Left in FY: {months_left}")
#     print(f"Estimated Full-Year Taxable Income Before Tax Deduction: {estimated_total_taxable_income}")

#     # net_taxable_income = estimated_total_taxable_income - total_tax_paid
#     net_taxable_income = estimated_total_taxable_income

#     print(f"Net Taxable Income (After Deducting Tax Paid): {net_taxable_income}")

#     # Tax slab calculation
#     tax = 0
#     remaining = net_taxable_income
#     slabs = [
#     (400000, 0.00),  # First 4L: no tax
#     (400000, 0.05),  # Next 4L: 5%
#     (400000, 0.10),  # ...
#     (400000, 0.15),
#     (400000, 0.20),
#     (400000, 0.25),(40000000,0.30)]

#     if remaining > 1200000:
#         for slab_amt, rate in slabs:
#             if remaining > slab_amt:
#                 slab_tax = slab_amt * rate
#                 tax += slab_tax
#                 remaining -= slab_amt
#                 print(f"Slab: {slab_amt} @ {rate*100}% = {slab_tax}")
#             else:
#                 slab_tax = remaining * rate
#                 tax += slab_tax
#                 print(f"Slab: {remaining} @ {rate*100}% = {slab_tax}")
#                 remaining = 0
#                 break
#     else:
#         remaining = 0
#         tax=0
#     if remaining > 0:
#         slab_tax = remaining * 0.30
#         tax += slab_tax
#         print(f"Remaining: {remaining} @ 30% = {slab_tax}")

#     cess = tax * 0.04
#     tax *= 1.04
#     tax-= sum(flt(row.tax_paid) for row in past_details)
#     # ================================================================
#     # slip.custom_current_net_total_earnings=estimated_total_taxable_income
#     # slip.custom_income_tax=sum(flt(row.tax_paid) for row in past_details)
#     # slip.custom_tax_calculation_month=months_left
#     # ====================================================================
#     print(f"Cess (4%): {cess}")
#     print(f"Final Monthly Tax Payable: {round(tax, 2)}")

#     monthly_tax = round(tax)
#     slip.custom_income_tax = round(monthly_tax/(months_left+1))
#     print(f"Final Tax Payable: {round(slip.custom_income_tax, 2)}")
#     tax_amount = flt(slip.custom_income_tax)

#     # # Update if exists, else append
#     row = next((d for d in slip.deductions if d.salary_component == "Income Tax"), None)

#     if row:
#         row.amount = tax_amount
#     else:
#         slip.append("deductions", {
#             "salary_component": "Income Tax",
#             "amount": tax_amount
#         })
#     slip.calculate_net_pay()


    # if deduction_row != slip.custom_income_tax:
    #     slip.save()

   

    # Append only new deductions
    # for rec in society_records:
    #     key = (rec.salary_component, float(rec.amount))
    #     if key not in existing:
    #         doc.append("deductions", {
    #             "salary_component": rec.salary_component,
    #             "amount": rec.amount
    #         })

# def apply_society_deduction_cap(doc, method):
#     """
#     Cap total deductions to 75% of earnings by adjusting Society deduction.
#     If there are multiple 'Society' rows (one from structure, one from Additional Salary),
#     the linked rows are unlinked so values don't revert.
#     """
#     # Society
#     for row in doc.deductions:
#         if row.salary_component == "Society":
#             if row.amount == 0:
#                 return
#     frappe.log_error("apply_society_deduction_cap started", "DEBUG")
#     total_earnings = sum(e.amount for e in doc.earnings)
#     max_deductions = total_earnings * 0.75
#     total_deductions = sum(d.amount for d in doc.deductions)

#     frappe.log_error("apply_society_deduction_cap started", "DEBUG")
#     print(f"Society deduction cap check: Max={max_deductions}, Current={total_deductions}")

#     if total_deductions <= max_deductions:
#         return  # No adjustment required

#     excess = total_deductions - max_deductions

#     society_main = None
#     society_linked = []

#     # Separate Society rows into structure-based and linked
#     for row in doc.deductions:
#         if row.salary_component == "Society":
#             if getattr(row, "additional_salary", None):
#                 society_linked.append(row)
#             else:
#                 society_main = row

#     # Unlink any linked Society rows so ERPNext won't refresh them
#     for row in society_linked:
#         row.additional_salary = None

#     # Choose which row to adjust: prefer structure-based
#     target = society_main or (society_linked[0] if society_linked else None)
#     frappe.logger().info("apply_society_deduction_cap triggered")

#     if not target:
#         return  # No Society row found to adjust

#     # Adjust amount to enforce the cap
#     adjusted_amount = max(target.amount - excess, 0)

#     # Round down to the nearest 1000
#     adjusted_amount = (adjusted_amount // 1000) * 1000
#     if adjusted_amount > 1000:
#         target.amount = adjusted_amount
#     else:
#         target.amount = 0

#     # Recalculate totals
#     total_current = sum(d.amount for d in doc.deductions)
#     total_ytd = sum(
#         getattr(d, "year_to_date", 0) or 0 for d in doc.deductions
#     )

#     doc.total_deduction = total_current
#     doc.net_pay = doc.gross_pay - doc.total_deduction
#     doc.custom_gross_deduction_year_to_date = total_ytd
#     doc.rounded_total = rounded(doc.net_pay)
#     doc.compute_year_to_date()
#     doc.compute_month_to_date()
#     doc.calculate_net_pay()
#     # doc.set_net_pay()
