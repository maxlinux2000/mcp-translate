#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""llama-server simulado: comprueba la integración con Hy-MT3 sin descargar el modelo (1,35 GB)."""
import json
import socketserver
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, data):
        raw = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.out({"status": "ok"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = body["messages"][0]["content"].split("\n\n", 1)[1]
        self.out({"choices": [{"message": {"content": "HQ " + text}, "finish_reason": "stop"}]})


class Fake(HTTPServer):
    def server_bind(self):      # sin la consulta al DNS de HTTPServer, muy lenta en macOS
        socketserver.TCPServer.server_bind(self)


Fake(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
