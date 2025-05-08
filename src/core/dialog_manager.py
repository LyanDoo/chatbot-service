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
            "Halo Kak! 👋\n\n"
            "Saya Davina dari Oli Indonesia Jaya. Senang bisa membantu Kakak hari ini.\n\n"
            "Ada yang bisa saya bantu untuk pembelian oli?"
        )
        send_whatsapp_message(sender, welcome)
        # Set flag so it's only sent once
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
        return

    if text.lower() == 'exit':
            send_whatsapp_message(
                sender,
                "Terima kasih sudah mampir ke Oli Indonesia Jaya ya Kak! 🙏\n\n"
                "Kalau ada yang dibutuhkan lagi, jangan ragu untuk chat Davina kembali. Sampai jumpa! 👋"
            )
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
            if leftover_lines:
                next_query = leftover_lines.pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = f"Berikut pilihan oli yang Kakak cari untuk \"{next_query}\" ya:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Only first two items get shimmer
                            msg += f"{i+1}. {r['nama_barang']}✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"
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
                    send_whatsapp_message(sender, f"Maaf ya Kak, untuk produk \"{next_query}\" sedang tidak tersedia. Mau cari oli lainnya? 😊")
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
                send_whatsapp_message(sender, "Maaf ya Kak, format pesanan kurang tepat nih. Coba ketik ulang sesuai contoh ya Kak 😊")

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
                send_whatsapp_message(sender, f"Kakak memilih {selected['nama_barang']}. Mau beli berapa nih Kak? 😊")
                return
        send_whatsapp_message(sender, "Pilih nomor yang sesuai ya Kak 😊")

    elif current_state == STATE_DIRECT_SEARCH:
        results = data.get("search_results", [])
        if text.isdigit():
            idx = int(text) - 1
            if 0 <= idx < len(results):
                selected = results[idx]
                # CEK: apakah ada pending_qty dari bulk input?
                if "pending_qty" in data:
                    qty = data["pending_qty"]
                    data["order_items"].append(OrderItem(product=selected, quantity=qty))
                    # Hapus pending_qty agar tidak carry ke produk berikutnya
                    del data["pending_qty"]
                    user_state[sender] = {"state": STATE_ADD_MORE, "data": data}
                    send_whatsapp_message(sender, (
                        f"Baik Kak, pesanan {qty} {selected['nama_barang']} sudah Davina catat ya 😊\n\n"
                        "Ada yang mau dipesan lagi Kak?\n"
                        "Jika ya, silakan ketik merek oli yang diinginkan.\n"
                        "Jika tidak, ketik 'selesai' untuk lanjut ke proses selanjutnya ya 😊"
                    ))
                else:
                    data["selected_product"] = selected
                    send_whatsapp_message(sender, f"Kakak memilih {selected['nama_barang']}. Mau beli berapa nih Kak? 😊")
                    user_state[sender] = {"state": STATE_DIRECT_SEARCH_QTY, "data": data}
            else:
                send_whatsapp_message(sender, "Nomor yang Kakak masukkan belum sesuai nih, coba dicek lagi ya 😊")
        else:
            send_whatsapp_message(sender, "Mohon ketik nomor produk yang sesuai dari daftar pilihan ya Kak 😊")

    elif current_state == STATE_DIRECT_SEARCH_QTY:
        if text.isdigit() and int(text) > 0:
            qty = int(text)
            selected = data["selected_product"]
            data["order_items"].append(OrderItem(product=selected, quantity=qty))

            if data["pending_lines"]:
                next_query = data["pending_lines"].pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = f"Berikut pilihan oli yang Kakak cari untuk {next_query} ya:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Beri efek shimmer untuk dua teratas
                            msg += f"{i+1}. {r['nama_barang']}✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"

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
                # Always ask if they want to add more items
                user_state[sender] = {
                    "state": STATE_ADD_MORE,
                    "data": data
                }
                send_whatsapp_message(sender, (
                    f"Baik Kak, pesanan {qty} {selected['nama_barang']} sudah Davina catat ya 😊\n\n"
                    "Ada yang mau dipesan lagi Kak?\n"
                    "Jika ya, silakan ketik merek oli yang diinginkan.\n"
                    "Jika tidak, ketik 'selesai' untuk lanjut ke proses selanjutnya ya 😊"
                ))
        else:
            # Tambahkan parsing bulk input (qty + produk)
            parts = text.strip().split(maxsplit=1)
            if len(parts) == 2 and parts[0].isdigit():
                qty = int(parts[0])
                brand_query = parts[1]
                results = searcher.search(brand_query)
                if results:
                    msg = f"Berikut pilihan oli yang Kakak cari untuk \"{brand_query}\" ya:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Only first two items get shimmer
                            msg += f"{i+1}. {r['nama_barang']}✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": {
                            "search_results": results,
                            "query": brand_query,
                            "order_items": data["order_items"],
                            "pending_lines": [],
                            "parsed_items": [],
                            "pending_qty": qty
                        }
                    }
                    send_whatsapp_message(sender, msg)
                    return
            # flow lama: treat the input as a new product search
            results = searcher.search(text)
            if results:
                msg = f"Berikut pilihan oli yang Kakak cari untuk \"{text}\" ya:\n\n"
                for i, r in enumerate(results):
                    if i < 2:  # Only first two items get shimmer
                        msg += f"{i+1}. {r['nama_barang']}✨\n"
                    else:
                        msg += f"{i+1}. {r['nama_barang']}\n"
                msg += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"
                user_state[sender] = {
                    "state": STATE_DIRECT_SEARCH,
                    "data": {
                        "search_results": results,
                        "query": text,
                        "order_items": data["order_items"],
                        "pending_lines": [],
                        "parsed_items": []
                    }
                }
                send_whatsapp_message(sender, msg)
            else:
                send_whatsapp_message(sender, f"Maaf ya Kak, untuk produk \"{text}\" sedang tidak tersedia. Mau cari oli lainnya? 😊")

    elif current_state == STATE_ADD_MORE:
        if text.lower() == 'selesai':
            user_state[sender] = {
                "state": STATE_CUSTOMER_NAME,
                "data": {
                    "order_items": data["order_items"]
                }
            }
            send_whatsapp_message(sender, (
                "Baik Kak, untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang Kakak pesan ya 😊\n\n"
                "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice preorder selesai dibuat.\n\n"
                "Boleh tau nama Kakak siapa ya? 😊"
            ))
        else:
            # Tambahkan parsing bulk input (qty + produk)
            parts = text.strip().split(maxsplit=1)
            if len(parts) == 2 and parts[0].isdigit():
                qty = int(parts[0])
                brand_query = parts[1]
                results = searcher.search(brand_query)
                if results:
                    msg = f"Berikut pilihan oli yang Kakak cari untuk \"{brand_query}\" ya:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Only first two items get shimmer
                            msg += f"{i+1}. {r['nama_barang']}✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": {
                            "search_results": results,
                            "query": brand_query,
                            "order_items": data["order_items"],
                            "pending_lines": [],
                            "parsed_items": [],
                            "pending_qty": qty
                        }
                    }
                    send_whatsapp_message(sender, msg)
                    return
            # flow lama: treat the input as a new product search
            results = searcher.search(text)
            if results:
                msg = f"Berikut pilihan oli yang Kakak cari untuk \"{text}\" ya:\n\n"
                for i, r in enumerate(results):
                    if i < 2:  # Only first two items get shimmer
                        msg += f"{i+1}. {r['nama_barang']}✨\n"
                    else:
                        msg += f"{i+1}. {r['nama_barang']}\n"
                msg += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"
                user_state[sender] = {
                    "state": STATE_DIRECT_SEARCH,
                    "data": {
                        "search_results": results,
                        "query": text,
                        "order_items": data["order_items"],
                        "pending_lines": [],
                        "parsed_items": []
                    }
                }
                send_whatsapp_message(sender, msg)
            else:
                send_whatsapp_message(sender, f"Maaf ya Kak, untuk produk \"{text}\" sedang tidak tersedia. Mau cari oli lainnya? 😊")

    elif current_state == STATE_COLLECT_DATA:
        if text.isdigit() and int(text) > 0:
            quantity = int(text)
            selected = data["product"]
            order_item = OrderItem(product=selected, quantity=quantity)
            # Always ask if they want to add more
            user_state[sender] = {
                "state": STATE_ADD_MORE,
                "data": {
                    "order_items": [order_item]
                }
            }
            send_whatsapp_message(sender, (
                f"Baik Kak, pesanan {quantity} {selected['nama_barang']} sudah Davina catat ya 😊\n\n"
                "Ada yang mau dipesan lagi Kak?\n"
                "Jika ya, silakan ketik merek oli yang diinginkan.\n"
                "Jika tidak, ketik 'selesai' untuk lanjut ke proses selanjutnya ya 😊"
            ))
        else:
            send_whatsapp_message(sender, "Maaf Kak, mohon masukkan jumlah pesanan dengan angka yang valid ya 😊")

    elif current_state == STATE_UNCERTAIN_ITEM:
        item_idx = data.get("current_index", 0)
        pending = data["pending_items"]

        if text == "__next__":
            current = pending[item_idx]
            results = searcher.search(current["query"])
            data["search_results"] = results
            data["current_query"] = current["query"]

            if results:
                message = f"Berikut pilihan produk untuk \"{current['query']}\":\n\n"
                for i, r in enumerate(results):
                    if i < 2:  # Beri efek shimmer untuk dua teratas
                        message += f"{i+1}. {r['nama_barang']}✨\n"
                    else:
                        message += f"{i+1}. {r['nama_barang']}\n"
                message += "\nSilakan pilih nomor produk yang Kakak inginkan ya 😊"
                send_whatsapp_message(sender, message)
            else:
                send_whatsapp_message(sender, f"Maaf ya Kak, Davina belum menemukan produk yang cocok untuk: {current['query']}")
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
                send_whatsapp_message(sender, "Nomor tidak sesuai nih. Coba dicek lagi ya 😊")
                return
        else:
            send_whatsapp_message(sender, "Ketik angka yang sesuai atau 'skip' ya Kak 😊")
            return

        if data["current_index"] < len(pending):
            user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
            handle_user_input(sender, "__next__")
        else:
            if not data["order_items"]:
                    send_whatsapp_message(sender, "Sepertinya Kakak melewati semua pilihan produk.\nYuk coba lagi masukkan produk yang ingin dipesan! 😊")
                    user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
            else:
                    user_state[sender] = {"state": STATE_ADD_MORE, "data": data}
                    send_whatsapp_message(sender, (
                        "Baik Kak, pesanan sudah Davina catat ya 😊\n\n"
                        "Ada yang mau dipesan lagi Kak?\n"
                        "Jika ya, silakan ketik merek oli yang diinginkan.\n"
                        "Jika tidak, ketik 'selesai' untuk lanjut ke proses selanjutnya ya 😊"
                    ))

    elif current_state == STATE_CUSTOMER_NAME:
        customer_name = text.strip()
        data["customer_name"] = customer_name
        # Get first name for more personal interaction
        first_name = customer_name.split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_EMAIL, "data": data}
        send_whatsapp_message(sender, (
            f"Terima kasih Kak {first_name}! 😊\n\n"
            "Boleh minta alamat email untuk pengiriman invoice ya?"
        ))

    elif current_state == STATE_CUSTOMER_EMAIL:
        data["customer_email"] = text.strip()
        first_name = data["customer_name"].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, f"Baik Kak {first_name}, satu lagi nih. Boleh minta nomor WhatsApp Kak {first_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya 😊")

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
            f"Pesanannya sudah benar Kak {first_name}? 😊\n\n"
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
                    f"Terima kasih Kak {first_name}! 🙏\n"
                    f"Pesananmu sudah berhasil dikonfirmasi.\n"
                    f"Order ID: {order_data['order_id']}\n\n"
                    "Invoice preorder pesanan akan segera kami kirimkan ke email yang sudah diberikan.\n"
                    "Tim kami akan segera menghubungi Kakak untuk proses pembayaran ya 😊"
                )
                user_state[sender] = {"state": STATE_DONE, "data": {"first_name": first_name}}
            else:
                send_whatsapp_message(
                    sender,
                    f"Mohon maaf Kak {first_name}, sepertinya ada kendala teknis.\n"
                    "Bisa tolong ulangi pesanannya? 😊"
                )
        else:
            first_name = data["customer_name"].split()[0]
            send_whatsapp_message(
                sender,
                f"Baik Kak {first_name}, pesanan Davina batalkan dahulu ya.\n"
                "Kalau butuh bantuan lagi, langsung ketik aja ya apa yang dibutuhkan 😊"
            )
            user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}

    elif current_state == STATE_DONE:
        first_name = data.get("first_name", "")
        send_whatsapp_message(
            sender,
            f"Hai Kak {first_name}, mau pesan oli lagi? 😊\n\n"
            "Bisa ketik 'rekomendasi' untuk lihat rekomendasi oli,\n"
            "atau langsung ketik saja nama produk yang diinginkan ya"
        )
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
