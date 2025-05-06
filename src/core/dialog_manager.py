from src.utils.whatsapp_utils import send_whatsapp_message, user_state, send_whatsapp_pdf
from src.utils.states import *
from src.core.milvus_search_whatsapp import MilvusSearch, OrderItem
from decimal import Decimal

searcher = MilvusSearch()

def handle_user_input(sender: str, text: str):
    state_info = user_state.get(sender, {"state": STATE_INITIAL, "data": {}})
    current_state = state_info["state"]
    data = state_info["data"]

    if sender not in user_state or current_state == STATE_INITIAL and not data.get("greeted"):
        welcome = (
            "🤖 Bot: Halo! Selamat datang di toko oli kita ya! 👋\n"
            "Masukkan satu atau beberapa produk oli. Contoh:\n"
            "1 oli pertamina 1l\n2 oli ahm\n3 oli shell advance\n\n"
            "Ketik dan kirim sekarang ya!"
        )
        send_whatsapp_message(sender, welcome)
        # Set flag so it's only sent once
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
        return


    if text.lower() == 'exit':
        send_whatsapp_message(sender, "👋 Terima kasih! Sampai jumpa.")
        user_state[sender] = {"state": STATE_INITIAL, "data": {}}
        return

    # === STATE MACHINE ===
    if current_state == STATE_INITIAL:
        if "rekomendasi" in text.lower():
            msg = searcher.get_oil_recommendation(text)
            if searcher.last_recommendations:
                user_state[sender] = {
                    "state": STATE_RECOMMENDATION,
                    "data": {"results": searcher.last_recommendations}
                }
            send_whatsapp_message(sender, msg)
        else:
            parsed_items = searcher.parse_bulk_input(text)
            if parsed_items:
                user_state[sender] = {
                    "state": STATE_UNCERTAIN_ITEM,
                    "data": {
                        "pending_items": parsed_items,
                        "order_items": [],
                        "current_index": 0
                    }
                }
                handle_user_input(sender, "__next__")
            else:
                send_whatsapp_message(sender, "⚠️ Format tidak dikenali. Coba contoh: `2 oli ahm`")

    elif current_state == STATE_RECOMMENDATION:
        if text.isdigit():
            idx = int(text) - 1
            results = data.get("results", [])
            if 0 <= idx < len(results):
                selected = results[idx]
                user_state[sender] = {
                    "state": STATE_COLLECT_DATA,
                    "data": {"product": selected}
                }
                send_whatsapp_message(sender, f"👍 Anda memilih: {selected['nama_barang']}. Berapa jumlahnya?")
                return
        send_whatsapp_message(sender, "⚠️ Pilih nomor yang sesuai ya.")

    elif current_state == STATE_COLLECT_DATA:
        if text.isdigit() and int(text) > 0:
            quantity = int(text)
            selected = data["product"]
            order_item = OrderItem(product=selected, quantity=quantity)
            user_state[sender] = {
                "state": STATE_CUSTOMER_NAME,
                "data": {
                    "order_items": [order_item]
                }
            }
            send_whatsapp_message(sender, "📩 Nama kamu siapa?")
        else:
            send_whatsapp_message(sender, "❌ Masukkan angka yang valid ya.")

    elif current_state == STATE_UNCERTAIN_ITEM:
        item_idx = data.get("current_index", 0)
        pending = data["pending_items"]

        if text == "__next__":
            current = pending[item_idx]
            results = searcher.search(current["query"])
            data["search_results"] = results
            data["current_query"] = current["query"]

            if results:
                send_whatsapp_message(sender, f"🔍 Pilihan untuk *{current['query']}*:")
                for i, r in enumerate(results):
                    send_whatsapp_message(sender, f"{i+1}. {r['nama_barang']}")
                send_whatsapp_message(sender, "📩 Ketik nomor pilihan (atau 'skip'):")
            else:
                send_whatsapp_message(sender, f"❌ Produk tidak ditemukan untuk: {current['query']}")
                data["current_index"] += 1
                user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
                handle_user_input(sender, "__next__")
            return

        if text.lower() == "skip":
            data["current_index"] += 1
        elif text.isdigit():
            idx = int(text) - 1
            results = data["search_results"]
            if 0 <= idx < len(results):
                qty = pending[item_idx]["qty"]
                item = OrderItem(product=results[idx], quantity=qty)
                data["order_items"].append(item)
                data["current_index"] += 1
            else:
                send_whatsapp_message(sender, "❌ Nomor tidak sesuai.")
                return
        else:
            send_whatsapp_message(sender, "⚠️ Ketik angka yang sesuai atau 'skip'.")
            return

        if data["current_index"] < len(pending):
            user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
            handle_user_input(sender, "__next__")
        else:
            user_state[sender] = {"state": STATE_CUSTOMER_NAME, "data": data}
            send_whatsapp_message(sender, "📩 Nama Anda?")

    elif current_state == STATE_CUSTOMER_NAME:
        data["customer_name"] = text.strip()
        user_state[sender] = {"state": STATE_CUSTOMER_EMAIL, "data": data}
        send_whatsapp_message(sender, "📧 Email kamu? (boleh kosongkan)")

    elif current_state == STATE_CUSTOMER_EMAIL:
        data["customer_email"] = text.strip()
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, "📱 Nomor WhatsApp kamu?")

    elif current_state == STATE_CUSTOMER_CONTACT:
        data["customer_contact"] = text.strip()
        subtotal = sum(i.line_total for i in data["order_items"])
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = "\n".join([
            f"{item.product['nama_barang']} x{item.quantity}: Rp{item.line_total:,}"
            for item in data["order_items"]
        ])
        summary += f"\n\nSubtotal: Rp{subtotal:,}\nTax (10%): Rp{tax:,}\nTotal: Rp{total:,}"

        send_whatsapp_message(sender, "📋 Order Summary:\n" + summary)
        send_whatsapp_message(sender, "✅ Ketik 'yes' untuk konfirmasi, atau 'no' untuk batalkan.")
        user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}

    elif current_state == STATE_CONFIRMATION:
        if text.lower() == "yes":
            customer_info = {
                "name": data["customer_name"],
                "email": data.get("customer_email", ""),
                "contact": data["customer_contact"]
            }
            order_data = searcher.save_order_with_items(data["order_items"], customer_info)
            if order_data:
                send_whatsapp_message(sender, f"✅ Pesanan dikonfirmasi! Order ID: {order_data['order_id']}")
                send_whatsapp_message(sender, "📄 Invoice sudah dibuat.")
                # send_whatsapp_pdf(sender, f"url/{order_data['invoice_path']}", "Invoice.pdf")
            else:
                send_whatsapp_message(sender, "❌ Gagal menyimpan pesanan.")
        else:
            send_whatsapp_message(sender, "❌ Pesanan dibatalkan.")

        user_state[sender] = {"state": STATE_DONE, "data": {}}

    elif current_state == STATE_DONE:
        send_whatsapp_message(sender, "🙏 Ingin pesan lagi? Ketik 'rekomendasi' atau langsung nama produk.")
        user_state[sender] = {"state": STATE_INITIAL, "data": {}}
