from decimal import Decimal
from dotenv import load_dotenv
from sympy import resultant

from src.utils.api_client import upsert_user, get_user
from src.utils.utility import get_valid_string
from src.utils.order_utility import OrderItem
import logging
import sys
import os

# Load environment variables
load_dotenv(override=True)
cs_bot_name = os.getenv("CS_BOT_NAME")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/dialog_manager.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("dialog_manager")

class State:
    def __init__(self, dialog_manager):
        self.dialog_manager = dialog_manager
    def handle(self, user_input, sender):
        raise NotImplementedError

class OpeningState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: OPENING STATE')
        self.dialog_manager.profile_initialization(sender)
        if not self.dialog_manager.context.is_greeted:
            if not self.dialog_manager.context.user_profile.get('address_name'):
                self.dialog_manager.channel.send_message(sender, "Halo Kak, biasanya saya panggilnya gimana nih? (Contoh: Kak, Mas, Mbak)")
                self.dialog_manager.set_state(AddressNameState(self.dialog_manager))
                return
            welcome = self.dialog_manager.ai_assistant.introduction(self.dialog_manager.context.user_profile)
            self.dialog_manager.channel.send_message(sender, welcome)
            self.dialog_manager.context.is_greeted = True
            self.dialog_manager.set_state(InitialIntentDetectionState(self.dialog_manager))
            return
        else:
            self.dialog_manager.channel.send_message(sender, f"Halo Kak, ada yang bisa {cs_bot_name} bantu lagi?")
            self.dialog_manager.set_state(InitialIntentDetectionState(self.dialog_manager))

class AddressNameState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: ADDRESS_NAME STATE')
        address_name = user_input.strip().title()
        upsert_user(sender, {
            "address_name": address_name,
        })

        # Simpan juga di local state agar langsung bisa dipakai
        self.dialog_manager.context.user_profile.setdefault("user_profile", {})["address_name"] = address_name

        welcome = self.dialog_manager.ai_assistant.introduction(self.dialog_manager.context.user_profile)
        self.dialog_manager.channel.send_message(sender, welcome)

        self.dialog_manager.context.is_greeted = True
        self.dialog_manager.set_state(InitialIntentDetectionState(self.dialog_manager))
        return

class InitialIntentDetectionState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: INITIAL_INTENT STATE')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        user_intent = self.dialog_manager.ai_assistant.detect_intent(user_input)
        if user_intent == 'recommendation':
            self.dialog_manager.channel.send_message(sender, f"Oke, sebentar yaa {address_name}. {cs_bot_name} carikan rekomendasinyaa")
            self.dialog_manager.set_state(RecommendationState(self.dialog_manager))
            self.dialog_manager.handle_input(user_input, sender)
        elif user_intent == 'direct_search':
            self.dialog_manager.channel.send_message(sender,
                                  f"Oke, sebentar yaa {address_name}. {cs_bot_name} carikan produknyaa")
            self.dialog_manager.set_state(ProductsSearchOrderState(self.dialog_manager))
            self.dialog_manager.handle_input(user_input, sender)
        else:
            self.dialog_manager.channel.send_message(
                sender,
                f"Waduh, maaf ya {address_name}! {cs_bot_name} tidak mengerti dan tidak bisa melakukan itu. Bisa tolong chat lagi {address_name}?")

class RecommendationState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: RECOMMENDATION STATE')
        msg, results = self.dialog_manager.ai_assistant.get_recommendation(user_input, self.dialog_manager.searcher.search)
        self.dialog_manager.context.last_recommendations = results
        if self.dialog_manager.context.last_recommendations:
            self.dialog_manager.channel.send_message(sender, msg)
            self.dialog_manager.set_state(ProcessOrderFromContextState(self.dialog_manager))
            return
        else:
            self.dialog_manager.channel.send_message(sender,
                                  "Maaf aku ga nemuin produknya nih, ada produk lain yang mau {cs_bot_name} rekomendasi?")
            return

