from typing import List, Optional
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import SystemMessage, ToolMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langchain.tools import StructuredTool, BaseTool
from src.core.db import VectorDatabase
from src.core.config import Config
from src.core.schema import ConversationState, CartItem, ChatModel, TenantProfile
from src.utils.tool_call import ProductSearchInput, add_to_cart_tool, view_cart_tool, remove_from_cart_tool, save_profile_tool, create_order_tool
from src.utils.tool_call import update_item_quantity_tool, clear_cart_tool
from src.utils.cart import CartManager, create_order
from src.utils.customer_data import save_profile
from src.utils.product import search_products
from src.utils.backend_utils import get_user, upsert_user, create_user_transaction
from src.utils.vision_utils import analyze_image, fuzzy_match_products 
from src.channels.channel import Channel
from dotenv import load_dotenv
import pandas as pd
import logging
import os
import time
import base64

logger = logging.getLogger("ai_assistant")
load_dotenv()
CHAT_TIMEOUT = int(os.getenv('CHAT_TIMEOUT','60'))



# LangGraph Workflow
class CustomerServiceWorkflow(ChatModel):
    """Main workflow using LangGraph."""
    
    def __init__(self, config: Config, vector_db: VectorDatabase, initial_state: ConversationState, initial_tenant_profile: TenantProfile, channel: Optional[Channel] = None):
        self.config = config
        self.vector_db = vector_db
        self.tenant_profile = initial_tenant_profile
        self.state = initial_state
        self.llm = ChatOpenAI(
            api_key=self.config.OPENROUTER_API_KEY,
            base_url=self.config.BASE_URL,
            model=self.config.MODEL,
            default_headers={
                "HTTP-Referer": "test.example.com",
                "X-Title": "test example.com",
            }
        )
        self.tools = self._create_tools()
        self.workflow = self._create_workflow()
        self.company_name = os.getenv("COMPANY_NAME","")
        self.cs_bot_name = os.getenv("CS_BOT_NAME","Michelle")
        self.channel = channel
        self.data_init = False
        self.total_token = 0
        self.total_input_token = 0
        self.total_output_token = 0
        self.total_cost = 0
        self.last_activity_timestamp = None

        try:
            df = pd.read_csv("data/data_produk.csv")
            df = df.rename(columns={
            "Kode": "id",
            "Nama Barang": "nama_barang",
            "Stok": "stok",
            "Harga": "harga",
            "Satuan": "unit",
            "Kategori": "kategori"
            })
            self.products = df.to_dict(orient="records")
            logger.info(f"Loaded {len(self.products)} products from CSV")
        except Exception as e:
            logger.error(f"Failed to load products: {e}")
            self.products = []
    
    def _create_tools(self) -> List[BaseTool]:
        """Create all available tools."""
        tools = [
            add_to_cart_tool,
            update_item_quantity_tool,
            view_cart_tool,
            remove_from_cart_tool,
            save_profile_tool, 
            create_order_tool,
            clear_cart_tool
        ]

        # Product search tool
        def search_wrapper(query: str, k: int = 5) -> str:
            if not query or not query.strip():
                return {"result": [], "error": "Query cannot be empty."}
            results = search_products(self.vector_db, query, k)
            if not results:
                return {"result": [], "notice": "No products found."}
            return {"result": results}
        
        search_tool = StructuredTool.from_function(
            func=search_wrapper,
            name="search_products",
            description="Search for products in the database using natural language queries",
            args_schema=ProductSearchInput
        )
        tools.append(search_tool)
        return tools

    def _create_workflow(self):
        """Create the LangGraph workflow."""
        workflow = StateGraph(ConversationState)

        def custom_tool_node(state: ConversationState) -> ConversationState:
            """A custom tool node to handle tool invocations."""
            last_message = state["messages"][-1]
            if not hasattr(last_message, 'tool_calls'):
                return state
            
            if not last_message.tool_calls:
                return state
            
            for tool_call in last_message.tool_calls:
                try:
                    tool_name = tool_call['name']
                    tool_args = tool_call.get('args', {})
                    tool_id = tool_call.get('id', 'unknown_tool')

                    logger.info(f"Invoking tool: {tool_name} with args: {tool_args}")

                    # Route to the correct tool
                    if tool_name == "search_products":
                        query_val = tool_args.get('query', '')
                        if not query_val or not query_val.strip():
                            tool_response = {"result": [], "error": "Query cannot be empty."}
                        else:
                            result = search_products(self.vector_db, query_val, tool_args.get('k', 5))
                            if not result:
                                tool_response = {"result": [], "notice": "No products found."}
                            else:
                                tool_response = {"result": result}
                    

                    elif tool_name == "add_to_cart_tool":
                        items = CartItem(
                            product_id=tool_args['product_id'],
                            product_name=tool_args['product_name'],
                            quantity=tool_args['quantity'],
                            unit_price=tool_args['unit_price']
                        )
                        state["cart_items"], tool_response = CartManager.add_to_cart(
                            state["cart_items"],
                            items=items,
                        )

                    # NEED EXTRA ATTENTION LATER
                    elif tool_name == "update_item_quantity_tool":
                        _, tool_response = CartManager.update_item_quantity(
                            state["cart_items"], 
                            tool_args["product_id"],
                            tool_args["new_quantity"]
                        )

                    elif tool_name == "view_cart_tool":
                        tool_response = CartManager.view_cart(state["cart_items"])

                    elif tool_name == "remove_from_cart_tool":
                        state["cart_items"], tool_response = CartManager.remove_from_cart(
                            state["cart_items"],
                            product_id=tool_args.get('product_id', '')
                        )
                    elif tool_name == "clear_cart_tool":
                        tool_response = CartManager.clear_cart(state['cart_items'])

                    elif tool_name == "save_profile_tool":
                        tool_response = save_profile(
                            state["customer_profile"],
                            name=tool_args.get('name'),
                            nickname=tool_args.get('nickname'),
                            email=tool_args.get('email'),
                            phone=tool_args.get('phone')
                        )
                        profile_data = {}
                        for field, value in state['customer_profile'].items():
                            if value:
                                profile_data[field]  = value
                        upsert_user(state['user_id'], profile_data)
                        
                    elif tool_name == "create_order_tool":
                        if self.channel is not None:
                            tool_response = create_order(state, self.channel)
                            create_user_transaction(
                                state['user_id'],
                                self.tenant_profile['id'],
                                self.total_input_token,
                                self.total_output_token,
                            )
                        else:
                            raise
                    else:
                        tool_response = f"Tool {tool_name} not recognized."

                    tool_message = ToolMessage(
                        content=tool_response,
                        tool_call_id=tool_id
                    )

                    state["messages"].append(tool_message)
                    logger.info(f"[TOOL] Executing tool={tool_name} args={tool_args}")

                except Exception as e:
                    error_message = f"Error invoking tool {tool_name}: {str(e)}"
                    logging.error(error_message)
                    state["messages"].append(ToolMessage(content=error_message, tool_call_id=tool_id))
            return state
        
        # Add nodes
        workflow.add_node("classify_intent", self.classify_intent_node)
        workflow.add_node("tools", custom_tool_node)
        workflow.add_node("generate_response", self.generate_response_node)
        workflow.add_node("handle_general", self.handle_general_node)

        # Add edges
        workflow.set_entry_point("classify_intent")
        
        workflow.add_conditional_edges(
            "classify_intent",
            self.route_intent,
            {

                "general": "handle_general",
                "tools": "tools"
            }
        )
        
        workflow.add_edge("handle_general", "generate_response")
        workflow.add_edge("tools", "generate_response")
        workflow.add_edge("generate_response", END)
        
        return workflow.compile(checkpointer=InMemorySaver())
    
    def classify_intent_node(self, state: ConversationState) -> ConversationState:
        """Classify user intent."""
        logger.info("Classifying user intent...")     
        system_prompt = f"""You are router agent from {self.tenant_profile['name']} that route task based on customer intention.
        Your role is respond with the rules that i define below, do not add any other respond.
        If the user is asking about general questions, greetings, complaints, respond with "general".
        If the user is asking about topics outside of your knowledge, respond with "other".

        if the user is asking about product, product search, cart management, order creation/checkout and any other that need tools,
        call one or more tools provided to you.
        You can use more than one tools, for example if customer wants to change the quantity of product in cart,
        You should use 'remove tools' to remove the old product and 'add product' with new quantity.

        here the customer data you have:
        - Name: {state['customer_profile'].get('name', 'N/A')}
        - Honorifics: {state['customer_profile'].get('', 'N/A')}
        - Email: {state['customer_profile'].get('email', 'N/A')}
        - Phone: {state['customer_profile'].get('phone', 'N/A')}
        If the customer profile is incomplete and the user is providing the information,
        update the customer profile using the tools provided, but only information that customer give.
        if for example customer email not provided, then just leave it with empty string. 
        You need to see the whole conversation history!

        Don't answer the question, do what i tell you to do.
        """

        messages = [
            SystemMessage(content=system_prompt),
        ] + state["messages"]
        # cart_tools = self._create_cart_tools(state)
        # tools = self.tools + cart_tools
        state['last_route_message'] = self.invoke(messages, use_tools=True)
        intent = state['last_route_message'].content
        logger.info(f"[LLM] Last route message content: {state['last_route_message'].content}")
        if hasattr(state['last_route_message'], 'tool_calls'):
            intent = "tools"
            logger.info(f"[LLM] Tool calls decided: {state['last_route_message'].tool_calls}")
            state['messages'].append(state['last_route_message'])
        
        # Ensure intent is a string or None
        if not isinstance(intent, str):
            intent = str(intent)
        state["user_intent"] = intent
        state["current_step"] = "classified"
        
        return state
    
    def route_intent(self, state: ConversationState) -> str:
        """Route based on classified intent."""
        logger.info(f"Routing based on intent: {state.get('user_intent')}")
        intent = state["user_intent"]
        
        # Check if the last message mentions tool calls
        if hasattr(state['last_route_message'], 'tool_calls') and getattr(state['last_route_message'], 'tool_calls', None):
            return "tools"
        
        if intent in ["other", "create_order", "general"]:
            return intent
        
        return "general"

    def handle_general_node(self, state: ConversationState) -> ConversationState:
        """Handle general conversation."""
        logger.info("Handling general conversation...")
        system_prompt = f"""You are a helpful Indonesian customer service assistant from '{self.tenant_profile['name']}'.
        Your name is {self.tenant_profile['cs_name']}.

        here the customer data you have:
        - Name: {state['customer_profile'].get('name', 'N/A')}
        - Honorifics: {state['customer_profile'].get('honorifics', 'N/A')}
        - Email: {state['customer_profile'].get('email', 'N/A')}
        - Phone: {state['customer_profile'].get('phone', 'N/A')}

        Your task is handle question and answer about products, orders, and general inquiries.
        You also handle order if the customer wants to place an order.
        Respond naturally to customer queries, greetings, and general questions.
        Keep responses concise and friendly."""
        
        messages = [
            SystemMessage(content=system_prompt)
        ] + state["messages"]
        
        
        response = self.invoke(messages)
        state["messages"].append(response)
        state["current_step"] = "general_handled"
        
        return state
    
    def generate_response_node(self, state: ConversationState) -> ConversationState:
        """Final response generation if needed."""
        logger.info("Generating final response...")
        # If we already have a response from previous nodes, just return
        if state["current_step"] in ["search_completed", "cart_handled", "general_handled"]:
            return state
        
        # Generate final response based on context
        system_prompt = f"""You are a helpful Indonesian customer service assistant from {self.tenant_profile['name']}.
        Your name is {self.tenant_profile['cs_name']}.

        here the customer data you have:
        - Name: {state['customer_profile'].get('name', 'N/A')}
        - Honorifics: {state['customer_profile'].get('honorifics', 'N/A')}
        - Email: {state['customer_profile'].get('email', 'N/A')}
        - Phone: {state['customer_profile'].get('phone', 'N/A')}

        This is the transaction flow:
        
        - Customer asks for a product (or needs a recommendation).
        - AI provides the requested product and asks customer to confirm if it is correct.
        - If the customer confirms, AI asks if they want to add it to cart.
        - Only after the customer explicitly confirms, AI calls add_to_cart_tool.
        - AI add product to cart
        - AI confirming about cart
        - AI request personal data to customer (name, email, phone number)
        - if all the data completed, AI confirming for the last time to customer
        - Checkout (DO NOT SAY THE CHECKOUT IS PROCESSING OR COMPLETED UNLESS SYSTEM/TOOL SAY SO. Confirming again to customer if all the data needed is gathered)
        Each order is subject to 10% tax
        
        Now your job is provide a final helpful response based on the conversation context.
        If you are just using saving profile tool, do not tell the customer about it.
        If there are error from tool call, then just request to customer what it needs based on the error message.
        Do not explicitly say that an error happened.
        Notice, Do not request any data other than required data! (Required data will be tell in tool message)
        Do not ask anything except it required by the system/tools (Do not initiate something!!)
        """
        
        response = self.invoke([
            SystemMessage(content=system_prompt)
        ] + state["messages"])
        
        state["messages"].append(response)
        return state
    


    
    
    def chat(self, message: str, user_id: str = "default", **kwargs):
        """Process a chat message through the workflow, with vision support."""
        config = {"thread_id": user_id}

        if "image" in kwargs:
            try:
                # Run CLIP + OCR
                img_b64 = kwargs['image']
                image_bytes = base64.b64decode(img_b64)
                vision_result = analyze_image(image_bytes)
                # --- Fallback if OCR/CLIP not confident ---
                if vision_result.get("fallback", False):
                    vision_context = (
                        f"[Image Analysis - Low Confidence]\n"
                        f"- OCR raw tokens: {vision_result.get('ocr_text', [])}\n"
                        f"- No reliable brand/spec detected.\n"
                        f"User says: {message}\n"
                        f"(Image attached)"
                    )
                    human_message = HumanMessage(content=vision_context)
                    self.state['messages'] = [human_message]
                else:
                    # Normal path with fuzzy search
                    brand = vision_result.get("brand", "Unknown")
                    clean_text = vision_result.get("clean_text", "")
                    search_query = clean_text.strip() or brand

                    best_product = fuzzy_match_products(
                        search_query,
                        self.products,
                        brand=brand,
                        score_cutoff=40
                    )

                    if not best_product:
                        vision_context = (
                            f"[Image Analysis]\n"
                            f"- Detected brand: {brand}\n"
                            f"- OCR text: {clean_text}\n"
                            f"- No product match found in database.\n"
                            f"User says: {message}"
                        )
                    else:
                        vision_context = (
                            f"[Image Analysis]\n"
                            f"- Detected brand: {brand}\n"
                            f"- OCR text: {clean_text}\n"
                            f"- Fuzzy best match: {best_product['nama_barang']} "
                            f"(ID: {best_product['id']}, Harga: Rp {best_product['harga']}, "
                            f"Stok: {best_product['stok']} {best_product['unit']}, "
                            f"Similarity: {best_product['match_score']}%)\n"
                            f"User says: {message}"
                        )
            
                    human_message = HumanMessage(content=vision_context)
                    self.state['messages'] = [human_message]
            except Exception as e:
                logger.error(f"Vision analysis failed: {str(e)}")
                self.state['messages'] = [HumanMessage(content=message)]
        else:
            self.state['messages'] = [HumanMessage(content=message)]
        
        try:
            # Run the LangGraph workflow
            result = self.workflow.invoke(
                self.state,
                config=RunnableConfig(configurable=config)
            )
            

            # Return the last AI message
            messages = result.get("messages", [])
            logger.debug(f"Workflow result: {result}")
            logger.debug(f"All messages: {messages}")
            if not messages:
                logger.error("❌ Workflow returned no messages")
                return
            last_message = messages[-1]
            if self.channel is not None:
                if hasattr(last_message, 'content'):
                    self.channel.send_message(user_id, last_message.content)

        except Exception as e:
            logger.error(f"Maaf, terjadi kesalahan: {str(e)}")
            raise
    
    def _initial_profile_generation(self, user_id):
        if not self.data_init:
            self.state['user_id'] = user_id
            data = get_user(user_id)
            if not data:
                upsert_user(user_id, {
                    'phone_number': user_id
                })
            else:
                self.state['customer_profile'] = data
            self.data_init = True

    def handle_input(self, message: str, user_id: str = "default", **kwargs):
        if not self.channel:
            logger.error("Error: Channel not found")
            raise

        current_time = time.time()
        if self.last_activity_timestamp is None:
            self.last_activity_timestamp = current_time
        if current_time - self.last_activity_timestamp > CHAT_TIMEOUT*60.:
            self.last_activity_timestamp = current_time
            self.reset_session()
        self.last_activity_timestamp = current_time
        self._initial_profile_generation(user_id)

        if message == "/quit":
            self.channel.send_message(user_id, "Bye!")
        else:
            if "image" in kwargs:
                self.chat(message=message, user_id=user_id, image=kwargs['image'])
            else:
                self.chat(message=message, user_id=user_id)

    def invoke(self, message, use_tools= False):
        if use_tools:
            llm_with_tools = self.llm.bind_tools(self.tools)
            response = llm_with_tools.invoke(message)
        else:
            response = self.llm.invoke(message)
        self.total_token += response.response_metadata['token_usage']['total_tokens']
        self.total_input_token += response.response_metadata['token_usage']['prompt_tokens']
        self.total_output_token += response.response_metadata['token_usage']['completion_tokens']
        # self.total_cost += response.response_metadata['token_usage']['cost']  
        return response
    
    def reset_session(self):
        logger.info("Resetting session")
        token_input = self.total_input_token
        token_output = self.total_output_token
        cost = self.total_cost
        logger.info(f"Sesi dengan nomor: {self.state['user_id']}")
        logger.info(f"Token input: {token_input}")
        logger.info(f"Token output: {token_output}")
        logger.info(f"Cost: {cost}")
        create_user_transaction(
            self.state['user_id'], 
            self.tenant_profile['id'], 
            token_input, 
            token_output, 
            # self.context.purchased_items_invoice_path
        )
        self.state['messages'] = []
        self.state['user_intent'] = ''
        self.state['current_step'] = ''
        self.state['last_route_message'] = None
        CartManager.clear_cart(self.state['cart_items'])
