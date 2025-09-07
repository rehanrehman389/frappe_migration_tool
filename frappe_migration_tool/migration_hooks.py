import frappe
import pymysql
from frappe import enqueue
from frappe.utils import cint


# Read secondary DB connection details from site_config
def get_secondary_conn():
    sc = frappe.get_site_config()
    conn = sc.get("secondary_db") or {}
    # expected keys: host, user, password, database, port
    return conn




def connect_secondary():
    cfg = get_secondary_conn()
    if not cfg:
        raise Exception("secondary_db not configured in site_config.json")

    return pymysql.connect(
        host=cfg.get("host", "127.0.0.1"),
        user=cfg.get("user"),
        password=cfg.get("password"),
        database=cfg.get("database"),
        port=int(cfg.get("port", 3306)),
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
    )




def dual_write(doc, method=None):
    """
    Basic dual write example. For production:
    - Convert to prepared statements
    - Avoid writing huge binary fields inline
    - Respect field ordering & defaults
    """
    try:
        if not frappe.local.site:
            return

    secondary = connect_secondary()
    with secondary.cursor() as cur:
        d = doc.as_dict()
        cols = ", ".join([f"`{c}`" for c in d.keys()])
        vals_placeholders = ", ".join(["%s"] * len(d))
        sql = f"REPLACE INTO `tab{doc.doctype}` ({cols}) VALUES ({vals_placeholders})"
        cur.execute(sql, tuple(d.values()))
        # autocommit True
    except Exception as e:
        # push to queue for retry
        frappe.log_error(message=str(e), title="Dual write failed")
        enqueue(retry_dual_write, queue="long", timeout=600, doc=doc.as_dict())

def dual_write_on_update(doc, method=None):
    # For updates, we can reuse same replace semantics
    dual_write(doc, method)

def retry_dual_write(doc=None):
    try:
        # doc is dict
        secondary = connect_secondary()
        with secondary.cursor() as cur:
            cols = ", ".join([f"`{c}`" for c in doc.keys()])
            vals_placeholders = ", ".join(["%s"] * len(doc))
            sql = f"REPLACE INTO `tab{doc.get('doctype')}` ({cols}) VALUES ({vals_placeholders})"
            cur.execute(sql, tuple(doc.values()))
    except Exception as e:
        frappe.log_error(message=f"retry_dual_write failed: {e}", title="Dual write retry")
        # If you want exponential backoff, re-enqueue with delay
        enqueue(retry_dual_write, queue="long", timeout=600, doc=doc)


# --- Shadow read helpers ---


def run_shadow_read(name, doctype):
    """
    Fetch document from main DB and secondary DB and compare. Log mismatch if any.
    """
    try:
        primary = frappe.get_doc(doctype, name).as_dict()
    except Exception:
        primary = None


    try:
        secondary = None
        sec = connect_secondary()
        with sec.cursor() as cur:
            cur.execute("SELECT * FROM `tab%s` WHERE name=%s" % doctype, (name,))
            secondary = cur.fetchone()
    except Exception as e:
        frappe.log_error(message=str(e), title="Shadow read secondary DB error")


    if primary != secondary:
        frappe.log_error(
            message={"name": name, "doctype": doctype, "primary": primary, "secondary": secondary},
            title="Shadow Read Mismatch",
        )
        # Optionally store mismatch to a doctype for inspection
        return False
    return True

def run_shadow_read_sampling():
    # A simple sampling job to pick latest N docs and diff
    for doctype in ["Sales Invoice", "Payment Entry"]:
        rows = frappe.get_all(doctype, fields=["name"], limit=50)
        for r in rows:
            run_shadow_read(r.name, doctype)