class ProcessOrderFromContextState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: PROCESS_ORDER_FROM_CONTEXT STATE')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        invalid_orders = []
        results = self.dialog_manager.context.last_recommendations
        context = ""
        for count, result in enumerate(results):
            stock_display = " (Kosong)" if result.get("stok", 0) == 0 else ""
            context += str(count + 1) + ". " + result["nama_barang"] + stock_display + "\n"
        print('user input: \n', user_input)
        entity = self.dialog_manager.ai_assistant.infer_object_to_purchase(user_input, context)
        selected = [result for result in results if result['nama_barang'] in list(entity.keys())]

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
            self.dialog_manager.context.cart_items.append(OrderItem(product=result, quantity=qty))
            self.dialog_manager.channel.send_message(sender, f"👍 {address_name} memilih: {nama} sejumlah {qty} buah")

        if invalid_orders:
            msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
            msg += "\n".join(invalid_orders)
            msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
            self.dialog_manager.channel.send_message(sender, msg)
            if not self.dialog_manager.context.cart_items:  # If no valid orders
                return

        self.dialog_manager.channel.send_message(sender, f"Baik {address_name}, pesanan sudah {cs_bot_name} catat ya 😊")
        self.dialog_manager.channel.send_message(sender,
                                          f"untuk proses selanjutnya, {cs_bot_name} akan buatkan invoice preorder untuk barang yang {address_name} pesan yaaa")
        self.dialog_manager.set_state(PersonalDataState(self.dialog_manager))
        self.dialog_manager.handle_input('__next__', sender)
        return

class ProductsSearchOrderState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: PRODUCTS SEARCH_ORDER STATE')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        order_items = []
        invalid_orders = []
        order_not_detail = []
        if not user_input == '__next__':
            entity = self.dialog_manager.ai_assistant.infer_object_to_purchase_without_context(user_input)
            for nama_barang, qty in entity.items():
                match_item = self.dialog_manager.searcher.search(nama_barang)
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

                self.dialog_manager.channel.send_message(sender, f"👍 {address_name} memilih: {top_result['nama_barang']} sejumlah {qty} buah")
                top_result['jumlah_beli'] = qty
                order_items.append(OrderItem(product=top_result, quantity=qty))

            if invalid_orders:
                msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
                msg += "\n".join(invalid_orders)
                msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
                self.dialog_manager.channel.send_message(sender, msg)
                if not order_items:  # If no valid orders
                    return
            self.dialog_manager.context.cart_items = order_items
            if order_not_detail:
                self.dialog_manager.channel.send_message(sender,
                                      f"{address_name}, "
                                      f"untuk '{order_not_detail[0][0]}' ada beberapa produk ni\n")
                products_list = ""
                for counter, item in enumerate(order_not_detail[0][2]):
                    products_list += f"{counter + 1}. {item['nama_barang']}\n"
                self.dialog_manager.channel.send_message(sender, products_list)
                self.dialog_manager.channel.send_message(sender, f"{address_name} pilih nomor berapa?\n")
                self.dialog_manager.context.ambiguous_product_query = order_not_detail
                self.dialog_manager.state_before = 'ProductSearchOrderState'
                self.dialog_manager.set_state(PerProductQueryState(self.dialog_manager))
                return
        else:
            for i in self.dialog_manager.context.cart_items:
                if i.quantity == -1:
                    self.dialog_manager.context.invalid_qty.append(i.product['nama_barang'])
            print('invalid qty: ', self.dialog_manager.context.invalid_qty)
            if self.dialog_manager.context.invalid_qty:
                self.dialog_manager.set_state(ChangeProductQuantityState(self.dialog_manager))
                self.dialog_manager.state_before = 'ProductSearchOrderState'
                self.dialog_manager.channel.send_message(sender, f'{address_name}, untuk produk {self.dialog_manager.context.invalid_qty[0]} mau berapa?')
                return
            self.dialog_manager.channel.send_message(sender, f"Baik {address_name}, pesanan sudah {cs_bot_name} catat ya 😊")
            self.dialog_manager.channel.send_message(sender,
                                  f"untuk proses selanjutnya, {cs_bot_name} akan buatkan invoice preorder untuk barang yang {address_name} pesan yaaa")

            self.dialog_manager.set_state(PersonalDataState(self.dialog_manager))
            self.dialog_manager.handle_input('__next__', sender)
        return

