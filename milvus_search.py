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
from typing import List, Dict

# Constants
INVOICE_DIR = "invoices"
ORDER_DB_PATH = "milvus_orders.json"
TAX_RATE = Decimal('0.10')  # 10% tax rate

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

    def display_results(self, results: list):
        """Display search results"""
        if not results:
            print("\n❌ No matching products found.")
            return

        print("\n=== Search Results ===")
        print("=" * 80)

        for i, result in enumerate(results, 1):
            print(f"\n📌 Result {i} (Match: {result['similarity']:.1f}%)")
            print(f"   {'Kode':<10}: {result['kode']}")
            print(f"   {'Nama':<10}: {result['nama_barang']}")
            print(f"   {'Harga':<10}: Rp{result['harga']:,}")
            print(f"   {'Stok':<10}: {result['stok']}")
            print(f"   {'Kategori':<10}: {result['kategori']}")

        print("\n" + "=" * 80)

    def close(self):
        """Close Milvus connection"""
        try:
            self.collection.release()
            connections.disconnect("default")
            logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error closing connection: {e}")

    def process_order(self, selected_product):
        """Process order with multiple items"""
        print("\n📝 Order Processing")
        order_items = []

        while True:
            # Get quantity for current product
            while True:
                try:
                    quantity = int(input(f"How many units of {selected_product['nama_barang']} would you like? "))
                    if quantity > 0:
                        break
                    print("❌ Please enter a positive number")
                except ValueError:
                    print("❌ Please enter a valid number")

            # Add item to order
            order_items.append(OrderItem(selected_product, quantity))

            # Ask if want to order more
            more = input("\nWould you like to order anything else? (yes/no): ").lower().strip()
            if more != 'yes':
                break

            # Show product search for additional items
            query = input("\n🔎 What other product would you like to order? ")
            results = self.search(query)
            self.display_results(results)

            if results:
                choice = input("\nEnter product number: ").strip()
                if choice.isdigit() and 1 <= int(choice) <= len(results):
                    selected_product = results[int(choice)-1]
                else:
                    print("❌ Invalid selection")
                    break
            else:
                print("❌ No products found")
                break

        # Get customer information
        print("\nPlease provide your contact information:")
        name = input("Name: ").strip()
        email = input("Email: ").strip()
        contact = input("Phone/WhatsApp: ").strip()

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

def main():
    searcher = MilvusSearch()
    print("\n🔍 Milvus Product Search")
    print("💡 Tips: Be specific with brand names and product types")
    print("Type 'exit' to quit\n")

    try:
        while True:
            query = input("🔎 Enter search query: ").strip()

            if query.lower() == 'exit':
                break

            if query:
                results = searcher.search(query)
                searcher.display_results(results)

                if results:
                    choice = input("\nWant to order a product? Enter product number or 'no': ").strip()
                    if choice.isdigit() and 1 <= int(choice) <= len(results):
                        selected_product = results[int(choice)-1]
                        searcher.process_order(selected_product)
            else:
                print("⚠️ Please enter a valid query")

    finally:
        searcher.close()
        print("\n👋 Search session ended")

if __name__ == "__main__":
    main()

