import socket
import os
import threading
import sys
import time

# Konfigurasi UDS
HOST = '127.0.0.1'  # Alamat IP server (localhost)
PORT = 12345  # Port yang sama dengan server

client_socket = None

def receive_output_from_main():
    """Menerima output dari program utama dan menampilkannya."""
    global client_socket
    while True:
        try:
            if client_socket:
                data = client_socket.recv(4096).decode('utf-8')
                if not data:
                    print("\n[UI] Koneksi ke chatbot terputus. Menutup UI.")
                    if client_socket:
                        client_socket.close()
                    os._exit(0)  # Keluar dari program secara paksa jika koneksi terputus
                print(f"\n[Chatbot]: {data}")
                sys.stdout.write("Anda: ")  # Tampilkan prompt kembali setelah menerima pesan
                sys.stdout.flush()
            else:
                time.sleep(0.1)  # Tunggu sampai socket terhubung
        except Exception as e:
            print(f"\n[UI Error] Error menerima data: {e}")
            if client_socket:
                client_socket.close()
            os._exit(0)


def send_input_to_main():
    """Menerima input dari pengguna dan mengirimkannya ke program utama."""
    global client_socket
    while True:
        try:
            user_input = input("Anda: ")
            if client_socket:
                client_socket.sendall(user_input.encode('utf-8'))
                if user_input.lower() == "keluar":
                    break  # Keluar dari loop input jika pengguna mengetik 'keluar'
            else:
                print("[UI] Belum terhubung ke chatbot. Coba lagi.")
        except EOFError:  # Ketika Ctrl+D ditekan
            print("\n[UI] Input dihentikan. Menutup UI.")
            break
        except Exception as e:
            print(f"\n[UI Error] Error mengirim data: {e}")
            break

    if client_socket:
        client_socket.close()
    os._exit(0)  # Pastikan program anak keluar setelah input selesai


def connect_to_main():
    """Mencoba koneksi ke program utama."""
    global client_socket
    while True:
        try:
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.connect((HOST, PORT))
            print("[UI] Terhubung ke chatbot!")
            break
        except FileNotFoundError:
            print("[UI] Menunggu chatbot tersedia...")
            time.sleep(2)
        except Exception as e:
            print(f"[UI] Error koneksi: {e}. Mencoba lagi...")
            time.sleep(2)


if __name__ == "__main__":
    print("[UI] Memulai program anak (UI)...")

    # Thread untuk mencoba koneksi ke main program
    connection_thread = threading.Thread(target=connect_to_main)
    connection_thread.start()
    connection_thread.join()  # Tunggu sampai koneksi terbentuk

    # Setelah koneksi berhasil, mulai thread untuk menerima output dan mengirim input
    if client_socket:
        # Thread untuk menerima output dari main program
        output_listener_thread = threading.Thread(target=receive_output_from_main, daemon=True)
        output_listener_thread.start()

        # Thread untuk menerima input dari user dan mengirimkannya ke main program
        input_sender_thread = threading.Thread(target=send_input_to_main)
        input_sender_thread.start()

        input_sender_thread.join()  # Tunggu sampai thread pengirim input selesai

    print("[UI] Program anak (UI) selesai.")