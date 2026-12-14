"""ADG LSP JSON-RPC 传输与运行循环（由 tools.lsp.server 门面重导出）。"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

from tools.lsp._lsp_server_class import AdgLanguageServer

logger = logging.getLogger("adg-lsp")


# ─────────────────────────────────────────────────────────────
# JSON-RPC Transport
# ─────────────────────────────────────────────────────────────


def read_message() -> tuple[str, dict[str, Any], int | None]:
    """Read a JSON-RPC message from stdin."""
    # Read Content-Length header
    content_length = 0
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            raise EOFError
        line_str = line.decode("utf-8").strip()
        if line_str.startswith("Content-Length:"):
            content_length = int(line_str.split(":")[1].strip())
        elif line_str == "":
            break

    if content_length == 0:
        raise ValueError("No Content-Length found")

    # Read body
    body = sys.stdin.buffer.read(content_length)
    message = json.loads(body.decode("utf-8"))
    method = message.get("method", "")
    params = message.get("params", {})
    msg_id = message.get("id")

    return method, params, msg_id


def write_message(response: dict[str, Any]) -> None:
    """Write a JSON-RPC response to stdout."""
    body = json.dumps(response)
    content = f"Content-Length: {len(body.encode('utf-8'))}\r\n\r\n{body}"
    sys.stdout.buffer.write(content.encode("utf-8"))
    sys.stdout.buffer.flush()


def send_notification(method: str, params: dict[str, Any]) -> None:
    """Send a JSON-RPC notification."""
    write_message({"jsonrpc": "2.0", "method": method, "params": params})


# ─────────────────────────────────────────────────────────────
# Main Loop
# ─────────────────────────────────────────────────────────────


_DOC_CHANGE_METHODS = (
    "textDocument/didOpen",
    "textDocument/didChange",
    "textDocument/didSave",
)


def _publish_diagnostics(server: AdgLanguageServer, params: dict[str, Any]) -> None:
    """文档变更后主动推送一次诊断 —— 客户端不会自己请求。"""
    if not isinstance(params, dict) or params.get("method") not in _DOC_CHANGE_METHODS:
        return
    uri = params.get("textDocument", {}).get("uri", "")
    if not uri:
        return
    diagnostics = server._handle_diagnostic({"textDocument": {"uri": uri}})
    send_notification(
        "textDocument/publishDiagnostics",
        {"uri": uri, "diagnostics": diagnostics},
    )


def run_stdio_server() -> None:
    """Run the LSP server over stdio."""
    server = AdgLanguageServer()

    logger.info("ADG LSP Server starting (stdio mode)")

    while True:
        method: str | None = None
        msg_id: int | None = None
        try:
            method, params, msg_id = read_message()
            logger.debug(f"Request: {method}")

            result = server.handle_request(method, params)

            if msg_id is not None:
                response: dict[str, Any] = {"jsonrpc": "2.0", "id": msg_id}
                if result is not None:
                    response["result"] = result
                write_message(response)

            # Send diagnostics after document changes
            _publish_diagnostics(server, params if isinstance(params, dict) else {})

        except EOFError:
            break
        except Exception as e:  # noqa: BLE001 -- LSP 请求处理为协议顶层边界，失败回 error 响应继续服务
            logger.error(f"Error handling {method}: {e}")
            if msg_id is not None:
                write_message(
                    {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32603, "message": str(e)},
                    }
                )


def run_tcp_server(port: int) -> None:
    """Run the LSP server over TCP."""
    import socket

    AdgLanguageServer()
    logger.info(f"ADG LSP Server starting (TCP mode on port {port})")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(1)
    logger.info(f"Listening on 127.0.0.1:{port}")

    conn, addr = sock.accept()
    logger.info(f"Client connected from {addr}")

    # Replace stdin/stdout with socket
    sys.stdin = conn.makefile("rb")
    sys.stdout = conn.makefile("wb")

    run_stdio_server()
