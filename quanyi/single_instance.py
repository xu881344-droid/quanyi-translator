from __future__ import annotations

import logging

from PySide6.QtNetwork import QLocalServer, QLocalSocket

log = logging.getLogger(__name__)

SERVER_NAME = "QuanYiTranslator.v1"


def send_command(command: str, timeout_ms: int = 800) -> bool:
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)
    if not socket.waitForConnected(timeout_ms):
        log.info("no running instance detected (%s)", socket.errorString())
        return False
    payload = (command.strip() + "\n").encode("utf-8")
    socket.write(payload)
    socket.flush()
    socket.waitForBytesWritten(timeout_ms)
    socket.disconnectFromServer()
    if socket.state() != QLocalSocket.LocalSocketState.UnconnectedState:
        socket.waitForDisconnected(200)
    return True


def create_server(parent=None) -> QLocalServer | None:
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer(parent)
    if not server.listen(SERVER_NAME):
        log.error("failed to create single-instance server: %s", server.errorString())
        return None
    return server
