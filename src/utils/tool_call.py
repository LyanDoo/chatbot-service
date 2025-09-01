from pydantic import BaseModel, Field
from typing_extensions import TypedDict
from langchain_core.tools import tool
from src.core.schema import CartItem

# Tool Input Schemas
class ProductSearchInput(BaseModel):
    query: str = Field(description="Search query for products")
    k: int = Field(description="Number of results to return", default=5)
    # category: Optional[str] = Field(description="Product category filter", default=None)

class AddToCartInput(BaseModel):
    product_id: str = Field(description="Product ID to add to cart")
    product_name: str = Field(description="Name of the product")
    quantity: int = Field(description="Quantity to add", default=1)
    unit_price: float = Field(description="Unit price of the product")

class ViewCartInput(BaseModel):
    pass

class RemoveFromCartInput(BaseModel):
    product_id: str = Field(description="Product ID to remove from cart")

class CustomerProfileFormat(TypedDict):
    name: str
    email: str
    phone: str

class MakeOrderInput(BaseModel):
    customer_profile: CustomerProfileFormat = Field(description="Customer Profile Dictionary that contain name, email, and phone")



# Tool Definitions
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