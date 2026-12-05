# V08 adaptation (w3lib-291): the fix (#293) extended one test function, tests/test_encoding.py::TestRequestEncoding::
# test_http_encoding_header, with asserts for two defects: the regression from #291 (anything after the charset drops it)
# and a pre-existing quoted-string bug (a charset inside another parameter's quoted value). The asserts below are the
# fix's "anything follows the charset" asserts, header and expected value copied verbatim, one parametrization each so the
# result of every assert is visible on its own. Nothing else from the fix's test is here.
import pytest

from w3lib.encoding import http_content_type_encoding


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        pytest.param("text/html;charset=utf-8, text/html", "utf-8", id="comma"),
        pytest.param('text/html; charset="utf-8", text/html', "utf-8", id="quoted-comma"),
        pytest.param("Content-Type: text/html; charset=utf-8\r\n", "utf-8", id="crlf"),
        pytest.param("text/html; charset=utf-8, text/plain; charset=utf-16", "utf-8", id="comma-two-essences"),
    ],
)
def test_charset_followed_by_more(header: str, expected: str) -> None:
    assert http_content_type_encoding(header) == expected
