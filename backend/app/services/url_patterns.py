"""URL pattern definitions and utilities for different dealer backend systems."""

from enum import Enum
from typing import Dict, List, Optional, Tuple
import re
from urllib.parse import quote, urlencode


class DealerBackendType(Enum):
    """Enumeration of dealer website backend types."""
    CDK_GLOBAL = "CDK_GLOBAL"  # dealer.com platform
    DEALER_INSPIRE = "DEALER_INSPIRE"  # DealerInspire platform
    DEALER_SOCKET = "DEALER_SOCKET"  # DealerSocket/ASPX systems
    FOX_DEALER = "FOX_DEALER"  # Fox Dealer platform
    DEALER_PROCESS = "DEALER_PROCESS"  # DealerProcess/Express
    DEALER_ALCHEMY = "DEALER_ALCHEMY"  # DealerAlchemy
    DEALER_VENOM = "DEALER_VENOM"  # DealerVenom platform
    TEAM_VELOCITY = "TEAM_VELOCITY"  # Team Velocity Marketing (Sincro/Ansira)
    DEALERON = "DEALERON"  # DealerOn platform
    CUSTOM = "CUSTOM"  # Custom or unknown systems
    UNKNOWN = "UNKNOWN"  # Not yet classified
    MINIMAL_SITE = "MINIMAL_SITE"  # Minimal or placeholder sites


class URLPatternConfig:
    """Configuration for URL patterns by backend type."""

    # Model ID mappings for DealerSocket and similar systems
    TOYOTA_MODEL_IDS = {
        "land-cruiser": "306",
        "4runner": "298",
        "camry": "300",
        "corolla": "301",
        "highlander": "302",
        "rav4": "303",
        "tacoma": "304",
        "tundra": "305",
        "prius": "307",
        "sienna": "308",
        "grand-highlander": "309",
        "crown": "310",
        "gr86": "311",
        "supra": "312",
        "sequoia": "313",
        "venza": "314",
        "c-hr": "315",
    }

    # URL templates by backend type
    URL_TEMPLATES = {
        DealerBackendType.CDK_GLOBAL: {
            "new": "/new-inventory/index.htm?make=Toyota&model={model}&gvBodyStyle={body_style}",
            "used": "/used-inventory/index.htm?make=Toyota&model={model}",
            "certified": "/certified-inventory/index.htm?make=Toyota&model={model}",
            "model_format": "space_plus",  # Land Cruiser -> Land+Cruiser
            "requires_body_style": True,
        },
        DealerBackendType.DEALER_INSPIRE: {
            "new": "/new-vehicles/{model_slug}/",
            "used": "/used-vehicles/{model_slug}/",
            "new_filtered": "/new-vehicles/?_dFR[model][0]={model_encoded}",
            "model_format": "hyphen",  # Land Cruiser -> land-cruiser
            "requires_body_style": False,
        },
        DealerBackendType.DEALER_SOCKET: [
            {
                "new": "/searchnew.aspx?model={model}",
                "used": "/searchused.aspx?model={model}",
                "all": "/searchall.aspx?model={model}",
                "model_format": "space_encoded",  # Land Cruiser -> Land%20Cruiser
            },
            {
                "new": "/search/new-toyota-{model_slug}/?md={model_id}&tp=new",
                "used": "/search/used-toyota-{model_slug}/?md={model_id}&tp=used",
                "model_format": "hyphen",
                "requires_model_id": True,
            },
            {
                # Geographic variant (detected from actual dealer sites)
                "new": "/search/new-toyota-{model_slug}-{city}-{state}/?cy={city_code}&md={model_id}&tp=new",
                "used": "/search/used-toyota-{model_slug}-{city}-{state}/?cy={city_code}&md={model_id}&tp=used",
                "model_format": "hyphen",
                "requires_model_id": True,
                "requires_geographic": True,
            }
        ],
        DealerBackendType.FOX_DEALER: {
            "new": "/inventory/new-toyota-{model_underscore}/",
            "used": "/inventory/used-toyota-{model_underscore}/",
            "new_filtered": "/inventory/?make=Toyota&model={model}",
            "model_format": "underscore",  # Land Cruiser -> land_cruiser
        },
        DealerBackendType.DEALER_ALCHEMY: {
            "new": "/new-vehicles/?model={model}",
            "used": "/used-vehicles/?model={model}",
            "smartpath": "https://smartpath.{domain}/inventory/search?dealerCd={dealer_code}&series={model_series}&source=t3",
            "model_format": "space_encoded",
        },
        DealerBackendType.DEALER_VENOM: {
            "new": "/new-vehicles/?make=Toyota&model={model_encoded}",
            "used": "/used-vehicles/?make=Toyota&model={model_encoded}",
            "model_format": "space_encoded",  # Land Cruiser -> Land%20Cruiser
        },
        DealerBackendType.TEAM_VELOCITY: {
            "new": "/inventory/new/toyota/{model_slug}",
            "used": "/inventory/used/toyota/{model_slug}",
            "certified": "/inventory/cpo/toyota/{model_slug}",
            "new_filtered": "/inventory/new/toyota/{model_slug}?paymenttype=cash&instock=true&intransit=true&inproduction=true",
            "model_format": "hyphen",  # Land Cruiser -> land-cruiser
        },
        DealerBackendType.DEALERON: {
            "new": "/new-inventory/?_dFR[make][0]=Toyota&_dFR[model][0]={model_encoded}",
            "used": "/used-inventory/?_dFR[make][0]=Toyota&_dFR[model][0]={model_encoded}",
            "certified": "/certified-inventory/?_dFR[make][0]=Toyota&_dFR[model][0]={model_encoded}",
            "model_format": "space_encoded",  # Land Cruiser -> Land%20Cruiser
        },
        DealerBackendType.DEALER_PROCESS: {
            "new": "/search/new-toyota-{model_slug}/?md={model_id}&tp=new",
            "express": "https://express.{domain}/inventory/Toyota/{model}",
            "model_format": "hyphen",
        },
    }

    # Body style mappings
    BODY_STYLES = {
        "land-cruiser": "SUV",
        "4runner": "SUV",
        "highlander": "SUV",
        "grand-highlander": "SUV",
        "rav4": "SUV",
        "sequoia": "SUV",
        "venza": "SUV",
        "c-hr": "SUV",
        "camry": "Sedan",
        "corolla": "Sedan",
        "crown": "Sedan",
        "prius": "Hatchback",
        "gr86": "Coupe",
        "supra": "Coupe",
        "tacoma": "Truck",
        "tundra": "Truck",
        "sienna": "Van",
    }


