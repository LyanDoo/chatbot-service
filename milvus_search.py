from pymilvus import Collection, connections
from sentence_transformers import SentenceTransformer
import logging
import json
import os
import random
import string
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from decimal import Decimal
from typing import List, Dict, Optional
import requests
import time

# Constants
INVOICE_DIR = "invoices"
ORDER_DB_PATH = "milvus_orders.json"
TAX_RATE = Decimal('0.10')  # 10% tax rate

# Add these constants at the top
OPENROUTER_API_KEY = os.environ.get(
    "OPENROUTER_API_KEY",
    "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"
)

# Add state constants
STATE_INITIAL = "initial"
STATE_RECOMMENDATION = "recommendation"
STATE_COLLECT_DATA = "collect_data"
STATE_CONFIRMATION = "confirmation"
STATE_DONE = "done"

# Create invoice directory if not exists
os.makedirs(INVOICE_DIR, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("milvus_search.log"), logging.StreamHandler()]
)
logger = logging.getLogger("milvus_search")

class OrderItem:
    def __init__(self, product: Dict, quantity: int):
        self.product = product
        self.quantity = quantity
        self.unit_price = Decimal(str(product['harga']))

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity

class MilvusSearch:
    def __init__(self):
        self.model = SentenceTransformer('intfloat/multilingual-e5-base')
        self.connect_milvus()
        self.load_orders()
        self.state = STATE_INITIAL
        self.conversation_history = []
        self.last_recommendations = []

    def call_openrouter_with_retry(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_retries: int = 3
    ) -> str:
        """Call OpenRouter API with retry mechanism"""
        retries = 0
        while retries < max_retries:
            try:
                res = requests.post(
                    url="https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://yourdomain.com",
                        "X-Title": "Chatbot Spare Parts",
                    },
                    json={
                        "model": model,
                        "messages": messages,
                        "temperature": temperature,
                    },
                    timeout=30
                )

                if res.status_code == 200:
                    return res.json()["choices"][0]["message"]["content"]
                else:
                    logger.error(f"API Error: {res.status_code} - {res.text}")
                    retries += 1
                    time.sleep(1)
            except Exception as e:
                logger.error(f"Error calling API: {e}")
                retries += 1
                time.sleep(1)

        return "❌ Maaf, terjadi kesalahan sistem. Silakan coba lagi."

    def generate_po_number(self):
        """Generate a unique Purchase Order number"""
        date_part = datetime.now().strftime("%Y%m%d")
        random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
        return f"PO-{date_part}-{random_part}"

    def create_invoice_pdf(self, order_data):
        """Generate a PDF invoice for the order with multiple items"""
        try:
            invoice_filename = f"{INVOICE_DIR}/Invoice_{order_data['po_number']}.pdf"

            doc = SimpleDocTemplate(
                invoice_filename,
                pagesize=letter,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=72
            )

            styles = getSampleStyleSheet()
            elements = []

            # Header
            elements.append(Paragraph("INVOICE", styles["Heading1"]))
            elements.append(Spacer(1, 0.25 * inch))

            # Invoice details
            elements.append(Paragraph(f"Invoice No: {order_data['po_number']}", styles["Normal"]))
            elements.append(Paragraph(f"Date: {datetime.now().strftime('%B %d, %Y')}", styles["Normal"]))
            elements.append(Spacer(1, 0.25 * inch))

            # Customer info
            elements.append(Paragraph("Bill To:", styles["Heading2"]))
            elements.append(Paragraph(f"Name: {order_data['customer_name']}", styles["Normal"]))
            elements.append(Paragraph(f"Email: {order_data.get('customer_email', 'N/A')}", styles["Normal"]))
            elements.append(Paragraph(f"Phone: {order_data['customer_contact']}", styles["Normal"]))
            elements.append(Spacer(1, 0.25 * inch))

            # Items table
            data = [["Item Description", "Quantity", "Unit Price", "Line Total"]]
            for item in order_data['items']:
                data.append([
                    item['product'],
                    str(item['quantity']),
                    f"Rp{item['unit_price']:,.2f}",
                    f"Rp{item['line_total']:,.2f}"
                ])

            # Add totals
            data.extend([
                ["", "", "Subtotal:", f"Rp{order_data['subtotal']:,.2f}"],
                ["", "", "Tax (10%):", f"Rp{order_data['tax']:,.2f}"],
                ["", "", "Total Due:", f"Rp{order_data['total']:,.2f}"]
            ])

            table = Table(data, colWidths=[4*inch, inch, 1.25*inch, 1.25*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -2), 1, colors.black),
                ('LINEBELOW', (2, -3), (-1, -1), 1, colors.black),
                ('ALIGN', (2, -3), (-1, -1), 'RIGHT'),
                ('FONTNAME', (2, -3), (-1, -1), 'Helvetica-Bold'),
            ]))

            elements.append(table)
            doc.build(elements)

            logger.info(f"Invoice generated: {invoice_filename}")
            return invoice_filename

        except Exception as e:
            logger.error(f"Failed to generate invoice: {e}")
            return None

    def load_orders(self):
        """Load existing orders from JSON file"""
        if os.path.exists(ORDER_DB_PATH):
            try:
                with open(ORDER_DB_PATH, 'r') as f:
                    self.orders = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load orders: {e}")
                self.orders = []
        else:
            self.orders = []

    def save_order(self, product_info, customer_info):
        """Save order and generate invoice"""
        order_data = {
            "order_id": f"ORD-{int(datetime.now().timestamp())}",
            "po_number": self.generate_po_number(),
            "timestamp": datetime.now().isoformat(),
            "customer_name": customer_info.get('name'),
            "customer_contact": customer_info.get('contact'),
            "product": product_info.get('nama_barang'),
            "price": product_info.get('harga'),
            "status": "new"
        }

        # Generate invoice
        invoice_path = self.create_invoice_pdf(order_data)
        if invoice_path:
            order_data["invoice_path"] = invoice_path

        # Save to orders list
        self.orders.append(order_data)

        try:
            with open(ORDER_DB_PATH, 'w') as f:
                json.dump(self.orders, f, indent=2)
            logger.info(f"Order saved: {order_data['order_id']}")
            return order_data
        except Exception as e:
            logger.error(f"Failed to save order: {e}")
            return None

    def save_order_with_items(self, order_items: List[OrderItem], customer_info: Dict) -> Dict:
        """Save order with multiple items and generate invoice"""
        subtotal = sum(item.line_total for item in order_items)
        tax = subtotal * TAX_RATE
        total = subtotal + tax

        order_data = {
            "order_id": f"ORD-{int(datetime.now().timestamp())}",
            "po_number": self.generate_po_number(),
            "timestamp": datetime.now().isoformat(),
            "customer_name": customer_info.get('name'),
            "customer_email": customer_info.get('email'),
            "customer_contact": customer_info.get('contact'),
            "items": [
                {
                    "product": item.product['nama_barang'],
                    "quantity": item.quantity,
                    "unit_price": float(item.unit_price),
                    "line_total": float(item.line_total)
                }
                for item in order_items
            ],
            "subtotal": float(subtotal),
            "tax": float(tax),
            "total": float(total),
            "status": "new"
        }

        # Generate invoice
        invoice_path = self.create_invoice_pdf(order_data)
        if invoice_path:
            order_data["invoice_path"] = invoice_path

        # Save to orders list
        self.orders.append(order_data)

        try:
            with open(ORDER_DB_PATH, 'w') as f:
                json.dump(self.orders, f, indent=2)
            logger.info(f"Order saved: {order_data['order_id']}")
            return order_data
        except Exception as e:
            logger.error(f"Failed to save order: {e}")
            return None

    def connect_milvus(self):
        """Connect to Milvus server and load collection"""
        try:
            connections.connect(host='localhost', port='19530')
            self.collection = Collection("produk_oli")
            self.collection.load()
            logger.info("Connected to Milvus and collection loaded")
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            raise

    def calculate_score(self, distance):
        """Convert distance to similarity score"""
        sim = 1 / (1 + distance)  # inverse of L2 distance
        return sim * 100  # scale to [0,100]

    def search(self, query: str) -> list:
        """Search for similar products in Milvus, with fallback to exact name matching"""
        try:
            preprocessed_query = query.strip()
            embedding = self.model.encode(preprocessed_query).tolist()

            search_params = {
                "metric_type": "L2",
                "params": {"nprobe": 10}
            }

            results = self.collection.search(
                data=[embedding],
                anns_field="embedding",
                param=search_params,
                limit=5,
                output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
            )

            hits = results[0]
            final_results = []

            for hit in hits:
                distance = hit.distance
                result = hit.entity
                similarity_score = self.calculate_score(distance)

                # Boost if keyword match
                if preprocessed_query.lower() in result.get("nama_barang", "").lower():
                    similarity_score += 25

                final_results.append({
                    "kode": result.get("kode", ""),
                    "nama_barang": result.get("nama_barang", ""),
                    "harga": result.get("harga", 0),
                    "stok": result.get("stok", 0),
                    "kategori": result.get("kategori", ""),
                    "similarity": min(similarity_score, 100.0)
                })

            # ✅ Fallback: if no good match (e.g. max score < 50)
            if len(final_results) == 0 or max(r["similarity"] for r in final_results) < 50:
                logger.info("🔁 Fallback: using exact name match with Milvus query()")
                fallback_hits = self.collection.query(
                    expr=f'nama_barang like "%{preprocessed_query}%"',
                    output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
                )
                for r in fallback_hits:
                    final_results.append({
                        "kode": r["kode"],
                        "nama_barang": r["nama_barang"],
                        "harga": r["harga"],
                        "stok": r["stok"],
                        "kategori": r["kategori"],
                        "similarity": 100.0  # treat fallback as perfect match
                    })

            return sorted(final_results, key=lambda x: -x["similarity"])

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    def process_bulk_order_input(self, multiline_input: str, auto_add_threshold: float = 80.0) -> List[OrderItem]:
        """Process multi-line input of quantity and item name, confirm or ask clarification"""
        lines = multiline_input.strip().split('\n')
        order_items = []

        for line in lines:
            try:
                parts = line.strip().split(maxsplit=1)
                if len(parts) != 2:
                    print(f"Format salah: {line}")
                    continue

                quantity = int(parts[0])
                query = parts[1]

                results = self.search(query)

                if not results:
                    print(f"❌ Tidak ada hasil untuk: {query}")
                    continue

                # Case 1: Only one result or clear winner
                top_result = results[0]
                second_result = results[1] if len(results) > 1 else None

                if top_result['similarity'] >= auto_add_threshold and (
                    second_result is None or top_result['similarity'] - second_result['similarity'] >= 15
                ):
                    print(f"✅ Ditambahkan otomatis: {top_result['nama_barang']} (x{quantity})")
                    order_items.append(OrderItem(product=top_result, quantity=quantity))
                else:
                    print(f"\n🤖 Bot: Ada beberapa pilihan untuk '{query}', pilih salah satu:")
                    self.display_results(results)
                    print("🤖 Ketik nomor produk yang sesuai (atau 'skip' untuk lewati):")
                    print("👤 You: ", end="")
                    choice = input().strip()

                    if choice.isdigit() and 1 <= int(choice) <= len(results):
                        selected = results[int(choice) - 1]
                        order_items.append(OrderItem(product=selected, quantity=quantity))
                        print(f"✅ Ditambahkan: {selected['nama_barang']} (x{quantity})")
                    else:
                        print(f"⏩ Dilewati: {query}")

            except Exception as e:
                logger.error(f"❌ Error processing line '{line}': {e}")
                continue

        return order_items


    def display_results(self, results: list):
        """Display search results in a simplified format"""
        if not results:
            print("\n🤖 Bot: Maaf, produk tidak ditemukan.")
            return

        print("\n🤖 Bot: Ini nih beberapa produk yang aku temuin:")

        for i, result in enumerate(results, 1):
            print(f"\n{i}. {result['nama_barang']}")

        print("\n🤖 Bot: Mau beli yang mana? Ketik nomornya aja ya (atau 'no' kalau gak jadi)")

    def close(self):
        """Close Milvus connection"""
        try:
            self.collection.release()
            connections.disconnect("default")
            logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error closing connection: {e}")

    def handle_order_flow(self, order_items: Optional[List[OrderItem]] = None, selected_product: Optional[Dict] = None):
        """Unified handler for both single and multi-product orders"""
        if order_items is None:
            order_items = []

        # If user selected a product directly, ask for quantity
        if selected_product:
            while True:
                print("👤 You (jumlah): ", end="")
                try:
                    qty = int(input())
                    if qty <= 0:
                        print("❌ Jumlah harus lebih dari 0.")
                        continue
                    order_items.append(OrderItem(product=selected_product, quantity=qty))
                    print(f"✅ Ditambahkan: {selected_product['nama_barang']} (x{qty})")
                except ValueError:
                    print("❌ Ketik angka ya.")
                    continue

                # Ask for more
                print("\n🤖 Bot: Mau tambah oli lain gak? Ketik 'yes' kalau mau, 'no' kalau udah cukup")
                print("👤 You: ", end="")
                more = input().strip().lower()

                if more != 'yes':
                    break

                # Search another
                print("\n🤖 Bot: Oke, mau cari oli apa lagi? Bisa ketik 'rekomendasi' kalau butuh saran")
                print("👤 You: ", end="")
                new_query = input().strip()

                if "rekomendasi" in new_query:
                    print("🤖 Bot: Untuk motor apa nih?")
                    print("👤 You: ", end="")
                    vehicle = input()
                    print(self.get_oil_recommendation(vehicle))
                    return  # end here, recommendation leads to new loop
                else:
                    results = self.search(new_query)
                    if results:
                        self.display_results(results)
                        print("👤 You (pilih nomor): ", end="")
                        choice = input().strip()
                        if choice.isdigit() and 1 <= int(choice) <= len(results):
                            selected = results[int(choice)-1]
                            print("👤 You (jumlah): ", end="")
                            try:
                                qty = int(input())
                                order_items.append(OrderItem(product=selected, quantity=qty))
                            except:
                                print("❌ Gagal menambahkan item.")
                    else:
                        print("❌ Tidak ditemukan.")

        # Validate final item list
        if not order_items:
            print("❌ Tidak ada produk yang dipilih.")
            return

        # Get customer info
        print("\n🤖 Bot: Oke, buat kirim invoicenya nih, boleh minta data kamu?")
        print("         Namanya siapa?")
        print("👤 You: ", end="")
        name = input().strip()

        print("\n🤖 Bot: Email-nya apa? (boleh dikosongkan)")
        print("👤 You: ", end="")
        email = input().strip()

        print("\n🤖 Bot: Nah, terakhir nih. Nomor WA yang bisa dihubungi:")
        print("👤 You: ", end="")
        contact = input().strip()

        if not name or not contact:
            print("❌ Data kontak tidak lengkap.")
            return

        customer_info = {"name": name, "email": email, "contact": contact}

        # Summary
        subtotal = sum(item.line_total for item in order_items)
        tax = subtotal * TAX_RATE
        total = subtotal + tax

        print("\n📋 Order Summary:")
        for item in order_items:
            print(f"{item.product['nama_barang']} x{item.quantity}: Rp{item.line_total:,}")
        print(f"\nSubtotal: Rp{subtotal:,}")
        print(f"Tax (10%): Rp{tax:,}")
        print(f"Total: Rp{total:,}")

        print("\n🤖 Bot: Lanjutkan pemesanan?")
        confirm = input("Confirm order? (yes/no): ").lower().strip()
        if confirm == "yes":
            order = self.save_order_with_items(order_items, customer_info)
            if order:
                print(f"\n✅ Order confirmed! Order ID: {order['order_id']}")
                print(f"Invoice generated: {os.path.basename(order['invoice_path'])}")
                print("Our team will contact you soon via WhatsApp.")
            else:
                print("❌ Gagal menyimpan order.")
        else:
            print("🛑 Order dibatalkan.")

            """Process order with multiple items"""
            order_items = []

            while True:
                print("👤 You: ", end="")
                try:
                    quantity = int(input())
                    if quantity <= 0:
                        print("🤖 Bot: Eh, minimal 1 ya jumlahnya 😅")
                        continue
                except ValueError:
                    print("🤖 Bot: Aduh, ketik angka aja ya 😊")
                    continue

                order_items.append(OrderItem(selected_product, quantity))

                print("\n🤖 Bot: Mau tambah oli lain gak? Ketik 'yes' kalau mau, 'no' kalau udah cukup")
                print("👤 You: ", end="")
                more = input().lower().strip()

                if more != 'yes':
                    break

                print("\n🤖 Bot: Oke, mau cari oli apa lagi? Bisa ketik 'rekomendasi' kalau butuh saran")
                print("👤 You: ", end="")
                search_type = input().strip().lower()

                if "rekomendasi" in search_type:
                    print("🤖 Bot: Untuk motor apa nih?")
                    print("👤 You: ", end="")
                    vehicle = input()
                    response = self.get_oil_recommendation(vehicle)
                    print(response)

            # Get customer info
            print("\n🤖 Bot: Oke, buat kirim invoicenya nih, boleh minta data kamu?")
            print("         Namanya siapa?")
            print("👤 You: ", end="")
            name = input().strip()

            print("\n🤖 Bot: Email-nya apa? (boleh dikosongkan)")
            print("👤 You: ", end="")
            email = input().strip()

            print("\n🤖 Bot: Nah, terakhir nih. Nomor WA yang bisa dihubungi:")
            print("👤 You: ", end="")
            contact = input().strip()

            if not name or not contact:
                print("❌ Invalid contact information")
                return

            customer_info = {
                "name": name,
                "email": email,
                "contact": contact
            }

            # Calculate totals
            subtotal = sum(item.line_total for item in order_items)
            tax = subtotal * TAX_RATE
            total = subtotal + tax

            # Show order summary
            print("\n📋 Order Summary:")
            for item in order_items:
                print(f"{item.product['nama_barang']} x{item.quantity}: Rp{item.line_total:,}")
            print(f"\nSubtotal: Rp{subtotal:,}")
            print(f"Tax (10%): Rp{tax:,}")
            print(f"Total: Rp{total:,}")

            # Confirm and process order
            confirm = input("\nConfirm order? (yes/no): ").lower().strip()
            if confirm == 'yes':
                order = self.save_order_with_items(order_items, customer_info)
                if order:
                    print(f"\n✅ Order confirmed! Order ID: {order['order_id']}")
                    print(f"Invoice generated: {os.path.basename(order['invoice_path'])}")
                    print("Our team will contact you soon via WhatsApp.")
                else:
                    print("❌ Failed to process order")
            else:
                print("Order cancelled")

    def get_oil_recommendation(self, vehicle_info: str) -> str:
        """Get oil recommendations using OpenRouter AI"""
        try:
            recommendation_prompt = [
                {
                    "role": "system",
                    "content": """
                    Kamu adalah ahli oli motor dengan pengetahuan mendalam.
                    Berikan 3 rekomendasi oli yang paling cocok berdasarkan:
                    - Spesifikasi mesin
                    - Jenis penggunaan (harian/sport)
                    - Kondisi cuaca Indonesia
                    - Ketersediaan di pasaran

                    Format output harus:
                    1. [Merek] [Tipe] [SAE Grade]
                    2. [Merek] [Tipe] [SAE Grade]
                    3. [Merek] [Tipe] [SAE Grade]

                    Tanpa penjelasan tambahan.
                    """
                },
                {
                    "role": "user",
                    "content": f"Rekomendasi oli terbaik untuk {vehicle_info}"
                }
            ]

            # Get AI recommendations
            llm_response = self.call_openrouter_with_retry(
                "meta-llama/llama-4-scout:free",
                recommendation_prompt
            )

            # Parse recommendations and search products
            products = []
            for line in llm_response.split('\n'):
                if line.strip() and line[0].isdigit():
                    # Extract oil name and search
                    oil_spec = line.split('.')[1].strip()
                    results = self.search(oil_spec)
                    if results:
                        products.append(results[0])

            # Format response with recommendations and available products
            response = [f"🏍️ Rekomendasi oli untuk {vehicle_info}:\n"]

            if products:
                for i, product in enumerate(products, 1):
                    response.extend([
                        f"{i}. {product['nama_barang']}",
                        f"   💰 Harga: Rp{product['harga']:,}",
                        ""
                    ])
                response.append("Ketik nomor produk untuk pesan.")
                self.last_recommendations = products
                self.state = STATE_RECOMMENDATION
            else:
                response.append("❌ Maaf, produk tidak ditemukan.")
                self.state = STATE_INITIAL

            return "\n".join(response)

        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return "Maaf, terjadi kesalahan dalam memberikan rekomendasi."

    def process_input(self, user_input: str) -> str:
        """Process user input based on current state"""
        # Add to conversation history
        self.conversation_history.append({"role": "user", "content": user_input})

        try:
            if user_input.lower() == 'exit':
                return "Terima kasih telah menggunakan layanan kami."

            # Handle states
            if self.state == STATE_INITIAL:
                if "oli" in user_input.lower():
                    response = self.get_oil_recommendation(user_input)
                else:
                    results = self.search(user_input)
                    if results:
                        self.last_recommendations = results
                        self.state = STATE_RECOMMENDATION
                        response = self.format_search_results(results)
                    else:
                        response = "Maaf, produk tidak ditemukan."

            elif self.state == STATE_RECOMMENDATION:
                # Handle product selection
                if user_input.isdigit() and int(user_input) <= len(self.last_recommendations):
                    selected_product = self.last_recommendations[int(user_input)-1]
                    self.state = STATE_COLLECT_DATA
                    response = f"Anda memilih: {selected_product['nama_barang']}\n\nSilakan berikan nama dan nomor WhatsApp Anda."
                else:
                    response = "Pilihan tidak valid. Silakan pilih nomor produk yang tersedia."

            # ...handle other states...

            self.conversation_history.append({"role": "assistant", "content": response})
            return response

        except Exception as e:
            logger.error(f"Error processing input: {e}")
            return "Maaf, terjadi kesalahan. Silakan coba lagi."

