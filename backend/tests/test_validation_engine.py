import pytest
from unittest.mock import Mock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.base import Base
from app.models.email.staging import StagingSnapshot
from app.services.email.validation import ValidationEngine, ValidationResult, ValidationSeverity, ValidationCategory, ValidationResultStatus
import tempfile
import os

# Test database setup
@pytest.fixture(scope="function")
def test_db():
    # Create in-memory SQLite database for testing
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    yield db
    db.close()

@pytest.fixture(autouse=True)
def no_network():
    """Keep every test in this module off the internet.

    HEAD requests made through any requests.Session answer 200 unless a test
    patches the engine's own session, and anything that still reaches the
    transport layer fails loudly instead of opening a connection.
    """
    ok_response = Mock(status_code=200)
    with patch("requests.Session.head", Mock(return_value=ok_response)), \
            patch("requests.adapters.HTTPAdapter.send",
                  side_effect=RuntimeError("network access is disabled in tests")):
        yield

@pytest.fixture
def validation_engine():
    return ValidationEngine()

@pytest.fixture
def offline_engine():
    return ValidationEngine(check_reachability=False)

@pytest.fixture
def sample_html():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <title>Test Email</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
    </head>
    <body>
        <h1>Welcome to Our Service</h1>
        <p>This is a test email with <a href="https://example.com">a link</a>.</p>
        <img src="https://example.com/image.jpg" alt="Test image">
        <a href="https://example.com/button">Click Here</a>
    </body>
    </html>
    """

@pytest.fixture
def sample_staging_snapshot(sample_html):
    snapshot = Mock(spec=StagingSnapshot)
    snapshot.html_snapshot = sample_html
    snapshot.subject = "Test Subject"
    return snapshot

def test_validate_html_structure(validation_engine, sample_html):
    """Test HTML structure validation"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(sample_html, 'html.parser')
    
    results = validation_engine._validate_html_structure(soup)
    
    # Should have no errors for valid HTML
    error_results = [r for r in results if r.severity == ValidationSeverity.ERROR and r.status == ValidationResultStatus.FAIL]
    assert len(error_results) == 0

def test_validate_html_missing_title(validation_engine):
    """Test detection of missing title tag"""
    html = """
    <!DOCTYPE html>
    <html>
    <head>
    </head>
    <body>
        <h1>Test</h1>
    </body>
    </html>
    """
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    
    results = validation_engine._validate_html_structure(soup)
    
    # Should have a warning about missing title
    missing_title_results = [r for r in results if r.check_id == "missing_title"]
    assert len(missing_title_results) == 1
    assert missing_title_results[0].severity == ValidationSeverity.WARNING

def test_validate_links(validation_engine, sample_staging_snapshot):
    """Test link validation"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(sample_staging_snapshot.html_snapshot, 'html.parser')
    
    with patch.object(validation_engine.session, 'head') as mock_head:
        mock_head.return_value.status_code = 200
        
        results = validation_engine._validate_links(sample_staging_snapshot, soup)
        
        # Should have no errors for valid links
        error_results = [r for r in results if r.severity == ValidationSeverity.ERROR and r.status == ValidationResultStatus.FAIL]
        assert len(error_results) == 0

def test_validate_links_placeholder(validation_engine, sample_staging_snapshot):
    """Test detection of placeholder links"""
    html = """
    <!DOCTYPE html>
    <html>
    <body>
        <a href="#">Placeholder link</a>
        <a href="http://">Another placeholder</a>
    </body>
    </html>
    """
    
    sample_staging_snapshot.html_snapshot = html
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    
    results = validation_engine._validate_links(sample_staging_snapshot, soup)
    
    # Should have errors for placeholder links
    placeholder_results = [r for r in results if r.check_id == "placeholder_link"]
    assert len(placeholder_results) == 2

def test_validate_images(validation_engine, sample_staging_snapshot):
    """Test image validation"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(sample_staging_snapshot.html_snapshot, 'html.parser')
    
    with patch.object(validation_engine.session, 'head') as mock_head:
        mock_head.return_value.status_code = 200
        
        results = validation_engine._validate_images(sample_staging_snapshot, soup)
        
        # Should have a warning about missing alt text (our sample has alt text)
        missing_alt_results = [r for r in results if r.check_id == "missing_alt_text"]
        assert len(missing_alt_results) == 0  # Our sample has alt text

def test_validate_images_missing_alt(validation_engine):
    """Test detection of missing alt text"""
    html = """
    <!DOCTYPE html>
    <html>
    <body>
        <img src="https://example.com/image.jpg">
    </body>
    </html>
    """
    
    snapshot = Mock(spec=StagingSnapshot)
    snapshot.html_snapshot = html
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    
    results = validation_engine._validate_images(snapshot, soup)
    
    # Should have a warning about missing alt text
    missing_alt_results = [r for r in results if r.check_id == "missing_alt_text"]
    assert len(missing_alt_results) == 1

