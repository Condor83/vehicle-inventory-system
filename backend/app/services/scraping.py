"""Scraping service for vehicle inventory data."""
import json
import httpx
from typing import Dict, Any, Optional, List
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


class ScrapingService:
    """Service for scraping dealer websites."""

    def __init__(self, db: Session):
        self.db = db
        self.client = httpx.AsyncClient(
            headers={"User-Agent": settings.SCRAPING_USER_AGENT},
            timeout=settings.SCRAPING_TIMEOUT
        )

    async def scrape_dealer(
        self,
        dealer_id: int,
        job_id: str,
        scraping_type: ScrapingType,
        target_make: Optional[str] = None,
        target_model: Optional[str] = None,
        target_vin: Optional[str] = None
    ):
        """Main method to scrape dealer inventory."""
        # Get scraping log
        scraping_log = self.db.query(ScrapingLog).filter(
            ScrapingLog.job_id == job_id
        ).first()

        if not scraping_log:
            return

        # Update status to running
        scraping_log.status = ScrapingStatus.RUNNING
        scraping_log.started_at = datetime.utcnow()
        self.db.commit()

        try:
            # Get dealer
            dealer = self.db.query(Dealer).filter(Dealer.id == dealer_id).first()
            if not dealer:
                raise Exception(f"Dealer {dealer_id} not found")

            # Build target URL based on scraping type
            target_url = self._build_target_url(
                dealer, scraping_type, target_make, target_model, target_vin
            )
            scraping_log.target_url = target_url

            # Perform scraping based on type
            if scraping_type == ScrapingType.INVENTORY_LIST:
                results = await self._scrape_inventory_list(dealer, target_url)
            elif scraping_type == ScrapingType.VEHICLE_DETAIL:
                results = await self._scrape_vehicle_detail(dealer, target_url, target_vin)
            else:
                results = await self._scrape_full_site(dealer)

            # Process results
            await self._process_scraping_results(dealer, results, scraping_log)

            # Update scraping log
            scraping_log.status = ScrapingStatus.SUCCESS
            scraping_log.completed_at = datetime.utcnow()
            scraping_log.calculate_duration()

            # Update dealer last scraped timestamp
            dealer.last_scraped_at = datetime.utcnow()

        except Exception as e:
            # Handle errors
            scraping_log.status = ScrapingStatus.FAILED
            scraping_log.error_message = str(e)
            scraping_log.error_count += 1
            scraping_log.completed_at = datetime.utcnow()
            scraping_log.calculate_duration()

        finally:
            self.db.commit()
            await self.client.aclose()

    def _build_target_url(
        self,
        dealer: Dealer,
        scraping_type: ScrapingType,
        target_make: Optional[str] = None,
        target_model: Optional[str] = None,
        target_vin: Optional[str] = None
    ) -> str:
        """Build target URL based on dealer configuration and scraping type."""
        if scraping_type == ScrapingType.VEHICLE_DETAIL and target_vin:
            # Use vehicle URL template if available
            if dealer.vehicle_url_template:
                return dealer.vehicle_url_template.format(vin=target_vin)

        elif scraping_type == ScrapingType.INVENTORY_LIST:
            # Use inventory URL template if available
            if dealer.inventory_url_template:
                url = dealer.inventory_url_template
                if target_make:
                    url = url.replace("{make}", target_make.lower())
                if target_model:
                    url = url.replace("{model}", target_model.lower())
                return url

        # Default to homepage
        return dealer.homepage_url

    async def _scrape_inventory_list(
        self,
        dealer: Dealer,
        target_url: str
    ) -> Dict[str, Any]:
        """Scrape inventory list page."""
        # This is where Firecrawl integration would happen
        # For now, return mock data
        return {
            "vehicles": [],
            "pages_scraped": 1,
            "requests_made": 1
        }

    async def _scrape_vehicle_detail(
        self,
        dealer: Dealer,
        target_url: str,
        vin: str
    ) -> Dict[str, Any]:
        """Scrape individual vehicle detail page."""
        # This is where Firecrawl integration would happen
        # For now, return mock data
        return {
            "vehicle": None,
            "pages_scraped": 1,
            "requests_made": 1
        }

    async def _scrape_full_site(
        self,
        dealer: Dealer
    ) -> Dict[str, Any]:
        """Scrape entire dealer website."""
        # This would be a comprehensive crawl
        # For now, return mock data
        return {
            "vehicles": [],
            "pages_scraped": 0,
            "requests_made": 0
        }

    async def _process_scraping_results(
        self,
        dealer: Dealer,
        results: Dict[str, Any],
        scraping_log: ScrapingLog
    ):
        """Process and save scraping results."""
        vehicles_data = results.get("vehicles", [])

        # Track statistics
        vehicles_found = len(vehicles_data)
        vehicles_added = 0
        vehicles_updated = 0
        prices_updated = 0

        for vehicle_data in vehicles_data:
            vin = vehicle_data.get("vin")
            if not vin:
                continue

            # Normalize VIN
            vin = vin.upper().strip()

            # Check if vehicle exists
            vehicle = self.db.query(Vehicle).filter(Vehicle.vin == vin).first()

            if not vehicle:
                # Create new vehicle
                vehicle = Vehicle(
                    vin=vin,
                    make=vehicle_data.get("make", "Unknown"),
                    model=vehicle_data.get("model", "Unknown"),
                    year=vehicle_data.get("year", datetime.now().year),
                    trim=vehicle_data.get("trim"),
                    msrp=vehicle_data.get("msrp"),
                    body_style=vehicle_data.get("body_style"),
                    engine=vehicle_data.get("engine"),
                    transmission=vehicle_data.get("transmission"),
                    drivetrain=vehicle_data.get("drivetrain"),
                    fuel_type=vehicle_data.get("fuel_type"),
                    exterior_color=vehicle_data.get("exterior_color"),
                    interior_color=vehicle_data.get("interior_color"),
                    mileage=vehicle_data.get("mileage")
                )
                self.db.add(vehicle)
                vehicles_added += 1

            # Check if inventory exists
            inventory = self.db.query(DealerInventory).filter(
                and_(
                    DealerInventory.dealer_id == dealer.id,
                    DealerInventory.vin == vin
                )
            ).first()

            new_price = vehicle_data.get("advertised_price")

            if not inventory:
                # Create new inventory item
                inventory = DealerInventory(
                    dealer_id=dealer.id,
                    vin=vin,
                    stock_number=vehicle_data.get("stock_number"),
                    status=InventoryStatus.AVAILABLE,
                    advertised_price=new_price,
                    internet_price=vehicle_data.get("internet_price"),
                    special_price=vehicle_data.get("special_price"),
                    dealer_discount=vehicle_data.get("dealer_discount"),
                    manufacturer_rebates=vehicle_data.get("manufacturer_rebates"),
                    special_offers=json.dumps(vehicle_data.get("special_offers", [])),
                    vehicle_url=vehicle_data.get("url"),
                    image_urls=json.dumps(vehicle_data.get("images", [])),
                    is_certified=vehicle_data.get("is_certified", False),
                    is_featured=vehicle_data.get("is_featured", False),
                    has_photos=len(vehicle_data.get("images", [])) > 0
                )

                # Calculate price deltas
                inventory.vehicle = vehicle
                inventory.calculate_price_deltas()

                self.db.add(inventory)
                vehicles_added += 1

            else:
                # Update existing inventory
                old_price = inventory.advertised_price

                # Update price if changed
                if new_price and new_price != old_price:
                    inventory.advertised_price = new_price
                    inventory.last_price_update = datetime.utcnow()
                    prices_updated += 1

                    # Create price history entry
                    price_change = new_price - old_price if old_price else None
                    price_change_percentage = (
                        (price_change / old_price * 100) if old_price and price_change else None
                    )

                    price_history = PriceHistory(
                        dealer_id=dealer.id,
                        vin=vin,
                        advertised_price=new_price,
                        previous_price=old_price,
                        price_change=price_change,
                        price_change_percentage=price_change_percentage,
                        special_offers=inventory.special_offers
                    )
                    self.db.add(price_history)

                # Update other fields
                inventory.internet_price = vehicle_data.get("internet_price", inventory.internet_price)
                inventory.special_price = vehicle_data.get("special_price", inventory.special_price)
                inventory.special_offers = json.dumps(vehicle_data.get("special_offers", []))
                inventory.last_seen_date = datetime.utcnow()

                # Recalculate price deltas
                inventory.vehicle = vehicle
                inventory.calculate_price_deltas()

                vehicles_updated += 1

        # Update scraping log statistics
        scraping_log.vehicles_found = vehicles_found
        scraping_log.vehicles_added = vehicles_added
        scraping_log.vehicles_updated = vehicles_updated
        scraping_log.prices_updated = prices_updated
        scraping_log.pages_scraped = results.get("pages_scraped", 0)
        scraping_log.requests_made = results.get("requests_made", 0)