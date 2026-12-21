import pytest
from pydantic import ValidationError

from url_shortener.codes import ALPHABET, generate_short_code
from url_shortener.schemas import URLRequest


def test_generated_code_uses_six_base62_characters():
    code = generate_short_code()
    assert len(code) == 6
    assert set(code) <= set(ALPHABET)


@pytest.mark.parametrize("alias", ["ab", "a/b", "x" * 33])
def test_rejects_invalid_alias(alias):
    with pytest.raises(ValidationError):
        URLRequest(url="https://example.com", alias=alias)
