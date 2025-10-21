"""Unit tests for HTML parsing helpers."""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.html_parsers import parse_inventory_html, parse_vdp_html
from app.services.url_patterns import DealerBackendType


FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "html"


@pytest.mark.parametrize(
    "filename, backend, expectation",
    [
        (
            "tmp_CDK.html",
            DealerBackendType.CDK_GLOBAL,
            {
                "has_price": True,
                "has_status": True,
            },
        ),
        (
            "tmp_DealerOn.html",
            DealerBackendType.DEALERON,
            {
                "has_vin": True,
                "has_stock_number": True,
            },
        ),
    ],
)
def test_parse_inventory_html_snapshots(filename: str, backend: DealerBackendType, expectation: dict) -> None:
    html_path = FIXTURES_DIR / filename
    if not html_path.exists():
        pytest.skip(f"snapshot {filename} missing")

    html = html_path.read_text()
    vehicles = parse_inventory_html(html, backend, base_url="https://example.com")
    assert vehicles, f"Expected at least one vehicle for {filename}"

    first = vehicles[0]
    if expectation.get("has_vin"):
        assert first.get("vin"), "VIN should be populated"
    if expectation.get("has_stock_number"):
        assert first.get("stock_number"), "Stock number should be parsed"
    if expectation.get("has_price"):
        price = first.get("price") or first.get("advertised_price")
        assert isinstance(price, Decimal)
    if expectation.get("has_status"):
        status = first.get("status") or first.get("data", {}).get("status")
        assert status, "Status badge should be detected"


def test_parse_inventory_html_dealersocket_synthetic() -> None:
    html = """
    <div class=\"vehicle-card\" data-vin=\"1ABC12345DEF67890\">
        <a href=\"/inventory/vehicle-123\">View details</a>
        <span class=\"price\">$57,125</span>
    </div>
    """
    vehicles = parse_inventory_html(html, DealerBackendType.DEALER_SOCKET, base_url="https://dealer.test")
    assert vehicles
    vehicle = vehicles[0]
    assert vehicle["vin"] == "1ABC12345DEF67890"
    assert vehicle["url"] == "https://dealer.test/inventory/vehicle-123"
    assert isinstance(vehicle["price"], Decimal)


def test_parse_inventory_html_dealerinspire_synthetic() -> None:
    html = """
    <article class=\"vehicle-card\">
        <a class=\"cta\" href=\"/new-vehicles/example-car/\"></a>
        <div class=\"pricing\">
            <span class=\"price\">$63,500</span>
        </div>
        <div class=\"vin\">VIN: 5TDABRFH1SD123456</div>
    </article>
    """
    vehicles = parse_inventory_html(html, DealerBackendType.DEALER_INSPIRE, base_url="https://dealer.test")
    assert vehicles
    vehicle = vehicles[0]
    assert vehicle["vin"] == "5TDABRFH1SD123456"
    assert vehicle["url"] == "https://dealer.test/new-vehicles/example-car/"
    assert isinstance(vehicle["price"], Decimal)


def test_parse_inventory_html_team_velocity_synthetic() -> None:
    html = """
    <div class=\"inventory-item\">
        <a href=\"/inventory/new-toyota\" class=\"vehicle-link\">Link</a>
        <div class=\"details\">
            <span>VIN JT123456789012345</span>
            <div class=\"pricing\">$48,200</div>
        </div>
    </div>
    """
    vehicles = parse_inventory_html(html, DealerBackendType.TEAM_VELOCITY, base_url="https://dealer.test")
    assert vehicles
    vehicle = vehicles[0]
    assert vehicle["vin"] == "JT123456789012345"
    assert vehicle["url"] == "https://dealer.test/inventory/new-toyota"
    assert isinstance(vehicle["price"], Decimal)


def test_parse_vdp_html_extracts_core_fields() -> None:
    html = """
    <div>
        <span>VIN: 3N1AB7AP2KY123456</span>
        <div class=\"pricing\">Total SRP $55,995</div>
        <ul class=\"specs\">
            <li>Exterior Color: Ice Cap</li>
            <li>Interior Color: Black Fabric</li>
            <li>Engine: 3.5L V6</li>
            <li>Drive Type: 4WD</li>
            <li>Transmission: 8-Speed Automatic</li>
        </ul>
        <div class=\"status\">In Transit</div>
    </div>
    """
    parsed = parse_vdp_html(html)
    assert parsed.get("vin") == "3N1AB7AP2KY123456"
    assert parsed.get("price") == Decimal("55995")
    assert parsed.get("exterior_color") == "Ice Cap"
    assert parsed.get("interior_color") == "Black Fabric"
    assert parsed.get("engine") == "3.5L V6"
    assert parsed.get("drivetrain") == "4WD"
    assert parsed.get("transmission") == "8-Speed Automatic"
    assert parsed.get("status") == "In Transit"
