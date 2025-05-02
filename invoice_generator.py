from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from datetime import datetime
import logging
import os

logger = logging.getLogger("invoice_generator")

class InvoiceGenerator:
    def __init__(self, invoice_dir="invoices"):
        self.invoice_dir = invoice_dir
        os.makedirs(self.invoice_dir, exist_ok=True)

    def create_invoice_pdf(self, order_data):
        """Generate a PDF invoice for the order with multiple items"""
        try:
            invoice_filename = f"{self.invoice_dir}/Invoice_{order_data['po_number']}.pdf"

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
