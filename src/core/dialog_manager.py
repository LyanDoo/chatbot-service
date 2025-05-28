from src.utils.whatsapp_utils import send_whatsapp_message, user_state, send_whatsapp_pdf
from src.utils.states import *
from src.core.milvus_search_whatsapp import MilvusSearch, OrderItem
from src.utils.api_client import upsert_user, get_user
from src.utils.message_manager import ChatHistoryManager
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
chat_history_manager = ChatHistoryManager()

def get_valid_string(field):
    """Safely extract field whether it's {String, Valid} or just a string."""
    if isinstance(field, dict):
        return field.get("String", "") if field.get("Valid") else ""
    elif isinstance(field, str):
        return field
    return ""

def handle_user_input(sender: str, text: str):
     # Step 1: Always initialize user_state if not already
    if sender not in user_state:
        user_state[sender] = {
            "state": STATE_INITIAL,
            "data": {}
        }

    # Step 2: Get current state and data
    state_info = user_state[sender]
    current_state = state_info["state"]
    data = state_info["data"]
    profile = data.get("profile", {})
    if not profile:
        user_data = get_user(sender)
        if not user_data:
            upsert_user(sender, "phone_number", sender)
        else:
            profile = {
                "name": get_valid_string(user_data.get("name")),
                "address_name": get_valid_string(user_data.get("address_name")),
                "selected_phone_number": get_valid_string(user_data.get("selected_phone_number")),
                "email": get_valid_string(user_data.get("email")),
            }

    address_name = profile.get("address_name", "Kak")
    user_state[sender]["data"]["user_profile"] = profile

    if current_state == STATE_INITIAL and not data.get("greeted"):

        # Cek jika address_name belum ada
        if not profile.get("address_name"):
            send_whatsapp_message(sender, "Halo Kak, biasanya saya panggilnya gimana nih? (Contoh: Kak, Mas, Mbak)")
            user_state[sender]["state"] = STATE_ADDRESS_NAME
            return

        # Lanjutkan ke sambutan normal jika data lengkap
        welcome = searcher.ai_assistant.introduction(user_state[sender]["data"].get("user_profile"))
        send_whatsapp_message(sender, welcome)
        user_state[sender]["data"]["greeted"] = True
        return


    if text.lower() == 'exit':
        send_whatsapp_message(
            sender,
            f"Terima kasih udah mampir ke Oli Indonesia Jaya ya {address_name}! 🙏\n\n"
            "Kalau butuh bantuan lagi, jangan ragu buat chat Davina ya! Sampai ketemu lagi! 👋✨",
            chat_history_manager
        )
        user_state[sender] = {"state": STATE_ZERO, "data": {}}
        handle_user_input(sender, "__next__")
        return

    # === STATE MACHINE ===

    if current_state == STATE_INITIAL:
        logger.info('STATE: STATE_INITIAL')
        user_intent = searcher.ai_assistant.detect_intent(text)
        if user_intent == 'recommendation':
            send_whatsapp_message(sender, f"Oke, sebentar yaa {address_name}. Davina carikan rekomendasinyaa", chat_history_manager)
            msg = searcher.get_oil_recommendation(text)
            if searcher.last_recommendations:
                user_state[sender] = {
                    "state": STATE_RECOMMENDATION,
                    "data": {"results": searcher.last_recommendations}
                }
            send_whatsapp_message(sender, msg, chat_history_manager)
        elif user_intent == 'multiple_product_order':
            order_items = []
            invalid_orders = []
            order_not_detail = []
            entity = searcher.ai_assistant.infer_object_to_purchase_without_context(text)
            print(entity)
            for nama_barang, qty in entity.items():
                match_item = searcher.search(nama_barang)
                top_result = match_item[0]
                if top_result['similarity'] < 90.:
                    order_not_detail.append((nama_barang, qty, match_item))
                    continue

                nama = top_result["nama_barang"]
                current_stock = top_result.get('stok', 0)
                if current_stock == 0:
                    invalid_orders.append(f"• {nama} - Mohon maaf, produk ini sedang kosong")
                    continue

                if current_stock < 5 and qty > current_stock:
                    invalid_orders.append(f"• {nama} - Stok tinggal {current_stock} unit")
                    continue

                if qty > current_stock:
                    invalid_orders.append(f"• {nama} - Stok tidak mencukupi (tersedia: {current_stock})")
                    continue

                send_whatsapp_message(sender, f"👍 {address_name} memilih: {top_result['nama_barang']} sejumlah {qty} buah",
                                      chat_history_manager)
                top_result['jumlah_beli'] = qty
                order_items.append(OrderItem(product=top_result, quantity=qty))
            if invalid_orders:
                msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
                msg += "\n".join(invalid_orders)
                msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
                send_whatsapp_message(sender, msg, chat_history_manager)
                if not order_items:  # If no valid orders
                    return
            if order_not_detail:
                send_whatsapp_message(sender,
                                      f"{address_name},\n"
                                      f"untuk '{order_not_detail[0][0]}' ada beberapa produk ni\n",
                                      chat_history_manager)
                products_list = ""
                for counter, item in enumerate(order_not_detail[0][2]):
                    products_list += f"{counter + 1}. {item['nama_barang']}\n"
                send_whatsapp_message(sender, products_list, chat_history_manager)
                send_whatsapp_message(sender, f"{address_name} pilih nomor berapa?\n")
                user_state[sender] = {
                    "state": STATE_MULTIPLE_PRODUCT_DETAIL_ORDER,
                    "data": {
                        "order_not_detail": order_not_detail,
                        "order_items": order_items
                    }
                }
                return
            send_whatsapp_message(sender, f"Baik {address_name}, pesanan {address_name} sudah Davina catat ya 😊",
                                  chat_history_manager)
            send_whatsapp_message(sender,
                                  f"untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang {address_name} pesan yaaa",
                                  chat_history_manager)
            # send_whatsapp_message(sender,
            #                       f"Boleh minta nama, email dan nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya yaa",
            #                       chat_history_manager)
            user_state[sender] = {
                "state": STATE_PERSONAL_DATA,
                "data": {
                    "order_items": order_items
                }
            }
            handle_user_input(sender, "__next__")
            return

        elif user_intent == 'direct_search':
            parsed_items, leftover_lines = searcher.parse_bulk_input(text)
            print('parsed items: ', parsed_items)
            print('leftover lines: ', leftover_lines)
            if leftover_lines:
                next_query = leftover_lines.pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = (
                        f"Yay! Davina nemuin beberapa pilihan oli untuk \"{next_query}\" nih {address_name}:\n\n"
                    )
                    for i, r in enumerate(results):
                        if i < 2:  # Best matches get sparkle emoji
                            msg += f"{i+1}. {r['nama_barang']} ✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    context = msg
                    msg += f"\n{address_name} tinggal ketik nomor yang mau dipilih aja ya! 😊"
                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": {
                            "search_results": results,
                            "query": next_query,
                            "pending_lines": leftover_lines,
                            "parsed_items": parsed_items,
                            "order_items": [],
                            "context": context
                        }
                    }
                    send_whatsapp_message(sender, msg, chat_history_manager)
                else:
                    send_whatsapp_message(
                        sender,
                        f"Waduh, maaf ya {address_name}! Davina belum nemu oli \"{next_query}\" di katalog nih 😅\n"
                        "Mau coba cari oli lainnya? Atau mau Davina kasih rekomendasi yang cocok nih? 😊",
                        chat_history_manager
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
                    f"Hai {address_name}! Davina kurang paham nih dengan format pesanannya 😅\n\n"
                    f"{address_name} bisa coba format berikut ya:\n"
                    "- Untuk cari oli: cukup ketik 'saya mau oli yamalube'\n"
                    "- Untuk pesan langsung: ketik '2 oli yamalube sport, 3 oli shell'\n"
                    "- Atau ketik 'rekomendasi' biar Davina kasih saran oli yang cocok! 😊✨",
                    chat_history_manager
                )
        else:
            send_whatsapp_message(
                sender,
                f"Waduh, maaf ya {address_name}! Davina tidak mengerti dan tidak bisa melakukan itu. Bisa tolong chat lagi {address_name}?",
                chat_history_manager
            )
            user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}

    elif current_state == STATE_ADDRESS_NAME:
        address_name = text.strip().title()
        upsert_user(sender, "address_name", address_name)
        
        # Simpan juga di local state agar langsung bisa dipakai
        user_state[sender]["data"].setdefault("user_profile", {})["address_name"] = address_name
        
        welcome = searcher.ai_assistant.introduction(user_state[sender]["data"]["user_profile"])
        send_whatsapp_message(sender, welcome)
        
        user_state[sender]["data"]["greeted"] = True
        user_state[sender]["state"] = STATE_INITIAL  # tetap di initial untuk proses intent selanjutnya
        return


    elif current_state == STATE_RECOMMENDATION:
        logger.info('STATE: STATE_RECOMMENDATION')
        results = data.get("results", [])
        # cust_name = data.get("cust_name", None)
        context = ""
        for count, result in enumerate(results):
            stock_display = " (Kosong)" if result.get("stok", 0) == 0 else ""
            context += str(count+1) + ". " + result["nama_barang"] + stock_display + "\n"
        entity = searcher.ai_assistant.infer_object_to_purchase(text, context)
        selected = [result for result in results if result['nama_barang'] in list(entity.keys())]
        order_items = []
        invalid_orders = []
        for result in selected:
            nama = result['nama_barang']
            qty = entity.get(nama, 1)
            current_stock = result.get('stok', 0)

            if current_stock == 0:
                invalid_orders.append(f"• {nama} - Mohon maaf, produk ini sedang kosong")
                continue

            if current_stock < 5 and qty > current_stock:
                invalid_orders.append(f"• {nama} - Stok tinggal {current_stock} unit")
                continue

            if qty > current_stock:
                invalid_orders.append(f"• {nama} - Stok tidak mencukupi (tersedia: {current_stock})")
                continue

            result['jumlah_beli'] = qty
            order_items.append(OrderItem(product=result, quantity=qty))
            send_whatsapp_message(sender,f"👍 {address_name} memilih: {nama} sejumlah {qty} buah", chat_history_manager)

        if invalid_orders:
            msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
            msg += "\n".join(invalid_orders)
            msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
            send_whatsapp_message(sender, msg, chat_history_manager)
            if not order_items:  # If no valid orders
                return

        send_whatsapp_message(sender, f"Baik {address_name}, pesanan {address_name} sudah Davina catat ya 😊", chat_history_manager)
        send_whatsapp_message(sender, f"untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang {address_name} pesan yaaa", chat_history_manager)
        # if cust_name:
        #     send_whatsapp_message(sender,f"Boleh minta nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya yaa", chat_history_manager)
        # else:
        #     send_whatsapp_message(sender,f"Boleh minta nama, email dan nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya yaa", chat_history_manager)
        user_state[sender] = {
            "state": STATE_PERSONAL_DATA,
            "data": {
                "product": selected,
                "raw_product": results,
                "order_items": order_items
            }
        }
        handle_user_input(sender, "__next__")
        return

    elif current_state == STATE_DIRECT_SEARCH:
        logger.info('STATE: STATE_DIRECT_SEARCH')
        # print(data['search_results'])
        # cust_name = data.get("cust_name", None)
        results = data.get("search_results", [])
        print('Results: \n', results)
        entity = searcher.ai_assistant.infer_object_to_purchase(text, data['context'])
        print('Entity: \n', entity)
        selected = [result for result in results if result['nama_barang'] in list(entity.keys())]
        print('Selected:\n', selected)
        order_items = []

        invalid_orders = []
        for result in selected:
            nama = result['nama_barang']
            qty = entity.get(nama, 1)
            current_stock = result.get('stok', 0)

            if current_stock == 0:
                invalid_orders.append(f"• {nama} - Mohon maaf, produk ini sedang kosong")
                continue

            if current_stock < 5 and qty > current_stock:
                invalid_orders.append(f"• {nama} - Stok tinggal {current_stock} unit")
                continue

            if qty > current_stock:
                invalid_orders.append(f"• {nama} - Stok tidak mencukupi (tersedia: {current_stock})")
                continue

            result['jumlah_beli'] = qty
            order_items.append(OrderItem(product=result, quantity=qty))
            send_whatsapp_message(sender, f"👍 {address_name} memilih: {result['nama_barang']} sejumlah {qty} buah",
                                  chat_history_manager)
        print('Invalid Orders: \n', invalid_orders)
        if invalid_orders:
            msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
            msg += "\n".join(invalid_orders)
            msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
            send_whatsapp_message(sender, msg, chat_history_manager)
            if not order_items:  # If no valid orders
                return
        send_whatsapp_message(sender, f"Baik {address_name}, pesanan {address_name} sudah Davina catat ya 😊", chat_history_manager)
        send_whatsapp_message(sender,
                              f"untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang {address_name} pesan yaaa",
                              chat_history_manager)
        # if cust_name:
        #     send_whatsapp_message(sender,
        #                           f"Boleh minta nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya yaa",
        #                           chat_history_manager)
        # else:
        #     send_whatsapp_message(sender,
        #                           f"Boleh minta nama, email dan nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya yaa",
        #                           chat_history_manager)
        user_state[sender] = {
            "state": STATE_PERSONAL_DATA,
            "data": {
                "product": selected,
                "raw_product": results,
                "order_items": order_items
            }
        }
        handle_user_input(sender, "__next__")
        return

    elif current_state == STATE_MULTIPLE_PRODUCT_DETAIL_ORDER:
        logger.info('STATE: STATE_MULTIPLE_PRODUCT_DETAIL_ORDER')
        order_items = data['order_items'] if data['order_items'] else []
        order_not_detail = data['order_not_detail']
        print(order_not_detail)
        products = order_not_detail[0][2]
        print('Products: \n', products)
        context = ""
        for counter, product in enumerate(products):
            context += f'{str(counter+1)}. {product['nama_barang']}\n'
        entity = searcher.ai_assistant.infer_object_to_purchase(text, context)
        selected = [product for product in products if product['nama_barang'] in list(entity.keys())]
        for result in selected:
            nama = result['nama_barang']
            qty = order_not_detail[0][1]
            order_items.append(OrderItem(product=result, quantity=qty))
            send_whatsapp_message(sender,f"👍 {address_name} memilih: {nama} sejumlah {qty} buah", chat_history_manager)
        order_not_detail.pop(0)
        data['order_items'] = order_items
        if order_not_detail:
            print(order_not_detail)
            send_whatsapp_message(sender,
                                  f"Haii {address_name},\n"
                                  f"untuk '{order_not_detail[0][0]}' ada beberapa produk ni\n",
                                  chat_history_manager)
            products_list = ""
            for counter, item in enumerate(order_not_detail[0][2]):
                products_list += f"{str(counter + 1)}. {item['nama_barang']}\n"
            send_whatsapp_message(sender,  products_list, chat_history_manager)
            send_whatsapp_message(sender, f"{address_name} pilih nomor berapa?\n")
            data['order_not_detail'] = order_not_detail
            user_state[sender] = {
                "state": STATE_MULTIPLE_PRODUCT_DETAIL_ORDER,
                "data": data
            }
            return

        if 'personal_data' in data:
            first_name = data['personal_data']["customer_name"].split()[0]
            subtotal = sum(i.line_total for i in data["order_items"])
            tax = subtotal * Decimal('0.1')
            total = subtotal + tax

            summary = f"Ini detail pesanannya ya:\n\n"
            summary += "\n".join([
                f"• {i.product['nama_barang']}\n"
                f"  {i.quantity} pcs x Rp{i.line_total // i.quantity:,} = Rp{i.line_total:,}"
                for i in data["order_items"]
            ])
            order_summary = summary
            summary += f"\n\n" \
                       f"Rincian biaya:\n" \
                       f"Subtotal: Rp{subtotal:,}\n" \
                       f"Pajak (10%): Rp{tax:,}\n" \
                       f"---------------------------\n" \
                       f"Total: Rp{total:,}"

            send_whatsapp_message(sender, summary, chat_history_manager)
            send_whatsapp_message(sender,
                                  f"Pesanannya sudah sesuai {address_name} {first_name}? 😊\n\n",
                                  chat_history_manager
                                  )
            data['order_summary'] = order_summary
            user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}
            user_state[sender] = {
                "state": STATE_CONFIRMATION,
                "data": data
            }
            return

        send_whatsapp_message(sender, f"Baik {address_name}, pesanan {address_name} sudah Davina catat ya 😊",
                              chat_history_manager)
        send_whatsapp_message(sender,
                              f"untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang {address_name} pesan yaaa",
                              chat_history_manager)
        user_state[sender] = {
            "state": STATE_PERSONAL_DATA,
            "data": data
        }
        handle_user_input(sender, "__next__")
        return

    elif current_state == STATE_DIRECT_SEARCH_QTY:
        logger.info('STATE: STATE_DIRECT_SEARCH_QTY')
        if text.isdigit() and int(text) > 0:
            qty = int(text)
            selected = data["selected_product"]

            # Check stock availability
            current_stock = selected.get("stok", 0)

            if current_stock == 0:
                send_whatsapp_message(
                    sender,
                    f"Mohon maaf {address_name}, untuk produk ini sedang kosong stoknya. 😔\n"
                    "Mau pilih produk lain yang tersedia? 😊",
                    chat_history_manager
                )
                user_state[sender] = {
                    "state": STATE_ADD_MORE,
                    "data": {"order_items": data.get("order_items", [])}
                }
                return

            if current_stock < 5 and qty > current_stock:
                send_whatsapp_message(
                    sender,
                    f"Mohon maaf {address_name}, stok produk ini tinggal {current_stock} unit. 😊\n"
                    f"Bisa pesan maksimal {current_stock} unit ya.\n"
                    "Silakan masukkan jumlah yang sesuai dengan stok tersedia.",
                    chat_history_manager
                )
                return

            if qty > current_stock:
                send_whatsapp_message(
                    sender,
                    f"Mohon maaf {address_name}, stok tidak mencukupi. Stok tersedia: {current_stock} unit.\n"
                    "Silakan masukkan jumlah yang sesuai dengan stok tersedia ya. 😊",
                    chat_history_manager
                )
                return

            data["order_items"].append(OrderItem(product=selected, quantity=qty))

            if data["pending_lines"]:
                next_query = data["pending_lines"].pop(0)
                results = searcher.search(next_query)
                if results:
                    msg = f"Yay! Davina nemuin beberapa pilihan oli untuk \"{next_query}\" nih {address_name}:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Best matches get sparkle emoji
                            msg += f"{i+1}. {r['nama_barang']} ✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += f"\n{address_name} tinggal ketik nomor yang mau dipilih aja ya! 😊"

                    user_state[sender] = {
                        "state": STATE_DIRECT_SEARCH,
                        "data": data | {"search_results": results, "query": next_query}
                    }
                    send_whatsapp_message(sender, msg, chat_history_manager)
                else:
                    send_whatsapp_message(
                        sender,
                        f"Waduh, maaf ya {address_name}! Davina belum nemu oli \"{next_query}\" di katalog nih 😅\n"
                        "Mau coba cari oli lainnya? Atau mau Davina kasih rekomendasi yang cocok nih? 😊",
                        chat_history_manager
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
                        "state": STATE_PERSONAL_DATA,
                        "data": data  # tetap pertahankan data lama termasuk user_profile
                    }
                    handle_user_input(sender, "__next__")
                    
        else:
            # Tambahkan parsing bulk input (qty + produk)
            parts = text.strip().split(maxsplit=1)
            if len(parts) == 2 and parts[0].isdigit():
                qty = int(parts[0])
                brand_query = parts[1]
                results = searcher.search(brand_query)
                if results:
                    msg = f"Berikut pilihan oli yang {address_name} cari untuk \"{brand_query}\" ya:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Only first two items get shimmer
                            msg += f"{i+1}. {r['nama_barang']}✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += f"\nSilakan pilih nomor produk yang {address_name} inginkan ya 😊"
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
                    send_whatsapp_message(sender, msg, chat_history_manager)
                    return
            # flow lama: treat the input as a new product search
            results = searcher.search(text)
            if results:
                msg = f"Berikut pilihan oli yang {address_name} cari untuk \"{text}\" ya:\n\n"
                for i, r in enumerate(results):
                    if i < 2:  # Only first two items get shimmer
                        msg += f"{i+1}. {r['nama_barang']}✨\n"
                    else:
                        msg += f"{i+1}. {r['nama_barang']}\n"
                msg += f"\nSilakan pilih nomor produk yang {address_name} inginkan ya 😊"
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
                send_whatsapp_message(sender, msg, chat_history_manager)
            else:
                send_whatsapp_message(sender, f"Maaf ya {address_name}, untuk produk \"{text}\" sedang tidak tersedia. Mau cari oli lainnya? 😊", chat_history_manager)

    elif current_state == STATE_ADD_MORE:
        logger.info("STATE: STATE_ADD_MORE")
        if text.lower() == 'selesai':
            print('selesai state')
            user_state[sender] = {
                "state": STATE_PERSONAL_DATA,
                "data": data 
            }
            handle_user_input(sender, "__next__")
        else:
            # Tambahkan parsing bulk input (qty + produk)
            parts = text.strip().split(maxsplit=1)
            if len(parts) == 2 and parts[0].isdigit():
                qty = int(parts[0])
                brand_query = parts[1]
                results = searcher.search(brand_query)
                if results:
                    msg = f"Berikut pilihan oli yang {address_name} cari untuk \"{brand_query}\" ya:\n\n"
                    for i, r in enumerate(results):
                        if i < 2:  # Only first two items get shimmer
                            msg += f"{i+1}. {r['nama_barang']}✨\n"
                        else:
                            msg += f"{i+1}. {r['nama_barang']}\n"
                    msg += f"\nSilakan pilih nomor produk yang {address_name} inginkan ya 😊"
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
                    send_whatsapp_message(sender, msg, chat_history_manager)
                    return
            # flow lama: treat the input as a new product search
            results = searcher.search(text)
            if results:
                msg = f"Berikut pilihan oli yang {address_name} cari untuk \"{text}\" ya:\n\n"
                for i, r in enumerate(results):
                    if i < 2:  # Only first two items get shimmer
                        msg += f"{i+1}. {r['nama_barang']}✨\n"
                    else:
                        msg += f"{i+1}. {r['nama_barang']}\n"
                msg += f"\nSilakan pilih nomor produk yang {address_name} inginkan ya 😊"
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
                send_whatsapp_message(sender, msg, chat_history_manager)
            else:
                send_whatsapp_message(sender, f"Maaf ya {address_name}, untuk produk \"{text}\" sedang tidak tersedia. Mau cari oli lainnya? 😊", chat_history_manager)

    elif current_state == STATE_COLLECT_DATA:
        logger.info("STATE: STATE_COLLECT_DATA")
        # Check if user_profile is already available and valid
        user_profile = user_state[sender]["data"].get("user_profile", {})
        name = user_profile.get("name", "")
        email = user_profile.get("email", "")
        phone = user_profile.get("selected_phone_number", "")

        if name and email and phone:
            # Store personal_data temporarily for verification
            user_state[sender]["data"]["personal_data"] = {
                "customer_name": name,
                "customer_email": email,
                "customer_phone_number": phone
            }

            # Ask for confirmation
            confirmation_msg = (
                f"Berikut data {address_name} yang Davina catat sebelumnya ya:\n\n"
                f"• Nama: {name}\n"
                f"• Email: {email}\n"
                f"• No. WhatsApp: {phone}\n\n"
                "Apakah data ini sudah benar semua? 😊 (balas iya atau sebutkan bagian yang salah)"
            )
            user_state[sender]["state"] = STATE_PERSONAL_VERIFY
            send_whatsapp_message(sender, confirmation_msg)
        else:
            # Fall back to manual data input flow
            results = data['product']
            order_items = []
            for result in results:
                order_items.append(OrderItem(product=result, quantity=result['jumlah_beli']))
            user_state[sender] = {
                    "state": STATE_PERSONAL_DATA,
                    "data": data  # tetap pertahankan data lama termasuk user_profile
                }
            # send_whatsapp_message(sender, (
            #     "Baik Kak, untuk proses selanjutnya, Davina akan buatkan invoice preorder untuk barang yang Kakak pesan ya 😊\n\n"
            #     "Tim kami akan segera menghubungi untuk proses pembayarannya setelah invoice preorder selesai dibuat.\n\n"
            #     "Boleh Davina minta nama Kakak, email dan nomor whatsapp kakak? "
            # ), chat_history_manager)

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
                message += f"\nSilakan pilih nomor produk yang {address_name} inginkan ya 😊"
                send_whatsapp_message(sender, message, chat_history_manager)
                user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
                return
            else:
                send_whatsapp_message(sender, f"Maaf ya {address_name}, Davina belum menemukan produk yang cocok untuk: {current['query']}", chat_history_manager)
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
                send_whatsapp_message(sender, "Nomor tidak sesuai nih. Coba dicek lagi ya 😊", chat_history_manager)
                return
        else:
            send_whatsapp_message(
                sender,
                f"{address_name}, bisa ketik nomor yang sesuai atau 'skip' kalau mau lewatin ya! 😊",
                chat_history_manager
            )
            return

        if data["current_index"] < len(pending):
            user_state[sender] = {"state": STATE_UNCERTAIN_ITEM, "data": data}
            handle_user_input(sender, "__next__")
        else:
            if not data["order_items"]:
                send_whatsapp_message(sender, f"Sepertinya {address_name} melewati semua pilihan produk.\nYuk coba lagi masukkan produk yang ingin dipesan! 😊", chat_history_manager)
                user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
            else:
                user_state[sender] = {
                    "state": STATE_PERSONAL_DATA,
                    "data": data  # tetap pertahankan data lama termasuk user_profile
                }
                handle_user_input(sender, "__next__")  

    elif current_state == STATE_PERSONAL_DATA:
        logger.info("STATE: STATE_PERSONAL_DATA")

        if "user_profile" not in data:
            user_data = get_user(sender)
            if user_data:
                data["user_profile"] = {
                    "name": get_valid_string(user_data.get("name")),
                    "address_name": get_valid_string(user_data.get("address_name")),
                    "selected_phone_number": get_valid_string(user_data.get("selected_phone_number")),
                    "email": get_valid_string(user_data.get("email")),
                }

        personal_data = user_state[sender]["data"].get("personal_data", {})
        print(f"personal_data before: {personal_data}")

        if not personal_data:
            personal_data = {}

        user_profile = user_state[sender]["data"].get("user_profile", {})
        if "customer_name" not in personal_data and user_profile.get("name"):
            personal_data["customer_name"] = user_profile["name"]
        if "customer_email" not in personal_data and user_profile.get("email"):
            personal_data["customer_email"] = user_profile["email"]
        if "customer_phone_number" not in personal_data and user_profile.get("selected_phone_number"):
            personal_data["customer_phone_number"] = user_profile["selected_phone_number"]

        logger.info(f"user_profile: {user_profile}")
        logger.info(f"updated personal_data: {personal_data}")

        user_state[sender]["data"]["personal_data"] = personal_data

        # If user typed something meaningful, extract
        if text.strip().lower() != "__next__":
            extracted = searcher.ai_assistant.infer_personal_data(text)
            personal_data.update(extracted)
            user_state[sender]["data"]["personal_data"] = personal_data
        # Check if this was a correction flow

        if "correction_fields" in user_state[sender]["data"]:
            needed = user_state[sender]["data"]["correction_fields"]
            if not all(f in personal_data for f in needed):
                # Still missing some corrected fields
                remaining = [f for f in needed if f not in personal_data]
                field_map = {
                    "customer_name": "nama",
                    "customer_email": "email",
                    "customer_phone_number": "nomor WhatsApp"
                }
                ask_more = [field_map[f] for f in remaining]
                send_whatsapp_message(sender, f"Masih perlu {', dan '.join(ask_more)} yang benar ya {address_name} 😊")
                return
            else:
                # All corrected fields received, go back to verification
                del user_state[sender]["data"]["correction_fields"]
                user_state[sender]["state"] = STATE_PERSONAL_VERIFY
                handle_user_input(sender, "__next__")
                return


        # Proceed if complete
        if all(k in personal_data for k in ["customer_name", "customer_email", "customer_phone_number"]):
            user_state[sender]["state"] = STATE_PERSONAL_VERIFY
            send_whatsapp_message(sender, (
                f"Berikut data {address_name} yang Davina catat:\n\n"
                f"• Nama: {personal_data['customer_name']}\n"
                f"• Email: {personal_data['customer_email']}\n"
                f"• No. WhatsApp: {personal_data['customer_phone_number']}\n\n"
                # "Apakah data ini sudah benar semua? 😊 (balas iya atau sebutkan bagian yang salah)"
                "Apakah data ini sudah benar semua? (iya atau tidak)"
            ))
            return

        # Otherwise prompt what’s missing
        missing = []
        if 'customer_name' not in personal_data:
            missing.append("nama")
        if 'customer_email' not in personal_data:
            missing.append("email")
        if 'customer_phone_number' not in personal_data:
            missing.append("nomor WhatsApp")

        send_whatsapp_message(sender, f"Boleh minta {', dan '.join(missing)} {address_name}? 😊")

    # elif current_state == STATE_CUSTOMER_EMAIL:
    #     logger.info('STATE: STATE_CUSTOMER_EMAIL')
    #     data["personal_data"]['customer_email'] = text.strip()
    #     if 'customer_name' not in data['personal_data']:
    #         send_whatsapp_message(sender, "Boleh minta nama kakak?")
    #         user_state[sender] = {
    #             "state": STATE_CUSTOMER_NAME,
    #             "data": data
    #         }
    #     if 'customer_phone_number' not in data['personal_data']:
    #         send_whatsapp_message(sender, "Boleh minta nomor WhatsApp Kakak yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya")
    #         user_state[sender] = {
    #             "state": STATE_CUSTOMER_NUMBER,
    #             "data": data
    #         }
    #     first_name = data['personal_data']["customer_name"].split()[0]
    #     user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
    #     send_whatsapp_message(sender, f"Terima kasih Kak {first_name}! 😊\n\n")
    #     return True

    # elif current_state == STATE_CUSTOMER_NUMBER:
    #     logger.info('STATE: STATE_CUSTOMER_NUMBER')
    #     data["personal_data"]['customer_phone_number'] = text.strip()
    #     if 'customer_name' not in data['personal_data']:
    #         send_whatsapp_message(sender, "Boleh minta nama kakak?")
    #         user_state[sender] = {
    #             "state": STATE_CUSTOMER_NAME,
    #             "data": data
    #         }
    #     if 'customer_email' not in data['personal_data']:
    #         send_whatsapp_message(sender, "Boleh minta email Kakak? Untuk saya kirim invoice nantinya ya")
    #         user_state[sender] = {
    #             "state": STATE_CUSTOMER_EMAIL,
    #             "data": data
    #         }
    #     first_name = data['personal_data']["customer_name"].split()[0]
    #     user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
    #     send_whatsapp_message(sender, f"Baik Kak {first_name}, satu lagi nih. Boleh minta nomor WhatsApp Kak {first_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya 😊")
    #     return True
    
    elif current_state == STATE_PERSONAL_VERIFY:
        logger.info("STATE: STATE_PERSONAL_VERIFY")
        response = text.strip().lower()
        decision = searcher.ai_assistant.detect_yes_or_no(response)

        if decision == "yes":
            user_state[sender]["state"] = STATE_CUSTOMER_CONTACT
            handle_user_input(sender, "__next__")
            return
        else:
            # Detect multiple wrong fields
            correction_fields = searcher.ai_assistant.detect_wrong_fields(response)  # returns list: ["customer_name", "customer_email"]

            if not correction_fields:
                send_whatsapp_message(sender, f"Bagian mana yang tidak benar ya {address_name}? Nama, email, atau nomor WhatsApp?")
                return

            # Store correction list and go to personal data correction
            user_state[sender]["data"]["correction_fields"] = correction_fields
            user_state[sender]["state"] = STATE_PERSONAL_DATA

            # Ask in 1 message what is needed
            field_map = {
                "customer_name": "nama",
                "customer_email": "email",
                "customer_phone_number": "nomor WhatsApp"

            }
            ask_fields = [field_map.get(f) for f in correction_fields]
            send_whatsapp_message(sender, f"Boleh minta {', dan '.join(ask_fields)} yang benar {address_name}? 😊")
            return
        # Get first name for more personal interaction
        first_name = data['personal_data']['customer_name'].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, (
            f"Terima kasih {address_name} {first_name}! 😊\n\n"
        ), chat_history_manager)
        return True

    elif current_state == STATE_CUSTOMER_NAME:
        logger.info('STATE: STATE_CUSTOMER_NAME')
        data["personal_data"]['customer_name'] = text.strip()
        if 'customer_email' not in data['personal_data']:
            send_whatsapp_message(sender, f"Boleh minta email {address_name}? Untuk saya kirim invoice nantinya ya", chat_history_manager)
            user_state[sender] = {
                "state": STATE_CUSTOMER_EMAIL,
                "data": data
            }
        if 'customer_phone_number' not in data['personal_data']:
            send_whatsapp_message(sender,
                                  f"Boleh minta nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya",
                                  chat_history_manager)
            user_state[sender] = {
                "state": STATE_CUSTOMER_NUMBER,
                "data": data
            }
        first_name = data['personal_data']["customer_name"].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, f"Terima kasih {address_name} {first_name}! 😊\n\n", chat_history_manager)
        return True

    elif current_state == STATE_CUSTOMER_EMAIL:
        logger.info('STATE: STATE_CUSTOMER_EMAIL')
        data["personal_data"]['customer_email'] = text.strip()
        if 'customer_name' not in data['personal_data']:
            send_whatsapp_message(sender, f"Boleh minta nama {address_name}?", chat_history_manager)
            user_state[sender] = {
                "state": STATE_CUSTOMER_NAME,
                "data": data
            }
        if 'customer_phone_number' not in data['personal_data']:
            send_whatsapp_message(sender, f"Boleh minta nomor WhatsApp {address_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya", chat_history_manager)
            user_state[sender] = {
                "state": STATE_CUSTOMER_NUMBER,
                "data": data
            }
        first_name = data['personal_data']["customer_name"].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, f"Terima kasih {address_name} {first_name}! 😊\n\n", chat_history_manager)
        return True

    elif current_state == STATE_CUSTOMER_NUMBER:
        logger.info('STATE: STATE_CUSTOMER_NUMBER')
        data["personal_data"]['customer_phone_number'] = text.strip()
        if 'customer_name' not in data['personal_data']:
            send_whatsapp_message(sender, f"Boleh minta nama {address_name}?", chat_history_manager)
            user_state[sender] = {
                "state": STATE_CUSTOMER_NAME,
                "data": data
            }
        if 'customer_email' not in data['personal_data']:
            send_whatsapp_message(sender, f"Boleh minta email {address_name}? Untuk saya kirim invoice nantinya ya", chat_history_manager)
            user_state[sender] = {
                "state": STATE_CUSTOMER_EMAIL,
                "data": data
            }
        first_name = data['personal_data']["customer_name"].split()[0]
        user_state[sender] = {"state": STATE_CUSTOMER_CONTACT, "data": data}
        send_whatsapp_message(sender, f"Baik {address_name} {first_name}, satu lagi nih. Boleh minta nomor WhatsApp {address_name} {first_name} yang bisa dihubungi? Untuk konfirmasi pembayaran nantinya ya 😊", chat_history_manager)
        return True

    elif current_state == STATE_CUSTOMER_CONTACT:
        logger.info('STATE: STATE_CUSTOMER_CONTACT')
        upsert_user(sender, "name", data["personal_data"]["customer_name"])
        upsert_user(sender, "selected_phone_number", data["personal_data"]["customer_phone_number"])
        upsert_user(sender, "email", data['personal_data']['customer_email'])
        first_name = data['personal_data']["customer_name"].split()[0]
        subtotal = sum(i.line_total for i in data["order_items"])
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = f"Oke {address_name} {first_name}, ini detail pesanannya ya:\n\n"
        summary += "\n".join([
                f"• {i.product['nama_barang']}\n"
                f"  {i.quantity} pcs x Rp{i.line_total//i.quantity:,} = Rp{i.line_total:,}"
                for i in data["order_items"]
            ])
        order_summary = summary
        summary += f"\n\n" \
            f"Rincian biaya:\n" \
            f"Subtotal: Rp{subtotal:,}\n" \
            f"Pajak (10%): Rp{tax:,}\n" \
            f"---------------------------\n" \
            f"Total: Rp{total:,}"

        send_whatsapp_message(sender, summary, chat_history_manager)
        send_whatsapp_message(sender,
            f"Pesanannya sudah sesuai {address_name} {first_name}? 😊\n\n",
            chat_history_manager
        )
        data['order_summary'] = order_summary
        user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}

    elif current_state == STATE_CONFIRMATION:
        logger.info('STATE: STATE_CONFIRMATION')
        order_summary = data['order_summary']
        response = searcher.ai_assistant.infer_confirmation_purchase(order_summary, text)
        print('Response: \n', response)

        if response['intent'] == "confirm":
            customer_info = {
                "name": data['personal_data']["customer_name"],
                "email": data['personal_data']['customer_email'],
                "contact": data['personal_data']["customer_phone_number"]
            }
            first_name = data['personal_data']["customer_name"].split()[0]
            order_data = searcher.save_order_with_items(data["order_items"], customer_info)
            if order_data:
                send_whatsapp_message(
                    sender,
                    f"Terima kasih {address_name} {first_name}! 🙏\n"
                    f"Pesananmu sudah berhasil dikonfirmasi.\n"
                    f"Order ID: {order_data['order_id']}\n\n"
                    "Invoice preorder pesanan akan segera kami kirimkan ke email dan Whatsapp yang sudah diberikan.\n"
                    f"Tim kami akan segera menghubungi {address_name} untuk proses pembayaran ya 😊",
                    chat_history_manager
                )
                send_whatsapp_pdf(
                    sender,
                    order_data['invoice_path'],
                    order_data['invoice_name'],
                    "Test Message"
                )
                user_state[sender] = {"state": STATE_DONE, "data": {"first_name": first_name}}
            else:
                send_whatsapp_message(
                    sender,
                    f"Mohon maaf {address_name} {first_name}, sepertinya ada kendala teknis.\n"
                    "Bisa tolong ulangi pesanannya? 😊",
                    chat_history_manager
                )
        elif response['intent'] == "cancel":
            first_name = data['personal_data']["customer_name"].split()[0]
            send_whatsapp_message(
                sender,
                f"Baik {address_name} {first_name}, pesanan Davina batalkan dahulu ya.\n"
                "Kalau butuh bantuan lagi, langsung ketik aja ya apa yang dibutuhkan 😊",
                chat_history_manager
            )
            user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
        elif response['intent'] == "modify":
            data['modified_order'] = response['modifications']
            user_state[sender] = {
                "state": STATE_MODIFY_ORDER,
                "data": data
            }
            handle_user_input(sender, "__next__")
            return
        else:  # Handle unclear responses
            first_name = data['personal_data']["customer_name"].split()[0]
            send_whatsapp_message(
                sender,
                f"Maaf {address_name} {first_name}, Davina kurang paham maksudnya 😅\n"
                "Mohon konfirmasi ya:\n"
                "- Kalau sudah sesuai, bisa ketik 'iya'\n"
                "- Kalau mau diubah, bisa ketik 'tidak'\n"
            )
            # Keep the same state to wait for clear confirmation
            user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}

    elif current_state == STATE_MODIFY_ORDER:
        logger.info('STATE: STATE_MODIFY_ORDER')
        modified_order = data['modified_order']
        order_items = []
        order_not_detail = []
        invalid_orders = []
        for nama_barang, qty in modified_order.items():
            match_item = searcher.search(nama_barang)
            top_result = match_item[0]
            if top_result['similarity'] < 90.:
                order_not_detail.append((nama_barang, qty, match_item))
                continue

            nama = top_result["nama_barang"]
            current_stock = top_result.get('stok', 0)
            if current_stock == 0:
                invalid_orders.append(f"• {nama} - Mohon maaf, produk ini sedang kosong")
                continue

            if current_stock < 5 and qty > current_stock:
                invalid_orders.append(f"• {nama} - Stok tinggal {current_stock} unit")
                continue

            if qty > current_stock:
                invalid_orders.append(f"• {nama} - Stok tidak mencukupi (tersedia: {current_stock})")
                continue
            top_result['jumlah_beli'] = qty
            order_items.append(OrderItem(product=top_result, quantity=qty))
        data['order_items'] = order_items
        if invalid_orders:
            msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
            msg += "\n".join(invalid_orders)
            msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
            send_whatsapp_message(sender, msg, chat_history_manager)
            if not order_items:  # If no valid orders
                return
        if order_not_detail:
            send_whatsapp_message(sender,
                                  f"{address_name},\n"
                                  f"untuk '{order_not_detail[0][0]}' ada beberapa produk ni\n",
                                  chat_history_manager)
            products_list = ""
            for counter, item in enumerate(order_not_detail[0][2]):
                products_list += f"{counter + 1}. {item['nama_barang']}\n"
            send_whatsapp_message(sender, products_list, chat_history_manager)
            send_whatsapp_message(sender, f"{address_name} pilih nomor berapa?\n")
            data["order_not_detail"] = order_not_detail
            user_state[sender] = {
                "state": STATE_MULTIPLE_PRODUCT_DETAIL_ORDER,
                "data": data
            }
            return
        user_state[sender] = {
            "state": STATE_CONFIRMATION,
            "data": data
        }
        send_whatsapp_message(sender, f"Baik {address_name}, pesanan {address_name} sudah Davina rubah ya 😊",
                              chat_history_manager)

        first_name = data['personal_data']["customer_name"].split()[0]
        subtotal = sum(i.line_total for i in data["order_items"])
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = f"iIni detail pesanannya ya:\n\n"
        summary += "\n".join([
            f"• {i.product['nama_barang']}\n"
            f"  {i.quantity} pcs x Rp{i.line_total // i.quantity:,} = Rp{i.line_total:,}"
            for i in data["order_items"]
        ])
        order_summary = summary
        summary += f"\n\n" \
                   f"Rincian biaya:\n" \
                   f"Subtotal: Rp{subtotal:,}\n" \
                   f"Pajak (10%): Rp{tax:,}\n" \
                   f"---------------------------\n" \
                   f"Total: Rp{total:,}"

        send_whatsapp_message(sender, summary, chat_history_manager)
        send_whatsapp_message(sender,
                              f"Pesanannya sudah sesuai {address_name} {first_name}? 😊\n\n",
                              chat_history_manager
                              )
        data['order_summary'] = order_summary
        user_state[sender] = {"state": STATE_CONFIRMATION, "data": data}
        return

    elif current_state == STATE_DONE:
        logger.info('STATE: STATE_DONE')
        first_name = data.get("first_name", "")
        send_whatsapp_message(
            sender,
            f"Hai {address_name} {first_name}, mau pesan oli lagi? 😊\n\n"
            "Bisa ketik 'rekomendasi' untuk lihat rekomendasi oli,\n"
            "atau langsung ketik saja nama produk yang diinginkan ya",
            chat_history_manager
        )
        user_state[sender] = {"state": STATE_INITIAL, "data": {"greeted": True}}
    
    elif current_state == STATE_ZERO:
        logger.info('STATE_ZERO')
        user_state[sender] = {
            "state": STATE_INITIAL,
            "data": data,
        }
        return

    user_state[sender]["data"]["user_profile"] = profile