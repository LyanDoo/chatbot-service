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
            "Halo Kak! Selamat datang di Toko Oli kami!\n"
            "Dengan senang hati saya akan membantu Kakak memilih oli yang tepat.\n\n"
            "Untuk pemesanan, Kakak bisa langsung ketik jumlah dan nama produknya ya.\n"
            "Contoh format pesanan:\n"
            "10 oli shell advance ax7\n"
            "5 oli pertamina enduro matic\n\n"
            "Atau ketik 'rekomendasi' jika Kakak butuh saran oli yang tepat.\n\n"
            "Silakan Kak, mau pesan oli apa?"
        )
        send_whatsapp_message(sender, welcome)
        # Set flag so it's only sent once
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
        return


    if text.lower() == 'exit':
        send_whatsapp_message(sender, "Terima kasih Kak sudah mampir ke toko kami! Sampai jumpa lagi ya!")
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
            parsed_items, leftover_lines = searcher.parse_bulk_input(text)
            if parsed_items:
                current = parsed_items[0]
                results = searcher.search(current["query"])
                if results:
                    # If found, show available products with size options
                    result_list = "\n".join([
                        f"{i+1}. {r['nama_barang']}"
                        for i, r in enumerate(results)
                    ])
                    msg = (
                        f"Untuk pesanan {current['qty']} {current['query']}, "
                        f"tersedia beberapa pilihan:\n\n{result_list}\n\n"
                        "Ketik nomor sesuai pilihan Kakak:"
                    )
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": {
                            "search_results": results,
                            "query": current["query"],
                            "qty": current["qty"],  # Store qty from input
                            "pending_items": parsed_items[1:],  # Store remaining items
                            "order_items": []
                        }
                    }
                    send_whatsapp_message(sender, msg)
                else:
                    send_whatsapp_message(sender, f"Maaf, produk tidak ditemukan untuk: {current['query']}")
            else:
                send_whatsapp_message(sender,
                    "Format pesanan tidak sesuai. Contoh format:\n"
                    "10 oli pertamina enduro matic\n"
                    "20 oli shell advance ax7"
                )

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
                send_whatsapp_message(sender, f"Anda memilih: {selected['nama_barang']}. Berapa jumlahnya?")
                return
        send_whatsapp_message(sender, "Pilih nomor yang sesuai ya.")

    elif current_state == STATE_DIRECT_SEARCH:
        results = data.get("search_results", [])
        if text.isdigit():
            idx = int(text) - 1
            if 0 <= idx < len(results):
                selected = results[idx]
                qty = data.get("qty", 1)  # Get stored quantity
                data["order_items"].append(OrderItem(product=selected, quantity=qty))

                # Check if there are more items to process
                pending_items = data.get("pending_items", [])
                if pending_items:
                    next_item = pending_items.pop(0)
                    results = searcher.search(next_item["query"])
                    if results:
                        result_list = "\n".join([
                            f"{i+1}. {r['nama_barang']}"
                            for i, r in enumerate(results)
                        ])
                        msg = (
                            f"Untuk pesanan {next_item['qty']} {next_item['query']}, "
                            f"tersedia beberapa pilihan:\n\n{result_list}\n\n"
                            "Ketik nomor sesuai pilihan Kakak:"
                        )
                        user_state[sender] = {
                            "state": STATE_DIRECT_SEARCH,
                            "data": {
                                "search_results": results,
                                "query": next_item["query"],
                                "qty": next_item["qty"],
                                "pending_items": pending_items,
                                "order_items": data["order_items"]
                            }
                        }
                        send_whatsapp_message(sender, msg)
                    else:
                        send_whatsapp_message(sender, f"Maaf, produk tidak ditemukan untuk: {next_item['query']}")
                else:
                    # All items processed, move to customer info
                    user_state[sender] = {
                        "state": STATE_CUSTOMER_NAME,
                        "data": {"order_items": data["order_items"]}
                    }
                    send_whatsapp_message(sender, (
                        "Baik Kak, semua pesanan sudah dicatat.\n\n"
                        "Untuk proses selanjutnya, saya akan buatkan invoice pesanan ya.\n"
                        "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice selesai dibuat.\n\n"
                        "Boleh tau nama lengkap Kakak?"
                    ))
            else:
                send_whatsapp_message(sender, "Maaf Kak, nomor pilihannya belum sesuai nih. Mohon pilih sesuai nomor yang tersedia ya")
        else:
            send_whatsapp_message(sender, "Kak, mohon ketik nomor sesuai pilihan produk yang tersedia ya")

    elif current_state == STATE_DIRECT_SEARCH_QTY:
        if text.isdigit() and int(text) > 0:
            qty = int(text)
            selected = data["selected_product"]
            data["order_items"].append(OrderItem(product=selected, quantity=qty))

            if data["pending_lines"]:
                # Handle additional items in order
                next_query = data["pending_lines"].pop(0)
                results = searcher.search(next_query)

                if results:
                    # Show available products for next item
                    result_list = "\n".join([
                        f"{i+1}. {r['nama_barang']}"
                        for i, r in enumerate(results)
                    ])
                    msg = (
                        f"Selanjutnya, untuk \"{next_query}\", tersedia beberapa pilihan:\n\n"
                        f"{result_list}\n\n"
                        "Ketik nomor sesuai pilihan Kakak:"
                    )
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": data | {"search_results": results, "query": next_query}
                    }
                    send_whatsapp_message(sender, msg)
                else:
                    handle_user_input(sender, "__next__")

            elif data["parsed_items"]:
                # Move to uncertain items processing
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
                # Order complete, move to customer info collection
                user_state[sender] = {
                    "state": STATE_CUSTOMER_NAME,
                    "data": {
                        "order_items": data["order_items"]
                    }
                }
                send_whatsapp_message(sender, (
                    f"Baik, pesanan {qty} {selected['nama_barang']} sudah dicatat.\n\n"
                    "Untuk proses selanjutnya, saya akan buatkan invoice pesanan ya.\n"
                    "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice selesai dibuat.\n\n"
                    "Boleh tau nama lengkap Kakak?"
                ))
        else:
            send_whatsapp_message(sender,
                "Mohon masukkan jumlah pesanan dengan angka yang valid ya\n"
                "Contoh: ketik '2' untuk pesan 2 pcs"
            )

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
            send_whatsapp_message(sender, (
                "Baik Kak, pesanan sudah dicatat.\n\n"
                "Untuk proses selanjutnya, saya akan buatkan invoice pesanan ya.\n"
                "Tim kami akan segera menghubungi Kakak untuk proses pembayarannya setelah invoice selesai dibuat.\n\n"
                "Boleh tau nama lengkap Kakak?"
            ))
        else:
            send_whatsapp_message(sender, "Maaf Kak, mohon masukkan jumlah pesanan dengan angka yang valid ya")

    elif current_state == STATE_UNCERTAIN_ITEM:
        item_idx = data.get("current_index", 0)
        pending = data["pending_items"]

        if text == "__next__":
            current = pending[item_idx]
            results = searcher.search(current["query"])
            data["search_results"] = results
            data["current_query"] = current["query"]

            if results:
                message = f"Pilihan untuk \"{current['query']}\":\n\n"
                for i, r in enumerate(results):
                    message += f"{i+1}. {r['nama_barang']}\n"
                message += "\nKetik nomor pilihan (atau 'skip'):"
                send_whatsapp_message(sender, message)
            else:
                send_whatsapp_message(sender, f"Produk tidak ditemukan untuk: {current['query']}")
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
                send_whatsapp_message(sender, "Nomor tidak sesuai.")
                return
        else:
            send_whatsapp_message(sender, "Ketik angka yang sesuai atau 'skip'.")
            return

        if data["current_index"] < len(pending):
            user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
            handle_user_input(sender, "__next__")
        else:
            if not data["order_items"]:
                send_whatsapp_message(sender, "Sepertinya Kakak melewati semua pilihan produk.\nYuk coba lagi masukkan produk yang ingin dipesan!")
                user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
            else:
                user_state[sender] = {"state": STATE_CUSTOMER_NAME, "data": data}
                send_whatsapp_message(sender, (
                    "Baik Kak, pesanan sudah dicatat.\n\n"
                    "Untuk proses selanjutnya, saya akan buatkan invoice pesanan ya.\n"
                    "Tim kami akan segera menghubungi Kakak untuk proses pembayarannya setelah invoice selesai dibuat.\n\n"
                    "Boleh tau nama lengkap Kakak?"
                ))

    elif current_state == STATE_CUSTOMER_NAME:
        customer_name = text.strip()
        data["customer_name"] = customer_name
        # Get first name for more personal interaction
        first_name = customer_name.split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_EMAIL, "data": data}
        send_whatsapp_message(sender, (
            f"Terima kasih Kak {first_name}! Untuk proses selanjutnya,\n\n"
            "Boleh minta alamat email untuk pengiriman invoice?"
        ))

    elif current_state == STATE_CUSTOMER_EMAIL:
        data["customer_email"] = text.strip()
        first_name = data["customer_name"].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, f"Baik Kak {first_name}, satu lagi nih. Boleh minta nomor WhatsApp Kak {first_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya.")

    elif current_state == STATE_CUSTOMER_CONTACT:
        data["customer_contact"] = text.strip()
        first_name = data["customer_name"].split()[0]
        subtotal = sum(i.line_total for i in data["order_items"])
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = (
            f"Oke Kak {first_name}, ini detail pesanannya ya:\n\n"
            + "\n".join([
                f"• {item.product['nama_barang']}\n"
                f"  {item.quantity} pcs x Rp{item.line_total//item.quantity:,} = Rp{item.line_total:,}"
                for item in data["order_items"]
            ])
            + f"\n\n"
            f"Rincian biaya:\n"
            f"Subtotal: Rp{subtotal:,}\n"
            f"Pajak (10%): Rp{tax:,}\n"
            f"---------------------------\n"
            f"Total: Rp{total:,}"
        )

        send_whatsapp_message(sender, summary)
        send_whatsapp_message(sender,
            f"Pesanannya sudah benar Kak {first_name}?\n\n"
            "Kalau sudah sesuai, silakan ketik 'yes' untuk konfirmasi pesanan\n"
            "Atau ketik 'no' kalau mau dibatalkan/diubah ya"
        )
        user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}

    elif current_state == STATE_CONFIRMATION:
        if text.lower() == "yes":
            customer_info = {
                "name": data["customer_name"],
                "email": data.get("customer_email", ""),
                "contact": data["customer_contact"]
            }
            first_name = data["customer_name"].split()[0]
            order_data = searcher.save_order_with_items(data["order_items"], customer_info)
            if order_data:
                send_whatsapp_message(
                    sender,
                    f"Terima kasih Kak {first_name}! Pesananmu sudah berhasil dikonfirmasi.\n"
                    f"Order ID: {order_data['order_id']}\n\n"
                    "Invoice pesanan akan segera kami kirimkan ke email yang sudah diberikan.\n"
                    "Tim kami akan segera menghubungimu untuk proses pembayaran ya."
                )
                user_state[sender] = {"state": STATE_DONE, "data": {"first_name": first_name}}
            else:
                send_whatsapp_message(
                    sender,
                    f"Mohon maaf Kak {first_name}, sepertinya ada kendala teknis.\n"
                    "Bisa tolong ulangi pesanannya?"
                )
        else:
            first_name = data["customer_name"].split()[0]
            send_whatsapp_message(
                sender,
                f"Baik Kak{first_name}, pesanan dibatalkan.\n"
                "Kalau butuh bantuan lagi, langsung ketik aja ya apa yang dibutuhkan."
            )
            user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}

    elif current_state == STATE_DONE:
        first_name = data.get("first_name", "")
        send_whatsapp_message(
            sender,
            f"Hai Kak {first_name}, mau pesan oli lagi?\n"
            "Bisa ketik 'rekomendasi' untuk lihat rekomendasi oli,\n"
            "atau langsung ketik saja nama produk yang diinginkan."
        )
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
