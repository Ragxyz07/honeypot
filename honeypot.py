import paramiko
import socket
import threading
import datetime

# This is where we'll write down everything hackers try
LOG_FILE = "honeypot_log.txt"

# Load our fake ID card (the key we just made)
host_key = paramiko.RSAKey(filename="server.key")


def log_attempt(ip, username, password):
    with open(LOG_FILE, "a") as f:
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        f.write(f"[{timestamp}] IP: {ip} | Username: {username} | Password: {password}\n")


class FakeSSHServer(paramiko.ServerInterface):
    def __init__(self, client_ip):
        self.client_ip = client_ip
        self.event = threading.Event()

    def check_auth_password(self, username, password):
        # Someone tried to log in - write it down, then reject them
        print(f"[LOGIN ATTEMPT] {self.client_ip} -> user: {username} | pass: {password}")
        log_attempt(self.client_ip, username, password)
        return paramiko.AUTH_FAILED  # always reject, we're just watching

    def get_allowed_auths(self, username):
        return "password"

    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED


def handle_connection(client_socket, client_addr):
    client_ip = client_addr[0]
    print(f"[CONNECTION] New connection from {client_ip}")

    transport = paramiko.Transport(client_socket)
    transport.add_server_key(host_key)
    transport.local_version = "SSH-2.0-OpenSSH_8.2p1"  # pretend to be a real server

    server = FakeSSHServer(client_ip)

    try:
        transport.start_server(server=server)
        # keep the connection open briefly so paramiko can process auth attempts
        chan = transport.accept(20)
        if chan is not None:
            chan.close()
    except Exception as e:
        print(f"[ERROR] {client_ip}: {e}")
    finally:
        transport.close()


def start_honeypot(host="0.0.0.0", port=2222):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(100)

    print(f"[*] SSH Honeypot listening on {host}:{port}")
    print(f"[*] Logging attempts to {LOG_FILE}")
    print("[*] Press Ctrl+C to stop")

    while True:
        try:
            client_socket, client_addr = sock.accept()
            thread = threading.Thread(target=handle_connection, args=(client_socket, client_addr))
            thread.daemon = True
            thread.start()
        except KeyboardInterrupt:
            print("\n[*] Shutting down honeypot")
            sock.close()
            break


if __name__ == "__main__":
    start_honeypot()