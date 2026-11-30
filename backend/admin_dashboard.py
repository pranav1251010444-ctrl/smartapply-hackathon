"""Owner-only account activity. No documents or identity numbers exposed."""
import os
import time
from datetime import datetime, timezone
from flask import jsonify, request, session
from psycopg2.extras import RealDictCursor
import db


def is_owner(user_id):
    owner = os.getenv("ADMIN_USER_ID", "").strip()
    return bool(owner and user_id and str(user_id) == owner)


def install(app):
    with db.get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS account_activity (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                last_login TEXT, last_seen TEXT, login_count INTEGER NOT NULL DEFAULT 0)""")
        conn.commit()

    @app.after_request
    def track_activity(response):
        uid = session.get("user_id")
        if not uid or not request.path.startswith("/api/") or response.status_code >= 400:
            return response
        login = request.path == "/api/auth/login" and request.method == "POST"
        now = time.time()
        if not login and now - session.get("activity_recorded_at", 0) < 60:
            return response
        stamp = datetime.now(timezone.utc).isoformat()
        try:
            with db.get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""INSERT INTO account_activity (user_id,last_login,last_seen,login_count)
                        VALUES (%s,%s,%s,%s) ON CONFLICT(user_id) DO UPDATE SET
                        last_login=COALESCE(excluded.last_login,account_activity.last_login),
                        last_seen=excluded.last_seen,
                        login_count=account_activity.login_count+excluded.login_count""",
                        (uid, stamp if login else None, stamp, int(login)))
                conn.commit()
            session["activity_recorded_at"] = now
        except Exception:
            app.logger.error("Account activity update failed")
        return response

    @app.get("/api/admin/users")
    def users():
        uid = session.get("user_id")
        if not is_owner(uid) or not db.get_user_by_id(uid):
            return jsonify({"error": "Not found"}), 404
        page = max(1, request.args.get("page", 1, type=int))
        with db.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT COUNT(*) AS total FROM users")
                total = cur.fetchone()["total"]
                cur.execute("""SELECT u.id,u.full_name,u.email,u.created_at,
                    a.last_login,a.last_seen,COALESCE(a.login_count,0) AS login_count
                    FROM users u LEFT JOIN account_activity a ON a.user_id=u.id
                    ORDER BY u.id DESC LIMIT 50 OFFSET %s""", ((page-1)*50,))
                rows = [dict(row) for row in cur.fetchall()]
        for row in rows:
            value = row["created_at"]
            if isinstance(value, datetime):
                row["created_at"] = value.replace(tzinfo=timezone.utc).isoformat() if value.tzinfo is None else value.isoformat()
            elif value:
                row["created_at"] = str(value).replace(" ", "T") + ("Z" if "+" not in str(value) and not str(value).endswith("Z") else "")
        return jsonify({"users": rows, "total": total, "page": page, "page_size": 50})