def detect_backend_type(markdown_content: str, homepage_url: str) -> Tuple[DealerBackendType, Dict]:
    """
    Detect the backend type from markdown content and homepage URL.

    Returns:
        Tuple of (backend_type, metadata_dict)
    """
    metadata = {"confidence": 0.0, "indicators": []}

    # CDK Global / dealer.com detection
    cdk_patterns = [
        r'images\.dealer\.com',
        r'pictures\.dealer\.com',
        r'/new-inventory/index\.htm',
        r'/used-inventory/index\.htm',
        r'gvBodyStyle=',
        r'cdn\.dealercustomerservice\.com',
    ]

    cdk_score = sum(1 for pattern in cdk_patterns if re.search(pattern, markdown_content, re.IGNORECASE))
    if cdk_score >= 2:
        metadata["confidence"] = min(cdk_score / len(cdk_patterns), 1.0)
        metadata["indicators"] = [p for p in cdk_patterns if re.search(p, markdown_content, re.IGNORECASE)]
        return DealerBackendType.CDK_GLOBAL, metadata

    # DealerInspire detection
    di_patterns = [
        r'di-uploads-pod\d+\.dealerinspire\.com',
        r'_dFR\[',
        r'/new-vehicles/',
        r'/used-vehicles/',
        r'dealerinspire\.com',
        r'DealerInspire',
    ]

    di_score = sum(1 for pattern in di_patterns if re.search(pattern, markdown_content, re.IGNORECASE))
    if di_score >= 2:
        metadata["confidence"] = min(di_score / len(di_patterns), 1.0)
        metadata["indicators"] = [p for p in di_patterns if re.search(p, markdown_content, re.IGNORECASE)]
        return DealerBackendType.DEALER_INSPIRE, metadata

    # DealerSocket / ASPX detection (including geographic variant)
    ds_patterns = [
        r'\.aspx',
        r'/searchnew\.aspx',
        r'/searchused\.aspx',
        r'AssetNet',
        r'DealerSocket',
        r'dealerimages\.dealereprocess\.com',
        r'/search/new-toyota-[\w-]+-[\w-]+-[a-z]{2}/\?cy=\d+&md=\d+',  # Geographic pattern
        r'/search/used-toyota-[\w-]+-[\w-]+-[a-z]{2}/\?cy=\d+&md=\d+',  # Used geographic
        r'/search/new-[\w-]+-[\w-]+-[a-z]{2}/\?cy=\d+',  # Generic geographic
        r'md=\d+&tp=(?:new|used|certified)',  # Model ID parameter pattern
    ]

    ds_score = sum(1 for pattern in ds_patterns if re.search(pattern, markdown_content, re.IGNORECASE))

    # Check specifically for geographic pattern (higher confidence)
    geographic_pattern = r'/search/new-toyota-[\w-]+-[\w-]+-[a-z]{2}/\?cy=\d+&md=\d+'
    if re.search(geographic_pattern, markdown_content, re.IGNORECASE):
        metadata["confidence"] = 0.9  # High confidence for geographic pattern
        metadata["indicators"] = ["DealerSocket Geographic Pattern"]
        metadata["variant"] = "geographic"
        return DealerBackendType.DEALER_SOCKET, metadata

    if ds_score >= 2:
        metadata["confidence"] = min(ds_score / len(ds_patterns), 1.0)
        metadata["indicators"] = [p for p in ds_patterns if re.search(p, markdown_content, re.IGNORECASE)]
        metadata["variant"] = "standard"
        return DealerBackendType.DEALER_SOCKET, metadata

    # Fox Dealer detection
    fox_patterns = [
        r'cdn\.foxdealer\.com',
        r'static\.foxdealer\.com',
        r'/inventory/new-toyota-',
        r'/inventory/\?',
        r'foxdealer',
    ]

    fox_score = sum(1 for pattern in fox_patterns if re.search(pattern, markdown_content, re.IGNORECASE))
    if fox_score >= 2:
        metadata["confidence"] = min(fox_score / len(fox_patterns), 1.0)
        metadata["indicators"] = [p for p in fox_patterns if re.search(p, markdown_content, re.IGNORECASE)]
        return DealerBackendType.FOX_DEALER, metadata

    # DealerAlchemy / DealerVenom detection
    da_patterns = [
        r'bucket\.dealeralchemist\.com',
        r'bucket\.dealervenom\.com',
        r'smartpath\.',
        r'dealeralchemist',
        r'dealervenom',
    ]

    da_score = sum(1 for pattern in da_patterns if re.search(pattern, markdown_content, re.IGNORECASE))
    if da_score >= 1:
        metadata["confidence"] = min(da_score / len(da_patterns), 1.0)
        metadata["indicators"] = [p for p in da_patterns if re.search(p, markdown_content, re.IGNORECASE)]
        return DealerBackendType.DEALER_ALCHEMY, metadata

    # Default to UNKNOWN
    metadata["confidence"] = 0.0
    return DealerBackendType.UNKNOWN, metadata