class ChangeProductQuantityState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: CHANGE_PRODUCT_QUANTITY_STATE')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        product_name = self.dialog_manager.context.invalid_qty[0]
        for i in self.dialog_manager.context.cart_items:
            if i.product['nama_barang'] == product_name:
                i.quantity = int(user_input)
                break
        self.dialog_manager.channel.send_message(sender, f"Untuk produk {product_name} jumlahnya {user_input} yaa {address_name}")
        self.dialog_manager.context.invalid_qty.pop(0)
        if self.dialog_manager.context.invalid_qty:
            self.dialog_manager.channel.send_message(sender,
                                              f'{address_name}, untuk produk {self.dialog_manager.context.invalid_qty[0]} mau berapa?')
            self.dialog_manager.set_state(ChangeProductQuantityState(self.dialog_manager))
        else:
            self.dialog_manager.set_state(TransitionState(self.dialog_manager))
            self.dialog_manager.handle_input(self.dialog_manager.state_before, sender)
        return

class TransitionState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: TRANSITION_STATE')
        match user_input:
            case 'ProductSearchOrderState':
                self.dialog_manager.set_state(ProductsSearchOrderState(self.dialog_manager))
                self.dialog_manager.handle_input('__next__', sender)
                return

class PerProductQueryState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: PER_PRODUCT_QUERY')
        order_items = self.dialog_manager.context.cart_items if self.dialog_manager.context.cart_items else []
        order_not_detail = self.dialog_manager.context.ambiguous_product_query
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        print(order_not_detail)
        products = order_not_detail[0][2]
        print('Products: \n', products)
        context = ""
        for counter, product in enumerate(products):
            context += f"{str(counter + 1)}. {product['nama_barang']}\n"
        entity = self.dialog_manager.ai_assistant.infer_object_to_purchase(user_input, context)
        selected = [product for product in products if product['nama_barang'] in list(entity.keys())]
        for result in selected:
            nama = result['nama_barang']
            qty = order_not_detail[0][1]
            order_items.append(OrderItem(product=result, quantity=qty))
            self.dialog_manager.channel.send_message(sender, f"👍 {address_name} memilih: {nama}" + (f" sejumlah {qty} buah" if not qty== -1 else ""))
        order_not_detail.pop(0)
        self.dialog_manager.context.cart_items = order_items
        if order_not_detail:
            print(order_not_detail)
            self.dialog_manager.channel.send_message(sender,
                                  f"{address_name}, "
                                  f"untuk '{order_not_detail[0][0]}' ada beberapa produk ni\n")
            products_list = ""
            for counter, item in enumerate(order_not_detail[0][2]):
                products_list += f"{str(counter + 1)}. {item['nama_barang']}\n"
            self.dialog_manager.channel.send_message(sender, products_list)
            self.dialog_manager.channel.send_message(sender, f"{address_name} pilih nomor berapa?\n")
            self.dialog_manager.context.ambiguous_product_query = order_not_detail
            return

        if  not self.dialog_manager.context.user_profile:
            first_name = self.dialog_manager.context.user_profile['name'].split()[0]
            subtotal = sum(i.line_total for i in self.dialog_manager.context.cart_items)
            tax = subtotal * Decimal('0.1')
            total = subtotal + tax

            summary = f"Ini detail pesanannya ya:\n\n"
            summary += "\n".join([
                f"• {i.product['nama_barang']}\n"
                f"  {i.quantity} pcs x Rp{i.line_total // i.quantity:,} = Rp{i.line_total:,}"
                for i in self.dialog_manager.context.cart_items
            ])
            order_summary = summary
            summary += f"\n\n" \
                       f"Rincian biaya:\n" \
                       f"Subtotal: Rp{subtotal:,}\n" \
                       f"Pajak (10%): Rp{tax:,}\n" \
                       f"---------------------------\n" \
                       f"Total: Rp{total:,}"

            self.dialog_manager.channel.send_message(sender, summary)
            self.dialog_manager.channel.send_message(sender,
                                  f"Pesanannya sudah sesuai {address_name} {first_name} atau ada yang mau ditambah? 😊\n\n")
            self.dialog_manager.context.order_summary = order_summary
            self.dialog_manager.set_state(OrderConfirmationState(self.dialog_manager))
            return

        self.dialog_manager.set_state(TransitionState(self.dialog_manager))
        self.dialog_manager.state_before = 'PerProductQueryState'
        self.dialog_manager.handle_input('ProductSearchOrderState', sender)
        return

