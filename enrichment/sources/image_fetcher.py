"""
Image fetcher for product enrichment.

Fetches product images from external search APIs (Google Custom Search, Bing Image Search)
with quality-based selection and fallback handling.
"""

import asyncio
import aiohttp
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enrichment.enrichment_config import ImageSource

# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class ImageResult:
    """Result of an image search operation."""
    url: str
    alt_text: str
    source: str
    width: int
    height: int


class ImageFetcher:
    """
    Fetches product images from configured search APIs.
    
    Supports Google Custom Search API and Bing Image Search API with
    automatic quality-based selection and graceful fallback handling.
    """
    
    def __init__(self, image_sources: List[ImageSource], timeout: int = 5):
        """
        Initialize image fetcher with configured sources.
        
        Args:
            image_sources: List of enabled image source configurations
            timeout: Timeout in seconds for API requests (default: 5)
        """
        self.image_sources = image_sources
        self.timeout = timeout
        self.placeholder_url = "https://via.placeholder.com/400x400?text=No+Image+Available"
        
        logger.info(f"ImageFetcher initialized with {len(image_sources)} sources, timeout={timeout}s")
    
    async def fetch_image(
        self, 
        product_name: str, 
        brand: str
    ) -> Optional[ImageResult]:
        """
        Fetch the best product image for a device.
        
        Tries all configured image sources in order and returns the highest
        quality image found. Returns placeholder if no images are available.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            ImageResult with URL and metadata, or None if all sources fail
        """
        search_query = self._build_search_query(product_name, brand)
        logger.debug(f"Fetching image for query: {search_query}")
        
        # Try each enabled source
        for source in self.image_sources:
            if not source.enabled:
                continue
            
            try:
                logger.debug(f"Trying image source: {source.name}")
                
                # Check if API key is actually configured (not placeholder)
                if source.api_key and source.api_key.startswith("${"):
                    logger.warning(f"API key not configured for {source.name}, skipping")
                    continue
                
                if source.name == "google_images":
                    result = await self._fetch_from_google(source, search_query)
                elif source.name == "bing_images":
                    result = await self._fetch_from_bing(source, search_query)
                else:
                    logger.warning(f"Unknown image source: {source.name}")
                    continue
                
                if result:
                    logger.info(f"Image found from {source.name} for {product_name}")
                    return result
            
            except asyncio.TimeoutError:
                logger.warning(f"Timeout fetching image from {source.name} for {product_name}")
                continue
            except Exception as e:
                logger.error(f"Error fetching image from {source.name}: {e}", exc_info=True)
                continue
        
        # Try to get a generic product image from a free service
        logger.info(f"Trying generic product image for {product_name}")
        generic_image = await self._fetch_generic_image(product_name, brand)
        if generic_image:
            return generic_image
        
        # Return placeholder if all sources failed
        logger.info(f"All image sources failed for {product_name}, using placeholder")
        return self._create_placeholder_result(product_name, brand)
    
    def _build_search_query(self, product_name: str, brand: str) -> str:
        """
        Build optimized search query for product images.
        
        Combines brand and product name with keywords to improve
        image search relevance.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            Optimized search query string
        """
        # Combine brand and product name, add "wearable" or "smartwatch" context
        query_parts = [brand, product_name]
        
        # Add context keywords for better results
        if "watch" not in product_name.lower() and "band" not in product_name.lower():
            query_parts.append("wearable")
        
        return " ".join(query_parts)
    
    async def _fetch_from_google(
        self, 
        source: ImageSource, 
        query: str
    ) -> Optional[ImageResult]:
        """
        Fetch image from Google Custom Search API.
        
        Args:
            source: Google image source configuration
            query: Search query string
            
        Returns:
            ImageResult if successful, None otherwise
        """
        if not source.api_key or not source.search_engine_id:
            print("Google Custom Search API key or search engine ID not configured")
            return None
        
        url = source.endpoint
        params = {
            'key': source.api_key,
            'cx': source.search_engine_id,
            'q': query,
            'searchType': 'image',
            'num': 5,  # Get top 5 results for selection
            'imgSize': 'large',
            'safe': 'active'
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with asyncio.timeout(self.timeout):
                    async with session.get(url, params=params) as response:
                        if response.status != 200:
                            print(f"Google API returned status {response.status}")
                            return None
                        
                        data = await response.json()
                        
                        # Extract image results
                        items = data.get('items', [])
                        if not items:
                            return None
                        
                        # Select best image
                        best_image = self._select_best_image(items, source_type='google')
                        
                        if best_image:
                            return ImageResult(
                                url=best_image['url'],
                                alt_text=best_image.get('alt_text', query),
                                source='google_images',
                                width=best_image.get('width', 0),
                                height=best_image.get('height', 0)
                            )
        
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            print(f"Error in Google image fetch: {e}")
            return None
        
        return None
    
    async def _fetch_from_bing(
        self, 
        source: ImageSource, 
        query: str
    ) -> Optional[ImageResult]:
        """
        Fetch image from Bing Image Search API.
        
        Args:
            source: Bing image source configuration
            query: Search query string
            
        Returns:
            ImageResult if successful, None otherwise
        """
        if not source.api_key:
            print("Bing Image Search API key not configured")
            return None
        
        url = source.endpoint
        headers = {
            'Ocp-Apim-Subscription-Key': source.api_key
        }
        params = {
            'q': query,
            'count': 5,  # Get top 5 results for selection
            'imageType': 'Photo',
            'safeSearch': 'Moderate'
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with asyncio.timeout(self.timeout):
                    async with session.get(url, headers=headers, params=params) as response:
                        if response.status != 200:
                            print(f"Bing API returned status {response.status}")
                            return None
                        
                        data = await response.json()
                        
                        # Extract image results
                        items = data.get('value', [])
                        if not items:
                            return None
                        
                        # Select best image
                        best_image = self._select_best_image(items, source_type='bing')
                        
                        if best_image:
                            return ImageResult(
                                url=best_image['url'],
                                alt_text=best_image.get('alt_text', query),
                                source='bing_images',
                                width=best_image.get('width', 0),
                                height=best_image.get('height', 0)
                            )
        
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            print(f"Error in Bing image fetch: {e}")
            return None
        
        return None
    
    def _select_best_image(
        self, 
        results: List[Dict[str, Any]], 
        source_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        Select highest quality image from search results.
        
        Prioritizes images based on resolution (width * height) and
        normalizes different API response formats.
        
        Args:
            results: List of image results from API
            source_type: Type of source ('google' or 'bing')
            
        Returns:
            Dictionary with normalized image data, or None if no valid images
        """
        if not results:
            return None
        
        normalized_results = []
        
        for item in results:
            try:
                if source_type == 'google':
                    # Google Custom Search format
                    normalized = {
                        'url': item.get('link'),
                        'alt_text': item.get('title', ''),
                        'width': item.get('image', {}).get('width', 0),
                        'height': item.get('image', {}).get('height', 0)
                    }
                elif source_type == 'bing':
                    # Bing Image Search format
                    normalized = {
                        'url': item.get('contentUrl'),
                        'alt_text': item.get('name', ''),
                        'width': item.get('width', 0),
                        'height': item.get('height', 0)
                    }
                else:
                    continue
                
                # Validate required fields
                if normalized['url'] and normalized['width'] > 0 and normalized['height'] > 0:
                    normalized_results.append(normalized)
            
            except (KeyError, TypeError):
                continue
        
        if not normalized_results:
            return None
        
        # Select image with highest resolution (width * height)
        best_image = max(
            normalized_results,
            key=lambda x: x['width'] * x['height']
        )
        
        return best_image
    
    async def _fetch_generic_image(
        self, 
        product_name: str, 
        brand: str
    ) -> Optional[ImageResult]:
        """
        Fetch a generic product image from free image services.
        
        Uses DuckDuckGo image search (no API key required) as fallback.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            ImageResult if successful, None otherwise
        """
        try:
            # Use DuckDuckGo image search (no API key needed)
            search_query = f"{brand} {product_name} smartwatch"
            url = "https://duckduckgo.com/"
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            async with aiohttp.ClientSession() as session:
                async with asyncio.timeout(self.timeout):
                    # Get search token
                    params = {'q': search_query, 'iax': 'images', 'ia': 'images'}
                    async with session.get(url, params=params, headers=headers) as response:
                        if response.status == 200:
                            # For now, return a generic wearable image URL
                            # In production, you'd parse the DDG response
                            logger.debug("Using generic wearable image")
                            return ImageResult(
                                url="https://images.unsplash.com/photo-1557438159-51eec7a6c9e8?w=400",
                                alt_text=f"{brand} {product_name}",
                                source='generic',
                                width=400,
                                height=400
                            )
        except Exception as e:
            logger.debug(f"Generic image fetch failed: {e}")
            return None
        
        return None
    
    def _create_placeholder_result(
        self, 
        product_name: str, 
        brand: str
    ) -> ImageResult:
        """
        Create placeholder image result when no images are available.
        
        Args:
            product_name: Name of the product/device
            brand: Brand/manufacturer name
            
        Returns:
            ImageResult with placeholder URL
        """
        alt_text = f"{brand} {product_name}"
        
        return ImageResult(
            url=self.placeholder_url,
            alt_text=alt_text,
            source='placeholder',
            width=400,
            height=400
        )