def format_model_name(model: str, format_type: str) -> str:
    """
    Format model name according to backend requirements.

    Args:
        model: Original model name (e.g., "Land Cruiser")
        format_type: Type of formatting needed

    Returns:
        Formatted model name
    """
    if format_type == "hyphen":
        # land-cruiser (lowercase with hyphens)
        return model.lower().replace(" ", "-")
    elif format_type == "underscore":
        # land_cruiser (lowercase with underscores)
        return model.lower().replace(" ", "_")
    elif format_type == "space_plus":
        # Land+Cruiser (preserve case, plus for spaces)
        return model.replace(" ", "+")
    elif format_type == "space_encoded":
        # Land%20Cruiser (URL encoded spaces)
        return quote(model)
    else:
        # Default: return as-is
        return model


def generate_inventory_url(
    dealer_homepage: str,
    backend_type: DealerBackendType,
    model: str,
    inventory_type: str = "new",
    dealer_code: Optional[str] = None
) -> List[str]:
    """
    Generate inventory URLs based on dealer backend type.

    Args:
        dealer_homepage: Base dealer website URL
        backend_type: Detected backend type
        model: Model name (e.g., "Land Cruiser")
        inventory_type: Type of inventory ("new", "used", "certified")
        dealer_code: Optional dealer code for some systems

    Returns:
        List of possible URLs to try
    """
    urls = []

    # Clean up homepage URL
    if not dealer_homepage.startswith("http"):
        dealer_homepage = "https://" + dealer_homepage
    if dealer_homepage.endswith("/"):
        dealer_homepage = dealer_homepage[:-1]

    # Get domain for special cases
    domain = dealer_homepage.replace("https://", "").replace("http://", "").replace("www.", "")

    # Normalize model name
    model_slug = format_model_name(model, "hyphen")
    model_underscore = format_model_name(model, "underscore")
    model_plus = format_model_name(model, "space_plus")
    model_encoded = format_model_name(model, "space_encoded")
    model_series = model_slug.replace("-", "")  # For smartpath

    # Get body style if needed
    body_style = URLPatternConfig.BODY_STYLES.get(model_slug, "")

    # Get model ID if available
    model_id = URLPatternConfig.TOYOTA_MODEL_IDS.get(model_slug, "")

    # Generate URLs based on backend type
    templates = URLPatternConfig.URL_TEMPLATES.get(backend_type, {})

    if isinstance(templates, list):
        # Multiple template options (like DealerSocket)
        for template_set in templates:
            if inventory_type in template_set:
                url_template = template_set[inventory_type]
                try:
                    url = dealer_homepage + url_template.format(
                        model=model_encoded,
                        model_slug=model_slug,
                        model_underscore=model_underscore,
                        model_id=model_id,
                        model_series=model_series,
                        body_style=body_style,
                        domain=domain,
                        dealer_code=dealer_code or "",
                    )
                except KeyError:
                    continue
                else:
                    urls.append(url)
    elif inventory_type in templates:
        url_template = templates[inventory_type]
        try:
            url = dealer_homepage + url_template.format(
                model=model_encoded,
                model_slug=model_slug,
                model_underscore=model_underscore,
                model_plus=model_plus,
                model_encoded=model_encoded,
                model_id=model_id,
                model_series=model_series,
                body_style=body_style,
                domain=domain,
                dealer_code=dealer_code or "",
            )
        except KeyError:
            url = None
        if url:
            urls.append(url)

        # Add alternative filtered URL if available
        if f"{inventory_type}_filtered" in templates:
            url_template = templates[f"{inventory_type}_filtered"]
            try:
                url = dealer_homepage + url_template.format(
                    model=model_encoded,
                    model_slug=model_slug,
                    model_underscore=model_underscore,
                    model_plus=model_plus,
                    model_encoded=model_encoded,
                    model_id=model_id,
                    model_series=model_series,
                    body_style=body_style,
                )
            except KeyError:
                url = None
            if url:
                urls.append(url)

        # Add SmartPath URL when available
        if "smartpath" in templates:
            smartpath_template = templates["smartpath"]
            try:
                smartpath_url = smartpath_template.format(
                    model=model_encoded,
                    model_slug=model_slug,
                    model_underscore=model_underscore,
                    model_plus=model_plus,
                    model_encoded=model_encoded,
                    model_id=model_id,
                    model_series=model_series,
                    body_style=body_style,
                    domain=domain,
                    dealer_code=dealer_code or "",
                )
            except KeyError:
                smartpath_url = None
            if smartpath_url:

                # Append inventory type hint when template does not specify it
                smartpath_type_map = {
                    "new": "new",
                    "used": "used",
                    "certified": "cpo",
                }
                if "{type" not in smartpath_template and inventory_type in smartpath_type_map:
                    smartpath_url = f"{smartpath_url}&type={smartpath_type_map[inventory_type]}"

                urls.append(smartpath_url)

    # Add fallback generic patterns if no specific URLs generated
    if not urls:
        urls.extend([
            f"{dealer_homepage}/new-vehicles/{model_slug}/",
            f"{dealer_homepage}/new-inventory/index.htm?make=Toyota&model={model_plus}",
            f"{dealer_homepage}/searchnew.aspx?model={model_encoded}",
            f"{dealer_homepage}/inventory/new-toyota-{model_underscore}/",
        ])

    return urls


