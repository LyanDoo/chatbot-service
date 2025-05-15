from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.graphics.barcode import code128
from reportlab.graphics.shapes import Drawing
from reportlab.lib.units import mm
import qrcode
import uuid
from decimal import Decimal
import os
from datetime import datetime, timedelta
import logging

logger = logging.getLogger("invoice_generator")

class InvoiceGenerator:
    def __init__(self, output_dir):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def generate_qr_code(self, order_id, filepath):
        """Generate QR code for order verification"""
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(f"https://tokoliolindonesia.com/verify/{order_id}")
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white")
        qr_path = f"{filepath}_qr.png"
        qr_img.save(qr_path)
        return qr_path

    def create_invoice_pdf(self, order_data):
        """Generate PDF invoice for order"""
        try:
            filename = f"invoice_{order_data['order_id']}.pdf"
            filepath = os.path.join(self.output_dir, filename)

            # Generate unique invoice number
            invoice_number = f"INV/{datetime.now().strftime('%Y%m')}/{uuid.uuid4().hex[:6].upper()}"

            doc = SimpleDocTemplate(filepath, pagesize=letter)
            styles = getSampleStyleSheet()

            # Create content elements
            elements = []

            # Company Logo (assuming you have a logo.png)
            # elements.append(Image("path/to/logo.png", width=150, height=50))
            elements.append(Spacer(1, 20))

            # Header with invoice number
            header_style = ParagraphStyle(
                'CustomHeader',
                parent=styles['Heading1'],
                fontSize=16,
                spaceAfter=10,
                alignment=1  # Center alignment
            )
            elements.append(Paragraph("INVOICE", header_style))
            elements.append(Paragraph(f"No: {invoice_number}", ParagraphStyle(
                'InvoiceNumber',
                parent=styles['Normal'],
                alignment=1,
                spaceAfter=20
            )))

            # Create and add barcode
            barcode = code128.Code128(invoice_number)
            barcode.barHeight = 20*mm
            barcode_drawing = Drawing(100, 30)
            barcode_drawing.add(barcode)
            elements.append(barcode_drawing)
            elements.append(Spacer(1, 10))

            # Order details in a professional format
            order_info = [
                ['Order ID:', order_data['order_id'], 'Date:', datetime.now().strftime('%Y-%m-%d %H:%M')],
                ['PO Number:', order_data['po_number'], 'Due Date:', (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')]
            ]
            order_table = Table(order_info, colWidths=[80, 150, 80, 150])
            order_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
                ('BACKGROUND', (2, 0), (2, -1), colors.lightgrey),
            ]))
            elements.append(order_table)
            elements.append(Spacer(1, 20))

            # Customer details in a box
            customer_info = [
                ['BILL TO:'],
                [order_data['customer_name']],
                [f"Email: {order_data.get('customer_email', 'N/A')}"],
                [f"Contact: {order_data['customer_contact']}"]
            ]
            customer_table = Table(customer_info, colWidths=[300])
            customer_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('BOX', (0, 0), (-1, -1), 0.25, colors.grey),
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ]))
            elements.append(customer_table)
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

            # Add QR code
            qr_path = self.generate_qr_code(order_data['order_id'], filepath)
            elements.append(Spacer(1, 20))
            elements.append(Image(qr_path, width=100, height=100))
            elements.append(Paragraph("Scan to verify invoice authenticity",
                ParagraphStyle('QRNote', parent=styles['Normal'], alignment=1)))

            # Add footer
            elements.append(Spacer(1, 20))
            footer_text = """
            Terms & Conditions:
            1. Payment is due within 7 days
            2. This is a computer generated invoice
            3. Please quote invoice number in all correspondence
            """
            elements.append(Paragraph(footer_text, styles['Normal']))

            # Build PDF
            doc.build(elements)
            logger.info(f"Invoice generated: {filepath}")

            # Clean up QR code file
            os.remove(qr_path)

            return filepath.replace("\\", "/"), filename

        except Exception as e:
            logger.error(f"Failed to generate invoice: {e}")
            return None
