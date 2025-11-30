"""
Link generator for product enrichment.

Generates purchase links to retailers (Amazon, Flipkart) with pricing information
and availability status.
"""

import asyncio
import aiohttp
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from bs4 import BeautifulSoup
from enrichment.enrichment_config import Retailer

# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class PurchaseLink:
    """Purchase link to a retailer."""
    retailer: str
    url: str
    price: Optional[float]
    currency: str
    availability: bool


class LinkGenerator:
    """
    Generates purchase links from configured retailers.
    
    Supports Amazon, Flipkart, and other e-commerce platforms with
    automatic price extraction and availability checking.
    """
    
    def __init__(self, retailers: List[Retailer], timeout: int = 5):
        """
        Initialize link generator with configured retailers.
        
        Args:
            retailers: List of enabled retailer configurations
            timeout: Timeout in seconds for retailer requests (default: 5)
        """
        self.retailers = retailers
        self.timeout = timeout
        self.max_links = 3  # Maximum number of purchase links to return
        
        logger.info(f"LinkGenerator initialized with {len(retailers)} retailers, timeout={timeout}s")
    
    async def generate_links(
        self, 
        product_name: str, 
        brand: str
    ) -> List[PurchaseLink]:
        """
        Generate purchase links from configured retailers.
        
        Searches all enabled retailers in parallel and returns up to 3 links
        with pricing information. Handles unavailable products gracefully.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            List of PurchaseLink objects (up to 3), empty list if none found
        """
        search_query = self._build_search_query(product_name, brand)
        logger.debug(f"Generating purchase links for query: {search_query}")
        
        # Search all retailers in parallel
        tasks = []
        for retailer in self.retailers:
            if retailer.enabled:
                tasks.append(self._search_retailer(retailer, search_query))
        
        # Wait for all tasks with timeout
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out None results and exceptions
        links = []
        for result in results:
            if isinstance(result, PurchaseLink):
                links.append(result)
                price_str = f"₹{result.price:.2f}" if result.price else "N/A"
                logger.debug(f"Link generated from {result.retailer}: price={price_str}, available={result.availability}")
            elif isinstance(result, Exception):
                logger.error(f"Error generating link: {result}", exc_info=True)
        
        # Limit to max_links (3)
        limited_links = links[:self.max_links]
        logger.info(f"Generated {len(limited_links)} purchase links for {search_query}")
        return limited_links
    
    def _build_search_query(self, product_name: str, brand: str) -> str:
        """
        Build search query for product links.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            Search query string
        """
        return f"{brand} {product_name}".strip()
    
    async def _search_retailer(
        self, 
        retailer: Retailer, 
        query: str
    ) -> Optional[PurchaseLink]:
        """
        Search a single retailer for the product.
        
        Args:
            retailer: Retailer configuration
            query: Search query string
            
        Returns:
            PurchaseLink if product found, None otherwise
        """
        try:
            if retailer.name == "amazon":
                return await self._search_amazon(retailer, query)
            elif retailer.name == "flipkart":
                return await self._search_flipkart(retailer, query)
            else:
                print(f"Unknown retailer: {retailer.name}")
                return None
        
        except asyncio.TimeoutError:
            print(f"Timeout searching {retailer.name} for {query}")
            return None
        except Exception as e:
            print(f"Error searching {retailer.name}: {e}")
            return None
    
    async def _search_amazon(
        self, 
        retailer: Retailer, 
        query: str
    ) -> Optional[PurchaseLink]:
        """
        Search Amazon for product and generate purchase link.
        
        Args:
            retailer: Amazon retailer configuration
            query: Search query string
            
        Returns:
            PurchaseLink if product found, None otherwise
        """
        # Build search URL
        search_url = f"{retailer.base_url}/s"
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
                        product_data = self._extract_amazon_product(soup, retailer)
                        
                        if product_data:
                            # Build full URL
                            product_url = f"{retailer.base_url}{product_data['link']}"
                            
                            # Add affiliate tag if configured
                            if retailer.affiliate_tag:
                                product_url += f"?tag={retailer.affiliate_tag}"
                            
                            return PurchaseLink(
                                retailer='amazon',
                                url=product_url,
                                price=product_data.get('price'),
                                currency='INR',
                                availability=product_data.get('availability', True)
                            )
        
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            print(f"Error in Amazon search: {e}")
            return None
        
        return None
    
    async def _search_flipkart(
        self, 
        retailer: Retailer, 
        query: str
    ) -> Optional[PurchaseLink]:
        """
        Search Flipkart for product and generate purchase link.
        
        Args:
            retailer: Flipkart retailer configuration
            query: Search query string
            
        Returns:
            PurchaseLink if product found, None otherwise
        """
        # Build search URL
        search_url = f"{retailer.base_url}/search"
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
                        product_data = self._extract_flipkart_product(soup, retailer)
                        
                        if product_data:
                            # Build full URL
                            product_url = f"{retailer.base_url}{product_data['link']}"
                            
                            # Add affiliate tag if configured
                            if retailer.affiliate_tag:
                                # Flipkart uses affid parameter
                                separator = '&' if '?' in product_url else '?'
                                product_url += f"{separator}affid={retailer.affiliate_tag}"
                            
                            return PurchaseLink(
                                retailer='flipkart',
                                url=product_url,
                                price=product_data.get('price'),
                                currency='INR',
                                availability=product_data.get('availability', True)
                            )
        
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            print(f"Error in Flipkart search: {e}")
            return None
        
        return None
    
    def _extract_amazon_product(
        self, 
        soup: BeautifulSoup, 
        retailer: Retailer
    ) -> Optional[Dict[str, Any]]:
        """
        Extract product link and price from Amazon search results.
        
        Args:
            soup: BeautifulSoup object of search results page
            retailer: Retailer configuration
            
        Returns:
            Dictionary with link, price, and availability, or None if not found
        """
        try:
            # Look for product in search results
            product_divs = soup.find_all('div', {'data-component-type': 's-search-result'}, limit=5)
            
            for div in product_divs:
                # Check if this is actually a wearable/smartwatch product
                title_elem = div.find('h2')
                if title_elem:
                    title_text = title_elem.text.lower()
                    # Skip accessories
                    if any(word in title_text for word in ['case', 'charger', 'strap', 'cable', 'screen protector']):
                        continue
                
                # Extract product link
                link_elem = div.find('a', {'class': 'a-link-normal s-no-outline'})
                if not link_elem:
                    link_elem = div.find('a', {'class': 'a-link-normal s-underline-text'})
                
                if not link_elem or not link_elem.get('href'):
                    continue
                
                product_link = link_elem['href']
                
                # Extract price
                price = None
                price_elem = div.find('span', {'class': 'a-price-whole'})
                if price_elem:
                    try:
                        price_text = price_elem.text.strip().replace(',', '').replace('₹', '').replace('.', '')
                        price = float(price_text)
                    except (ValueError, AttributeError):
                        pass
                
                # Check availability (if "Currently unavailable" text exists)
                availability = True
                unavailable_elem = div.find(string=lambda x: x and 'unavailable' in str(x).lower())
                if unavailable_elem:
                    availability = False
                
                return {
                    'link': product_link,
                    'price': price,
                    'availability': availability
                }
            
            # Fallback: look for any product link
            links = soup.find_all('a', href=True, limit=20)
            for link in links:
                href = link['href']
                if '/dp/' in href or '/gp/product/' in href:
                    link_text = link.text.lower() if link.text else ''
                    if link_text and not any(word in link_text for word in ['case', 'charger', 'strap']):
                        return {
                            'link': href,
                            'price': None,
                            'availability': True
                        }
        
        except Exception as e:
            print(f"Error extracting Amazon product: {e}")
        
        return None
    
    def _extract_flipkart_product(
        self, 
        soup: BeautifulSoup, 
        retailer: Retailer
    ) -> Optional[Dict[str, Any]]:
        """
        Extract product link and price from Flipkart search results.
        
        Args:
            soup: BeautifulSoup object of search results page
            retailer: Retailer configuration
            
        Returns:
            Dictionary with link, price, and availability, or None if not found
        """
        try:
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
                    
                    # Extract price from nearby elements
                    price = None
                    
                    # Try to find price in parent or sibling elements
                    parent = link.parent
                    if parent:
                        price_elem = parent.find('div', string=lambda x: x and '₹' in str(x))
                        if price_elem:
                            try:
                                price_text = price_elem.text.strip().replace(',', '').replace('₹', '')
                                price = float(price_text)
                            except (ValueError, AttributeError):
                                pass
                    
                    # Check availability
                    availability = True
                    if parent:
                        unavailable_elem = parent.find(string=lambda x: x and 'out of stock' in str(x).lower())
                        if unavailable_elem:
                            availability = False
                    
                    return {
                        'link': href,
                        'price': price,
                        'availability': availability
                    }
        
        except Exception as e:
            print(f"Error extracting Flipkart product: {e}")
        
        return None
