"""
Configuration management for the Product Enrichment Service.

This module handles loading and validating configuration from files,
with support for environment variable substitution for API keys.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path


@dataclass
class ImageSource:
    """Configuration for an image search API source."""
    name: str
    enabled: bool
    api_key: Optional[str] = None
    endpoint: Optional[str] = None
    search_engine_id: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ImageSource':
        """Create ImageSource from dictionary with env var substitution."""
        return cls(
            name=data['name'],
            enabled=data.get('enabled', True),
            api_key=_substitute_env_vars(data.get('api_key')),
            endpoint=data.get('endpoint'),
            search_engine_id=_substitute_env_vars(data.get('search_engine_id'))
        )


@dataclass
class ReviewSource:
    """Configuration for a review website source."""
    name: str
    enabled: bool
    base_url: str
    max_score: float = 5.0  # Maximum score scale for this source
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReviewSource':
        """Create ReviewSource from dictionary."""
        return cls(
            name=data['name'],
            enabled=data.get('enabled', True),
            base_url=data['base_url'],
            max_score=data.get('max_score', 5.0)
        )


@dataclass
class Retailer:
    """Configuration for a retailer/e-commerce platform."""
    name: str
    enabled: bool
    base_url: str
    api_key: Optional[str] = None
    affiliate_tag: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Retailer':
        """Create Retailer from dictionary with env var substitution."""
        return cls(
            name=data['name'],
            enabled=data.get('enabled', True),
            base_url=data['base_url'],
            api_key=_substitute_env_vars(data.get('api_key')),
            affiliate_tag=data.get('affiliate_tag')
        )


@dataclass
class EnrichmentConfig:
    """Main configuration for the Product Enrichment Service."""
    image_sources: List[ImageSource] = field(default_factory=list)
    review_sources: List[ReviewSource] = field(default_factory=list)
    retailers: List[Retailer] = field(default_factory=list)
    timeout: int = 5  # Timeout in seconds for individual API calls
    max_parallel: int = 10  # Maximum parallel enrichment tasks
    cache_ttl: int = 86400  # Cache TTL in seconds (24 hours)
    overall_timeout: int = 10  # Overall enrichment timeout in seconds
    
    @classmethod
    def from_file(cls, path: str) -> 'EnrichmentConfig':
        """
        Load configuration from a JSON file.
        
        Args:
            path: Path to the configuration JSON file
            
        Returns:
            EnrichmentConfig instance
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config file is invalid JSON or missing required fields
        """
        config_path = Path(path)
        
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {path}")
        
        try:
            with open(config_path, 'r') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in configuration file: {e}")
        
        return cls.from_dict(data)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EnrichmentConfig':
        """
        Create EnrichmentConfig from dictionary.
        
        Args:
            data: Dictionary containing configuration data
            
        Returns:
            EnrichmentConfig instance
        """
        image_sources = [
            ImageSource.from_dict(src) 
            for src in data.get('image_sources', [])
        ]
        
        review_sources = [
            ReviewSource.from_dict(src) 
            for src in data.get('review_sources', [])
        ]
        
        retailers = [
            Retailer.from_dict(ret) 
            for ret in data.get('retailers', [])
        ]
        
        return cls(
            image_sources=image_sources,
            review_sources=review_sources,
            retailers=retailers,
            timeout=data.get('timeout', 5),
            max_parallel=data.get('max_parallel', 10),
            cache_ttl=data.get('cache_ttl', 86400),
            overall_timeout=data.get('overall_timeout', 10)
        )
    
    def get_enabled_image_sources(self) -> List[ImageSource]:
        """Return only enabled image sources."""
        return [src for src in self.image_sources if src.enabled]
    
    def get_enabled_review_sources(self) -> List[ReviewSource]:
        """Return only enabled review sources."""
        return [src for src in self.review_sources if src.enabled]
    
    def get_enabled_retailers(self) -> List[Retailer]:
        """Return only enabled retailers."""
        return [ret for ret in self.retailers if ret.enabled]


def _substitute_env_vars(value: Optional[str]) -> Optional[str]:
    """
    Substitute environment variables in configuration values.
    
    Supports ${VAR_NAME} syntax for environment variable substitution.
    
    Args:
        value: String that may contain environment variable references
        
    Returns:
        String with environment variables substituted, or None if value is None
    """
    if value is None:
        return None
    
    # Pattern to match ${VAR_NAME}
    pattern = r'\$\{([^}]+)\}'
    
    def replace_env_var(match):
        var_name = match.group(1)
        return os.environ.get(var_name, match.group(0))
    
    return re.sub(pattern, replace_env_var, value)