def extract_inventory_urls_from_markdown(markdown_content: str) -> List[str]:
    """
    Extract potential inventory URLs from markdown content.

    Args:
        markdown_content: Scraped markdown content

    Returns:
        List of inventory-related URLs found
    """
    inventory_urls = []

    # Patterns to find inventory URLs
    patterns = [
        r'href="([^"]*(?:inventory|vehicles?|search(?:new|used|all)|cars?)(?:[/?][^"]*)?)"',
        r'\[([^\]]*)\]\(([^)]*(?:inventory|vehicles?|search)(?:[/?][^)]*)?)\)',
        r'(?:https?://[^\s]+(?:inventory|vehicles?|search)[^\s]*)',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, markdown_content, re.IGNORECASE)
        if isinstance(matches[0], tuple) if matches else None:
            # Handle tuple results from groups
            inventory_urls.extend([m[-1] for m in matches])
        else:
            inventory_urls.extend(matches)

    # Filter and clean URLs
    cleaned_urls = []
    for url in inventory_urls:
        # Skip image URLs, CSS, JS
        if any(ext in url.lower() for ext in ['.jpg', '.png', '.gif', '.css', '.js', '.svg']):
            continue
        # Skip anchor links
        if url.startswith('#'):
            continue
        cleaned_urls.append(url)

    return list(set(cleaned_urls))  # Remove duplicates
