"""Secure file validation utilities for uploaded documents."""

import os
from django.conf import settings
from django.core.exceptions import ValidationError


MAGIC_SIGNATURES = {
    '.pdf': (b'%PDF-',),
    '.jpg': (b'\xff\xd8\xff',),
    '.jpeg': (b'\xff\xd8\xff',),
    '.png': (b'\x89PNG\r\n\x1a\n',),
}


def validate_document_file(uploaded_file) -> None:
    """Validate uploaded file extension, size, and file magic bytes."""
    if not uploaded_file:
        return

    max_size = getattr(settings, 'MAX_UPLOAD_SIZE_BYTES', 5 * 1024 * 1024)
    allowed_exts = getattr(settings, 'ALLOWED_UPLOAD_EXTENSIONS', ['.pdf', '.jpg', '.jpeg', '.png'])

    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in allowed_exts:
        raise ValidationError(
            f"Unsupported file type '{ext}'. Allowed formats: PDF, JPG, JPEG, PNG."
        )

    if uploaded_file.size > max_size:
        max_mb = max_size / (1024 * 1024)
        raise ValidationError(
            f"File size exceeds the {max_mb:.0f} MB limit."
        )

    if uploaded_file.size == 0:
        raise ValidationError("Uploaded file cannot be empty.")

    # Verify magic bytes without consuming stream permanently
    was_closed = getattr(uploaded_file, 'closed', False)
    pos = 0
    if not was_closed and hasattr(uploaded_file, 'tell'):
        pos = uploaded_file.tell()
    header = uploaded_file.read(16)
    if was_closed and hasattr(uploaded_file, 'close'):
        uploaded_file.close()
    elif hasattr(uploaded_file, 'seek'):
        uploaded_file.seek(pos)

    expected_signatures = MAGIC_SIGNATURES.get(ext, ())
    if expected_signatures and not any(header.startswith(sig) for sig in expected_signatures):
        raise ValidationError(
            f"File content does not match the '{ext}' format. Please upload a valid PDF, JPG, or PNG file."
        )
