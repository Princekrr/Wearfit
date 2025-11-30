"""
Tests for LinkGenerator component.

Basic tests to verify link generation functionality, query building,
and retailer search handling.
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from enrichment.sources.link_generator import LinkGenerator, PurchaseLink
from enrichment.enrichment_config import Retailer


@pytest.fixture
def amazon_retailer():
    """Create a mock Amazon retailer configuration."""
    return Retailer(
        name="amazon",
        enabled=True,
        base_url="https://www.amazon.in",
        affiliate_tag="test-tag-21"
    )


@pytest.fixture
def flipkart_retailer():
    """Create a mock Flipkart retailer configuration."""
    return Retailer(
        name="flipkart",
        enabled=True,
        base_url="https://www.flipkart.com",
        affiliate_tag="test-affid"
    )


@pytest.fixture
def link_generator(amazon_retailer, flipkart_retailer):
    """Create a LinkGenerator instance with test configuration."""
    return LinkGenerator([amazon_retailer, flipkart_retailer], timeout=5)


def test_build_search_query(link_generator):
    """Test search query building."""
    query = link_generator._build_search_query("Fitbit Charge 5", "Fitbit")
    assert "Fitbit" in query
    assert "Fitbit Charge 5" in query


def test_max_links_limit(link_generator):
    """Test that max_links is set to 3."""
    assert link_generator.max_links == 3


def test_extract_amazon_product_with_valid_data(link_generator, amazon_retailer):
    """Test Amazon product extraction with valid search results."""
    from bs4 import BeautifulSoup
    
    html = """
    <div data-component-type="s-search-result">
        <a class="a-link-normal s-no-outline" href="/dp/B08TESTID">Product Link</a>
        <span class="a-price-whole">5,999</span>
    </div>
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    result = link_generator._extract_amazon_product(soup, amazon_retailer)
    
    assert result is not None
    assert result['link'] == '/dp/B08TESTID'
    assert result['price'] == 5999.0
    assert result['availability'] is True


def test_extract_amazon_product_unavailable(link_generator, amazon_retailer):
    """Test Amazon product extraction with unavailable product."""
    from bs4 import BeautifulSoup
    
    html = """
    <div data-component-type="s-search-result">
        <a class="a-link-normal s-no-outline" href="/dp/B08TESTID">Product Link</a>
        <span>Currently unavailable</span>
    </div>
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    result = link_generator._extract_amazon_product(soup, amazon_retailer)
    
    assert result is not None
    assert result['availability'] is False


def test_extract_amazon_product_no_results(link_generator, amazon_retailer):
    """Test Amazon product extraction with no results."""
    from bs4 import BeautifulSoup
    
    html = "<div>No results found</div>"
    soup = BeautifulSoup(html, 'html.parser')
    
    result = link_generator._extract_amazon_product(soup, amazon_retailer)
    
    # Should return None when no products found
    assert result is None


def test_extract_flipkart_product_with_valid_data(link_generator, flipkart_retailer):
    """Test Flipkart product extraction with valid search results."""
    from bs4 import BeautifulSoup
    
    html = """
    <div>
        <a href="/p/product-name?pid=TESTPID123">Product Link</a>
        <div>₹6,999</div>
    </div>
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    result = link_generator._extract_flipkart_product(soup, flipkart_retailer)
    
    assert result is not None
    assert '/p/' in result['link']
    assert 'pid=' in result['link']


def test_extract_flipkart_product_no_results(link_generator, flipkart_retailer):
    """Test Flipkart product extraction with no results."""
    from bs4 import BeautifulSoup
    
    html = "<div>No results found</div>"
    soup = BeautifulSoup(html, 'html.parser')
    
    result = link_generator._extract_flipkart_product(soup, flipkart_retailer)
    
    # Should return None when no products found
    assert result is None


@pytest.mark.asyncio
async def test_generate_links_returns_empty_on_failure(amazon_retailer):
    """Test that generate_links returns empty list when all retailers fail."""
    # Create retailer with invalid base URL
    invalid_retailer = Retailer(
        name="unknown",
        enabled=True,
        base_url="https://invalid.example.com"
    )
    
    generator = LinkGenerator([invalid_retailer], timeout=5)
    result = await generator.generate_links("Test Product", "Test Brand")
    
    assert isinstance(result, list)
    assert len(result) == 0


@pytest.mark.asyncio
async def test_generate_links_limits_to_max_links(amazon_retailer, flipkart_retailer):
    """Test that generate_links limits results to max_links (3)."""
    # Create 4 retailers
    retailers = [
        Retailer(name="amazon", enabled=True, base_url="https://www.amazon.in"),
        Retailer(name="flipkart", enabled=True, base_url="https://www.flipkart.com"),
        Retailer(name="amazon", enabled=True, base_url="https://www.amazon.com"),
        Retailer(name="flipkart", enabled=True, base_url="https://www.flipkart.com"),
    ]
    
    generator = LinkGenerator(retailers, timeout=5)
    
    # Mock successful responses for all retailers
    with patch.object(generator, '_search_retailer', new_callable=AsyncMock) as mock_search:
        mock_search.return_value = PurchaseLink(
            retailer='test',
            url='https://example.com/product',
            price=5999.0,
            currency='INR',
            availability=True
        )
        
        result = await generator.generate_links("Test Product", "Test Brand")
        
        # Should return at most 3 links
        assert len(result) <= 3


@pytest.mark.asyncio
async def test_search_retailer_timeout_handling(amazon_retailer):
    """Test that search_retailer handles timeouts gracefully."""
    generator = LinkGenerator([amazon_retailer], timeout=0.001)  # Very short timeout
    
    with patch('aiohttp.ClientSession.get') as mock_get:
        # Simulate a slow response
        async def slow_response(*args, **kwargs):
            await asyncio.sleep(1)
            return AsyncMock()
        
        mock_get.return_value.__aenter__.return_value.text = slow_response
        
        result = await generator._search_retailer(amazon_retailer, "Test Product")
        
        # Should return None after timeout
        assert result is None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
