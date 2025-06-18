from typing import List, Dict
from decimal import Decimal
from datetime import datetime
import logging
import os
import sys
import random
import json
import string

from src.orders.invoice_generator import InvoiceGenerator

TAX_RATE = Decimal('0.10')  # 10% tax rate
ORDER_DB_PATH = "milvus_orders.json"
INVOICE_DIR = "public/invoices"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/order.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("milvus_search")

def generate_po_number():
    """Generate a unique Purchase Order number"""
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"PO-{date_part}-{random_part}"

class OrderItem:
    def __init__(self, product: Dict, quantity: int):
        self.product = product
        self.quantity = quantity
        self.unit_price = Decimal(str(product['harga']))

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity

class Order:
    def __init__(self):
        self.load_orders()
        logger.info('Orders loaded')
        self.invoice_generator = InvoiceGenerator(INVOICE_DIR)
        self.orders = None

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

    def save_order_with_items(self, order_items: List[OrderItem], customer_info: Dict):
        """Save order with multiple items and generate invoice"""
        subtotal = sum(item.line_total for item in order_items)
        tax = subtotal * TAX_RATE
        total = subtotal + tax

        order_data = {
            "order_id": f"ORD-{int(datetime.now().timestamp())}",
            "po_number": generate_po_number(),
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
            order_data["invoice_path"] = "/invoices/" + invoice_name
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
