from typing import Annotated, Optional, Dict, List, Any
from typing_extensions import TypedDict
from pydantic import Field, BaseModel
from enum import Enum
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage

class ChatModel():
    def handle_input(self, message: str, user_id: str, **kwargs):
        raise NotImplementedError

class OrderStatus(Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"

class CartItem(BaseModel):
    """
    Schema for individual product
    """
    product_id: str = Field(description="ID of the product")
    product_name: str = Field(description="Name of the product")
    quantity: int = Field(description="Quantity of the product", default=1)
    unit_price: float = Field(description="Unit price of the product")

class CustomerProfile(TypedDict):
    id: Optional[str]
    name: Optional[str]
    honorifics: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    selected_phone_number: Optional[str]

class TenantProfile(TypedDict):
    name: Optional[str]
    id: Optional[int]
    address: Optional[str]
    phone_number: Optional[str]
    cs_name: Optional[str]

class ConversationState(TypedDict):
    messages: Annotated[list, add_messages]  # Chat history
    user_intent: Optional[str]  # Current user intent
    context: Dict[str, Any]  # Conversation context
    cart_items: List[CartItem]  # User's cart
    user_id: Optional[str]  # User identifier
    current_step: str  # Current workflow step
    last_route_message: Optional[BaseMessage]  # Last routed message
    customer_profile: CustomerProfile  # Customer profile