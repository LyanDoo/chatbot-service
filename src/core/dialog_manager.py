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
        welcome = searcher.ai_assistant.introduction()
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
        user_intent = searcher.ai_assistant.detect_intent(text)
        if user_intent == 'recommendation':
            msg = searcher.get_oil_recommendation(text)
            if searcher.last_recommendations:
                user_state[sender] = {
                    "state": STATE_RECOMMENDATION,
                    "data": {"results": searcher.last_recommendations}
                }
            send_whatsapp_message(sender, msg)
        else:
            response = searcher.ai_assistant.detect_object(text)
            print(response)
            parsed_items, leftover_lines = searcher.parse_bulk_input(text)
            if leftover_lines:
                next_query = leftover_lines.pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = f"🔍 *Hasil pencarian untuk \"{next_query}\"*:\n\n"
                    for i, r in enumerate(results):
                        msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\n📩 Ketik nomor pilihan produk:"
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": {
                            "search_results": results,
                            "query": next_query,
                            "pending_lines": leftover_lines,
                            "parsed_items": parsed_items,
                            "order_items": []
                        }
                    }
                    send_whatsapp_message(sender, msg)
                else:
                    send_whatsapp_message(sender, f"❌ Tidak ada produk ditemukan untuk: {next_query}")
                    handle_user_input(sender, "__next__")
            elif parsed_items:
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
                send_whatsapp_message(sender, f"❌ Format salah. Mohon ketik ulang.")
                # results = searcher.search(text)
                # if results:
                #     msg = f"🔍 *Hasil pencarian untuk \"{text}\"*:\n\n"
                #     for i, r in enumerate(results):
                #         msg += f"{i+1}. {r['nama_barang']}\n"
                #     msg += "\n 📩Ketik nomor pilihan produk:"
                #     user_state[sender] = {
                #         "state": STATE_DIRECT_SEARCH,
                #         "data": {
                #             "search_results": results,
                #             "query": text
                #         }
                #     }
                #     send_whatsapp_message(sender, msg)
                # else:
                #     send_whatsapp_message(sender, f"❌ Tidak ada produk ditemukan untuk: {text}")

    elif current_state == STATE_RECOMMENDATION:
        results = data.get("results", [])
        # print(results)
        context = ""
        for count, result in enumerate(results):
            context += str(count) + ". " + result["nama_barang"] + "\n"
        entity = searcher.ai_assistant.infer_object_to_purchase(text, context)
        # print(entity)
        selected = [result for result in results if result['nama_barang'] in list(entity.keys())]
        # print(selected)
        for result in selected:
            nama = result['nama_barang']
            if nama in entity:
                result['jumlah_beli'] = entity[nama]
            else:
                result['jumlah_beli'] = 0

        # print('after preprocessing')
        # print(selected)
        user_state[sender] = {
            "state": STATE_COLLECT_DATA,
            "data": {"product": selected}
        }
        for result in selected:
            send_whatsapp_message(sender, f"👍 Anda memilih: {result['nama_barang']} sejumlah {result['jumlah_beli']} buah")


        # if text.isdigit():
        #     idx = int(text) - 1
        #     print(results)
        #     if 0 <= idx < len(results):
        #         selected = results[idx]
        #         print(selected)
        #         user_state[sender] = {
        #             "state": STATE_COLLECT_DATA,
        #             "data": {"product": selected}
        #         }
        #         send_whatsapp_message(sender, f"👍 Anda memilih: {selected['nama_barang']}. Berapa jumlahnya?")
        #         return
        # send_whatsapp_message(sender, "⚠️ Pilih nomor yang sesuai ya.")

    elif current_state == STATE_DIRECT_SEARCH:
        results = data.get("search_results", [])
        if text.isdigit():
            idx = int(text) - 1
            if 0 <= idx < len(results):
                selected = results[idx]
                data["selected_product"] = selected
                send_whatsapp_message(sender, f"👍 Anda memilih: {selected['nama_barang']}. Berapa jumlahnya?")
                user_state[sender] = {"state": STATE_DIRECT_SEARCH_QTY, "data": data}
            else:
                send_whatsapp_message(sender, "⚠️ Nomor tidak sesuai.")
        else:
            send_whatsapp_message(sender, "⚠️ Ketik nomor pilihan yang valid.")

    elif current_state == STATE_DIRECT_SEARCH_QTY:
        if text.isdigit() and int(text) > 0:
            qty = int(text)
            selected = data["selected_product"]
            data["order_items"].append(OrderItem(product=selected, quantity=qty))

            if data["pending_lines"]:
                next_query = data["pending_lines"].pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = f"🔍 *Hasil pencarian untuk \"{next_query}\"*:\n\n"
                    for i, r in enumerate(results):
                        msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\n📩 Ketik nomor pilihan produk:"
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": data | {"search_results": results, "query": next_query}
                    }
                    send_whatsapp_message(sender, msg)
                else:
                    handle_user_input(sender, "__next__")
            elif data["parsed_items"]:
                user_state[sender] = {
                    "state": STATE_UNCERTAIN_ITEM,
                    "data": {
                        "pending_items": data["parsed_items"],
                        "order_items": data["order_items"],
                        "current_index": 0 
                    }
                }
                handle_user_input(sender, "__next__")
            else:
                user_state[sender] = {
                    "state": STATE_CUSTOMER_NAME,
                    "data": {
                        "order_items": data["order_items"]
                    }
                }
                send_whatsapp_message(sender, "📩 Nama kamu?")
        else:
            send_whatsapp_message(sender, "❌ Masukkan jumlah yang valid ya.")

    elif current_state == STATE_COLLECT_DATA:
        quantity = data['product']['jumlah_beli']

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
                message = f"🔍 *Pilihan untuk \"{current['query']}\"*:\n\n"
                for i, r in enumerate(results):
                    message += f"{i+1}. {r['nama_barang']}\n"
                message += "\n📩 Ketik nomor pilihan (atau 'skip'):"
                send_whatsapp_message(sender, message)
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
            if not data["order_items"]:
                send_whatsapp_message(sender, "⚠️ Sepertinya kamu melewati semua pilihan produk.\n Yuk coba lagi masukkan produk yang ingin dipesan!")
                user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
            else:
                user_state[sender] = {"state": STATE_CUSTOMER_NAME, "data": data}
                send_whatsapp_message(sender, "📩 Nama Kamu?")

    elif current_state == STATE_CUSTOMER_NAME:
        data["customer_name"] = text.strip()
        user_state[sender] = {"state": STATE_CUSTOMER_EMAIL, "data": data}
        send_whatsapp_message(sender, "📧 Email kamu?")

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