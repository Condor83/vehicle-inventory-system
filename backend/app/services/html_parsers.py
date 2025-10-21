"""HTML parsing utilities for dealer inventory and VDP pages.

Each parser returns lightweight dictionaries that mirror the schema used by the
scraping service (VIN, price, colours, etc.) so callers can avoid Firecrawl
extract unless a page genuinely requires it.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation
import re
from typing import Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup, FeatureNotFound

from app.services.url_patterns import DealerBackendType


@dataclass
class ParsedVehicle:
    """Standard representation of inventory card data."""

    vin: Optional[str] = None
    url: Optional[str] = None
    price: Optional[Decimal] = None
    stock_number: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    trim: Optional[str] = None
    data: Dict[str, Optional[str]] = None

    def as_dict(self) -> Dict[str, Optional[str]]:
        base = asdict(self)
        base.setdefault("data", {})
        return base


def _parse_decimal(value: str) -> Optional[Decimal]:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9.]", "", value)
    try:
        return Decimal(cleaned)
    except (InvalidOperation, AttributeError):
        return None


def _make_soup(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html or "", "lxml")
    except FeatureNotFound:
        return BeautifulSoup(html or "", "html.parser")


def parse_inventory_html(html: str, backend_type: DealerBackendType, base_url: Optional[str] = None) -> List[Dict[str, Optional[str]]]:
    """Parse list-page HTML into a list of vehicle dictionaries."""

    soup = _make_soup(html)
    if not soup:
        return []

    if backend_type == DealerBackendType.CDK_GLOBAL:
        vehicles = _parse_cdk_inventory(soup, base_url)
    elif backend_type == DealerBackendType.DEALER_SOCKET:
        vehicles = _parse_dealersocket_inventory(soup, base_url)
    elif backend_type == DealerBackendType.DEALER_INSPIRE:
        vehicles = _parse_dealerinspire_inventory(soup, base_url)
    elif backend_type == DealerBackendType.DEALERON:
        vehicles = _parse_dealeron_inventory(soup, base_url)
    elif backend_type == DealerBackendType.TEAM_VELOCITY:
        vehicles = _parse_team_velocity_inventory(soup, base_url)
    else:
        vehicles = _parse_generic_inventory(soup, base_url)

    return [vehicle.as_dict() for vehicle in vehicles if vehicle.vin or vehicle.url]


def parse_vdp_html(html: str) -> Dict[str, Optional[str]]:
    """Parse a vehicle detail page into structured data."""

    soup = _make_soup(html)
    if not soup:
        return {}

    parsed = ParsedVehicle(data={})

    # VIN appears frequently as "VIN: XXXXX" or in a span with data-label attribute.
    vin_tag = soup.find(lambda tag: tag.name in {"span", "div", "li"} and "vin" in tag.get_text(" ", strip=True).lower())
    if vin_tag:
        text = vin_tag.get_text(" ", strip=True)
        for token in text.replace("#", " ").split():
            token = token.strip()
            if len(token) == 17 and token.isalnum():
                parsed.vin = token
                break

    # Prices – look for MSRP / Sale price blocks first.
    price_tag = soup.select_one('[class*="price"], [data-price], [data-msrp]')
    if not price_tag:
        price_candidates = [
            tag
            for tag in soup.find_all(
                lambda tag: tag.name in {"span", "div"} and "$" in tag.get_text()
            )
            if len(tag.get_text(strip=True)) < 120
        ]
        if price_candidates:
            price_candidates.sort(key=lambda tag: len(tag.get_text(strip=True)))
            price_tag = price_candidates[0]
    if price_tag:
        parsed.price = _parse_decimal(price_tag.get_text())

    # Colours & Specs heuristics
    spec_items = soup.select("li")
    for item in spec_items:
        text = item.get_text(" ", strip=True)
        lower = text.lower()
        value = text.split(":")[-1].strip() if ":" in text else text.strip()
        if "exterior" in lower and "color" in lower and not parsed.data.get("exterior_color"):
            parsed.data["exterior_color"] = value
        elif "interior" in lower and "color" in lower and not parsed.data.get("interior_color"):
            parsed.data["interior_color"] = value
        elif "drive" in lower and not parsed.data.get("drivetrain"):
            parsed.data["drivetrain"] = value
        elif "engine" in lower and not parsed.data.get("engine"):
            parsed.data["engine"] = value
        elif "transmission" in lower and not parsed.data.get("transmission"):
            parsed.data["transmission"] = value

    status_tag = soup.select_one(".status, .vehicle-status, .inventory-status")
    if not status_tag:
        status_tag = soup.find(
            lambda tag: tag.name in {"span", "div"}
            and any(
                keyword in tag.get_text(" ", strip=True).lower()
                for keyword in ["sold", "in transit", "in production", "available"]
            )
            and len(tag.get_text(strip=True)) < 120
        )
    if status_tag:
        parsed.data["status"] = status_tag.get_text(" ", strip=True)

    result = parsed.as_dict()
    if parsed.data:
        result.update(parsed.data)
    return result


# ---------------------------------------------------------------------------
# Backend-specific helpers
# ---------------------------------------------------------------------------


def _parse_cdk_inventory(soup: BeautifulSoup, base_url: Optional[str]) -> List[ParsedVehicle]:
    vehicles: List[ParsedVehicle] = []
    cards = soup.select("li.vehicle-card, li[data-vehicle-card]")
    for card in cards:
        vehicle = ParsedVehicle(data={})
        link = card.find("a", href=True)
        if link:
            href = link.get("href")
            if href:
                vehicle.url = href if href.startswith("http") else urljoin(base_url or "", href)

        price_tag = card.select_one(".price-value, .pricing-detail .price-value")
        if price_tag:
            vehicle.price = _parse_decimal(price_tag.get_text())

        badge_img = card.select_one(".vehicle-card-badge img[alt]")
        if badge_img and badge_img.get("alt"):
            vehicle.data["status"] = badge_img["alt"].strip()

        stock_tag = card.find(lambda tag: tag.name in {"span", "div"} and "stock" in tag.get_text(" ", strip=True).lower())
        if stock_tag:
            vehicle.stock_number = stock_tag.get_text(" ", strip=True).split(":")[-1].strip()

        vehicles.append(vehicle)
    return vehicles


def _parse_dealersocket_inventory(soup: BeautifulSoup, base_url: Optional[str]) -> List[ParsedVehicle]:
    vehicles: List[ParsedVehicle] = []
    cards = soup.select("div[data-vin], div.vehicle-card[data-vin]")
    for card in cards:
        vehicle = ParsedVehicle(data={})
        vehicle.vin = card.get("data-vin")
        link = card.find("a", href=True)
        if link:
            href = link.get("href")
            if href:
                vehicle.url = href if href.startswith("http") else urljoin(base_url or "", href)
        price_tag = card.find(lambda tag: tag.name in {"span", "div"} and "$" in tag.get_text())
        if price_tag:
            vehicle.price = _parse_decimal(price_tag.get_text())
        vehicles.append(vehicle)
    return vehicles


def _parse_dealerinspire_inventory(soup: BeautifulSoup, base_url: Optional[str]) -> List[ParsedVehicle]:
    vehicles: List[ParsedVehicle] = []
    cards = soup.select("div.vehicle-card, article.vehicle-card")
    for card in cards:
        vehicle = ParsedVehicle(data={})
        vin_tag = card.find(lambda tag: tag.name in {"span", "div"} and "vin" in tag.get_text(" ", strip=True).lower())
        if vin_tag:
            parts = vin_tag.get_text(" ", strip=True).split()
            for part in parts:
                if len(part) == 17 and part.isalnum():
                    vehicle.vin = part
                    break
        link = card.find("a", href=True)
        if link:
            href = link.get("href")
            if href:
                vehicle.url = href if href.startswith("http") else urljoin(base_url or "", href)
        price_tag = card.select_one(".price, .payment-amount, .vehicle-pricing")
        if price_tag:
            vehicle.price = _parse_decimal(price_tag.get_text())
        vehicles.append(vehicle)
    return vehicles


def _parse_dealeron_inventory(soup: BeautifulSoup, base_url: Optional[str]) -> List[ParsedVehicle]:
    vehicles: List[ParsedVehicle] = []
    cards = soup.select("div.listing[data-vehicle-vin]")
    for card in cards:
        vehicle = ParsedVehicle(data={})
        vehicle.vin = card.get("data-vehicle-vin")
        vehicle.stock_number = card.get("data-vehicle-stock-number")
        vehicle.make = card.get("data-ag-make")
        vehicle.model = card.get("data-ag-model")
        vehicle.year = int(card.get("data-vehicle-year") or 0) or None
        href = card.get("data-ag-vdp-url")
        if href:
            vehicle.url = href if href.startswith("http") else urljoin(base_url or "", href)
        ag_price = card.get("data-ag-price")
        if ag_price:
            vehicle.price = _parse_decimal(ag_price)
        ext_color = card.get("data-ag-ext-color")
        if ext_color:
            vehicle.data["exterior_color"] = ext_color
        vehicles.append(vehicle)
    return vehicles


def _parse_team_velocity_inventory(soup: BeautifulSoup, base_url: Optional[str]) -> List[ParsedVehicle]:
    vehicles: List[ParsedVehicle] = []
    cards = soup.select(".inventory-item, .vehicle-card")
    for card in cards:
        vehicle = ParsedVehicle(data={})
        vin_tag = card.find(lambda tag: tag.name in {"span", "div"} and "vin" in tag.get_text(" ", strip=True).lower())
        if vin_tag:
            parts = vin_tag.get_text(" ", strip=True).split()
            for part in parts:
                if len(part) == 17 and part.isalnum():
                    vehicle.vin = part
                    break
        link = card.find("a", href=True)
        if link:
            href = link.get("href")
            if href:
                vehicle.url = href if href.startswith("http") else urljoin(base_url or "", href)
        price_tag = card.find(lambda tag: tag.name in {"span", "div"} and "$" in tag.get_text())
        if price_tag:
            vehicle.price = _parse_decimal(price_tag.get_text())
        vehicles.append(vehicle)
    return vehicles


def _parse_generic_inventory(soup: BeautifulSoup, base_url: Optional[str]) -> List[ParsedVehicle]:
    vehicles: List[ParsedVehicle] = []
    candidates = soup.select('[data-vin], .vehicle-card, .inventory-item')
    for card in candidates:
        vehicle = ParsedVehicle(data={})
        vehicle.vin = card.get("data-vin")
        link = card.find("a", href=True)
        if link:
            href = link.get("href")
            if href:
                vehicle.url = href if href.startswith("http") else urljoin(base_url or "", href)
        price_tag = card.find(lambda tag: tag.name in {"span", "div"} and "$" in tag.get_text())
        if price_tag:
            vehicle.price = _parse_decimal(price_tag.get_text())
        vehicles.append(vehicle)
    return vehicles