def test_validate_content_missing_subject(validation_engine):
    """Test detection of missing subject"""
    snapshot = Mock(spec=StagingSnapshot)
    snapshot.subject = ""  # Missing subject
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup("<html><body><h1>Test</h1></body></html>", 'html.parser')
    
    results = validation_engine._validate_content(snapshot, soup)
    
    # Should have an error about missing subject
    missing_subject_results = [r for r in results if r.check_id == "missing_subject"]
    assert len(missing_subject_results) == 1
    assert missing_subject_results[0].severity == ValidationSeverity.ERROR

def test_validate_content_placeholder_text(validation_engine):
    """Test detection of placeholder text"""
    html = """
    <!DOCTYPE html>
    <html>
    <body>
        <p>Lorem ipsum dolor sit amet</p>
        <p>This is placeholder text for testing</p>
    </body>
    </html>
    """
    
    snapshot = Mock(spec=StagingSnapshot)
    snapshot.subject = "Test Subject"
    snapshot.html_snapshot = html
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    
    results = validation_engine._validate_content(snapshot, soup)
    
    # Should have warnings about placeholder text
    placeholder_results = [r for r in results if r.check_id == "placeholder_text_detected"]
    assert len(placeholder_results) > 0

def test_is_valid_url(validation_engine):
    """Test URL validation"""
    assert validation_engine._is_valid_url("https://example.com") == True
    assert validation_engine._is_valid_url("http://example.com/path") == True
    assert validation_engine._is_valid_url("https://example.com?param=value") == True
    assert validation_engine._is_valid_url("invalid-url") == False
    assert validation_engine._is_valid_url("") == False

def test_is_safe_url(validation_engine):
    """Test safe URL checking"""
    assert validation_engine._is_safe_url("https://example.com") == True
    assert validation_engine._is_safe_url("http://localhost") == False
    assert validation_engine._is_safe_url("http://127.0.0.1") == False
    assert validation_engine._is_safe_url("http://10.0.0.1") == False
    assert validation_engine._is_safe_url("http://192.168.1.1") == False

def test_calculate_score_no_results(validation_engine):
    """Test score calculation with no results"""
    results = []
    score = validation_engine._calculate_score(results)
    assert score == 100

def test_calculate_score_with_errors(validation_engine):
    """Test score calculation with errors"""
    results = [
        ValidationResult(
            check_id="test1",
            category=ValidationCategory.HTML,
            severity=ValidationSeverity.ERROR,
            status=ValidationResultStatus.FAIL,
            description="Test error"
        )
    ]
    score = validation_engine._calculate_score(results)
    assert 0 <= score < 100  # Score should be reduced due to error


# ---------------------------------------------------------------------------
# Deliverability and compliance checks
# ---------------------------------------------------------------------------
from bs4 import BeautifulSoup

NEW_CHECK_IDS = {
    "missing_unsubscribe_link",
    "gmail_clipping",
    "gmail_clipping_near_limit",
    "missing_physical_address",
    "low_text_to_image_ratio",
    "url_shortener_link",
}

LONG_TEXT = "<p>" + "Our spring collection is here, with new styles for every day of the week. " * 10 + "</p>"
GOOD_FOOTER = (
    '<p>Acme Inc, 123 Main Street, Springfield, IL 62701</p>'
    '<p><a href="https://acme.io/unsubscribe?u=1">Unsubscribe</a></p>'
)


def make_snapshot(body, subject="Spring sale"):
    snapshot = Mock(spec=StagingSnapshot)
    snapshot.html_snapshot = (
        "<!DOCTYPE html><html lang=\"en\"><head><title>Spring sale</title>"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"></head>"
        f"<body>{body}</body></html>"
    )
    snapshot.subject = subject
    return snapshot


def soup_of(body):
    return BeautifulSoup(make_snapshot(body).html_snapshot, "html.parser")


def results_for(engine, check_id, body):
    results, _ = engine.validate_staging_snapshot(make_snapshot(body))
    return [r for r in results if r.check_id == check_id]


def test_well_formed_email_passes_all_new_checks(offline_engine):
    body = (
        "<h1>Spring is here</h1>" + LONG_TEXT
        + '<img src="https://acme.io/hero.jpg" alt="Spring collection">'
        + '<p><a href="https://acme.io/shop">Shop the spring collection</a></p>'
        + GOOD_FOOTER
    )
    results, score = offline_engine.validate_staging_snapshot(make_snapshot(body))
    assert NEW_CHECK_IDS.isdisjoint(r.check_id for r in results)


