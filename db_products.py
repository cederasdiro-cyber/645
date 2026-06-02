"""
SQLite database module for storing product tracking history.
Enables persistent storage and querying of product metadata and event history.
"""
import sqlite3
import json
import os
from datetime import datetime
from threading import Lock

DB_FILE = "products.db"
db_lock = Lock()


def init_db():
    """Initialize database schema if not exists."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        # Main products table
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                product_code TEXT,
                product_name TEXT,
                company_name TEXT,
                registration_number TEXT,
                status TEXT,
                registry_inclusion_date TEXT,
                production_address TEXT,
                production_capacity TEXT,
                localization_level TEXT,
                dvc_percent TEXT,
                tnved_code TEXT,
                kpved_code TEXT,
                enstru_code TEXT,
                raw_data TEXT,
                last_updated TEXT,
                first_seen TEXT
            )
            """
        )

        # Events/history table
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS product_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id TEXT,
                event_type TEXT,
                event_data TEXT,
                event_timestamp TEXT,
                created_at TEXT,
                FOREIGN KEY(product_id) REFERENCES products(id)
            )
            """
        )

        # Create indices for faster queries
        c.execute(
            "CREATE INDEX IF NOT EXISTS idx_product_code ON products(product_code)"
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_status ON products(status)")
        c.execute(
            "CREATE INDEX IF NOT EXISTS idx_company ON products(company_name)"
        )
        c.execute(
            "CREATE INDEX IF NOT EXISTS idx_product_events ON product_events(product_id)"
        )

        conn.commit()
        conn.close()


def add_or_update_product(product_dict):
    """Add or update a product in the database."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        product_id = product_dict.get("product_code", "unknown")
        now = datetime.now().isoformat()

        c.execute("SELECT first_seen FROM products WHERE id = ?", (product_id,))
        row = c.fetchone()
        first_seen = row[0] if row else now

        c.execute(
            """
            INSERT OR REPLACE INTO products
            (id, product_code, product_name, company_name, registration_number,
             status, registry_inclusion_date, production_address, production_capacity,
             localization_level, dvc_percent, tnved_code, kpved_code, enstru_code,
             raw_data, last_updated, first_seen)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                product_dict.get("product_code"),
                product_dict.get("product_name"),
                product_dict.get("company_name"),
                product_dict.get("registration_number"),
                product_dict.get("status"),
                product_dict.get("registry_inclusion_date"),
                product_dict.get("production_address"),
                product_dict.get("production_capacity"),
                product_dict.get("localization_level"),
                product_dict.get("dvc_percent"),
                product_dict.get("tnved_code"),
                product_dict.get("kpved_code"),
                product_dict.get("enstru_code"),
                json.dumps(product_dict, ensure_ascii=False),
                now,
                first_seen,
            ),
        )
        conn.commit()
        conn.close()


def add_product_event(product_id, event_type, event_data):
    """Add an event/status change for a product."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        now = datetime.now().isoformat()

        c.execute(
            """
            INSERT INTO product_events
            (product_id, event_type, event_data, event_timestamp, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                product_id,
                event_type,
                json.dumps(event_data, ensure_ascii=False),
                now,
                now,
            ),
        )
        conn.commit()
        conn.close()


def get_product_history(product_code):
    """Get product and its event history."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        c.execute("SELECT * FROM products WHERE product_code = ?", (product_code,))
        product_row = c.fetchone()

        if not product_row:
            conn.close()
            return None

        product = {
            "id": product_row[0],
            "product_code": product_row[1],
            "product_name": product_row[2],
            "company_name": product_row[3],
            "registration_number": product_row[4],
            "status": product_row[5],
            "registry_inclusion_date": product_row[6],
            "production_address": product_row[7],
            "production_capacity": product_row[8],
            "localization_level": product_row[9],
            "dvc_percent": product_row[10],
            "tnved_code": product_row[11],
            "kpved_code": product_row[12],
            "enstru_code": product_row[13],
            "last_updated": product_row[15],
            "first_seen": product_row[16],
        }

        c.execute(
            "SELECT event_type, event_data, event_timestamp FROM product_events WHERE product_id = ? ORDER BY created_at DESC",
            (product_code,),
        )
        events = []
        for row in c.fetchall():
            events.append(
                {
                    "type": row[0],
                    "data": json.loads(row[1]) if row[1] else {},
                    "timestamp": row[2],
                }
            )

        conn.close()
        return {"product": product, "history": events}


def search_products(query=None, status=None, company=None, limit=100):
    """Search products by various criteria."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        sql = "SELECT * FROM products WHERE 1=1"
        params = []

        if query:
            sql += " AND (product_name LIKE ? OR product_code LIKE ? OR company_name LIKE ?)"
            params.extend([f"%{query}%", f"%{query}%", f"%{query}%"])

        if status:
            sql += " AND status = ?"
            params.append(status)

        if company:
            sql += " AND company_name LIKE ?"
            params.append(f"%{company}%")

        sql += " ORDER BY last_updated DESC LIMIT ?"
        params.append(limit)

        c.execute(sql, params)
        rows = c.fetchall()

        results = []
        for row in rows:
            results.append(
                {
                    "product_code": row[1],
                    "product_name": row[2],
                    "company_name": row[3],
                    "status": row[5],
                    "registry_inclusion_date": row[6],
                    "production_address": row[7],
                    "last_updated": row[15],
                }
            )

        conn.close()
        return results


def get_stats():
    """Get database statistics."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        c.execute("SELECT COUNT(*) FROM products")
        total_products = c.fetchone()[0]

        c.execute("SELECT COUNT(*) FROM product_events")
        total_events = c.fetchone()[0]

        c.execute("SELECT COUNT(*) FROM products WHERE status = ?", ("active",))
        active_products = c.fetchone()[0]

        c.execute(
            "SELECT COUNT(DISTINCT company_name) FROM products WHERE company_name IS NOT NULL"
        )
        unique_companies = c.fetchone()[0]

        conn.close()
        return {
            "total_products": total_products,
            "active_products": active_products,
            "total_events": total_events,
            "unique_companies": unique_companies,
            "db_file": DB_FILE,
            "db_exists": os.path.exists(DB_FILE),
        }


def export_to_json(format="compact"):
    """Export all products to JSON format."""
    with db_lock:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        c.execute("SELECT * FROM products ORDER BY last_updated DESC")
        rows = c.fetchall()

        results = []
        for row in rows:
            product = {
                "product_code": row[1],
                "product_name": row[2],
                "company_name": row[3],
                "registration_number": row[4],
                "status": row[5],
                "registry_inclusion_date": row[6],
                "production_address": row[7],
                "production_capacity": row[8],
                "localization_level": row[9],
                "dvc_percent": row[10],
                "tnved_code": row[11],
                "kpved_code": row[12],
                "enstru_code": row[13],
                "last_updated": row[15],
                "first_seen": row[16],
            }

            if format == "full":
                product["raw_data"] = json.loads(row[14])
                c.execute(
                    "SELECT event_type, event_data, event_timestamp FROM product_events WHERE product_id = ? ORDER BY created_at DESC",
                    (row[1],),
                )
                product["history"] = [
                    {
                        "type": e[0],
                        "data": json.loads(e[1]) if e[1] else {},
                        "timestamp": e[2],
                    }
                    for e in c.fetchall()
                ]

            results.append(product)

        conn.close()
        return results


# Initialize database on module import
init_db()
