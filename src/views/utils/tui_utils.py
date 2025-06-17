from src.views.channel import Channel
from src.utils.message_manager import MessageSession
from src.core.dialog_manager import DialogManager
from src.utils.message_manager import ChatHistoryManager
import socket
import os
import threading
import time
import subprocess
import queue

# Konfigurasi UDS
UDS_PATH = "/tmp/chatbot_uds_socket"
CHILD_PROGRAM_PATH = "src/views/tui.py"  # Pastikan path ini benar

sessions = {}
def cleanup_session(sender):
    if sender in sessions:
        del sessions[sender]

class TUIChannel(Channel):
    def __init__(self):
        self.server_socket = None
        self.client_connection = None  # Menyimpan koneksi aktif ke UI
        self.client_address = None
        self.message_queue = queue.Queue()  # Antrian untuk pesan keluar ke UI
        self.is_running = True
        self.dialog_manager = DialogManager()
        self.dialog_manager.channel = self
        self.sessions = {}
        self.chat_history_manager = ChatHistoryManager()

    def _setup_uds_server(self):
        """Menyiapkan server UDS."""
        if os.path.exists(UDS_PATH):
            os.remove(UDS_PATH)

        self.server_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server_socket.bind(UDS_PATH)
        self.server_socket.listen(1)  # Hanya perlu mendengarkan satu klien (UI)

        print(f"[Main Program] Server UDS mendengarkan di: {UDS_PATH}")

    def _handle_client_connection(self, conn, addr):
        """Menangani koneksi klien dari UI."""
        print(f"[Main Program] Koneksi diterima dari: {addr}")
        self.client_connection = conn
        self.client_address = addr

        try:
            while self.is_running:
                data = conn.recv(4096).decode('utf-8')
                if not data:
                    print(f"[Main Program] Klien terputus: {addr}")
                    self.client_connection = None
                    self.client_address = None
                    break

                print(f"[Main Program - LOG] Menerima input dari UI: '{data}'")
                self._process_user_input(data)  # Memproses input dari UI

        except Exception as e:
            print(f"[Main Program] Error dalam penanganan klien {addr}: {e}")
        finally:
            if conn:
                conn.close()
            self.client_connection = None
            self.client_address = None

    def _process_user_input(self, user_input):
        """Memproses input dari pengguna dan menghasilkan respons chatbot."""
        recipient = '628979515232'
        session = self.sessions.get(recipient)
        if not session:
            print(f"Membuat sesi baru untuk pengirim: {recipient}")  # Untuk debugging
            session = MessageSession(
                sender=recipient,
                handler_func=self.dialog_manager.handle_input,
                cleanup_func=self._cleanup_session,
            )
            self.sessions[recipient] = session
        session.add_message(user_input)
        # response = f"Echo dari Chatbot: Anda mengatakan '{user_input}'"
        # if user_input.lower() == "halo":
        #     response = "Halo juga! Ada yang bisa saya bantu?"
        # elif user_input.lower() == "keluar":
        #     response = "Sampai jumpa! Menutup koneksi..."
        #     self.send_message(recipient, response)  # Kirim pesan perpisahan
        #     self.stop()  # Hentikan server setelah pesan keluar dikirim
        #     return  # Keluar dari fungsi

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

    def _start_uds_listener(self):
        """Memulai thread listener UDS."""
        try:
            while self.is_running:
                conn, addr = self.server_socket.accept()
                # Jika ada koneksi sebelumnya, tutup dulu
                if self.client_connection:
                    print("[Main Program] Menutup koneksi UI sebelumnya untuk menerima yang baru.")
                    self.client_connection.close()

                # Menangani koneksi baru di thread terpisah
                client_handler_thread = threading.Thread(target=self._handle_client_connection, args=(conn, addr))
                client_handler_thread.start()
        except OSError as e:
            if self.is_running:  # Hanya cetak jika server tidak sengaja dimatikan
                print(f"[Main Program] Error saat mendengarkan socket: {e}")
        except Exception as e:
            print(f"[Main Program] Error listener UDS: {e}")
        finally:
            self._cleanup_uds_socket()

    def _start_child_program(self):
        """Memulai child program di terminal Alacritty."""
        print(f"[Main Program] Memulai child program: {CHILD_PROGRAM_PATH} di Alacritty.")
        try:
            subprocess.Popen(['alacritty', '-e', 'python3', CHILD_PROGRAM_PATH])
            print("[Main Program] Child program berhasil diluncurkan di Alacritty.")
        except FileNotFoundError:
            print(
                f"[Main Program ERROR] Gagal menemukan 'alacritty' atau 'python3'. Pastikan keduanya ada di PATH Anda.")
        except Exception as e:
            print(f"[Main Program ERROR] Gagal memulai child program: {e}")

    def _cleanup_uds_socket(self):
        """Membersihkan file socket UDS."""
        if self.server_socket:
            self.server_socket.close()
            self.server_socket = None
        if os.path.exists(UDS_PATH):
            os.remove(UDS_PATH)
            print("[Main Program] Socket UDS dibersihkan.")

    def run(self):
        """Memulai program utama chatbot."""
        print("[Main Program] Memulai Chatbot Utama...")
        self._setup_uds_server()

        # Thread untuk listener server UDS
        self.uds_listener_thread = threading.Thread(target=self._start_uds_listener)
        self.uds_listener_thread.start()

        # Beri sedikit waktu agar server socket siap
        time.sleep(1)

        # Memulai child program di terminal baru
        self._start_child_program()

        print("[Main Program] Chatbot Utama berjalan. Menunggu koneksi dari UI...")
        try:
            while self.is_running:
                time.sleep(1)  # Jaga agar program utama tetap berjalan
        except KeyboardInterrupt:
            print("\n[Main Program] Deteksi Ctrl+C. Mematikan Chatbot...")
        finally:
            self.stop()

    def stop(self):
        """Menghentikan program utama chatbot."""
        print("[Main Program] Mematikan Chatbot Utama...")
        self.is_running = False
        # Tutup koneksi klien jika masih ada
        if self.client_connection:
            try:
                self.client_connection.shutdown(socket.SHUT_RDWR)  # Memberi sinyal penutupan
                self.client_connection.close()
                print("[Main Program] Koneksi UI ditutup.")
            except Exception as e:
                print(f"[Main Program ERROR] Gagal menutup koneksi UI: {e}")

        # Untuk menghentikan accept() blocking, buat koneksi dummy ke socket itu sendiri
        # Ini akan membebaskan thread accept() dari blokir
        try:
            dummy_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            dummy_socket.connect(UDS_PATH)
            dummy_socket.close()
        except (FileNotFoundError, ConnectionRefusedError):
            pass  # Socket mungkin sudah dihapus atau server sudah mati

        self._cleanup_uds_socket()
        if self.uds_listener_thread and self.uds_listener_thread.is_alive():
            self.uds_listener_thread.join(timeout=5)  # Tunggu thread listener selesai
            if self.uds_listener_thread.is_alive():
                print("[Main Program WARNING] Thread listener tidak berhenti dengan gracefully.")
        print("[Main Program] Chatbot Utama dimatikan.")

    def send_message(self, recipient, message):
        """
        [Fungsi Utama yang Diimplementasikan]
        Mengirim output dari chatbot ke UI (child program).
        """
        if self.client_connection:
            try:
                self.client_connection.sendall(message.encode('utf-8'))
                print(f"[Main Program - LOG] Mengirim output ke UI: '{message}'")
                self.chat_history_manager.add_message(recipient, 'assistant', message)
            except BrokenPipeError:
                print(f"[Main Program ERROR] Koneksi ke UI terputus saat mencoba mengirim pesan.")
                self.client_connection = None  # Set koneksi menjadi None jika putus
            except Exception as e:
                print(f"[Main Program ERROR] Gagal mengirim pesan ke UI: {e}")
        else:
            print(f"[Main Program WARNING] Tidak ada koneksi UI aktif untuk mengirim pesan: '{message}'")

    def send_pdf(self, recipient, filepath, filename, message):
        pass