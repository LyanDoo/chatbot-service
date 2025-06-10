import logging
import json
import random
import string
from datetime import datetime
from decimal import Decimal
from typing import List, Dict, Tuple
from sentence_transformers import SentenceTransformer
from pymilvus import connections, Collection
import sys
import os
# Add parent directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Update imports
from src.orders.invoice_generator import InvoiceGenerator
from src.core.ai_assistant import AIAssistant

# Constants
INVOICE_DIR = "public/invoices"
ORDER_DB_PATH = "milvus_orders.json"
TAX_RATE = Decimal('0.10')  # 10% tax rate

# Remove OPENROUTER_API_KEY as it's moved to ai_assistant.py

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
        self.invoice_generator = InvoiceGenerator(INVOICE_DIR)
        self.ai_assistant = AIAssistant()  # Add AI assistant instance

    def generate_po_number(self):
        """Generate a unique Purchase Order number"""
        date_part = datetime.now().strftime("%Y%m%d")
        random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
        return f"PO-{date_part}-{random_part}"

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

        # Generate invoice menggunakan InvoiceGenerator
        invoice_path, invoice_name = self.invoice_generator.create_invoice_pdf(order_data)
        if invoice_path:
            order_data["invoice_path"] = invoice_path
            order_data["invoice_name"] = invoice_name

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

                # Only show (Kosong) for out of stock items
                # stock_display = " (Kosong)" if result.get("stok", 0) == 0 else ""
                stock_display = ""

                final_results.append({
                    "kode": result.get("kode", ""),
                    "nama_barang": result.get("nama_barang", "") + stock_display,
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

    def parse_bulk_input(self, multiline_input: str) -> Tuple[List[Dict], List[str]]:
        """
        Returns:
            - parsed: [{"query": str, "qty": int}]
            - leftovers: ["oli ahm", ...] (no qty)
        """

        lines = multiline_input.strip().split('\n')
        parsed = []
        leftovers = []
        for line in lines:
            parts = line.strip().split(maxsplit=1)
            if len(parts) != 2:
                leftovers.append(line.strip())
                continue
            try:
                qty = int(parts[0])
                query = parts[1].strip()
                parsed.append({"query": query, "qty": qty})
            except ValueError:
                # fallback: treat whole line as a query with unknown qty
                leftovers.append(line.strip())
        return parsed, leftovers

    def display_results(self, results: List[Dict]) -> None:
        """Display search results in a formatted way"""
        print("\n🤖 Bot: Ini nih beberapa produk yang aku temuin:\n")
        for i, result in enumerate(results, 1):
            if result.get("stok", 0) == 0:
                print(f"{i}. {result['nama_barang']} (Mohon maaf, stok sedang kosong)\n")
            else:
                print(f"{i}. {result['nama_barang']}\n")

    def close(self):
        """Close Milvus connection"""
        try:
            self.collection.release()
            connections.disconnect("default")
            logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error closing connection: {e}")

    def get_oil_recommendation(self, vehicle_info: str):
        """Get oil recommendations using AI Assistant"""
        response, products = self.ai_assistant.get_oil_recommendation(vehicle_info, self.search)
        # if products:
        #     self.last_recommendations = products
        #     self.state = STATE_RECOMMENDATION
        # else:
        #     self.state = STATE_INITIAL
        return response, products

# Test
if __name__ == "__main__":
    searcher = MilvusSearch()
    loop = True
    while loop:
        query_user = input("Masukin Barang:\n")
        if query_user == "exit":
            loop = False
            break
        print(searcher.search(query_user))