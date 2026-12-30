import pytest

from digest.storage.vec_client import _sanitize_for_embedding


@pytest.mark.parametrize(
    "phone",
    ["+1 312 205 6452", "(312) 205-6452", "312-205-6452", "312.205.6452", "833-780-5900"],
)
def test_masks_phone_numbers(phone):
    assert _sanitize_for_embedding(f"Media Contact {phone} press@example.com") == (
        "Media Contact [phone] [email]"
    )


@pytest.mark.parametrize(
    "text",
    ["2026-12-30", "v1.2.3", "10.0.0.1", "1,000,000 events", "2,500 TB", "ISO 27001 2022"],
)
def test_leaves_non_phone_numbers_alone(text):
    assert _sanitize_for_embedding(text) == text
