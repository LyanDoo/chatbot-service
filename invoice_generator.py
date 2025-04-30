import os
import time
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm


def generate_invoice_pdf(user_data, order_id):
    """Generate a PDF invoice using the user's order data"""
    # Create directory for invoices if it doesn't exist
    invoice_dir = "invoices"
    if not os.path.exists(invoice_dir):
        os.makedirs(invoice_dir)

    # Create a unique filename for the invoice
    timestamp = int(time.time())
    filename = f"{invoice_dir}/invoice_{order_id}_{timestamp}.pdf"

    # Get data from user_data
    customer_name = user_data.get("nama", "Unknown Customer")
    customer_contact = user_data.get("wa", "No contact provided")
    product_name = user_data.get("produk_dipilih", "Unknown Product")

    # Get detailed product information if available
    product_details = user_data.get("product_details", {})
    product_info = product_details.get("details", "No additional information")

    # Format the invoice date
    invoice_date = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

    # Create the PDF document
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )

    # Define styles
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='Center',
        parent=styles['Heading1'],
        alignment=1,  # Center alignment
    ))

    # Define content
    content = []

    # Add header
    content.append(Paragraph("INVOICE PRE-ORDER", styles['Center']))
    content.append(Spacer(1, 0.5*cm))

    # Add invoice information
