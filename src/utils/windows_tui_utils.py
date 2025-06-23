# chatbot_server.py
import subprocess
import os
import time
import socket
import threading
from pathlib import Path

from src.core.dialog_manager import DialogManager
from src.utils.channel import Channel
from src.utils.message_manager import ChatHistoryManager, MessageSession

HOST = '127.0.0.1'  # Alamat IP untuk mendengarkan koneksi
PORT = 12345  # Port untuk mendengarkan koneksi


class WindowsTUIChannel(Channel):
    def __init__(self):
        self.client_process = None
        self.server_socket = None
        self.client_connection = None
        self.dialog_manager = DialogManager()
        self.dialog_manager.channel = self
        self.client_address = None
        self.is_running = True
        self.chat_history_manager = ChatHistoryManager()
        self.sessions = {}
        self.recipient = '0000000000'

    def stop(self):
        print("[Main Program] Mematikan Chatbot Utama...")
        self.is_running = False
        try:
            self._cleanup()
        except Exception as e:
            print(f"[Main Program ERROR] Gagal menutup koneksi UI: {e}")

    def _handle_client(self, client_sock, addr):
        """Menangani komunikasi dengan satu klien."""
        print(f"[Server] Klien terhubung dari {addr}")
        self.client_connection = client_sock
        self.client_address = addr
        try:
            while self.is_running:
                data = client_sock.recv(4096)
                if not data:
                    print(f"[Server] Klien {addr} memutuskan koneksi.")
                    break

                message = data.decode('utf-8')
                print(f"[Server] Menerima dari {addr}: {message}")
                session = self.sessions.get(self.recipient)
                if not session:
                    print(f"Membuat sesi baru untuk pengirim: {self.recipient}")  # Untuk debugging
                    session = MessageSession(
                        sender=self.recipient,
                        handler_func=self.dialog_manager.handle_input,
                        cleanup_func=self._cleanup_session,
                    )
                    self.sessions[self.recipient] = session
                session.add_message(message)
                time.sleep(0.05)  # Beri sedikit jeda

        except ConnectionResetError:
            print(f"[Server] Klien {addr} memaksa tutup koneksi.")
        except Exception as e:
            print(f"[Server] Error saat menangani klien {addr}: {e}")
        finally:
            if client_sock:
                client_sock.close()
            self.client_connection = None
            self.client_address = None
            print(f"[Server] Koneksi dengan {addr} ditutup.")

    def _start_server_socket(self):
        """Memulai server socket untuk mendengarkan koneksi."""
        client_sock = None
        addr = None
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR,
                                      1)  # Memungkinkan penggunaan kembali alamat
        try:
            self.server_socket.bind((HOST, PORT))
            self.server_socket.listen(1)  # Mendengarkan hingga 1 koneksi antri
            print(f"[Server Socket] Mendengarkan koneksi di {HOST}:{PORT}...")

            # Terima koneksi klien (ini akan memblokir hingga ada koneksi)
            # Karena ini berjalan di thread terpisah, tidak akan memblokir UI server utama
            client_sock, addr = self.server_socket.accept()
            print(f"[Server Socket] Koneksi diterima dari {addr}")

            # Tangani klien di thread terpisah lainnya
            client_handler = threading.Thread(target=self._handle_client, args=(client_sock, addr))
            client_handler.daemon = True
            client_handler.start()

        except OSError as e:
            if e.errno == 10048:  # Error "Address already in use"
                print(f"[Server Socket] Error: Port {PORT} sudah digunakan. Pastikan tidak ada server lain berjalan.")
            else:
                print(f"[Server Socket] Error socket: {e}")
            self.is_running = False  # Hentikan server jika ada error fatal
        except Exception as e:
            print(f"[Server Socket] Error saat memulai server socket: {e}")
            self.is_running = False

    def run(self):
        """
        Menjalankan server TUI, meluncurkan klien di terminal terpisah,
        dan memulai server socket.
        """
        print("Memulai server TUI...")

        # Mulai server socket di thread terpisah
        socket_thread = threading.Thread(target=self._start_server_socket)
        socket_thread.daemon = True
        socket_thread.start()

        # Beri waktu sebentar untuk server socket memulai
        time.sleep(1)

        # Path ke script klien
        client_script_path = os.path.join(os.path.dirname(__file__), Path("../views/windows_tui_client.py"))

        if not os.path.exists(client_script_path):
            print(f"Error: File client tidak ditemukan di {client_script_path}")
            self.is_running = False
            return

        try:
            print("Meluncurkan klien di terminal terpisah...")
            command = f"start cmd /k python \"{client_script_path}\""

            self.client_process = subprocess.Popen(
                command,
                shell=True,
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )

            print(f"Klien diluncurkan dengan PID: {self.client_process.pid}")

            # Simulasi logika server TUI utama
            print("\n--- SERVER TUI UTAMA ---")
            print("Server TUI berjalan. Menunggu klien untuk berinteraksi.")
            print("Ketik 'exit_server' untuk mematikan server dan klien.")

            while self.is_running:
                server_input = input("Server (ketik 'exit_server'): ")
                if server_input.lower() == 'exit_server':
                    print("Mematikan server TUI...")
                    self.is_running = False
                    break

                # Anda bisa menggunakan send_message di sini untuk mengirim pesan dari server TUI
                # langsung ke klien yang terhubung jika diperlukan.
                if self.client_connection:
                    self.send_message(self.recipient, f"[Server Chat] {server_input}")
                else:
                    print("[Server] Klien belum terhubung atau sudah terputus.")

        except Exception as e:
            print(f"Terjadi error saat menjalankan server: {e}")
        finally:
            self._cleanup()

    def send_message(self, recipient, message):
        """
        Mengirim pesan ke klien yang terhubung melalui socket.
        """
        recipient = self.recipient
        if self.client_connection:
            try:
                self.client_connection.sendall(message.encode('utf-8'))
                print(f"[Server] Pesan terkirim ke klien: {message}")
                self.chat_history_manager.add_message(recipient, 'assistant', message)
            except BrokenPipeError:
                print("[Server] Gagal mengirim: Klien memutuskan koneksi.")
                self.client_connection = None
            except Exception as e:
                print(f"[Server] Error saat mengirim pesan ke klien: {e}")
        else:
            print("[Server] Tidak ada klien yang terhubung untuk dikirim pesan.")

    def send_pdf(self, recipient, filepath, filename, message):
        pass

    def _cleanup_session(self, sender):
        """
        Membersihkan sesi untuk pengirim tertentu.
        Ini adalah metode pembantu internal.

        Args:
            sender (str): ID pengirim yang sesinya akan dibersihkan.
        """
        if sender in self.sessions:
            print(f"Membersihkan sesi untuk pengirim: {sender}") # Untuk debugging
            del self.sessions[sender]

    def _cleanup(self):
        """
        Menghentikan proses klien dan menutup semua socket.
        """
        print("[Server] Melakukan cleanup...")
        self.is_running = False  # Pastikan semua thread berhenti

        # Tutup koneksi klien jika masih ada
        if self.client_connection:
            try:
                self.client_connection.close()
                print("Koneksi klien ditutup.")
            except Exception as e:
                print(f"Error menutup koneksi klien: {e}")

        # Tutup server socket
        if self.server_socket:
            try:
                self.server_socket.shutdown(socket.SHUT_RDWR)  # Tutup baik membaca/menulis
                self.server_socket.close()
                print("Server socket ditutup.")
            except OSError as e:
                # Jika server_socket sudah tertutup karena error lain, ini bisa terjadi
                if e.errno == 10057:  # WSAENOTSOCK - Socket operation on non-socket
                    print("Server socket sudah tidak aktif.")
                else:
                    print(f"Error menutup server socket: {e}")
            except Exception as e:
                print(f"Error menutup server socket: {e}")

        # Hentikan proses klien eksternal
        if self.client_process and self.client_process.poll() is None:
            print("Menghentikan proses klien eksternal...")
            try:
                self.client_process.terminate()
                self.client_process.wait(timeout=5)
                if self.client_process.poll() is None:
                    print("Klien tidak berhenti, mencoba kill...")
                    self.client_process.kill()
            except Exception as e:
                print(f"Gagal menghentikan klien eksternal: {e}")
            print("Proses klien eksternal dihentikan.")
        else:
            print("Tidak ada proses klien eksternal yang berjalan untuk dihentikan.")

        print("[Server] Cleanup selesai.")