class PersonalDataState(State):
    def handle(self, user_input, sender):
        logger.info('STATE: PERSONAL_DATA_STATE')
        print('User profile 1: ', self.dialog_manager.context.user_profile)
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        if not self.dialog_manager.context.user_profile:
            user_data = get_user(sender)
            if user_data:
                self.dialog_manager.context.user_profile = {
                    "name": get_valid_string(user_data['data'].get("name")),
                    "address_name": get_valid_string(user_data['data'].get("address_name")),
                    "selected_phone_number": get_valid_string(user_data['data'].get("selected_phone_number")),
                    "email": get_valid_string(user_data['data'].get("email")),
                }
        key_to_del = []
        for f in self.dialog_manager.context.user_profile:
            if self.dialog_manager.context.user_profile[f] == '':
                key_to_del.append(f)
        for f in key_to_del:
            del self.dialog_manager.context.user_profile[f]

        # If user typed something meaningful, extract
        if user_input.strip().lower() != "__next__":
            extracted = self.dialog_manager.ai_assistant.infer_personal_data(user_input)
            self.dialog_manager.context.user_profile.update(extracted)

        # Check if this was a correction flow
        if hasattr(self.dialog_manager.context, 'correction_fields'):
            needed = self.dialog_manager.context.correction_fields
            if not all(f in self.dialog_manager.context.user_profile for f in needed):
                # Still missing some corrected fields
                remaining = [f for f in needed if f not in self.dialog_manager.context.correction_fields]
                field_map = {
                    "name": "nama",
                    "email": "email",
                    "selected_phone_number": "nomor WhatsApp"
                }
                ask_more = [field_map[f] for f in remaining]
                self.dialog_manager.channel.send_message(sender, f"Masih perlu {', dan '.join(ask_more)} yang benar ya {address_name} 😊")
                return
            else:
                # All corrected fields received, go back to verification
                del self.dialog_manager.context.correction_fields
                self.dialog_manager.set_state(PersonalDataVerifyState(self.dialog_manager))
                self.dialog_manager.handle_input("__next__", sender)
                return

        # Proceed if complete
        if all(k in self.dialog_manager.context.user_profile for k in ["name", "email", "selected_phone_number"]):
            self.dialog_manager.set_state(PersonalDataVerifyState(self.dialog_manager))
            self.dialog_manager.channel.send_message(sender, (
                f"Berikut data {address_name} yang {cs_bot_name} catat:\n\n"
                f"• Nama: {self.dialog_manager.context.user_profile['name']}\n"
                f"• Email: {self.dialog_manager.context.user_profile['email']}\n"
                f"• No. WhatsApp: {self.dialog_manager.context.user_profile['selected_phone_number']}\n\n"
                "Apakah data ini sudah benar semua?"
            ))
            return

        # Otherwise prompt what’s missing
        missing = []
        if 'name' not in self.dialog_manager.context.user_profile:
            missing.append("nama")
        if 'email' not in self.dialog_manager.context.user_profile:
            missing.append("email")
        if 'selected_phone_number' not in self.dialog_manager.context.user_profile:
            missing.append("nomor WhatsApp")

        self.dialog_manager.channel.send_message(sender, f"Boleh minta {', dan '.join(missing)} {address_name}? 😊")

class PersonalDataVerifyState(State):
    def handle(self, user_input, sender):
        # logger.info("STATE: STATE_PERSONAL_VERIFY")
        logger.info('STATE: PERSONAL_DATA_VERIFY')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        response = user_input.strip().lower()
        decision = self.dialog_manager.ai_assistant.detect_yes_or_no(response)

        if decision == "yes":
            self.dialog_manager.set_state(OrderSummaryState(self.dialog_manager))
            self.dialog_manager.handle_input("__next__", sender)
            return
        else:
            # Detect multiple wrong fields
            correction_fields = self.dialog_manager.ai_assistant.detect_wrong_fields(
                response)  # returns list: ["customer_name", "customer_email"]

            if not correction_fields:
                self.dialog_manager.channel.send_message(sender,
                                      f"Bagian mana yang tidak benar ya {address_name}? Nama, email, atau nomor WhatsApp?")
                return

            # Store correction list and go to personal data correction
            self.dialog_manager.context.user_profile.correction_fields = correction_fields
            self.dialog_manager.set_state(PersonalDataState(self.dialog_manager))

            # Ask in 1 message what is needed
            field_map = {
                "name": "nama",
                "email": "email",
                "selected_phone_number": "nomor WhatsApp"
            }
            ask_fields = [field_map.get(f) for f in correction_fields]
            self.dialog_manager.channel.send_message(sender, f"Boleh minta {', dan '.join(ask_fields)} yang benar {address_name}? 😊")
            return

