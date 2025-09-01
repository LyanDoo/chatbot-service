from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import os
from datetime import datetime
import logging

logger = logging.getLogger("invoice_generator")

class InvoiceGenerator:
    def __init__(self, output_dir):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def create_invoice_pdf(self, order_data):
        """Generate PDF invoice for order"""
        try:
            filename = f"invoice_{order_data['order_id']}_{order_data['customer_name']}.pdf"
            filepath = os.path.join(self.output_dir, filename)

            doc = SimpleDocTemplate(filepath, pagesize=letter)
            styles = getSampleStyleSheet()

            # Create content elements
            elements = []

            # Header
            header_style = ParagraphStyle(
                'CustomHeader',
                parent=styles['Heading1'],
                fontSize=16,
                spaceAfter=30
            )
            elements.append(Paragraph("INVOICE", header_style))

            # Order details
            elements.append(Paragraph(f"Order ID: {order_data['order_id']}", styles['Normal']))
            elements.append(Paragraph(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
            elements.append(Paragraph(f"PO Number: {order_data['po_number']}", styles['Normal']))
            elements.append(Spacer(1, 20))

            # Customer details
            elements.append(Paragraph("Customer Details:", styles['Heading3']))
            elements.append(Paragraph(f"Name: {order_data['customer_name']}", styles['Normal']))
            if order_data.get('customer_email'):
                elements.append(Paragraph(f"Email: {order_data['customer_email']}", styles['Normal']))
            elements.append(Paragraph(f"Contact: {order_data['customer_contact']}", styles['Normal']))
            elements.append(Spacer(1, 20))

            # Items table
            table_data = [['Product', 'Quantity', 'Unit Price', 'Total']]
            for item in order_data['items']:
                table_data.append([
                    item['product'],
                    str(item['quantity']),
                    f"Rp{item['unit_price']:,.0f}",
                    f"Rp{item['line_total']:,.0f}"
                ])

            # Add summary rows
            table_data.extend([
                ['', '', 'Subtotal:', f"Rp{order_data['subtotal']:,.0f}"],
                ['', '', 'Tax (10%):', f"Rp{order_data['tax']:,.0f}"],
                ['', '', 'Total:', f"Rp{order_data['total']:,.0f}"]
            ])

            # Create and style the table
            table = Table(table_data)
            table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
                ('FONTNAME', (0, -3), (-1, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -4), 1, colors.black),
                ('LINEABOVE', (0, -3), (-1, -3), 1, colors.black),
                ('LINEABOVE', (0, -1), (-1, -1), 1, colors.black),
            ]))
            elements.append(table)

            # Build PDF
            doc.build(elements)
            logger.info(f"Invoice generated: {filepath}")
            return filepath.replace("\\", "/"), filename

        except Exception as e:
            logger.error(f"Failed to generate invoice: {e}")
            return None
