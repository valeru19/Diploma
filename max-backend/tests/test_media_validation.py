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
