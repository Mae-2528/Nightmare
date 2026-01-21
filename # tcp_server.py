# tcp_server.py
# Release 1.2.2-1

import socket
import threading
import struct
import json

HOST = "192.168.2.212"
PORT = 5000
CHAT_PASSWORD = "Flesh"

clients = {}
clients_lock = threading.Lock()

chat_history = []
MAX_HISTORY = 300

print_lock = threading.Lock()
def safe_print(*args):
    with print_lock:
        print(*args)

def send_message(conn, obj):
    data = json.dumps(obj).encode("utf-8")
    conn.sendall(struct.pack("!I", len(data)) + data)

def recv_message(conn):
    header = conn.recv(4)
    if not header:
        return None
    length = struct.unpack("!I", header)[0]
    data = b""
    while len(data) < length:
        chunk = conn.recv(length - len(data))
        if not chunk:
            return None
        data += chunk
    return json.loads(data.decode("utf-8"))

def broadcast(msg, exclude=None, save=True):
    if save:
        chat_history.append(msg)
        if len(chat_history) > MAX_HISTORY:
            chat_history.pop(0)

    with clients_lock:
        for c in list(clients.keys()):
            if c is exclude:
                continue
            try:
                send_message(c, msg)
            except Exception:
                del clients[c]
                c.close()

def send_history(conn):
    for msg in chat_history:
        send_message(conn, msg)

def handle_client(conn, addr):
    username = None
    attempts = 0
    MAX_ATTEMPTS = 3

    try:
        safe_print(f"[+] Connection from {addr}")

        # ===== AUTH PHASE =====
        while attempts < MAX_ATTEMPTS:
            join = recv_message(conn)
            if join is None:
                return

            if join.get("type") != "join":
                continue

            if join.get("password") != CHAT_PASSWORD:
                attempts += 1
                send_message(conn, {
                    "type": "auth",
                    "ok": False,
                    "error": "Authentication failed"
                })
                continue

            username = join.get("from")
            if not username:
                send_message(conn, {
                    "type": "auth",
                    "ok": False,
                    "error": "Invalid username"
                })
                continue

            send_message(conn, {
                "type": "auth",
                "ok": True
            })
            break

        if attempts == MAX_ATTEMPTS:
            send_message(conn, {
                "type": "auth",
                "ok": False,
                "error": "Too many failed attempts"
            })
            conn.close()
            safe_print(f"[!] Auth lockout from {addr}")
            return

        # ===== CHAT PHASE =====
        with clients_lock:
            clients[conn] = username

        send_history(conn)

        broadcast({
            "system": True,
            "text": f"{username} has connected"
        })

        while True:
            msg = recv_message(conn)
            if msg is None:
                break

            text = msg.get("text")
            if not text:
                continue

            safe_print(f"{username}@{addr}: {text}")

            broadcast({
                "from": username,
                "text": text
            }, exclude=conn)

    finally:
        with clients_lock:
            if conn in clients:
                del clients[conn]
        conn.close()
        if username:
            broadcast({
                "system": True,
                "text": f"{username} has disconnected"
            })
        safe_print(f"[-] Disconnected {addr}")

def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind((HOST, PORT))
    sock.listen()
    safe_print(f"[SERVER] Listening on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = sock.accept()
            threading.Thread(
                target=handle_client,
                args=(conn, addr),
                daemon=True
            ).start()
    finally:
        sock.close()

if __name__ == "__main__":
    main()
