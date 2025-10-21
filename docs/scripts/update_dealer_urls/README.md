# `update_dealer_urls.py`

Maintenance helper used to patch homepage URLs and inventory templates for specific dealers.

## Usage

```bash
python3 backend/scripts/update_dealer_urls.py
```

The script’s `URL_UPDATES` list contains dealer codes plus new `homepage` / `inventory` templates. Edit that list before running to apply further corrections.

## When to Run

- After identifying a dealer whose stored URL no longer points to the correct inventory page.
- When onboarding new SmartPath domains or geo-specific DealerSocket links.
- Any time a manual correction needs to be repeatable (the script is idempotent—safe to rerun).

## How It Works

1. Loads `backend/.env` for database credentials.
2. Iterates over the `URL_UPDATES` table and applies home/inventory template overrides.
3. Prints a short audit line per dealer and commits the transaction.

**Note:** Keep the list sorted or grouped by recent fixes to ease future maintenance.