# --- Network access --------------------------------------------------------

def test_reachability_check_is_on_by_default(validation_engine):
    assert validation_engine.check_reachability is True
    soup = soup_of('<a href="https://acme.io/missing-page">Our catalogue</a>')
    with patch.object(validation_engine.session, "head") as mock_head:
        mock_head.return_value.status_code = 404
        results = validation_engine._validate_links(Mock(spec=StagingSnapshot), soup)

    mock_head.assert_called_once()
    assert mock_head.call_args.kwargs["timeout"] == validation_engine.request_timeout
    assert [r.check_id for r in results] == ["unreachable_link"]


def test_reachability_check_can_be_disabled(offline_engine):
    body = (
        '<a href="https://acme.io/missing-page">Our catalogue</a>'
        '<img src="https://acme.io/missing.jpg" alt="Hero">'
    )
    with patch.object(offline_engine.session, "head") as mock_head:
        mock_head.return_value.status_code = 404
        results, _ = offline_engine.validate_staging_snapshot(make_snapshot(body))

    mock_head.assert_not_called()
    ids = {r.check_id for r in results}
    assert not ids & {"unreachable_link", "unreachable_image", "link_check_error", "image_check_error"}


# --- Unsubscribe link ------------------------------------------------------

@pytest.mark.parametrize("footer", [
    '<a href="https://acme.io/unsubscribe?u=42">Manage preferences</a>',
    '<a href="https://acme.io/prefs">Unsubscribe</a>',
    '<a href="https://acme.io/prefs">Opt out of these emails</a>',
    '<a href="https://acme.io/prefs">opt-out</a>',
    '<a href="mailto:list@acme.io?subject=UNSUBSCRIBE">Email us</a>',
    '<p>Don\'t want these? *|UNSUB|*</p>',
    '<p>Don\'t want these? [unsubscribe]</p>',
    '<p>Stop emails: {{ unsubscribe_url }}</p>',
    '<a href="<%asm_group_unsubscribe_raw_url%>">Stop</a>',
])
def test_unsubscribe_link_present(offline_engine, footer):
    soup = soup_of(LONG_TEXT + footer)
    assert offline_engine._validate_unsubscribe_link(soup, str(soup)) == []


def test_unsubscribe_link_missing(offline_engine):
    body = LONG_TEXT + '<p><a href="https://acme.io/shop">Shop now</a></p><p>123 Main Street, Springfield, IL 62701</p>'
    missing = results_for(offline_engine, "missing_unsubscribe_link", body)

    assert len(missing) == 1
    assert missing[0].severity == ValidationSeverity.ERROR
    assert missing[0].category == ValidationCategory.CONTENT
    assert missing[0].status == ValidationResultStatus.FAIL


def test_unsubscribe_word_outside_a_link_does_not_count(offline_engine):
    soup = soup_of(LONG_TEXT + "<p>Reply with unsubscribe in the subject.</p>")
    results = offline_engine._validate_unsubscribe_link(soup, str(soup))
    assert [r.check_id for r in results] == ["missing_unsubscribe_link"]


# --- Gmail clipping --------------------------------------------------------

def test_gmail_clipping_small_email(offline_engine):
    assert offline_engine._validate_gmail_clipping("<p>" + "a" * 10_000 + "</p>") == []


def test_gmail_clipping_near_limit(offline_engine):
    results = offline_engine._validate_gmail_clipping("a" * (95 * 1024))
    assert [r.check_id for r in results] == ["gmail_clipping_near_limit"]
    assert results[0].severity == ValidationSeverity.INFORMATION
    assert "close to" in results[0].description


def test_gmail_clipping_over_limit(offline_engine):
    results = offline_engine._validate_gmail_clipping("a" * (103 * 1024))
    assert [r.check_id for r in results] == ["gmail_clipping"]
    assert results[0].severity == ValidationSeverity.WARNING
    assert results[0].category == ValidationCategory.HTML


def test_gmail_clipping_exactly_at_limit_is_not_clipped(offline_engine):
    results = offline_engine._validate_gmail_clipping("a" * (102 * 1024))
    assert [r.check_id for r in results] == ["gmail_clipping_near_limit"]


def test_gmail_clipping_counts_utf8_bytes_not_characters(offline_engine):
    html = "é" * (52 * 1024)  # 52K characters, 104 KB in UTF-8
    results = offline_engine._validate_gmail_clipping(html)
    assert [r.check_id for r in results] == ["gmail_clipping"]


def test_gmail_clipping_runs_in_full_validation(offline_engine):
    padding = "<!-- " + "x" * (103 * 1024) + " -->"
    clipped = results_for(offline_engine, "gmail_clipping", LONG_TEXT + GOOD_FOOTER + padding)
    assert len(clipped) == 1