class OrderSummaryState(State):
    def handle(self, user_input, sender):
        # logger.info('STATE: STATE_CUSTOMER_CONTACT')
        logger.info('STATE: ORDER_SUMMARY')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        upsert_user(sender, {
            "name": self.dialog_manager.context.user_profile['name']
        })
        upsert_user(sender, {
            "selected_phone_number": self.dialog_manager.context.user_profile['selected_phone_number']
        })
        upsert_user(sender, {
            "email": self.dialog_manager.context.user_profile['email']
        })
        first_name = self.dialog_manager.context.user_profile['name'].split()[0]
        subtotal = sum(i.line_total for i in self.dialog_manager.context.cart_items)
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = f"Oke {address_name} {first_name}, ini detail pesanannya ya:\n\n"
        summary += "\n".join([
            f"• {i.product['nama_barang']}\n"
            f"  {i.quantity} pcs x Rp{i.line_total // i.quantity:,} = Rp{i.line_total:,}"
            for i in self.dialog_manager.context.cart_items
        ])
        order_summary = summary
        summary += f"\n\n" \
                   f"Rincian biaya:\n" \
                   f"Subtotal: Rp{subtotal:,}\n" \
                   f"Pajak (10%): Rp{tax:,}\n" \
                   f"---------------------------\n" \
                   f"Total: Rp{total:,}"

        self.dialog_manager.channel.send_message(sender, summary)
        self.dialog_manager.channel.send_message(sender,
                              f"Pesanannya sudah sesuai {address_name} {first_name} atau ada yang mau ditambah? 😊\n\n")
        self.dialog_manager.context.order_summary = order_summary
        self.dialog_manager.set_state(OrderConfirmationState(self.dialog_manager))

class OrderConfirmationState(State):
    def handle(self, user_input, sender):
        # logger.info('STATE: STATE_CONFIRMATION')
        logger.info('STATE: ORDER_CONFIRMATION')
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        order_summary = self.dialog_manager.context.order_summary
        response = self.dialog_manager.ai_assistant.infer_confirmation_purchase(order_summary, user_input)
        first_name = self.dialog_manager.context.user_profile['name'].split()[0]
        print('Response: \n', response)

        if response['intent'] == "confirm":
            customer_info = {
                "name": self.dialog_manager.context.user_profile['name'],
                "email": self.dialog_manager.context.user_profile['email'],
                "contact": self.dialog_manager.context.user_profile['selected_phone_number'],
            }
            order_data = self.dialog_manager.order_utility.save_order_with_items(self.dialog_manager.context.cart_items, customer_info)
            if order_data:
                self.dialog_manager.channel.send_message(
                    sender,
                    f"Terima kasih {address_name} {first_name}! 🙏\n"
                    f"Pesananmu sudah berhasil dikonfirmasi.\n"
                    f"Order ID: {order_data['order_id']}\n\n"
                    "Invoice preorder pesanan akan segera kami kirimkan ke email dan Whatsapp yang sudah diberikan.\n"
                    f"Tim kami akan segera menghubungi {address_name} untuk proses pembayaran ya 😊")
                self.dialog_manager.context.purchased_items_invoice_path.append(order_data['invoice_path'])
                self.dialog_manager.channel.send_pdf(
                    sender,
                    order_data['invoice_path'],
                    order_data['invoice_name'],
                    "Test Message"
                )
                self.dialog_manager.set_state(CompletedOrderState(self.dialog_manager))
            else:
                self.dialog_manager.channel.send_message(
                    sender,
                    f"Mohon maaf {address_name} {first_name}, sepertinya ada kendala teknis.\n"
                    "Bisa tolong ulangi pesanannya? 😊")
        elif response['intent'] == "cancel":
            self.dialog_manager.channel.send_message(
                sender,
                f"Baik {address_name} {first_name}, pesanan {cs_bot_name} batalkan dahulu ya.\n"
                "Kalau butuh bantuan lagi, langsung ketik aja ya apa yang dibutuhkan 😊")
            self.dialog_manager.set_state(OpeningState(self.dialog_manager))
        elif response['intent'] == "modify":
            self.dialog_manager.context.modified_order = response['modifications']
            self.dialog_manager.set_state(OrderModifyState(self.dialog_manager))
            self.dialog_manager.handle_input('__next__', sender)
            return
        else:  # Handle unclear responses
            self.dialog_manager.channel.send_message(
                sender,
                f"Maaf {address_name} {first_name}, {cs_bot_name} kurang paham maksudnya 😅\n"
                "Mohon konfirmasi ya:\n"
                "- Kalau sudah sesuai, bisa ketik 'iya'\n"
                "- Kalau mau diubah, bisa ketik 'tidak'\n"
            )

