import frappe
from frappe.utils import now_datetime
from frappe_migration_tool.migration_hooks import connect_secondary


def bulk_migrate(doctype, start_name=None, batch_size=10000):
    """
    Simple chunked migration that reads from primary site DB and inserts into secondary.
    - `start_name` : optional, name to resume from
    - `batch_size` : rows per chunk
    This is a minimal example. For production you'll want to:
      - Use primary key ranges (numeric ids) when possible for efficiency
      - Store checksums after each chunk
      - Run this from a dedicated worker process
    """
    last = start_name
    count = 0
    sec_conn = connect_secondary()

    while True:
        rows = frappe.get_all(doctype, fields=["*"], limit_page_length=batch_size, filters={"name": [">", last]} if last else None, order_by="name asc")
        if not rows:
            break

        with sec_conn.cursor() as cur:
            for r in rows:
                cols = ", ".join([f"`{c}`" for c in r.keys()])
                placeholders = ", ".join(["%s"] * len(r))
                sql = f"REPLACE INTO `tab{doctype}` ({cols}) VALUES ({placeholders})"
                cur.execute(sql, tuple(r.values()))
        frappe.db.commit()
        last = rows[-1]["name"]
        count += len(rows)
        frappe.publish_realtime("migration_progress", {"doctype": doctype, "migrated": count, "last": last})

    frappe.msgprint(f"Migration completed for {doctype}, rows migrated: {count}")