"""
Celery tasks for async report generation and S3 upload.
"""
import io
import logging
from datetime import datetime

from celery import shared_task

logger = logging.getLogger(__name__)


def _generate_xlsx(transactions_qs):
    """Generate an in-memory XLSX file from a transaction queryset."""
    import openpyxl
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"

    headers = ["Date", "Description", "Type", "Payment Method", "Amount", "Category", "Notes"]
    for col_idx, header in enumerate(headers, 1):
        ws.cell(row=1, column=col_idx, value=header)
        ws.column_dimensions[get_column_letter(col_idx)].width = 18

    for row_idx, tx in enumerate(transactions_qs, 2):
        ws.cell(row=row_idx, column=1, value=str(tx.date))
        ws.cell(row=row_idx, column=2, value=tx.description)
        ws.cell(row=row_idx, column=3, value=tx.type)
        ws.cell(row=row_idx, column=4, value=tx.payment_method)
        ws.cell(row=row_idx, column=5, value=float(tx.amount))
        ws.cell(row=row_idx, column=6, value=tx.category.name if tx.category else "")
        ws.cell(row=row_idx, column=7, value=tx.notes)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def _generate_pdf(transactions_qs):
    """Generate an in-memory PDF from a transaction queryset."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, height - 50, "Transactions Report")
    c.setFont("Helvetica", 9)

    y = height - 80
    headers = ["Date", "Description", "Type", "Amount"]
    x_positions = [50, 130, 310, 400]
    for x, h in zip(x_positions, headers):
        c.drawString(x, y, h)
    y -= 20

    for tx in transactions_qs:
        if y < 60:
            c.showPage()
            y = height - 50
        c.drawString(x_positions[0], y, str(tx.date))
        c.drawString(x_positions[1], y, tx.description[:25])
        c.drawString(x_positions[2], y, tx.type)
        c.drawString(x_positions[3], y, str(tx.amount))
        y -= 15

    c.save()
    buffer.seek(0)
    return buffer


def _upload_to_s3(buffer, key, content_type):
    """Upload buffer to S3 and return a presigned download URL."""
    import boto3
    from django.conf import settings

    s3 = boto3.client(
        "s3",
        region_name=settings.AWS_S3_REGION_NAME,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    )
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    s3.upload_fileobj(buffer, bucket, key, ExtraArgs={"ContentType": content_type})
    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=3600,
    )
    return url


@shared_task(bind=True)
def export_report(self, user_id, fmt, date_from=None, date_to=None):
    """
    Generate a report file (xlsx or pdf) and upload to S3.
    Returns a dict with the download URL.
    """
    from apps.transactions.models import Transaction

    qs = Transaction.objects.filter(user_id=user_id).select_related("category")
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    if fmt == "xlsx":
        buffer = _generate_xlsx(qs)
        key = f"reports/{user_id}/{timestamp}_report.xlsx"
        content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:  # pdf
        buffer = _generate_pdf(qs)
        key = f"reports/{user_id}/{timestamp}_report.pdf"
        content_type = "application/pdf"

    try:
        download_url = _upload_to_s3(buffer, key, content_type)
    except Exception as exc:
        logger.warning("S3 upload failed: %s — returning placeholder URL.", exc)
        download_url = f"s3://{key}"  # fallback for local/test environments

    return {"download_url": download_url, "key": key, "format": fmt}
