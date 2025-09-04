from src.core.schema import ConversationState, CustomerProfile
from src.core.schema import CartItem
from src.channels.channel import Channel
from src.utils.invoice_generator import InvoiceGenerator
from typing import List, Tuple, Optional
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import string
import random
import os
import logging
import json

logger = logging.getLogger('cart')

TAX_RATE = Decimal('0.10')  # 10% tax rate
ORDER_DB_PATH = Path('data/orders.json')
INVOICE_DIR = "public/invoices"

# Cart Management Class
class CartManager:
    """Manages shopping cart operations."""
    
    @staticmethod
    def add_to_cart(cart_items: List[CartItem], items: CartItem) -> tuple[List[CartItem], str]:
        """Add item to cart and return updated cart and message."""
        confirmation_msg = ""
        for cart_item in cart_items:
            if cart_item.product_id == items.product_id:
                cart_item.quantity += items.quantity
                return cart_items, f"Updated {items.product_name} quantity to {items.quantity} in cart."
        
        cart_items.append(items)
        confirmation_msg += f"Added {items.quantity} x {items.product_name} to cart."
        logger.info(confirmation_msg)
        return cart_items, confirmation_msg
    
    @staticmethod
    def update_item_quantity(cart_items: List[CartItem], product_id: str, new_quantity: int) -> tuple[List[CartItem], str]:
        """Update the quantity of an item in the cart."""
        if new_quantity <= 0:
            return CartManager.remove_from_cart(cart_items, product_id)
        
        for item in cart_items:
            if item.product_id == product_id:
                old_quantity = item.quantity
                item.quantity = new_quantity
                confirmation_msg = f"Updated quantity for {item.product_name} from {old_quantity} to {new_quantity}."
                # logger.info(confirmation_msg)
                return cart_items, confirmation_msg
        
        # logger.info("Product not found in cart.")
        return cart_items, "Product not found in cart."
    
    @staticmethod
    def remove_from_cart(cart_items: List[CartItem], product_id: str) -> tuple[List[CartItem], str]:
        """Remove item from cart and return updated cart and message."""
        confirmation_message = ""
        to_remove_index = []

        for index, cart_item in enumerate(cart_items):
            if cart_item.product_id == product_id:
                to_remove_index.append(index)
        if to_remove_index:
            for index in to_remove_index:
                removed_item = cart_items.pop(index)
                confirmation_message += f"Removed {removed_item.product_name} from cart.\n"
            logger.info(confirmation_message)
            return cart_items, confirmation_message
        else:
            logger.info(confirmation_message)
            return cart_items, "Product not found in cart."
    
    @staticmethod
    def view_cart(cart_items: List[CartItem]) -> str:
        """View current cart contents."""
        if not cart_items:
            return "Your cart is empty."
        
        cart_summary = "**Your Cart:**\n\n"
        total = 0.0
        
        for item in cart_items:
            item_total = item.quantity * item.unit_price
            total += item_total
            cart_summary += (
                f"• {item.product_name} (ID: {item.product_id})\n"
                f"  Quantity: {item.quantity}\n"
                f"  Unit Price: Rp {item.unit_price:,.0f}\n"
                f"  Subtotal: Rp {item_total:,.0f}\n\n"
            )
        
        logger.info('view cart is called')
        cart_summary += f"**Total: Rp {total:,.0f}**"
        return cart_summary

    @staticmethod
    def clear_cart(cart_items: List[CartItem]) -> str:
        """Clear item in cart"""
        cart_items.clear()
        logger.info("Cart is cleared")
        return "Cart is cleared"

def generate_po_number():
    """Generate a unique Purchase Order number"""
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    logger.info('PO Number Generated')
    return f"PO-{date_part}-{random_part}"

def save_order_with_items(invoice_generator: InvoiceGenerator, order_items: List[CartItem], customer_info: CustomerProfile) -> Optional[Tuple[str, str, str]]:
    """Save order with multiple items and generate invoice"""
    def load_orders():
        """Load existing orders from JSON file"""
        if os.path.exists(ORDER_DB_PATH):
            try:
                with open(ORDER_DB_PATH, 'r') as f:
                    orders = json.load(f)
                    logger.info('Orders data are loaded')
            except Exception as e:
                logger.error(f"Failed to load orders: {e}")
                orders = []
        else:
            with open(ORDER_DB_PATH, 'w') as file:
                pass
            logger.info('Orders.json has been created')
            orders = []
        return orders
    
    orders = load_orders()

    subtotal = sum(Decimal(item.unit_price) * Decimal(item.quantity) for item in order_items)
    tax = subtotal * TAX_RATE
    total = subtotal + tax

    order_data = {
        "order_id": f"ORD-{int(datetime.now().timestamp())}",
        "po_number": generate_po_number(),
        "timestamp": datetime.now().isoformat(),
        "customer_name": customer_info.get('name','N/A'),
        "customer_email": customer_info.get('email','N/A'),
        "customer_contact": customer_info.get('phone','N/A'),
        "items": [
            {
                "product": item.product_name,
                "product_id": item.product_id,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
                "line_total": float(item.quantity*item.unit_price)
            }
            for item in order_items
        ],
        "subtotal": float(subtotal),
        "tax": float(tax),
        "total": float(total),
        "status": "new"
    }

    # Generate invoice menggunakan InvoiceGenerator
    invoice_path, invoice_name = invoice_generator.create_invoice_pdf(order_data)
    if invoice_path:
        order_data["invoice_path"] = str(Path("invoices/") / Path(invoice_name))
        order_data["invoice_name"] = invoice_name

    # Save to orders list
    orders.append(order_data)

    try:
        with open(ORDER_DB_PATH, 'w') as f:
            json.dump(orders, f, indent=2)
        logger.info(f"Order saved: {order_data['order_id']}")
        return (order_data['order_id'], order_data['invoice_path'], order_data['invoice_name'])
    
    except Exception as e:
        logger.error(f"Failed to save order: {e}")
        return None

def create_order(state: ConversationState, channel: Channel) -> str:
    confirmation_msg = ""

    if state['cart_items'] is None:
        confirmation_msg += "Cart is empty.\n"
        return "Error!\n"+confirmation_msg

    if state['customer_profile'].get('name') is None:
        confirmation_msg += f"Need to know Customer Name.\n"
    if state['customer_profile'].get('email') is None:
        confirmation_msg += f"Need to know Customer Email.\n"
    if state['customer_profile'].get('phone') is None:
        confirmation_msg += f"Need to know Customer Phone Number.\n"
    
    if confirmation_msg != "":
        return "Need customer data!\n"+confirmation_msg
    else:
        invoice_generator = InvoiceGenerator(INVOICE_DIR)
        try:
            result = save_order_with_items(invoice_generator, state['cart_items'], state['customer_profile'])
            if result is None:
                raise 
            (order_id, filepath, filename) = result
            recipient = state.get("user_id") or ""
            channel.send_pdf(recipient, filepath, filename, "")
            confirmation_msg += "Order has been made, Invoice will be send via whatsapp and email\n"
            confirmation_msg += f"The Order ID of your product is {order_id}"
            CartManager.clear_cart(state['cart_items'])
        except Exception as e:
            confirmation_msg += "There's a problem in generating invoice"
            logger.error(confirmation_msg)
        finally:
            return confirmation_msg
    


