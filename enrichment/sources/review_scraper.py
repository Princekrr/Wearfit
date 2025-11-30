"""
Review scraper for product enrichment.

Aggregates product reviews from multiple e-commerce websites (Amazon, Flipkart)
with score normalization and error handling.
"""

import asyncio
import aiohttp
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from bs4 import BeautifulSoup
from enrichment.enrichment_config import ReviewSource

# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class ReviewData:
    """Review data from a single source."""
    source: str
    score: float  # normalized to 0-10
    count: int
    summary: str
    url: str


@dataclass
class ReviewAggregation:
    """Aggregated review data from multiple sources."""
    reviews: List[ReviewData]
    average_score: float
    total_count: int


class ReviewScraper:
    """
    Aggregates product reviews from configured review sources.
    
    Supports web scraping from Amazon, Flipkart, and other e-commerce sites
    with automatic score normalization and graceful error handling.
    """
    
    def __init__(self, review_sources: List[ReviewSource], timeout: int = 5):
        """
        Initialize review scraper with configured sources.
        
        Args:
            review_sources: List of enabled review source configurations
            timeout: Timeout in seconds for scraping requests (default: 5)
        """
        self.review_sources = review_sources
        self.timeout = timeout
        
        logger.info(f"ReviewScraper initialized with {len(review_sources)} sources, timeout={timeout}s")
    
    async def fetch_reviews(
        self, 
        product_name: str, 
        brand: str
    ) -> ReviewAggregation:
        """
        Fetch and aggregate reviews from all configured sources.
        
        Fetches reviews in parallel from all enabled sources, normalizes
        scores to 0-10 scale, and aggregates the results.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            ReviewAggregation with normalized scores and aggregated data
        """
        search_query = self._build_search_query(product_name, brand)
        logger.debug(f"Fetching reviews for query: {search_query}")
        
        # Fetch from all sources in parallel
        tasks = []
        for source in self.review_sources:
            if source.enabled:
                tasks.append(self._fetch_from_source(source, search_query))
        
        # Wait for all tasks with timeout
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out None results and exceptions
        reviews = []
        for result in results:
            if isinstance(result, ReviewData):
                reviews.append(result)
                logger.debug(f"Review fetched from {result.source}: score={result.score:.1f}, count={result.count}")
            elif isinstance(result, Exception):
                logger.error(f"Error fetching review: {result}", exc_info=True)
        
        # Calculate aggregated metrics
        if reviews:
            average_score = sum(r.score for r in reviews) / len(reviews)
            total_count = sum(r.count for r in reviews)
            logger.info(f"Reviews aggregated: {len(reviews)} sources, avg={average_score:.1f}, total={total_count}")
        else:
            average_score = 0.0
            total_count = 0
            logger.warning(f"No reviews found for {search_query}")
        
        return ReviewAggregation(
            reviews=reviews,
            average_score=average_score,
            total_count=total_count
        )
    
    def _build_search_query(self, product_name: str, brand: str) -> str:
        """
        Build search query for product reviews.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            Search query string
        """
        return f"{brand} {product_name}".strip()
    
    async def _fetch_from_source(
        self, 
        source: ReviewSource, 
        query: str
    ) -> Optional[ReviewData]:
        """
        Fetch reviews from a single source.
        
        Args:
            source: Review source configuration
            query: Search query string
            
        Returns:
            ReviewData if successful, None otherwise
        """
        try:
            if source.name == "amazon":
                return await self._fetch_from_amazon(source, query)
            elif source.name == "flipkart":
                return await self._fetch_from_flipkart(source, query)
            else:
                print(f"Unknown review source: {source.name}")
                return None
        
        except asyncio.TimeoutError:
            print(f"Timeout fetching reviews from {source.name} for {query}")
            return None
        except Exception as e:
            print(f"Error fetching reviews from {source.name}: {e}")
            return None
    
    async def _fetch_from_amazon(
        self, 
        source: ReviewSource, 
        query: str
    ) -> Optional[ReviewData]:
        """
        Fetch reviews from Amazon.
        
        Args:
            source: Amazon review source configuration
            query: Search query string
            
        Returns:
            ReviewData if successful, None otherwise
        """
        # Build search URL
        search_url = f"{source.base_url}/s"
        params = {'k': query, 'i': 'electronics'}
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with asyncio.timeout(self.timeout):
                    # Search for product
                    async with session.get(search_url, params=params, headers=headers) as response:
                        if response.status != 200:
                            print(f"Amazon search returned status {response.status}")
                            return None
                        
                        html = await response.text()
                        soup = BeautifulSoup(html, 'html.parser')
                        
                        # Find first product result
                        product_link = self._extract_amazon_product_link(soup)
                        if not product_link:
                            print(f"No Amazon product found for {query}")
                            return None
                        
                        # Fetch product page for reviews
                        product_url = f"{source.base_url}{product_link}"
                        async with session.get(product_url, headers=headers) as prod_response:
                            if prod_response.status != 200:
                                return None
                            
                            prod_html = await prod_response.text()
                            prod_soup = BeautifulSoup(prod_html, 'html.parser')
                            
                            # Extract review data
                            review_data = self._extract_amazon_reviews(prod_soup, source)
                            
                            if review_data:
                                review_data['url'] = product_url
                                
                                # Normalize score to 0-10 scale
                                normalized_score = self._normalize_score(
                                    review_data['score'], 
                                    source.max_score
                                )
                                
                                return ReviewData(
                                    source='amazon',
                                    score=normalized_score,
                                    count=review_data['count'],
                                    summary=review_data['summary'],
                                    url=product_url
                                )
        
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            print(f"Error in Amazon review fetch: {e}")
            return None
        
        return None
    
    async def _fetch_from_flipkart(
        self, 
        source: ReviewSource, 
        query: str
    ) -> Optional[ReviewData]:
        """
        Fetch reviews from Flipkart.
        
        Args:
            source: Flipkart review source configuration
            query: Search query string
            
        Returns:
            ReviewData if successful, None otherwise
        """
        # Build search URL
        search_url = f"{source.base_url}/search"
        params = {'q': query}
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with asyncio.timeout(self.timeout):
                    # Search for product
                    async with session.get(search_url, params=params, headers=headers) as response:
                        if response.status != 200:
                            print(f"Flipkart search returned status {response.status}")
                            return None
                        
                        html = await response.text()
                        soup = BeautifulSoup(html, 'html.parser')
                        
                        # Find first product result
                        product_link = self._extract_flipkart_product_link(soup)
                        if not product_link:
                            print(f"No Flipkart product found for {query}")
                            return None
                        
                        # Fetch product page for reviews
                        product_url = f"{source.base_url}{product_link}"
                        async with session.get(product_url, headers=headers) as prod_response:
                            if prod_response.status != 200:
                                return None
                            
                            prod_html = await prod_response.text()
                            prod_soup = BeautifulSoup(prod_html, 'html.parser')
                            
                            # Extract review data
                            review_data = self._extract_flipkart_reviews(prod_soup, source)
                            
                            if review_data:
                                review_data['url'] = product_url
                                
                                # Normalize score to 0-10 scale
                                normalized_score = self._normalize_score(
                                    review_data['score'], 
                                    source.max_score
                                )
                                
                                return ReviewData(
                                    source='flipkart',
                                    score=normalized_score,
                                    count=review_data['count'],
                                    summary=review_data['summary'],
                                    url=product_url
                                )
        
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            print(f"Error in Flipkart review fetch: {e}")
            return None
        
        return None
    
    def _extract_amazon_product_link(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Extract product link from Amazon search results.
        
        Args:
            soup: BeautifulSoup object of search results page
            
        Returns:
            Product link path, or None if not found
        """
        # Look for product links in search results
        # Amazon uses data-component-type="s-search-result"
        product_divs = soup.find_all('div', {'data-component-type': 's-search-result'}, limit=5)
        
        for div in product_divs:
            # Check if this is actually a wearable/smartwatch product
            title_elem = div.find('h2')
            if title_elem:
                title_text = title_elem.text.lower()
                # Skip if it's clearly not a wearable device
                if any(word in title_text for word in ['case', 'charger', 'strap', 'cable', 'screen protector']):
                    continue
            
            link = div.find('a', {'class': 'a-link-normal s-no-outline'})
            if link and link.get('href'):
                return link['href']
            
            # Try alternative link selector
            link = div.find('a', {'class': 'a-link-normal s-underline-text'})
            if link and link.get('href'):
                return link['href']
        
        # Fallback: look for any product link
        links = soup.find_all('a', href=True, limit=20)
        for link in links:
            href = link['href']
            if '/dp/' in href or '/gp/product/' in href:
                # Check if link text suggests it's a main product
                link_text = link.text.lower() if link.text else ''
                if link_text and not any(word in link_text for word in ['case', 'charger', 'strap']):
                    return href
        
        return None
    
    def _extract_flipkart_product_link(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Extract product link from Flipkart search results.
        
        Args:
            soup: BeautifulSoup object of search results page
            
        Returns:
            Product link path, or None if not found
        """
        # Look for product links in search results
        links = soup.find_all('a', href=True, limit=20)
        
        for link in links:
            href = link['href']
            # Flipkart product links contain /p/
            if '/p/' in href and 'pid=' in href:
                # Check if link text suggests it's a main product (not accessory)
                link_text = link.text.lower() if link.text else ''
                parent_text = link.parent.text.lower() if link.parent else ''
                combined_text = link_text + ' ' + parent_text
                
                # Skip accessories
                if any(word in combined_text for word in ['case', 'charger', 'strap', 'cable', 'screen guard']):
                    continue
                
                return href
        
        return None
    
    def _extract_amazon_reviews(
        self, 
        soup: BeautifulSoup, 
        source: ReviewSource
    ) -> Optional[Dict[str, Any]]:
        """
        Extract review data from Amazon product page.
        
        Args:
            soup: BeautifulSoup object of product page
            source: Review source configuration
            
        Returns:
            Dictionary with score, count, and summary, or None if not found
        """
        try:
            # Extract rating (e.g., "4.5 out of 5 stars")
            rating_elem = soup.find('span', {'class': 'a-icon-alt'})
            if not rating_elem:
                return None
            
            rating_text = rating_elem.text.strip()
            # Parse "4.5 out of 5 stars" format
            score = float(rating_text.split()[0])
            
            # Extract review count
            count_elem = soup.find('span', {'id': 'acrCustomerReviewText'})
            count = 0
            if count_elem:
                count_text = count_elem.text.strip()
                # Parse "1,234 ratings" format
                count = int(count_text.split()[0].replace(',', ''))
            
            # Extract review summary (first few reviews)
            summary_parts = []
            review_divs = soup.find_all('div', {'data-hook': 'review'}, limit=3)
            for review_div in review_divs:
                review_text = review_div.find('span', {'data-hook': 'review-body'})
                if review_text:
                    text = review_text.text.strip()
                    # Take first sentence or first 100 chars
                    if '.' in text:
                        text = text.split('.')[0] + '.'
                    else:
                        text = text[:100] + '...' if len(text) > 100 else text
                    summary_parts.append(text)
            
            summary = ' '.join(summary_parts) if summary_parts else "No review summary available"
            
            return {
                'score': score,
                'count': count,
                'summary': summary
            }
        
        except (ValueError, AttributeError, IndexError) as e:
            print(f"Error parsing Amazon reviews: {e}")
            return None
    
    def _extract_flipkart_reviews(
        self, 
        soup: BeautifulSoup, 
        source: ReviewSource
    ) -> Optional[Dict[str, Any]]:
        """
        Extract review data from Flipkart product page.
        
        Args:
            soup: BeautifulSoup object of product page
            source: Review source configuration
            
        Returns:
            Dictionary with score, count, and summary, or None if not found
        """
        try:
            # Extract rating (Flipkart shows rating in a div)
            rating_elem = soup.find('div', {'class': lambda x: x and 'gUuXy' in x})
            if not rating_elem:
                # Try alternative selector
                rating_elem = soup.find('div', text=lambda x: x and '★' in str(x))
            
            if not rating_elem:
                return None
            
            rating_text = rating_elem.text.strip()
            # Parse rating (e.g., "4.5★")
            score = float(rating_text.replace('★', '').strip())
            
            # Extract review count
            count_elem = soup.find('span', text=lambda x: x and 'Ratings' in str(x))
            count = 0
            if count_elem:
                count_text = count_elem.text.strip()
                # Parse "1,234 Ratings" format
                count = int(count_text.split()[0].replace(',', ''))
            
            # Extract review summary
            summary_parts = []
            review_divs = soup.find_all('div', {'class': lambda x: x and 'review' in str(x).lower()}, limit=3)
            for review_div in review_divs:
                review_text = review_div.find('div', {'class': lambda x: x and 't-ZTKy' in str(x)})
                if review_text:
                    text = review_text.text.strip()
                    # Take first sentence or first 100 chars
                    if '.' in text:
                        text = text.split('.')[0] + '.'
                    else:
                        text = text[:100] + '...' if len(text) > 100 else text
                    summary_parts.append(text)
            
            summary = ' '.join(summary_parts) if summary_parts else "No review summary available"
            
            return {
                'score': score,
                'count': count,
                'summary': summary
            }
        
        except (ValueError, AttributeError, IndexError) as e:
            print(f"Error parsing Flipkart reviews: {e}")
            return None
    
    def _normalize_score(self, score: float, max_score: float) -> float:
        """
        Normalize review score to 0-10 scale.
        
        Converts scores from various scales (0-5, 0-100, etc.) to a
        consistent 0-10 scale for comparison across sources.
        
        Args:
            score: Original score value
            max_score: Maximum possible score for the source
            
        Returns:
            Normalized score between 0 and 10
        """
        if max_score <= 0:
            return 0.0
        
        normalized = (score / max_score) * 10.0
        
        # Clamp to 0-10 range
        return max(0.0, min(10.0, normalized))
