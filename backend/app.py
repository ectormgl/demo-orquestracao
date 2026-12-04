"""Backend fake da demo.

Rotas:
  /health        -> usado pelo Kubernetes para saber se o Pod esta vivo
  /api/info      -> diz qual Pod respondeu (sem usar o banco)
  /api/visitas   -> grava uma visita no MySQL e devolve o total
"""
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pymysql

DB = {
    "host": os.getenv("DB_HOST", "mysql-service"),
    "user": os.getenv("DB_USER", "app"),
    "password": os.getenv("DB_PASSWORD", "app123"),
    "database": os.getenv("DB_NAME", "demo"),
}
POD = socket.gethostname()  # no Kubernetes, e o nome do Pod
VERSAO = os.getenv("APP_VERSION", "v1")


def registrar_visita():
    con = pymysql.connect(connect_timeout=3, autocommit=True, **DB)
    try:
        with con.cursor() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS visitas ("
                " id INT AUTO_INCREMENT PRIMARY KEY,"
                " pod VARCHAR(255),"
                " criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
            )
            c.execute("INSERT INTO visitas (pod) VALUES (%s)", (POD,))
            c.execute("SELECT COUNT(*) FROM visitas")
            return c.fetchone()[0]
    finally:
        con.close()


class Handler(BaseHTTPRequestHandler):
    def _json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self._json(200, {"status": "ok"})
        if self.path == "/api/info":
            return self._json(200, {"pod_backend": POD, "versao": VERSAO})
        if self.path == "/api/visitas":
            try:
                total = registrar_visita()
                return self._json(200, {"pod_backend": POD, "versao": VERSAO, "total_visitas": total})
            except Exception as erro:  # banco fora do ar, senha errada etc.
                return self._json(503, {"pod_backend": POD, "erro": str(erro)})
        return self._json(404, {"erro": "rota nao encontrada"})

    def log_message(self, fmt, *args):
        print(f"[{POD}] {self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    print(f"Backend {VERSAO} rodando no Pod {POD}, porta 8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