class OrderModifyState(State):
    def handle(self, user_input, sender):
        # logger.info('STATE: STATE_MODIFY_ORDER')
        logger.info('STATE: ORDER MODIFY')
        modified_order = self.dialog_manager.context.modified_order
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')
        order_items = []
        order_not_detail = []
        invalid_orders = []
        for nama_barang, qty in modified_order.items():
            match_item = self.dialog_manager.searcher.search(nama_barang)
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
        self.dialog_manager.context.cart_items = order_items

        if invalid_orders:
            msg = f"Mohon maaf {address_name}, ada beberapa produk yang tidak bisa diproses:\n\n"
            msg += "\n".join(invalid_orders)
            msg += "\n\nSilakan pilih produk lain yang masih tersedia ya 😊"
            self.dialog_manager.channel.send_message(sender, msg)
            if not order_items:  # If no valid orders
                return
        if order_not_detail:
            self.dialog_manager.channel.send_message(sender,
                                  f"{address_name}, "
                                  f"untuk '{order_not_detail[0][0]}' ada beberapa produk ni\n")
            products_list = ""
            for counter, item in enumerate(order_not_detail[0][2]):
                products_list += f"{counter + 1}. {item['nama_barang']}\n"
            self.dialog_manager.channel.send_message(sender, products_list)
            self.dialog_manager.channel.send_message(sender, f"{address_name} pilih nomor berapa?\n")
            self.dialog_manager.context.ambiguous_product_query = order_not_detail
            self.dialog_manager.set_state(PerProductQueryState(self.dialog_manager))
            return
        self.dialog_manager.channel.send_message(sender, f"Baik {address_name}, pesanan sudah {cs_bot_name} rubah ya 😊")

        first_name = self.dialog_manager.context.user_profile['name'].split()[0]
        subtotal = sum(i.line_total for i in self.dialog_manager.context.cart_items)
        tax = subtotal * Decimal('0.1')
        total = subtotal + tax

        summary = f"iIni detail pesanannya ya:\n\n"
        summary += "\n".join([
            f"• {i.product['nama_barang']}\n"
            f"  {i.quantity} pcs x Rp{i.line_total // i.quantity:,} = Rp{i.line_total:,}"
            for i in self.dialog_manager.context.cart_items
        ])
        order_summary = summary
        summary += f"\n\n" \
                   f"Rincian biaya:\n" \
                   f"Subtotal: Rp{subtotal:,}\n" \
                   f"Pajak (10%): Rp{tax:,}\n" \
                   f"---------------------------\n" \
                   f"Total: Rp{total:,}"

        self.dialog_manager.channel.send_message(sender, summary)
        self.dialog_manager.channel.send_message(sender,
                              f"Pesanannya sudah sesuai {address_name} {first_name} atau ada yang mau ditambah? 😊\n\n")
        self.dialog_manager.context.order_summary = order_summary
        self.dialog_manager.set_state(OrderConfirmationState(self.dialog_manager))
        return

class CompletedOrderState(State):
    def handle(self, user_input, sender):
        # logger.info('STATE: STATE_DONE')
        logger.info('STATE: ORDER COMPLETED')
        first_name = self.dialog_manager.context.user_profile['name'].split()[0]
        address_name = self.dialog_manager.context.user_profile.get('address_name', '')

        self.dialog_manager.channel.send_message(
            sender,
            f"Hai {address_name} {first_name}, mau pesan oli lagi? 😊\n\n"
            "Bisa ketik 'rekomendasi' untuk lihat rekomendasi oli,\n"
            "atau langsung ketik saja nama produk yang diinginkan ya")
        self.dialog_manager.set_state(OpeningState(self.dialog_manager))