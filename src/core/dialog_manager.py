from src.utils.whatsapp_utils import send_whatsapp_message, user_state, send_whatsapp_pdf
from src.utils.states import *
from src.core.milvus_search_whatsapp import MilvusSearch, OrderItem
from decimal import Decimal
import logging


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("dialog_manager.log"), logging.StreamHandler()]
)
logger = logging.getLogger("dialog_manager")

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
        send_whatsapp_message(
            sender,
            "Terima kasih udah mampir ke Oli Indonesia Jaya ya Kak! 🙏\n\n"
            "Kalau butuh bantuan lagi, jangan ragu buat chat Davina ya! Sampai ketemu lagi! 👋✨"
        )
        user_state[sender] = {"state": STATE_INITIAL, "data": {}}
        return

    # === STATE MACHINE ===
    if current_state == STATE_INITIAL:
        logger.info('STATE: STATE_INITIAL')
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
            parsed_items, leftover_lines = searcher.parse_bulk_input(text)
            if leftover_lines:
                next_query = leftover_lines.pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = (
                        f"Yay! Davina nemuin beberapa pilihan oli untuk \"{next_query}\" nih Kak:\n\n"
                    )
                    for i, r in enumerate(results):
                        if i < 2:  # Best matches get sparkle emoji
                            msg += f"{i+1}. {r['nama_barang']} ✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\nKakak tinggal ketik nomor yang mau dipilih aja ya! 😊"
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
                    send_whatsapp_message(
                        sender,
                        f"Waduh, maaf ya Kak! Davina belum nemu oli \"{next_query}\" di katalog nih 😅\n"
                        "Mau coba cari oli lainnya? Atau mau Davina kasih rekomendasi yang cocok nih? 😊"
                    )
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
                send_whatsapp_message(
                    sender,
                    "Hai Kak! Davina kurang paham nih dengan format pesanannya 😅\n\n"
                    "Kakak bisa coba format berikut ya:\n"
                    "- Untuk cari oli: cukup ketik 'saya mau oli yamalube'\n"
                    "- Untuk pesan langsung: ketik '2 oli yamalube sport, 3 oli shell'\n"
                    "- Atau ketik 'rekomendasi' biar Davina kasih saran oli yang cocok! 😊✨"
                )

    elif current_state == STATE_RECOMMENDATION:
        logger.info('STATE: STATE_RECOMMENDATION')
        results = data.get("results", [])
        context = ""
        for count, result in enumerate(results):
            context += str(count+1) + ". " + result["nama_barang"] + "\n"
        entity = searcher.ai_assistant.infer_object_to_purchase(text, context)
        selected = [result for result in results if result['nama_barang'] in list(entity.keys())]
        for result in selected:
            nama = result['nama_barang']
            if nama in entity:
                result['jumlah_beli'] = entity[nama]
            else:
                result['jumlah_beli'] = 1
            send_whatsapp_message(sender,f"👍 Kakak memilih: {result['nama_barang']} sejumlah {result['jumlah_beli']} buah")
        send_whatsapp_message(sender, f"Apakah semua sudah benar kak?")
        user_state[sender] = {
            "state": STATE_COLLECT_DATA,
            "data": {
                "product": selected,
                "raw_product": results
            }
        }

    elif current_state == STATE_DIRECT_SEARCH:
        logger.info('STATE: STATE_DIRECT_SEARCH')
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

                    # Transition directly to customer name state
                    user_state[sender] = {
                        "state": STATE_CUSTOMER_NAME,
                        "data": data
                    }
                    send_whatsapp_message(sender, (
                        f"Baik Kak, pesanan {qty} {selected['nama_barang']} sudah Davina catat ya 😊\n\n"
                        "Untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang Kakak pesan.\n\n"
                        "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice preorder selesai dibuat.\n\n"
                        "Boleh tau nama Kakak siapa ya? 😊"
                    ))
                else:
                    data["selected_product"] = selected
                    send_whatsapp_message(sender, f"Kakak memilih {selected['nama_barang']}. Mau beli berapa nih Kak? 😊")
                    user_state[sender] = {"state": STATE_DIRECT_SEARCH_QTY, "data": data}
            else:
                send_whatsapp_message(sender, "Nomor yang Kakak masukkan belum sesuai nih, coba dicek lagi ya 😊")
        else:
            send_whatsapp_message(
                sender,
                "Kak, tolong ketik nomor sesuai pilihan produk yang Davina kasih ya! 😊"
            )

    elif current_state == STATE_DIRECT_SEARCH_QTY:
        logger.info('STATE: STATE_DIRECT_SEARCH_QTY')
        if text.isdigit() and int(text) > 0:
            qty = int(text)
            selected = data["selected_product"]
            data["order_items"].append(OrderItem(product=selected, quantity=qty))

            if data["pending_lines"]:
                next_query = data["pending_lines"].pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = f"Yay! Davina nemuin beberapa pilihan oli untuk \"{next_query}\" nih Kak:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Best matches get sparkle emoji
                            msg += f"{i+1}. {r['nama_barang']} ✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += "\nKakak tinggal ketik nomor yang mau dipilih aja ya! 😊"

                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": data | {"search_results": results, "query": next_query}
                    }
                    send_whatsapp_message(sender, msg)
                else:
                    send_whatsapp_message(
                        sender,
                        f"Waduh, maaf ya Kak! Davina belum nemu oli \"{next_query}\" di katalog nih 😅\n"
                        "Mau coba cari oli lainnya? Atau mau Davina kasih rekomendasi yang cocok nih? 😊"
                    )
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
                    # Transition directly to customer name state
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

    elif current_state == STATE_ADD_MORE:
        logger.info("STATE: STATE_ADD_MORE")
        if text.lower() == 'selesai':
            print('selesai state')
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
            logger.info("STATE: STATE_COLLECT_DATA")
            if searcher.ai_assistant.detect_yes_or_no(text) == "no":
                send_whatsapp_message(sender, f"Kakak mau ganti yang mana?")
                user_state[sender] = {
                    "state": STATE_RECOMMENDATION,
                    "data": {
                        "results": data["raw_product"]
                    }
                }
            else:
                results = data['product']
                order_items = []
                for result in results:
                    order_items.append(OrderItem(product=result, quantity=result['jumlah_beli']))
                # Transition directly to customer name state instead of ADD_MORE
                user_state[sender] = {
                    "state": STATE_CUSTOMER_NAME,
                    "data": {
                        "order_items": order_items
                    }
                }
                send_whatsapp_message(sender, (
                    "Baik Kak, untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang Kakak pesan ya 😊\n\n"
                    "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice preorder selesai dibuat.\n\n"
                    "Boleh tau nama Kakak siapa ya? 😊"
                ))
    elif current_state == STATE_UNCERTAIN_ITEM:
        logger.info("STATE: STATE_UNCERTAIN_ITEM")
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
            send_whatsapp_message(
                sender,
                "Kak, bisa ketik nomor yang sesuai atau 'skip' kalau mau lewatin ya! 😊"
            )
            return

        if data["current_index"] < len(pending):
            user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
            handle_user_input(sender, "__next__")
        else:
            if not data["order_items"]:
                send_whatsapp_message(sender, "Sepertinya Kakak melewati semua pilihan produk.\nYuk coba lagi masukkan produk yang ingin dipesan! 😊")
                user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
            else:
                user_state[sender] = {
                    "state": STATE_CUSTOMER_NAME,
                    "data": {"order_items": data["order_items"]}
                }
                send_whatsapp_message(sender, (
                    "Baik Kak, untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang Kakak pesan ya 😊\n\n"
                    "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice preorder selesai dibuat.\n\n"
                    "Boleh tau nama Kakak siapa ya? 😊"
                ))

    elif current_state == STATE_CUSTOMER_NAME:
        logger.info('STATE: STATE_CUSTOMER_NAME')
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
        logger.info('STATE: STATE_CUSTOMER_EMAIL')
        data["customer_email"] = text.strip()
        first_name = data["customer_name"].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, f"Baik Kak {first_name}, satu lagi nih. Boleh minta nomor WhatsApp Kak {first_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya 😊")

    elif current_state == STATE_CUSTOMER_CONTACT:
        logger.info('STATE: STATE_CUSTOMER_CONTACT')
        data["customer_contact"] = text.strip()
        first_name = data["customer_name"].split()[0]
        subtotal = sum(i.line_total for i in data["order_items"])
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = f"Oke Kak {first_name}, ini detail pesanannya ya:\n\n"
        summary += "\n".join([
                f"• {i.product['nama_barang']}\n"
                f"  {i.quantity} pcs x Rp{i.line_total//i.quantity:,} = Rp{i.line_total:,}"
                for i in data["order_items"]
            ])
        summary += f"\n\n" \
            f"Rincian biaya:\n" \
            f"Subtotal: Rp{subtotal:,}\n" \
            f"Pajak (10%): Rp{tax:,}\n" \
            f"---------------------------\n" \
            f"Total: Rp{total:,}"

        send_whatsapp_message(sender, summary)
        send_whatsapp_message(sender,
            f"Pesanannya sudah benar Kak {first_name}? 😊\n\n"
            "Kalau sudah sesuai, silakan ketik 'yes' untuk konfirmasi pesanan\n"
            "Atau ketik 'no' kalau mau dibatalkan/diubah ya"
        )
        user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}
    elif current_state == STATE_CONFIRMATION:
            logger.info('STATE: STATE_CONFIRMATION')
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
                        "Invoice preorder pesanan akan segera kami kirimkan ke email dan Whatsapp yang sudah diberikan.\n"
                        "Tim kami akan segera menghubungi Kakak untuk proses pembayaran ya 😊"
                    )
                    # Send invoice PDF
                    send_whatsapp_pdf(
                        sender,
                        order_data['invoice_path'],
                        order_data['invoice_name'],
                        "Invoice Preorder"
                    )
                    # Return to STATE_ADD_MORE for next order
                    user_state[sender] = {"state": STATE_ADD_MORE, "data": {"order_items": []}}
                    send_whatsapp_message(
                        sender,
                        "Mau pesan oli lagi, Kak? 😊\n"
                        "Ketik jumlah dan merek oli yang ingin dipesan, atau ketik 'selesai' untuk selesai."
                    )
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
        logger.info('STATE: STATE_DONE')
        first_name = data.get("first_name", "")
        send_whatsapp_message(
            sender,
            f"Hai Kak {first_name}, mau pesan oli lagi? 😊\n\n"
            "Bisa ketik 'rekomendasi' untuk lihat rekomendasi oli,\n"
            "atau langsung ketik saja nama produk yang diinginkan ya"
        )
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
