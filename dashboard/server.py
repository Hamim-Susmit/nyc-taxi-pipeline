"""Local read-only analytics endpoint. Connections use libpq environment variables."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path

import psycopg2


def snapshot():
    with closing(psycopg2.connect(connect_timeout=5)) as db, db.cursor() as cur:
        db.set_session(readonly=True)
        cur.execute("SET LOCAL statement_timeout = '10s'")
        cur.execute("""
            SELECT service_date, total_trips, total_revenue, pickups, bands
            FROM public.taxi_mix ORDER BY service_date
        """)
        return [dict(date=d.isoformat(), trips=n, cents=int(round(amount * 100)), hours=h, bands=bands)
                for d, n, amount, h, bands in cur.fetchall()]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            data = Path(__file__).with_name("index.html").read_bytes()
            mime = "text/html"
        elif self.path == "/days":
            try:
                data = json.dumps(snapshot()).encode()
            except psycopg2.Error:
                logging.exception("Reporting query failed")
                self.send_error(503, "Reporting database unavailable")
                return
            mime = "application/json"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8090), Handler).serve_forever()