def main():
    searcher = MilvusSearch()
    print("\n🤖 Bot: Halo! Selamat datang di toko oli kita ya! 👋")
    print("         Masukkan satu atau beberapa produk oli. Contoh:")
    print("         1 oli pertamina 1l\n         2 oli ahm\n         3 oli shell advance")
    print("         Tekan Enter 2x kalau sudah selesai\n")

    try:
        while True:
            print("🤖 Bot: Ketik produk oli yang ingin dicari atau dipesan:")
            print("👤 You (Enter 2x to submit):")

            # Collect multiline input
            lines = []
            while True:
                line = input()
                if not line.strip():
                    break
                lines.append(line.strip())

            if not lines:
                print("\n🤖 Bot: Eh, belum ketik apa-apa nih? Mau cari oli apa? 😊")
                continue

            # Check for 'exit' command
            if len(lines) == 1 and lines[0].lower() == 'exit':
                print("\n🤖 Bot: Oke, makasih ya udah mampir! Sampai ketemu lagi 👋")
                break

            # MULTILINE → BULK ORDER
            if len(lines) > 1:
                multiline_input = "\n".join(lines)
                print("\n🤖 Bot: Bentar ya, aku proses semua permintaanmu dulu...")
                order_items = searcher.process_bulk_order_input(multiline_input)

                if order_items:
                    # Final confirmation & order process
                    print("\n🤖 Bot: Semua produk sudah diproses. Yuk lanjut ke detail pemesanan.")
                    searcher.handle_order_flow(order_items=order_items)

                else:
                    print("❌ Tidak ada item valid untuk diproses.")

            # SINGLE LINE → RECOMMENDATION / NORMAL SEARCH
            else:
                query = lines[0]
                is_recommendation = any(keyword in query.lower() for keyword in ["rekomendasi", "recommend", "saran"])
                is_general_oil = query.lower() == "oli" or query.lower() == "oli motor"

                if is_recommendation or is_general_oil:
                    print("\n🤖 Bot: Bentar ya, aku cariin rekomendasi yang cocok...")
                    response = searcher.get_oil_recommendation(query)
                    print(response)

                    if "Ketik nomor produk untuk pesan." in response:
                        print("\n🤖 Bot: Mau pilih yang mana? Ketik nomornya aja ya")
                        print("👤 You: ", end="")
                        choice = input().strip()
                        if choice.isdigit() and 1 <= int(choice) <= len(searcher.last_recommendations):
                            selected_product = searcher.last_recommendations[int(choice)-1]
                            print("\n🤖 Bot: Oke sip! Mau pesan berapa?")
                            searcher.handle_order_flow(selected_product=selected_product)
                else:
                    print(f"\n🤖 Bot: Oke, aku cariin dulu '{query}' ya...")
                    results = searcher.search(query)

                    if results:
                        print("\n🤖 Bot: Nah, ini nih yang aku temuin:")
                        searcher.display_results(results)

                        print("\n🤖 Bot: Mau beli yang mana? Ketik nomornya aja (atau 'no' kalau gak jadi)")
                        print("👤 You: ", end="")
                        choice = input().strip()
                        if choice.isdigit() and 1 <= int(choice) <= len(results):
                            selected_product = results[int(choice)-1]
                            print("\n🤖 Bot: Sip! Mau pesan berapa nih?")
                            searcher.handle_order_flow(selected_product=selected_product)
                    else:
                        print("\n🤖 Bot: Waduh, maaf nih kayaknya stok yang dicari lagi kosong 😅")
                        print("         Coba ketik 'rekomendasi oli' deh, nanti aku kasih saran yang bagus! 💡")

    finally:
        searcher.close()
        print("\n👋 Terima kasih telah menggunakan layanan kami!")

if __name__ == "__main__":
    main()

