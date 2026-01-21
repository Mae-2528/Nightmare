# tcp_client.py
# Release 1.1.2-2

import socket
import struct
import json
import threading
import sys
import getpass

SERVER_IP = sys.argv[1] if len(sys.argv) > 1 else "192.168.2.212"
SERVER_PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 5000

print_lock = threading.Lock()

def safe_print(msg):
    with print_lock:
        print(msg)

def send_message(sock, obj):
    data = json.dumps(obj).encode("utf-8")
    sock.sendall(struct.pack("!I", len(data)) + data)

def recv_message(sock):
    header = sock.recv(4)
    if not header:
        return None
    length = struct.unpack("!I", header)[0]
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            return None
        data += chunk
    return json.loads(data.decode("utf-8"))

def listener(sock):
    while True:
        msg = recv_message(sock)
        if msg is None:
            safe_print("[Disconnected from server]")
            break
        if msg.get("system"):
            safe_print(f"*** {msg['text']} ***")
        else:
            safe_print(f"{msg['from']}: {msg['text']}")

def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((SERVER_IP, SERVER_PORT))

    name = input("Your name: ").strip()

    MAX_ATTEMPTS = 3
    attempts = 0

    # ===== AUTH PHASE =====
    while attempts < MAX_ATTEMPTS:
        password = getpass.getpass("Chat password: ")

        send_message(sock, {
            "type": "join",
            "from": name,
            "password": password
        })

        reply = recv_message(sock)
        if reply is None:
            print("Disconnected during authentication.")
            sock.close()
            return

        if reply.get("type") == "auth" and reply.get("ok"):
            print("✔ Authenticated")
            break

        attempts += 1
        print(f"Authentication failed ({attempts}/{MAX_ATTEMPTS})")

    if attempts == MAX_ATTEMPTS:
        print("Too many failed attempts. Disconnecting.")
        sock.close()
        return

    # ===== CHAT PHASE =====
    threading.Thread(target=listener, args=(sock,), daemon=True).start()

    try:
        while True:
            msg = input("> ").strip()
            if msg:
                send_message(sock, {
                    "type": "chat",
                    "text": msg
                })
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()

if __name__ == "__main__":
    main()
