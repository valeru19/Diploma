import pytest

from app.storage.media_validation import MediaValidationError, sniff_mime_type, validate_uploaded_file


def test_sniff_jpeg() -> None:
    assert sniff_mime_type(b"\xff\xd8\xff\xe0") == "image/jpeg"


def test_validate_jpeg_upload() -> None:
    header = b"\xff\xd8\xff\xe0\x00" + b"\x00" * 59
    meta = validate_uploaded_file(
        original_filename="photo.jpg",
        header=header,
        total_bytes=1024,
        image_max_bytes=10_000_000,
        video_max_bytes=50_000_000,
        audio_max_bytes=20_000_000,
        file_max_bytes=20_000_000,
    )
    assert meta.max_upload_type == "image"
    assert meta.mime_type == "image/jpeg"


def test_validate_webp_upload() -> None:
    header = b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 52
    meta = validate_uploaded_file(
        original_filename="photo.webp",
        header=header,
        total_bytes=2048,
        image_max_bytes=10_000_000,
        video_max_bytes=50_000_000,
        audio_max_bytes=20_000_000,
        file_max_bytes=20_000_000,
    )
    assert meta.max_upload_type == "image"
    assert meta.mime_type == "image/webp"
    assert meta.extension == ".webp"


def test_validate_pdf_upload() -> None:
    header = b"%PDF-1.4\n" + b"\x00" * 55
    meta = validate_uploaded_file(
        original_filename="doc.pdf",
        header=header,
        total_bytes=4096,
        image_max_bytes=10_000_000,
        video_max_bytes=50_000_000,
        audio_max_bytes=20_000_000,
        file_max_bytes=20_000_000,
    )
    assert meta.max_upload_type == "file"
    assert meta.mime_type == "application/pdf"
    assert meta.extension == ".pdf"


def test_rejects_fake_pdf_extension() -> None:
    header = b"not a pdf" + b"\x00" * 55
    with pytest.raises(MediaValidationError, match="PDF"):
        validate_uploaded_file(
            original_filename="fake.pdf",
            header=header,
            total_bytes=100,
            image_max_bytes=10_000_000,
            video_max_bytes=50_000_000,
            audio_max_bytes=20_000_000,
            file_max_bytes=20_000_000,
        )


def test_rejects_unknown_extension_russian_message() -> None:
    with pytest.raises(MediaValidationError, match="не поддерживается"):
        from app.storage.media_validation import validate_extension

        validate_extension(".xyz")


def test_rejects_content_not_matching_image_extension() -> None:
    """Расширение .jpg при содержимом PDF должно отклоняться по magic bytes."""
    header = b"%PDF-1.4" + b"\x00" * 56
    with pytest.raises(MediaValidationError):
        validate_uploaded_file(
            original_filename="fake.jpg",
            header=header,
            total_bytes=100,
            image_max_bytes=10_000_000,
            video_max_bytes=50_000_000,
            audio_max_bytes=20_000_000,
            file_max_bytes=20_000_000,
        )
