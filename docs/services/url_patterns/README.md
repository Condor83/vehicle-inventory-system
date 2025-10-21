# URL Pattern Utilities (`backend/app/services/url_patterns.py`)

This module centralises backend-specific URL templates and detection logic for the dealer network.

## Responsibilities

- Define `DealerBackendType` and `URLPatternConfig.URL_TEMPLATES`, covering CDK, DealerSocket, Dealer Inspire, SmartPath, Team Velocity, and other platforms.
- Provide helper functions to format model strings (`format_model_name`) and map Toyota models to backend-specific IDs / body styles.
- Offer `generate_inventory_url()` to translate a dealer’s homepage + backend type into a curated list of candidate inventory URLs.
- Supply `detect_backend_type()` to infer the backend from scraped markdown—useful when onboarding new dealers.

## Recent Enhancements

- Added CDK support for `?model=` pages and DealerSocket support for `ModelAndTrim=` routes.
- Included SmartPath fallbacks for every dealer so we can point directly at Toyota’s cloud-hosted inventory when available.
- Extended DealerOn templates to cover `searchnew.aspx?ModelAndTrim=` variants used by Atlantic Toyota and similar stores.

## When to Update

- Add new templates whenever you encounter a novel dealer backend pattern; the scraping service will pick them up automatically.
- Update model/body-style mappings if we begin scraping additional Toyota models or other makes.
