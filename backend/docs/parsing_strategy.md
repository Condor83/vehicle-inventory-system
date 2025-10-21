# Vehicle Data Parsing Strategy

## Overview
Based on extensive testing of dealer VDP (Vehicle Detail Pages), we've identified key patterns and challenges for extracting vehicle data at scale while minimizing costs.

## Key Findings

### Price Display Patterns by Backend

#### CDK Global (37.6% of dealers)
- **Challenge**: Most complex pricing display
- **Patterns Found**:
  1. **Static in main content** (Jeff Wyler): Price visible in markdown
  2. **Static outside main content** (Toyota of Fayetteville #1): Requires full page scrape
  3. **Dynamically rendered** (Toyota of Fayetteville #2): JavaScript-rendered, not in markdown

- **Price Labels**: "TSRP", "Total SRP", "Total Suggested Retail Price"
- **Price Location**: Variable - can be in pricing section, summary, or dynamically injected

#### DealerSocket (31.5% of dealers)
- More consistent pricing display
- Usually in structured data sections
- Pattern: `"salePrice": "$XX,XXX"`

#### DealerInspire (25.5% of dealers)
- Pricing typically in dedicated price section
- Clear labeling with "Internet Price" or "Sale Price"

## Cost-Effective Scraping Pipeline

### Recommended Approach

```
1. Inventory Page Scrape (Low Cost)
   ↓
2. Extract VDP URLs locally
   ↓
3. VDP Scrape with markdown (Low Cost)
   ↓
4. Local parsing attempt
   ↓
5. If price not found → Selective extract (High Cost, only when needed)
```

### Cost Analysis
- **Scrape (markdown)**: ~1 credit per page
- **Extract (LLM)**: ~300-500 credits per page
- **Strategy**: Use extract only for ~5-10% of vehicles where markdown parsing fails

## Local Parsing Implementation

### Python Parser Example

```python
import re
from typing import Dict, Optional, Any
import json

class VehicleDataParser:
    """Parse vehicle data from markdown with fallback strategies."""

    # Price patterns in order of preference
    PRICE_PATTERNS = [
        (r'Total SRP[:\s]*\$?([\d,]+)', 'total_srp'),
        (r'TSRP[:\s]*\$?([\d,]+)', 'tsrp'),
        (r'Total Suggested Retail Price[:\s]*\$?([\d,]+)', 'tsrp'),
        (r'Internet Price[:\s]*\$?([\d,]+)', 'internet_price'),
        (r'Sale Price[:\s]*\$?([\d,]+)', 'sale_price'),
        (r'MSRP[:\s]*\$?([\d,]+)', 'msrp'),
        (r'"salePrice"[:\s]*"\$?([\d,]+)"', 'sale_price'),  # JSON format
        (r'data-price="(\d+)"', 'data_price'),  # HTML attributes
    ]

    def parse_vehicle(self, markdown: str, backend_type: str) -> Dict[str, Any]:
        """Parse vehicle data from markdown."""
        vehicle = {
            'vin': self._extract_vin(markdown),
            'price': None,
            'price_type': None,
            'requires_extract': False
        }

        # Try to extract price
        price_info = self._extract_price(markdown, backend_type)
        vehicle.update(price_info)

        # Extract other details
        vehicle['year'] = self._extract_year(markdown)
        vehicle['make'] = 'Toyota'  # Known for this system
        vehicle['model'] = self._extract_model(markdown)
        vehicle['trim'] = self._extract_trim(markdown)
        vehicle['exterior_color'] = self._extract_color(markdown, 'exterior')
        vehicle['interior_color'] = self._extract_color(markdown, 'interior')
        vehicle['mpg'] = self._extract_mpg(markdown)

        return vehicle

    def _extract_price(self, markdown: str, backend_type: str) -> Dict[str, Any]:
        """Extract price with backend-specific strategies."""

        # CDK Global requires special handling
        if backend_type == 'CDK_GLOBAL':
            # Try all patterns, prices might be anywhere
            for pattern, price_type in self.PRICE_PATTERNS:
                match = re.search(pattern, markdown, re.IGNORECASE)
                if match:
                    price_str = match.group(1).replace(',', '')
                    try:
                        price = int(price_str)
                        # Validate price is reasonable (not just options)
                        if price > 20000:  # Minimum reasonable vehicle price
                            return {
                                'price': price,
                                'price_type': price_type,
                                'requires_extract': False
                            }
                    except ValueError:
                        continue

            # No price found - mark for extract
            return {
                'price': None,
                'price_type': None,
                'requires_extract': True
            }

        # Standard pattern matching for other backends
        for pattern, price_type in self.PRICE_PATTERNS:
            match = re.search(pattern, markdown, re.IGNORECASE)
            if match:
                price_str = match.group(1).replace(',', '')
                try:
                    return {
                        'price': int(price_str),
                        'price_type': price_type,
                        'requires_extract': False
                    }
                except ValueError:
                    continue

        return {
            'price': None,
            'price_type': None,
            'requires_extract': True
        }

    def _extract_vin(self, markdown: str) -> Optional[str]:
        """Extract VIN number."""
        # VIN is 17 characters, alphanumeric
        vin_patterns = [
            r'VIN[:\s]*([A-Z0-9]{17})',
            r'Stock #[:\s]*([A-Z0-9]{17})',
            r'"vin"[:\s]*"([A-Z0-9]{17})"',
        ]

        for pattern in vin_patterns:
            match = re.search(pattern, markdown, re.IGNORECASE)
            if match:
                return match.group(1)
        return None

    def _extract_year(self, markdown: str) -> Optional[int]:
        """Extract model year."""
        patterns = [
            r'(202[4-6])\s+Toyota',
            r'New\s+(202[4-6])',
            r'"modelYear"[:\s]*"?(202[4-6])"?',
        ]

        for pattern in patterns:
            match = re.search(pattern, markdown)
            if match:
                return int(match.group(1))
        return None

    def _extract_model(self, markdown: str) -> Optional[str]:
        """Extract vehicle model."""
        models = [
            'Land Cruiser', 'Tacoma', 'Tundra', 'Camry', 'Corolla',
            'RAV4', 'Highlander', '4Runner', 'Prius', 'Sienna'
        ]

        for model in models:
            if model in markdown:
                return model
        return None

    def _extract_trim(self, markdown: str) -> Optional[str]:
        """Extract trim level."""
        patterns = [
            r'(SR5|TRD|Limited|Platinum|LE|XLE|SE|XSE)',
            r'Trim[:\s]*([A-Za-z0-9\s]+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, markdown)
            if match:
                return match.group(1).strip()
        return None

    def _extract_color(self, markdown: str, color_type: str) -> Optional[str]:
        """Extract exterior or interior color."""
        if color_type == 'exterior':
            patterns = [
                r'Exterior Color[:\s]*([A-Za-z\s]+)',
                r'Color[:\s]*([A-Za-z\s]+)Interior',
            ]
        else:
            patterns = [
                r'Interior Color[:\s]*([A-Za-z\s]+)',
                r'Interior[:\s]*([A-Za-z\s]+)',
            ]

        for pattern in patterns:
            match = re.search(pattern, markdown, re.IGNORECASE)
            if match:
                color = match.group(1).strip()
                # Clean up color name
                if len(color) < 30:  # Reasonable color name length
                    return color
        return None

    def _extract_mpg(self, markdown: str) -> Optional[Dict[str, int]]:
        """Extract fuel economy."""
        patterns = [
            r'(\d+)\s*city[/\s]+(\d+)\s*highway',
            r'Combined Fuel Economy[:\s]*(\d+)',
        ]

        # Try city/highway pattern
        match = re.search(patterns[0], markdown, re.IGNORECASE)
        if match:
            return {
                'city': int(match.group(1)),
                'highway': int(match.group(2))
            }

        # Try combined pattern
        match = re.search(patterns[1], markdown, re.IGNORECASE)
        if match:
            return {
                'combined': int(match.group(1))
            }

        return None
```

## Fallback Strategy for Dynamic Prices

### When to Use Extract

Only use expensive extract when:
1. Vehicle is high-priority (e.g., Land Cruiser, special editions)
2. Price not found in markdown AND backend is CDK_GLOBAL
3. Bulk pricing updates (batch multiple vehicles)

### Extract Optimization

When using extract:
```python
# Batch multiple URLs for efficiency
urls = [url1, url2, url3, ...]  # Up to 10 URLs

response = firecrawl_extract(
    urls=urls,
    prompt="Extract total vehicle price including all options",
    schema={
        "type": "object",
        "properties": {
            "vin": {"type": "string"},
            "totalPrice": {"type": "number"},
            "priceLabel": {"type": "string"}
        }
    }
)
```

## Backend-Specific Strategies

### CDK_GLOBAL
- Always scrape full page (no `onlyMainContent`)
- Check multiple price locations
- High likelihood of requiring extract fallback (~30% of vehicles)

### DEALER_SOCKET
- Can use `onlyMainContent: true` for faster scraping
- Prices usually in structured format
- Low extract requirement (~5%)

### DEALER_INSPIRE
- Consistent price placement
- Can use main content scraping
- Very low extract requirement (~2%)

### DEALERON
- Price in `/inventory/` section
- Structured data format
- Low extract requirement (~5%)

### SMARTPATH (Romeoville Toyota)
- Completely different system
- Uses API-based inventory
- May require separate API integration

## Implementation Recommendations

1. **Phase 1**: Implement local parser for 90% coverage
2. **Phase 2**: Add selective extract for high-value vehicles
3. **Phase 3**: Consider direct API integration for SmartPath-type systems
4. **Monitoring**: Track parse success rates by backend type

## Cost Projections

For 466 dealers with ~50 vehicles each (23,300 total):
- **Scrape-only approach**: ~23,300 credits
- **Scrape + 10% extract**: ~23,300 + 7,000 = ~30,300 credits
- **All extract approach**: ~11,650,000 credits (avoid!)

**Recommendation**: Use scrape + selective extract for 500x cost savings

## Next Steps

1. Implement the VehicleDataParser class
2. Test against sample of each backend type
3. Build extract fallback queue for failed parses
4. Monitor and adjust patterns based on real data