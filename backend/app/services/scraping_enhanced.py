"""Enhanced scraping service with backend-specific URL generation."""

import json
import httpx
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models import (
    Dealer,
    Vehicle,
    DealerInventory,
    ScrapingLog,
    PriceHistory,
    ScrapingStatus,
    ScrapingType,
    InventoryStatus
)
from app.core.config import settings
from app.services.url_patterns import (
    DealerBackendType,
    generate_inventory_url,
    format_model_name,
    URLPatternConfig,
    detect_backend_type,
)


class EnhancedScrapingService:
    """Enhanced service for scraping dealer websites with backend-specific logic."""

    def __init__(self, db: Session):
        self.db = db
        self.client = httpx.AsyncClient(
            headers={"User-Agent": settings.SCRAPING_USER_AGENT},
            timeout=settings.SCRAPING_TIMEOUT,
            follow_redirects=True,
        )

    def get_model_variations(self, model: str) -> Dict[str, str]:
        """
        Get all variations of a model name for different backend types.

        Args:
            model: Base model name (e.g., "Land Cruiser")

        Returns:
            Dictionary of format variations
        """
        return {
            "original": model,
            "hyphen": format_model_name(model, "hyphen"),
            "underscore": format_model_name(model, "underscore"),
            "space_plus": format_model_name(model, "space_plus"),
            "space_encoded": format_model_name(model, "space_encoded"),
            "slug": format_model_name(model, "hyphen"),
            "series": format_model_name(model, "hyphen").replace("-", ""),
        }

    def generate_dealer_inventory_urls(
        self,
        dealer: Dealer,
        model: str,
        inventory_type: str = "new"
    ) -> List[Tuple[str, Dict[str, Any]]]:
        """
        Generate inventory URLs for a dealer based on their backend type.

        Args:
            dealer: Dealer object
            model: Model name to search for
            inventory_type: Type of inventory ("new", "used", "certified")

        Returns:
            List of (url, metadata) tuples
        """
        urls_with_metadata = []

        # Get backend type
        backend_type_str = dealer.backend_type or "UNKNOWN"
        try:
            backend_type = DealerBackendType[backend_type_str]
        except KeyError:
            backend_type = DealerBackendType.UNKNOWN

        # Get model variations
        model_vars = self.get_model_variations(model)

        # Generate primary URLs based on backend type
        primary_urls = generate_inventory_url(
            dealer.homepage_url,
            backend_type,
            model,
            inventory_type,
            dealer.code
        )

        for url in primary_urls:
            urls_with_metadata.append((url, {
                "priority": 1,
                "backend_type": backend_type_str,
                "generated_from": "backend_detection",
                "model_format": model_vars,
            }))

        # Add dealer-specific template if available
        if dealer.inventory_url_template:
            try:
                template_url = dealer.homepage_url.rstrip('/') + '/' + dealer.inventory_url_template.lstrip('/')
                # Format the template with model variations
                formatted_url = template_url.format(**model_vars)
                urls_with_metadata.append((formatted_url, {
                    "priority": 0,  # Highest priority
                    "backend_type": backend_type_str,
                    "generated_from": "dealer_template",
                }))
            except KeyError:
                pass  # Template formatting failed

        # Add model-specific common patterns as fallbacks
        model_slug = model_vars["hyphen"]
        fallback_urls = [
            (f"{dealer.homepage_url}/new-toyota-{model_slug}/", {"priority": 2, "pattern": "toyota-specific"}),
            (f"{dealer.homepage_url}/inventory/{model_slug}/", {"priority": 2, "pattern": "inventory-slug"}),
            (f"{dealer.homepage_url}/new/{model_slug}/", {"priority": 3, "pattern": "new-slug"}),
        ]

        urls_with_metadata.extend(fallback_urls)

        # Sort by priority (0 is highest)
        urls_with_metadata.sort(key=lambda x: x[1].get("priority", 999))

        return urls_with_metadata

    async def test_inventory_url(
        self,
        url: str,
        metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Test if a URL returns valid inventory data.

        Args:
            url: URL to test
            metadata: Metadata about the URL

        Returns:
            Dictionary with test results
        """
        try:
            response = await self.client.get(url)

            # Check response status
            if response.status_code != 200:
                return {
                    "url": url,
                    "success": False,
                    "status_code": response.status_code,
                    "error": f"HTTP {response.status_code}",
                    "metadata": metadata,
                }

            # Check content for inventory indicators
            content = response.text.lower()
            indicators = {
                "has_vin": "vin" in content or "vehicle identification" in content,
                "has_price": "$" in content and ("price" in content or "msrp" in content),
                "has_inventory": "inventory" in content or "vehicles" in content,
                "has_model": any(model in content for model in ["land cruiser", "landcruiser", "land-cruiser"]),
                "has_toyota": "toyota" in content,
                "has_results": "results" in content or "found" in content or "available" in content,
                "no_results": "no results" in content or "0 results" in content or "no vehicles" in content,
            }

            # Calculate confidence score
            confidence = sum([
                indicators["has_vin"] * 0.3,
                indicators["has_price"] * 0.2,
                indicators["has_inventory"] * 0.15,
                indicators["has_model"] * 0.2,
                indicators["has_toyota"] * 0.1,
                indicators["has_results"] * 0.05,
                (not indicators["no_results"]) * 0.1,
            ])

            return {
                "url": url,
                "success": True,
                "status_code": response.status_code,
                "confidence": confidence,
                "indicators": indicators,
                "content_length": len(content),
                "metadata": metadata,
            }

        except Exception as e:
            return {
                "url": url,
                "success": False,
                "error": str(e),
                "metadata": metadata,
            }

    async def find_best_inventory_url(
        self,
        dealer: Dealer,
        model: str,
        inventory_type: str = "new"
    ) -> Optional[str]:
        """
        Find the best working inventory URL for a dealer and model.

        Args:
            dealer: Dealer object
            model: Model to search for
            inventory_type: Type of inventory

        Returns:
            Best URL or None
        """
        # Generate URLs
        urls_with_metadata = self.generate_dealer_inventory_urls(
            dealer,
            model,
            inventory_type
        )

        # Test URLs in priority order
        best_url = None
        best_confidence = 0.0

        for url, metadata in urls_with_metadata[:5]:  # Test top 5 URLs
            result = await self.test_inventory_url(url, metadata)

            if result["success"] and result.get("confidence", 0) > best_confidence:
                best_url = url
                best_confidence = result["confidence"]

                # If we have high confidence, stop testing
                if best_confidence >= 0.7:
                    break

        return best_url

    async def scrape_with_firecrawl(
        self,
        url: str,
        dealer: Dealer,
        model: str,
        scraping_log: Optional[ScrapingLog] = None
    ) -> Dict[str, Any]:
        """
        Scrape a URL using Firecrawl API with backend-specific instructions.

        Args:
            url: URL to scrape
            dealer: Dealer object
            model: Model being searched
            scraping_log: Optional scraping log to update

        Returns:
            Scraped data dictionary
        """
        # Get backend type for specific instructions
        backend_type_str = dealer.backend_type or "UNKNOWN"

        # Build semantic instructions based on backend type
        instructions = self._get_firecrawl_instructions(backend_type_str, model)

        # Prepare Firecrawl request
        firecrawl_request = {
            "url": url,
            "formats": ["markdown", "extract"],
            "extract": {
                "schema": self._get_extraction_schema(model),
                "systemPrompt": instructions,
            },
            "includeTags": ["a", "div", "span", "h1", "h2", "h3", "p", "img"],
            "excludeTags": ["script", "style", "nav", "footer", "header"],
            "waitFor": 3000,  # Wait for dynamic content
        }

        # TODO: Actual Firecrawl API call
        # For now, return mock data
        return {
            "success": True,
            "url": url,
            "vehicles": [],
            "total_found": 0,
            "metadata": {
                "backend_type": backend_type_str,
                "model": model,
                "dealer": dealer.name,
            }
        }

    def _get_firecrawl_instructions(self, backend_type: str, model: str) -> str:
        """
        Get Firecrawl semantic instructions based on backend type.

        Args:
            backend_type: Backend type string
            model: Model being searched

        Returns:
            Instruction string for Firecrawl
        """
        base_instructions = f"""
        Extract vehicle inventory data for {model} vehicles.
        Focus on:
        1. VIN (Vehicle Identification Number) - 17 characters
        2. Price information (MSRP, sale price, internet price)
        3. Vehicle details (year, make, model, trim)
        4. Stock number
        5. Special offers or discounts
        6. Vehicle status (available, in transit, sold)
        """

        # Add backend-specific instructions
        if backend_type == DealerBackendType.CDK_GLOBAL.value:
            base_instructions += """
            This is a CDK Global/dealer.com website.
            Look for:
            - Vehicle cards in grid or list format
            - Price in elements with class containing 'price'
            - VIN often in details section or as data attribute
            - Special badges for offers
            """
        elif backend_type == DealerBackendType.DEALER_INSPIRE.value:
            base_instructions += """
            This is a DealerInspire website.
            Look for:
            - Vehicle listings in modern card layouts
            - Pricing in prominent display elements
            - VIN in vehicle details or specifications
            - Filter results showing count
            """
        elif backend_type == DealerBackendType.DEALER_SOCKET.value:
            base_instructions += """
            This is a DealerSocket/ASPX website.
            Look for:
            - Table or grid-based vehicle listings
            - Price columns or cells
            - VIN in vehicle details links
            - Inventory count displays
            """

        return base_instructions

    def _get_extraction_schema(self, model: str) -> Dict[str, Any]:
        """
        Get Firecrawl extraction schema for vehicle data.

        Args:
            model: Model being searched

        Returns:
            Schema dictionary for Firecrawl
        """
        return {
            "type": "object",
            "properties": {
                "vehicles": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "vin": {"type": "string", "pattern": "^[A-HJ-NPR-Z0-9]{17}$"},
                            "year": {"type": "integer"},
                            "make": {"type": "string"},
                            "model": {"type": "string"},
                            "trim": {"type": "string"},
                            "stock_number": {"type": "string"},
                            "msrp": {"type": "number"},
                            "sale_price": {"type": "number"},
                            "internet_price": {"type": "number"},
                            "special_offers": {"type": "array", "items": {"type": "string"}},
                            "status": {"type": "string"},
                            "exterior_color": {"type": "string"},
                            "interior_color": {"type": "string"},
                            "mileage": {"type": "integer"},
                            "images": {"type": "array", "items": {"type": "string"}},
                            "detail_url": {"type": "string"},
                        },
                        "required": ["vin"]
                    }
                },
                "total_results": {"type": "integer"},
                "page_info": {
                    "type": "object",
                    "properties": {
                        "current_page": {"type": "integer"},
                        "total_pages": {"type": "integer"},
                        "results_per_page": {"type": "integer"},
                    }
                }
            },
            "required": ["vehicles"]
        }

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()