# --- Physical address ------------------------------------------------------

@pytest.mark.parametrize("address", [
    "Acme Inc, 123 Main Street, Springfield, IL 62701",
    "Acme Inc, 500 Market St, Suite 200",
    "PO Box 4521, Austin",
    "1 Infinite Loop, Cupertino, CA 95014",
    "Acme Ltd, London SW1A 2AA",
    "Acme Canada, Ottawa ON K1A 0B1",
    "Plot 12, Hitech City, Hyderabad, Telangana 500081",
    "Acme GmbH, Friedrichstraße 43, 10117 Berlin",
])
def test_physical_address_detected(offline_engine, address):
    soup = soup_of(LONG_TEXT + f'<div class="footer"><p>{address}</p></div>')
    assert offline_engine._validate_physical_address(soup) == []


def test_physical_address_missing(offline_engine):
    body = LONG_TEXT + '<p>&copy; 2026 Acme. All rights reserved.</p><p><a href="https://acme.io/unsubscribe">Unsubscribe</a></p>'
    missing = results_for(offline_engine, "missing_physical_address", body)

    assert len(missing) == 1
    assert missing[0].severity == ValidationSeverity.WARNING
    assert "heuristic" in missing[0].description.lower()


def test_physical_address_in_comment_is_not_visible(offline_engine):
    soup = soup_of(LONG_TEXT + "<!-- 123 Main Street, Springfield, IL 62701 -->")
    results = offline_engine._validate_physical_address(soup)
    assert [r.check_id for r in results] == ["missing_physical_address"]


# --- Image to text ratio ---------------------------------------------------

def test_image_ratio_text_rich_email(offline_engine):
    soup = soup_of(LONG_TEXT + '<img src="https://acme.io/hero.jpg" alt="Hero">')
    assert offline_engine._validate_image_text_ratio(soup) == []


def test_image_ratio_no_images(offline_engine):
    soup = soup_of("<p>Short note.</p>")
    assert offline_engine._validate_image_text_ratio(soup) == []


def test_image_ratio_single_banner_with_little_text(offline_engine):
    body = '<img src="https://acme.io/sale.jpg" alt="50% off everything"><p>Shop now</p>'
    results = results_for(offline_engine, "low_text_to_image_ratio", body)

    assert len(results) == 1
    assert results[0].severity == ValidationSeverity.WARNING
    assert results[0].category == ValidationCategory.IMAGE


def test_image_ratio_mostly_image_blocks(offline_engine):
    images = "".join(f'<img src="https://acme.io/p{i}.jpg" alt="Product {i}">' for i in range(4))
    soup = soup_of(LONG_TEXT + images)  # enough text, but 4 of 5 blocks are images
    results = offline_engine._validate_image_text_ratio(soup)
    assert [r.check_id for r in results] == ["low_text_to_image_ratio"]


def test_image_ratio_ignores_tracking_pixels(offline_engine):
    soup = soup_of('<p>Short note.</p><img src="https://acme.io/open.gif" width="1" height="1" alt="">')
    assert offline_engine._validate_image_text_ratio(soup) == []


# --- URL shorteners --------------------------------------------------------

@pytest.mark.parametrize("url", [
    "https://bit.ly/3abcDEF",
    "https://tinyurl.com/y7xyz",
    "https://t.co/AbC123",
    "https://goo.gl/maps/xyz",
    "http://ow.ly/abc",
    "https://is.gd/xyz",
    "https://buff.ly/2xyz",
    "https://www.bit.ly/3abc",
    "https://BIT.LY/3abc",
])
def test_url_shortener_detected(offline_engine, url):
    results = offline_engine._validate_url_shorteners(soup_of(f'<a href="{url}">Spring sale</a>'))
    assert [r.check_id for r in results] == ["url_shortener_link"]
    assert results[0].severity == ValidationSeverity.WARNING
    assert results[0].category == ValidationCategory.LINK


@pytest.mark.parametrize("url", [
    "https://acme.io/spring",
    "https://acme.io/t.co/page",
    "https://notbit.ly.example.org/x",
    "https://t.com/x",
    "mailto:hello@bit.ly",
])
def test_url_shortener_not_flagged(offline_engine, url):
    assert offline_engine._validate_url_shorteners(soup_of(f'<a href="{url}">Spring sale</a>')) == []


def test_url_shortener_reported_once_per_url(offline_engine):
    body = LONG_TEXT + GOOD_FOOTER + '<a href="https://bit.ly/x">One</a><a href="https://bit.ly/x">Two</a><a href="https://bit.ly/y">Three</a>'
    results = results_for(offline_engine, "url_shortener_link", body)
    assert len(results) == 2


if __name__ == "__main__":
    pytest.main([__file__])
