"""Links of a3_finance reports on ERPNext's own workspaces (after_migrate hook).

ERPNext's standard workspaces are synced from its files when it is updated, which can drop links added to them, and
saving them in developer mode would write into ERPNext's files; so the links are added as rows, again after every
migrate when missing."""

import json

import frappe

# (workspace, card, report)
LINKS = [
	# point 26: next to Budget Variance Report
	("Accounting", "Cost Center and Budgeting", "Cost Center Budget vs Actual"),
]


def add_links():
	add_imprest_card()
	for workspace, card, report in LINKS:
		add_report_link(workspace, card, report)


def add_report_link(workspace, card, report):
	if not frappe.db.exists("Workspace", workspace) or not frappe.db.exists("Report", report):
		return
	links = frappe.get_all(
		"Workspace Link",
		filters={"parent": workspace, "parenttype": "Workspace", "parentfield": "links"},
		fields=["name", "idx", "type", "label", "link_to", "link_count"],
		order_by="idx",
	)
	if any(link.type == "Link" and link.link_to == report for link in links):
		return
	card_row = next((link for link in links if link.type == "Card Break" and link.label == card), None)
	if not card_row:
		return

	# after the card's last link
	position = card_row.idx
	for link in links:
		if link.idx <= card_row.idx:
			continue
		if link.type == "Card Break":
			break
		position = link.idx
	for link in links:
		if link.idx > position:
			frappe.db.set_value("Workspace Link", link.name, "idx", link.idx + 1, update_modified=False)

	frappe.get_doc(
		{
			"doctype": "Workspace Link",
			"parent": workspace,
			"parenttype": "Workspace",
			"parentfield": "links",
			"idx": position + 1,
			"type": "Link",
			"label": report,
			"link_type": "Report",
			"link_to": report,
			"is_query_report": 1,
			"onboard": 0,
			"hidden": 0,
		}
	).db_insert()
	frappe.db.set_value(
		"Workspace Link", card_row.name, "link_count", (card_row.link_count or 0) + 1, update_modified=False
	)
	frappe.clear_cache()


# (label, link_type, link_to) for the Imprest card on the Accounting workspace
IMPREST_CARD = "Imprest"
IMPREST_LINKS = [
	("Imprest Schedule", "DocType", "Imprest Schedule"),
	("Cash Purchase Indent", "DocType", "Cash Purchase Indent"),
	("Imprest Statement", "DocType", "Imprest Statement"),
	("Imprest Report", "Report", "Imprest Report"),
	("Imprest Item Purchase Analysis", "Report", "Imprest Item Purchase Analysis"),
]


def add_imprest_card(workspace="Accounting"):
	"""Put the Imprest card at the end of ERPNext's Accounting workspace, which its own sync would drop.

	The card is rebuilt each time, so a change to IMPREST_LINKS takes effect on the next migrate."""
	if not frappe.db.exists("Workspace", workspace):
		return

	links = frappe.get_all(
		"Workspace Link",
		filters={"parent": workspace, "parenttype": "Workspace"},
		fields=["name", "idx", "type", "label"],
		order_by="idx",
	)
	# drop the card's existing rows: the Card Break and everything up to the next one
	stale, in_card = [], False
	for link in links:
		if link.type == "Card Break":
			in_card = link.label == IMPREST_CARD
		if in_card:
			stale.append(link)
	for link in stale:
		frappe.delete_doc("Workspace Link", link.name, force=True, ignore_permissions=True)

	last_idx = max((l.idx for l in links if l not in stale), default=0)
	rows = [{"type": "Card Break", "label": IMPREST_CARD, "link_count": len(IMPREST_LINKS)}]
	rows += [
		{
			"type": "Link",
			"label": label,
			"link_type": link_type,
			"link_to": link_to,
			"is_query_report": 1 if link_type == "Report" else 0,
			"link_count": 0,
		}
		for label, link_type, link_to in IMPREST_LINKS
	]
	for offset, row in enumerate(rows, start=1):
		frappe.get_doc(
			{
				"doctype": "Workspace Link",
				"parent": workspace,
				"parenttype": "Workspace",
				"parentfield": "links",
				"idx": last_idx + offset,
				"onboard": 0,
				"hidden": 0,
				**row,
			}
		).db_insert()

	# v15 renders the workspace from `content`, so the card needs a block there too
	content = json.loads(frappe.db.get_value("Workspace", workspace, "content") or "[]")
	if not any(block.get("data", {}).get("card_name") == IMPREST_CARD for block in content):
		content.append({"id": "a3ImprestCard", "type": "card", "data": {"card_name": IMPREST_CARD, "col": 4}})
		frappe.db.set_value("Workspace", workspace, "content", json.dumps(content), update_modified=False)

	frappe.clear_cache()
