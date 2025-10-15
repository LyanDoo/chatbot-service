from pydantic import BaseModel, Field
from typing_extensions import TypedDict
from langchain_core.tools import tool
from src.core.schema import CartItem

# Tool Input Schemas
class ProductSearchInput(BaseModel):
    query: str = Field(description="Search query for products")
    k: int = Field(description="Number of results to return", default=5)
    # category: Optional[str] = Field(description="Product category filter", default=None)

# Tool Definitions
@tool
def search_products_tool(query: str, k: int) -> str:
    """
    Search(query) product in database.

    Args:
        query (str)         : Search query for products
        k (int)             : Number of results to return

    Returns:
        str: Result
    """
    return "placeholder" 

@tool(args_schema=CartItem)
def add_to_cart_tool(product_id: str, product_name: str, quantity: int, unit_price: float) -> str:
    """
    Add item to cart and return confirmation message.

    Args:
        product_id (str)    : id of the product
        product_name (str)  : name of the product
        quantity (int)      : quantity of the product
        unit_price (float)  : price per unit product

    Returns:
        str: Confirmation message.
    """
    return "placeholder" 
    
@tool
def remove_from_cart_tool(product_id: str) -> str:
    """
    Remove item from cart and return confirmation message.

    Args:
        product_id (str): ID of the product to remove.

    Returns:
        str: Confirmation message.  
    """
    return "placeholder"

@tool
def view_cart_tool() -> str:
    """
    View current cart contents.

    Args: None  

    Returns:
        str: Summary of cart contents.
    """
    return "placeholder"

@tool
def save_profile_tool(name: str, email: str, phone: str) -> str:
    """
    Save customer profile information.

    Args:
        name (str): Customer's name.
        email (str): Customer's email.
        phone (str): Customer's phone number.

    Returns:
        str: Confirmation message.
    """
    return "placeholder"

@tool
def create_order_tool() -> str:
    """
    create order and send invoice via email

    Returns:
        str: Confirmation Message
    """
    return "placeholder"

@tool
def update_item_quantity_tool(product_id: str, new_quantity: int) -> str:
    """
    Update the quantity of an item in cart
    
    Args:
            product_id (str): ID of the product to update.
            new_quantity (int): new quantity to update.
    
    Returns:
        str: Confirmation Message
    """
    return "placeholder"

@tool
def clear_cart_tool() -> str:
    """
    Clear item in cart

    Returns:
        str: Confirmation Message
    """
    return "placeholder"

