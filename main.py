from src.chatbot import Chatbot

def main():
    print("\n🤖 Bot: Halo! Selamat datang di toko oli kita! 👋")
    print("Silakan tanyakan tentang oli atau rekomendasi untuk kendaraan Anda")
    print("Ketik 'exit' untuk keluar\n")

    chatbot = Chatbot()

    try:
        while True:
            user_input = input("🧑 Anda: ")

            if user_input.lower() == 'exit':
                break

            response = chatbot.process_input(user_input)
            print(f"\n🤖 Bot: {response}\n")

    except KeyboardInterrupt:
        print("\nProgram dihentikan...")
    finally:
        chatbot.close()

if __name__ == "__main__":
    main()
