import json
import logging
import os
import random
import re
import string
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Add these constants after the existing STATE constants
INVOICE_DIR = "invoices"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("chatbot.log"), logging.StreamHandler()],
)
logger = logging.getLogger("BotSpareParts")

# Setup environment variables
OPENROUTER_API_KEY = os.environ.get(
    "OPENROUTER_API_KEY",
    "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",
)
FAISS_INDEX_PATH = os.environ.get("FAISS_INDEX_PATH", "faiss_index_produk")
ORDER_DB_PATH = "orders.json"

# State machine definitions
STATE_INITIAL = "initial"
STATE_RECOMMENDATION = "recommendation"
STATE_COLLECT_DATA = "collect_data"
STATE_CONFIRMATION = "confirmation"
STATE_DONE = "done"
STATE_HELP = "help"


class ChatbotBengkel:
    def __init__(self):
        self.state = STATE_INITIAL
        self.user_data = {}
        self.session_id = f"session_{int(time.time())}"
        self.last_context = ""
        self.conversation_history = []
        self.recommended_products = []  # Store complete product recommendations

        # Load embedding & vectorstore
        logger.info("Initializing embeddings and vector store...")
        try:
            self.embeddings = HuggingFaceEmbeddings(
                model_name="intfloat/multilingual-e5-base",
                encode_kwargs={"normalize_embeddings": True},
            )
            self.vectorstore = FAISS.load_local(
                FAISS_INDEX_PATH, self.embeddings, allow_dangerous_deserialization=True
            )
            logger.info("Vector store loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load vector store: {e}")
            raise

        # Load existing orders if available
        self.load_orders()

    # Add this to the ChatbotBengkel class methods

    def generate_po_number(self):
        """Generate a unique Purchase Order number"""
        # Format: PO-YYYYMMDD-XXXX (where XXXX is a random 4-character alphanumeric string)
        date_part = datetime.now().strftime("%Y%m%d")
        random_part = "".join(
            random.choices(string.ascii_uppercase + string.digits, k=4)
        )
        return f"PO-{date_part}-{random_part}"

    def create_invoice_pdf(self, order_data):
        """Generate a PDF invoice for the order"""
        try:
            # Generate PO number if not exists
            if "po_number" not in order_data:
                order_data["po_number"] = self.generate_po_number()

            # Create filename
            invoice_filename = f"{INVOICE_DIR}/Invoice_{order_data['po_number']}.pdf"

            # Create PDF document
            doc = SimpleDocTemplate(
                invoice_filename,
                pagesize=letter,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=72,
            )

            # Container for PDF elements
            elements = []

            # Get styles
            styles = getSampleStyleSheet()
            title_style = styles["Heading1"]
            subtitle_style = styles["Heading2"]
            normal_style = styles["Normal"]

            # Add company header
            elements.append(Paragraph("SPARE PARTS SHOP", title_style))
            elements.append(Paragraph("Invoice", subtitle_style))
            elements.append(Spacer(1, 0.25 * inch))

            # Add invoice details
            elements.append(
                Paragraph(
                    f"Invoice Date: {datetime.now().strftime('%d-%m-%Y')}", normal_style
                )
            )
            elements.append(
                Paragraph(f"PO Number: {order_data['po_number']}", normal_style)
            )
            elements.append(
                Paragraph(f"Order ID: {order_data['order_id']}", normal_style)
            )
            elements.append(Spacer(1, 0.25 * inch))

            # Add customer info
            elements.append(Paragraph("Customer Information:", subtitle_style))
            elements.append(
                Paragraph(f"Name: {order_data['customer_name']}", normal_style)
            )
            elements.append(
                Paragraph(f"Contact: {order_data['customer_contact']}", normal_style)
            )
            elements.append(Spacer(1, 0.25 * inch))

            # Add product details
            elements.append(Paragraph("Order Details:", subtitle_style))

            # Create data for the product table
            # For now, we only have one product per order
            data = [
                ["Item", "Description", "Quantity", "Price", "Total"],
                ["1", order_data["product"], "1", "TBD*", "TBD*"],
            ]

            # Create table
            table = Table(
                data, colWidths=[0.5 * inch, 3 * inch, 0.75 * inch, 1 * inch, 1 * inch]
            )

            # Add style to table
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )

            elements.append(table)
            elements.append(Spacer(1, 0.25 * inch))

            # Add note about TBD prices
            note_style = ParagraphStyle(
                "Note", parent=normal_style, fontSize=8, textColor=colors.gray
            )
            elements.append(
                Paragraph(
                    "* Final pricing will be confirmed by our team via WhatsApp",
                    note_style,
                )
            )

            # Add terms and conditions
            elements.append(Spacer(1, 0.5 * inch))
            elements.append(Paragraph("Terms and Conditions:", subtitle_style))
            terms = [
                "1. Payment is due within 7 days of invoice date.",
                "2. Our team will contact you to confirm pricing and delivery details.",
                "3. Returns accepted within 14 days with original packaging.",
            ]
            for term in terms:
                elements.append(Paragraph(term, normal_style))

            # Build PDF
            doc.build(elements)

            logger.info(f"Invoice generated: {invoice_filename}")
            return invoice_filename

        except Exception as e:
            logger.error(f"Failed to generate invoice: {e}")
            return None

    # Update the save_order method to include PO number generation
    def save_order(self):
        """Save the current order to the orders database and generate invoice"""
        # Generate PO number
        po_number = self.generate_po_number()

        order_data = {
            "order_id": f"ORD-{int(time.time())}",
            "po_number": po_number,
            "timestamp": datetime.now().isoformat(),
            "customer_name": self.user_data.get("nama", "Unknown"),
            "customer_contact": self.user_data.get("wa", "Unknown"),
            "product": self.user_data.get("produk_dipilih", "Unknown"),
            "original_query": self.user_data.get("original_query", ""),
            "status": "new",
        }

        # Generate invoice PDF
        invoice_path = self.create_invoice_pdf(order_data)
        if invoice_path:
            order_data["invoice_path"] = invoice_path

        self.orders.append(order_data)

        try:
            with open(ORDER_DB_PATH, "w") as f:
                json.dump(self.orders, f, indent=2)
            logger.info(f"Order saved: {order_data['order_id']} with PO: {po_number}")
            return order_data
        except Exception as e:
            logger.error(f"Failed to save order: {e}")
            return None

    def load_orders(self):
        """Load existing orders from the orders database"""
        if os.path.exists(ORDER_DB_PATH):
            try:
                with open(ORDER_DB_PATH, "r") as f:
                    self.orders = json.load(f)
                    logger.info(f"Loaded {len(self.orders)} existing orders")
            except Exception as e:
                logger.error(f"Failed to load orders: {e}")
                self.orders = []
        else:
            self.orders = []

    def call_openrouter_with_retry(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_retries: int = 3,
    ) -> str:
        """Call the OpenRouter API with retry mechanism and error handling"""
        retries = 0
        while retries < max_retries:
            try:
                res = requests.post(
                    url="https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://yourdomain.com",
                        "X-Title": "Chatbot Bengkel",
                    },
                    data=json.dumps(
                        {
                            "model": model,
                            "messages": messages,
                            "temperature": temperature,
                        }
                    ),
                    timeout=30,  # Add timeout to prevent hanging
                )

                if res.status_code == 200:
                    return res.json()["choices"][0]["message"]["content"]
                else:
                    logger.error(f"API Error: {res.status_code} - {res.text}")
                    retries += 1
                    time.sleep(1)  # Wait before retrying
            except requests.exceptions.Timeout:
                logger.error("API request timed out")
                retries += 1
                time.sleep(1)
            except requests.exceptions.ConnectionError:
                logger.error("Connection error")
                retries += 1
                time.sleep(1)
            except Exception as e:
                logger.error(f"Error calling API: {e}")
                retries += 1
                time.sleep(1)

        return "❌ Maaf, terjadi kesalahan sistem. Silakan coba lagi."

    def extract_contact_info(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """Extract name and WhatsApp number from user input with improved parsing"""
        # Use LLM to extract contact info more reliably
        extract_prompt = [
            {
                "role": "system",
                "content": """
                Kamu adalah sistem ekstraksi data yang akurat. Tugas kamu adalah mengekstrak:
                1. Nama pelanggan
                2. Nomor WhatsApp/telepon

                Berikan hasil dalam format JSON seperti berikut:
                {"nama": "extracted_name", "wa": "extracted_number"}

                Jika salah satu informasi tidak ada, berikan nilai null.
                """,
            },
            {"role": "user", "content": f"Teks: {text}"},
        ]

        try:
            response = self.call_openrouter_with_retry(
                "meta-llama/llama-4-scout:free", extract_prompt
            )
            # Extract JSON from the response
            json_match = re.search(r"\{.*\}", response, re.DOTALL)
            if json_match:
                extracted_data = json.loads(json_match.group(0))
                return extracted_data.get("nama"), extracted_data.get("wa")
            else:
                # Fallback to regex extraction if LLM fails
                wa_pattern = r"(\+?[\d\s\-]{8,15})"
                wa_match = re.search(wa_pattern, text)

                if not wa_match:
                    return None, None

                wa_number = wa_match.group(1).strip()
                name_text = re.sub(wa_pattern, "", text)
                name_text = re.sub(r"(?i)nama\s*[:|=]?", "", name_text)
                name_text = re.sub(r"(?i)wa\s*[:|=]?", "", name_text)
                name = name_text.strip()

                return name, wa_number
        except Exception as e:
            logger.error(f"Error extracting contact info: {e}")
            return None, None

    def search_products(self, query: str, k: int = 3) -> List[str]:
        """Search for products in the vector database"""
        try:
            results = self.vectorstore.similarity_search_with_score(query, k=k)
            return [(doc.page_content, score) for doc, score in results]
        except Exception as e:
            logger.error(f"Error searching products: {e}")
            return []

    def format_product_list(
        self, products: List[Tuple[str, float]]
    ) -> List[Dict[str, Any]]:
        """Format product search results for display and store them in a structured way"""
        formatted_products = []

        for i, (product_info, score) in enumerate(products, 1):
            # Clean up product info and extract key details
            product_lines = [
                line.strip()
                for line in product_info.strip().split("\n")
                if line.strip()
            ]

            # Default values
            product_id = "Produk Tidak Dikenal"
            product_name = "Nama Tidak Dikenal"
            details_list = []

            for line in product_lines:
                if line.lower().startswith("id produk:"):
                    product_id = line
                elif line.lower().startswith("nama produk:"):
                    product_name = line.split(":", 1)[1].strip()
                else:
                    details_list.append(line)

            product_data = {
                "id": i,
                "name": product_name,  # Mengambil nama produk asli
                "details": "\n".join(
                    details_list
                ),  # Membersihkan indentasi dan hanya menyimpan info penting
                "full_info": product_info.strip(),
                "relevance_score": float(
                    score
                ),  # Convert numpy.float32 to Python float
            }

        logger.info(f"INI PRODUK DATA : {product_data}")
        formatted_products.append(product_data)

        return formatted_products

    def determine_intent(self, user_input: str) -> Dict[str, Any]:
        """Use LLM to determine user intent and the appropriate state"""

        # Create a prompt that includes conversation history and current input
        history_context = "\n".join(
            [
                f"{'User' if msg['role'] == 'user' else 'Bot'}: {msg['content']}"
                for msg in self.conversation_history[-5:]  # Last 5 messages for context
            ]
        )

        intent_prompt = [
            {
                "role": "system",
                "content": """
                Analisis pesan pengguna dan tentukan intent serta state yang sesuai.
                Berikan respon HANYA dalam format JSON yang valid seperti berikut:
                {"intent": "INTENT_TYPE", "state": "STATE_NAME", "reasoning": "penjelasan singkat"}

                Intent yang mungkin:
                - INTENT_QUERY: Pengguna bertanya tentang produk/rekomendasi
                - INTENT_SELECT: Pengguna memilih produk tertentu
                - INTENT_CONTACT: Pengguna memberikan kontak (nama dan nomor WA)
                - INTENT_CONFIRM: Pengguna mengkonfirmasi atau menolak pesanan
                - INTENT_HELP: Pengguna meminta bantuan
                - INTENT_CANCEL: Pengguna ingin membatalkan atau reset

                State yang sesuai:
                - STATE_INITIAL: Awal percakapan atau pertanyaan baru
                - STATE_RECOMMENDATION: Sudah diberi rekomendasi, menunggu pilihan
                - STATE_COLLECT_DATA: Sudah pilih produk, menunggu data kontak
                - STATE_CONFIRMATION: Data lengkap, menunggu konfirmasi
                - STATE_HELP: Pengguna membutuhkan bantuan

                PENTING: Berikan HANYA objek JSON tanpa kode backtick atau keterangan lain.
                """,
            },
            {
                "role": "user",
                "content": f"Konteks percakapan sebelumnya:\n{history_context}\n\nPesan pengguna saat ini: {user_input}",
            },
        ]

        try:
            response = self.call_openrouter_with_retry(
                "meta-llama/llama-4-scout:free", intent_prompt
            )
            # Extract JSON from response - handling various formats the LLM might return
            json_match = re.search(r"\{.*\}", response, re.DOTALL)
            if json_match:
                intent_data = json.loads(json_match.group(0))
                logger.info(f"Intent analysis: {intent_data}")
                return intent_data
            else:
                logger.error(f"Failed to extract JSON from intent analysis: {response}")
                # Default fallback
                return {
                    "intent": "INTENT_QUERY",
                    "state": self.state,
                    "reasoning": "Failed to analyze intent",
                }
        except json.JSONDecodeError as e:
            logger.error(
                f"JSON decode error in intent analysis: {e}, Response: {response}"
            )
            return {
                "intent": "INTENT_QUERY",
                "state": self.state,
                "reasoning": f"JSON Error: {str(e)}",
            }
        except Exception as e:
            logger.error(f"Error in intent analysis: {e}")
            return {
                "intent": "INTENT_QUERY",
                "state": self.state,
                "reasoning": f"Error: {str(e)}",
            }

    def extract_product_selection(self, user_input: str) -> str:
        """Extract the selected product from user input based on recommendations"""
        if not self.recommended_products:
            return "Produk tidak dikenal"

        # Simplified product data for context - only include name and ID

        logger.info(f"INI REKOM PRODUCT : {self.recommended_products}")
        simplified_products = [
            {"id": p["id"], "name": p["name"]} for p in self.recommended_products
        ]

        logger.info(f"INI SIMPLIF PRODUCST : {simplified_products}")

        extract_prompt = [
            {
                "role": "system",
                "content": "Tentukan produk yang dipilih pengguna dari daftar. Jika disebutkan nomor, pilih produk sesuai nomor. Jika disebutkan nama, pilih yang paling cocok. Berikan nama produk dan Id Produk tanpa komentar.",
            },
            {
                "role": "user",
                "content": f"Produk: {json.dumps(simplified_products)}\nInput: {user_input}\nProduk dipilih:",
            },
        ]

        try:
            response = self.call_openrouter_with_retry(
                "meta-llama/llama-4-scout:free", extract_prompt
            )
            product_name = response.strip()
            logger.info(f"INI PRODUCT NAME : {product_name}")

            # Verify if the extracted product is in our recommendations
            for product in self.recommended_products:
                if (
                    product["name"].lower() in product_name.lower()
                    or product_name.lower() in product["name"].lower()
                ):
                    return product["name"]

            # If no match found, return first product as default if available
            if self.recommended_products:
                return self.recommended_products[0]["name"]
            return product_name
        except Exception as e:
            logger.error(f"Error extracting product selection: {e}")
            if self.recommended_products:
                return self.recommended_products[0]["name"]
            return "Produk tidak dikenal"

    def handle_initial_state(self, user_input: str) -> str:
        """Handle the initial state where user asks about products"""
        # Check for special commands
        if user_input.lower() in ["bantuan", "help", "tolong"]:
            return self.handle_help(user_input)

        if user_input.lower().startswith("ada "):
            # Ambil nama produk setelah "ada"
            product_query = user_input[4:].strip(" ?")
            product_results = self.search_products(product_query, k=1)
            if product_results:
                product = product_results[0][0]
                # Tambahkan baris berikut:
                self.recommended_products = self.format_product_list(product_results)
                self.user_data["produk_dipilih"] = self.recommended_products[0]["name"]
                return f"✅ Produk ditemukan:\n{product}\n\nJika ingin pesan, silakan ketik nama dan nomor WhatsApp Anda."
            else:
                return "❌ Maaf, produk tersebut tidak ditemukan di database kami."

        # Store original query
        self.user_data["original_query"] = user_input

        # Use LLM to interpret the query
        interpretation_msg = [
            {
                "role": "system",
                "content": """
                Kamu adalah pakar otomotif. Berikan rekomendasi 3 list dari permintaan user. Berikan nama saja!
                """,
            },
            {"role": "user", "content": user_input},
        ]

        interpreted_query = self.call_openrouter_with_retry(
            "meta-llama/llama-4-scout:free", interpretation_msg
        )

        self.user_data["interpreted_query"] = interpreted_query
        logger.info(f"Interpreted query: {interpreted_query}")

        # Search products based on interpreted query
        product_results = self.search_products(interpreted_query)

        if not product_results:
            self.state = STATE_INITIAL
            return "Maaf, tidak ada produk yang sesuai ditemukan. Silakan coba pertanyaan lain atau berikan detail lebih spesifik."

        # Format and store products
        self.recommended_products = self.format_product_list(product_results)

        # Create a simple numbered list for context
        product_list = "\n".join(
            [f"{p['id']}. {p['name']}" for p in self.recommended_products]
        )

        # Store context for later use
        self.user_data["context"] = product_list
        self.last_context = product_list

        # Generate product recommendations
        recommendations_prompt = [
            {
                "role": "system",
                "content": """
                Kamu adalah pakar otomotif dan konsultan suku cadang kendaraan.
                Berikan rekomendasi yang personal dan spesifik untuk kebutuhan pelanggan.
                Gunakan bahasa yang santai dan mudah dipahami oleh pelanggan bengkel.
                """,
            },
            {
                "role": "user",
                "content": f"""
                Data produk yang tersedia:
                {product_list}

                Detail produk:
                {json.dumps([{"id": p["id"], "name": p["name"], "details": p["details"]} for p in self.recommended_products], indent=2)}

                Kebutuhan pelanggan: {user_input}
                """,
            },
        ]

        response = self.call_openrouter_with_retry(
            "meta-llama/llama-4-scout:free", recommendations_prompt
        )

        # Add product selection prompt
        response += "\n\nSilakan pilih produk yang Anda minati dengan mengetik nomor atau nama produknya."

        # Update state
        self.state = STATE_RECOMMENDATION

        return response

    def handle_recommendation_state(self, user_input: str) -> str:
        """Handle product selection"""
        # Check if user wants to go back
        if user_input.lower() in ["back", "kembali", "ulang"]:
            self.state = STATE_INITIAL
            return "Baik, mari kita cari produk lain. Silakan ketik kebutuhan Anda."

        # Check if this is a new query rather than a selection
        if any(
            keyword in user_input.lower()
            for keyword in [
                "apa",
                "bagaimana",
                "kenapa",
                "siapa",
                "kapan",
                "dimana",
                "rekomendasi",
                "butuh",
                "cari",
            ]
        ):
            # This looks like a new query, not a selection
            self.state = STATE_INITIAL
            return self.handle_initial_state(user_input)

        # Extract product selection
        logger.info(f"INI USER INPUT : {user_input}")
        selected_product = self.extract_product_selection(user_input)

        # Store selected product
        self.user_data["produk_dipilih"] = selected_product

        # Update state
        self.state = STATE_COLLECT_DATA

        return f"Anda memilih: {selected_product}\n\nUntuk memproses pesanan, silakan berikan nama dan nomor WhatsApp Anda dengan format:\n[nama Anda], WA: [nomor WhatsApp]"

    def handle_collect_data_state(self, user_input: str) -> str:
        """Handle user contact information collection"""
        # Check for cancel command
        if user_input.lower() in ["cancel", "batal"]:
            self.state = STATE_INITIAL
            self.user_data.clear()
            return "Pesanan dibatalkan. Ada yang bisa saya bantu lagi?"

        # Check if this is a new query rather than contact info
        intent_data = self.determine_intent(user_input)
        if intent_data.get("intent") == "INTENT_QUERY":
            query_response = self.handle_query_during_order(user_input)
            return f"{query_response}\n\nUntuk melanjutkan pesanan Anda, silakan berikan nama dan nomor WhatsApp dengan format:\n[nama Anda], [nomor WhatsApp]"

        # Extract name and WhatsApp number
        nama, wa = self.extract_contact_info(user_input)

        if not nama or not wa:
            return "❗ Format tidak dikenali. Ketik: [nama Anda],  [nomor WhatsApp]\nContoh: Arip,  081234xxxx"

        # Store user data
        self.user_data["nama"] = nama
        self.user_data["wa"] = wa

        # Move to confirmation state
        self.state = STATE_CONFIRMATION

        # Show order summary for confirmation
        return f"""
📋 Ringkasan Pesanan:
Nama       : {nama}
Kontak WA  : {wa}
Produk     : {self.user_data.get('produk_dipilih', 'Tidak tercatat')}

Apakah data di atas sudah benar? Ketik "ya" untuk konfirmasi atau "ubah" untuk mengedit.
"""

    def handle_confirmation_state(self, user_input: str) -> str:
        """Handle order confirmation"""
        if user_input.lower() in [
            "ya",
            "yes",
            "benar",
            "confirm",
            "konfirmasi",
            "setuju",
        ]:
            # Save order and generate invoice
            order_data = self.save_order()

            # Reset state
            self.state = STATE_DONE

            # Include invoice information in the response
            invoice_info = ""
            if order_data and "invoice_path" in order_data:
                invoice_path = order_data["invoice_path"]
                invoice_filename = os.path.basename(invoice_path)
                invoice_info = f"\nInvoice telah dibuat dengan nomor PO: {order_data['po_number']}\nFile: {invoice_filename}"

            return f"""
    ✅ Pesanan dengan ID: {order_data['order_id']} telah dicatat!{invoice_info}
    Tim kami akan segera menghubungi Anda melalui WhatsApp untuk konfirmasi pesanan.
    Terima kasih telah menggunakan layanan kami.

    Ada lagi yang bisa saya bantu?
    """
        elif user_input.lower() in ["ubah", "edit", "ganti", "revisi"]:
            # Go back to data collection
            self.state = STATE_COLLECT_DATA
            return "Silakan masukkan kembali nama dan nomor WhatsApp Anda dengan format:\n[nama Anda], [nomor WhatsApp]"
        elif user_input.lower() in ["cancel", "batal"]:
            # Cancel order
            self.state = STATE_INITIAL
            self.user_data.clear()
            return "Pesanan dibatalkan. Ada yang bisa saya bantu lagi?"
        else:
            # Check if this is a query during confirmation
            intent_data = self.determine_intent(user_input)
            if intent_data.get("intent") == "INTENT_QUERY":
                query_response = self.handle_query_during_order(user_input)
                return f"{query_response}\n\nUntuk melanjutkan pesanan Anda, silakan ketik 'ya' untuk konfirmasi pesanan atau 'ubah' untuk mengedit data."

            # Invalid input
            return "Silakan ketik 'ya' untuk konfirmasi pesanan atau 'ubah' untuk mengedit data."

    def handle_done_state(self, user_input: str) -> str:
        """Handle post-order state"""
        # Reset for new conversation
        self.user_data.clear()
        self.state = STATE_INITIAL

        # Check if user wants help
        if user_input.lower() in ["bantuan", "help", "tolong"]:
            return self.handle_help(user_input)

        # Otherwise treat as a new query
        return self.handle_initial_state(user_input)

    def handle_query_during_order(self, user_input: str) -> str:
        """Handle queries during the order process without changing state"""
        # Use LLM to generate a helpful response without disrupting the order flow
        query_prompt = [
            {
                "role": "system",
                "content": """
                Kamu adalah pakar otomotif yang membantu pelanggan bengkel.
                Berikan jawaban singkat dan informatif untuk pertanyaan pengguna.
                Jawaban maksimal 3 kalimat, langsung dan to the point.
                """,
            },
            {"role": "user", "content": user_input},
        ]

        response = self.call_openrouter_with_retry(
            "meta-llama/llama-4-scout:free", query_prompt
        )
        return response

    def handle_help(self, user_input: str) -> str:
        """Handle help commands"""
        help_msg = """
        🔍 Bantuan Chatbot Bengkel:

        1. Untuk mencari produk - Cukup ketik kebutuhan Anda
        Contoh: "Oli untuk motor beat" atau "Saya butuh aki untuk avanza 2015"

        2. Untuk memesan - Ikuti panduan chatbot dan berikan informasi kontak
        Format: "[nama Anda], [nomor WhatsApp]"

        3. Perintah lain:
        - ketik "bantuan" untuk melihat menu ini
        - ketik "cancel" untuk membatalkan pesanan
        - ketik "exit" untuk keluar
                """
        return help_msg

    def process_input(self, user_input: str) -> str:
        """Process user input based on intent analysis"""
        # Add to conversation history
        self.conversation_history.append({"role": "user", "content": user_input})

        # Special global commands
        if user_input.lower() == "exit":
            return "Terima kasih sudah menggunakan layanan kami."

        if user_input.lower() in ["reset", "mulai baru", "clear", " ulangi"]:
            self.user_data.clear()
            self.state = STATE_INITIAL
            response = "Sesi telah direset. Silakan mulai dari awal dengan mengetikkan kebutuhan Anda."
            self.conversation_history.append({"role": "assistant", "content": response})
            return response

        if user_input.lower() in ["bantuan", "help", "tolong"]:
            previous_state = self.state
            response = self.handle_help(user_input)
            self.conversation_history.append({"role": "assistant", "content": response})
            return response

        # Analyze intent
        intent_data = self.determine_intent(user_input)
        intent = intent_data.get("intent", "INTENT_QUERY")
        suggested_state = intent_data.get("state")

        # Process based on intent and current state
        try:
            if intent == "INTENT_CANCEL":
                self.user_data.clear()
                self.state = STATE_INITIAL
                response = "Pesanan dibatalkan. Ada yang bisa saya bantu lagi?"
            elif intent == "INTENT_QUERY" and (
                self.state == STATE_INITIAL or self.state == STATE_DONE
            ):
                # Handle new product queries from initial state
                self.state = STATE_INITIAL
                response = self.handle_initial_state(user_input)
            elif intent == "INTENT_SELECT" or (
                self.state == STATE_RECOMMENDATION and intent != "INTENT_QUERY"
            ):
                # Handle product selection
                response = self.handle_recommendation_state(user_input)
            elif intent == "INTENT_CONTACT" or self.state == STATE_COLLECT_DATA:
                # Handle collecting contact info
                response = self.handle_collect_data_state(user_input)
            elif intent == "INTENT_CONFIRM" or self.state == STATE_CONFIRMATION:
                # Handle order confirmation
                response = self.handle_confirmation_state(user_input)
            elif self.state == STATE_DONE:
                # Handle done state
                response = self.handle_done_state(user_input)
            else:
                # Allow new queries even in the middle of an order flow
                if intent == "INTENT_QUERY":
                    # Save current state
                    previous_state = self.state
                    previous_data = self.user_data.copy()

                    # Process the query
                    self.state = STATE_INITIAL
                    response = self.handle_initial_state(user_input)

                    # Add reminder of previous order if applicable
                    if previous_state in [STATE_COLLECT_DATA, STATE_CONFIRMATION]:
                        product = previous_data.get("produk_dipilih", "")
                        if product:
                            response += f"\n\nAnda masih memiliki pesanan {product} yang belum selesai. Ketik 'lanjut' untuk melanjutkan pesanan atau 'batal' untuk membatalkan."
                else:
                    # Fallback for other intents
                    response = f"Maaf, saya tidak mengerti. Silakan ketik 'bantuan' untuk melihat panduan chatbot."
        except Exception as e:
            logger.error(f"Error processing input: {e}")
            response = "Maaf, terjadi kesalahan sistem. Silakan coba lagi atau ketik 'reset' untuk memulai ulang."

        # Add to conversation history
        self.conversation_history.append({"role": "assistant", "content": response})
        return response


# Main execution
if __name__ == "__main__":
    print("🚀 Chatbot Bengkel Siap digunakan!")
    print("💡 Ketik 'help' untuk bantuan atau 'exit' untuk keluar")

    chatbot = ChatbotBengkel()

    while True:
        user_input = input("\n👤 Kamu: ")

        if user_input.lower() == "exit":
            print("👋 Bye! Terima kasih sudah menggunakan layanan kami.")
            break

        response = chatbot.process_input(user_input)
        print(f"\n🤖 {response}")
