#!/usr/bin/env python3
"""
One-off helper to correct homepage and inventory URL templates
for specific dealers where automatic detection fell short.

Run:
    python3 backend/scripts/update_dealer_urls.py
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).parent.parent / ".env")

from app.core.database import SessionLocal  # noqa: E402
from app.models import Dealer  # noqa: E402


URL_UPDATES = [
    # St. Charles Toyota – fix homepage and prefer SmartPath
    {
        "code": "12138",
        "homepage": "https://www.stcharlestoyota.com",
        "inventory": "https://smartpath.stcharlestoyota.net/inventory/search?dealerCd=12138&series={model_series}&source=t3&type=new",
    },
    # St. Cloud Toyota – CDK site using /new-vehicles/?model=
    {
        "code": "22021",
        "inventory": "https://www.stcloudtoyota.com/new-vehicles/?model={model_plus}",
    },
    # Mungenast Alton Toyota – geo-specific DealerSocket URL
    {
        "code": "12112",
        "inventory": "https://www.altontoyota.com/search/new-toyota-{model_slug}-alton-il/?cy=62002&md={model_id}&tp=new",
    },
    # Marion Toyota – CDK site using ?model=
    {
        "code": "12153",
        "inventory": "https://www.mariontoyota.com/new-inventory/index.htm?model={model_plus}",
    },
    # Brian Bemis Toyota / DeKalb – DealerInspire new-vehicles filter
    {
        "code": "12151",
        "inventory": "https://www.dekalbtoyota.com/new-vehicles/?model={model_plus}",
    },
    # Advantage Toyota River Oaks – prefer SmartPath endpoint
    {
        "code": "12159",
        "inventory": "https://smartpath.advantagetoyotariveroaks.com/inventory/search?dealerCd=12159&series={model_series}&source=t3&zipcode=60419&type=new",
    },
    # Toyota on Edens – SmartPath domain
    {
        "code": "12167",
        "inventory": "https://smartpath.toyotaonedens.com/inventory/search?dealerCd=12167&series={model_series}&source=t3&type=new",
    },
    # AN Toyota Libertyville – correct homepage + SmartPath
    {
        "code": "12144",
        "homepage": "https://www.autonationtoyotalibertyville.com",
        "inventory": "https://smartpath.autonationtoyotalibertyville.com/inventory/search?dealerCd=12144&series={model_series}&source=t3&zipcode=60048&type=new",
    },
    # Romeoville Toyota – SmartPath domain
    {
        "code": "12133",
        "inventory": "https://smartpath.romeovilletoyota.com/inventory/search?dealerCd=12133&series={model_series}&source=t3&zipcode=60446&type=new",
    },
    # Toyota of Terre Haute – SmartPath domain
    {
        "code": "13069",
        "inventory": "https://smartpath.toyotaofterrehaute.com/inventory/search?dealerCd=13069&series={model_series}&source=t3&zipcode=47802&type=new",
    },
    # Atlantic Toyota – DealerSocket ModelAndTrim
    {
        "code": "20153",
        "inventory": "https://www.atlantictoyotany.com/searchnew.aspx?ModelAndTrim={model_plus}",
    },
    # Jeff Wyler Toyota Clarksville – CDK model filter
    {
        "code": "13047",
        "inventory": "https://jeffwylerclarksvilletoyota.com/new-inventory/index.htm?make=Toyota&model={model_plus}",
    },
    # Team Toyota – DealerSocket ModelAndTrim pattern
    {
        "code": "13060",
        "inventory": "https://www.team-toyota.com/searchnew.aspx?ModelAndTrim={model_plus}",
    },
]


def apply_updates() -> None:
    session = SessionLocal()
    try:
        for entry in URL_UPDATES:
            dealer = session.query(Dealer).filter(Dealer.code == entry["code"]).first()
            if not dealer:
                print(f"[WARN] Dealer code {entry['code']} not found")
                continue

            if entry.get("homepage"):
                dealer.homepage_url = entry["homepage"]

            if entry.get("inventory"):
                dealer.inventory_url_template = entry["inventory"]

            print(
                f"[OK] Updated {dealer.code} - {dealer.name}: "
                f"homepage={dealer.homepage_url} "
                f"inventory_template={dealer.inventory_url_template}"
            )

        session.commit()
        print("All updates committed.")
    except Exception as exc:  # pragma: no cover
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    apply_updates()
