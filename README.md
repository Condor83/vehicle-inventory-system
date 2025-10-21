# Vehicle Inventory & Pricing System

A comprehensive system for tracking vehicle inventory and pricing across dealership networks. This system ingests inventory data from spreadsheets, scrapes dealership websites for pricing information, and provides a powerful API and frontend for searching and analyzing vehicle pricing deltas.

## Features

- **Data Ingestion**: Import vehicle inventory from Excel/CSV spreadsheets
- **Web Scraping**: Automated scraping of dealership websites using Firecrawl.dev
- **Detail Fallback**: Automatically drills into vehicle detail pages when list views omit VIN or pricing
- **Price Tracking**: Historical tracking of price changes and special offers
- **Pricing Analytics**: Calculate and visualize pricing deltas from MSRP
- **RESTful API**: Comprehensive FastAPI backend with full CRUD operations
- **Search & Filter**: Advanced search capabilities across inventory
- **Dealer Management**: Configure and manage multiple dealership sources
- **Async Processing**: Celery-based task queue for background scraping jobs

## System Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  React Frontend │────▶│  FastAPI Backend │────▶│  PostgreSQL DB  │
└─────────────────┘     └──────────────────┘     └─────────────────┘
                               │
                               ├──────────────────┐
                               ▼                  ▼
                        ┌──────────────┐    ┌─────────────┐
                        │ Firecrawl.dev│    │    Celery   │
                        │   Scraping   │    │  Task Queue │
                        └──────────────┘    └─────────────┘
                                                   │
                                                   ▼
                                             ┌─────────────┐
                                             │    Redis    │
                                             └─────────────┘
```

## Prerequisites

- Python 3.9+
- PostgreSQL 13+
- Redis (for Celery task queue)
- Node.js 16+ (for frontend)
- Firecrawl.dev API key (for web scraping)

## Installation

### Backend Setup

1. **Clone the repository**
```bash
cd vehicle-inventory-system
```

2. **Create Python virtual environment**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\\Scripts\\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment variables**
```bash
cp .env.example .env
# Edit .env with your configuration
```

Required environment variables:
- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string
- `FIRECRAWL_API_KEY`: Your Firecrawl.dev API key
- `SECRET_KEY`: Secret key for JWT tokens

5. **Initialize database**
```bash
# Create the database
createdb vehicle_inventory

# Run migrations
alembic upgrade head
```

6. **Start the backend server**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`
API documentation: `http://localhost:8000/api/docs`

### Celery Setup (Optional - for background tasks)

In a separate terminal:
```bash
cd backend
source venv/bin/activate
celery -A app.tasks worker --loglevel=info
```

For task monitoring (optional):
```bash
celery -A app.tasks flower
```

## API Usage

### Authentication
The API uses JWT tokens for authentication. First, create a dealer account:

```bash
curl -X POST "http://localhost:8000/api/v1/dealers" \\
  -H "Content-Type: application/json" \\
  -d '{
    "name": "Example Motors",
    "code": "EXM001",
    "homepage_url": "https://examplemotors.com",
    "backend_type": "CDK"
  }'
```

### Import Spreadsheet

```bash
curl -X POST "http://localhost:8000/api/v1/import/spreadsheet" \\
  -F "file=@inventory.xlsx" \\
  -F "dealer_id=1" \\
  -F "update_existing=true"
```

### Search Inventory

```bash
curl "http://localhost:8000/api/v1/inventory?dealer_id=1&make=Toyota&model=Camry"
```

### Get Price Deltas

```bash
curl "http://localhost:8000/api/v1/inventory/price-deltas?min_delta=1000&sort_by=delta"
```

### Trigger Scraping

```bash
curl -X POST "http://localhost:8000/api/v1/scraping/trigger/1" \\
  -H "Content-Type: application/json" \\
  -d '{
    "scraping_type": "inventory_list",
    "target_make": "Toyota",
    "target_model": "Camry"
  }'
```

## Spreadsheet Format

The system accepts Excel (.xlsx, .xls) and CSV files with the following columns:

### Required Columns
- `VIN`: 17-character Vehicle Identification Number

### Optional but Recommended
- `Make`: Vehicle manufacturer
- `Model`: Vehicle model name
- `Year`: Model year
- `Trim`: Trim level/package
- `Stock_Number`: Dealer's stock number
- `Price` or `Advertised_Price`: Current selling price
- `MSRP`: Manufacturer's Suggested Retail Price
- `Invoice_Price`: Dealer invoice price
- `Status`: Availability status (available, sold, pending)
- `Mileage`: Current mileage
- `Exterior_Color`: External color
- `Interior_Color`: Interior color
- `Body_Style`: Vehicle type (Sedan, SUV, Truck, etc.)
- `Engine`: Engine specifications
- `Transmission`: Transmission type
- `Drivetrain`: Drive type (FWD, RWD, AWD, 4WD)
- `Fuel_Type`: Fuel type (Gas, Electric, Hybrid, etc.)
- `Special_Offers`: Any special pricing or offers

## Database Schema

### Core Tables

- **dealers**: Dealership information and configuration
- **vehicles**: Vehicle master data (VIN, make, model, specs)
- **dealer_inventory**: Links vehicles to dealers with pricing
- **price_history**: Tracks all price changes over time
- **scraping_logs**: Logs of all scraping operations

## Scraping Configuration

### URL Pattern Templates

Configure URL patterns for each dealer in the `scraping_config` JSON field:

```json
{
  "inventory_url_template": "https://dealer.com/inventory/{make}/{model}",
  "vehicle_url_template": "https://dealer.com/vehicle/{vin}",
  "selectors": {
    "price": ".price-value",
    "vin": ".vehicle-vin",
    "special_offers": ".special-offer-badge"
  }
}
```

### Firecrawl Integration

The system uses Firecrawl.dev's semantic scraping capabilities. Configure semantic instructions:

```json
{
"firecrawl_instructions": [
    "Find the advertised vehicle price",
    "Extract VIN number",
    "Identify special offers or discounts",
    "Get vehicle specifications"
  ]
}
```

## Documentation & Navigation

- Repository overview: [`map.yaml`](./map.yaml)
- Service guides: [`docs/services/`](./docs/services/)
- Script guides: [`docs/scripts/`](./docs/scripts/)
- Session history & datasets: [`docs/`](./docs/)

## Development

### Running Tests

```bash
cd backend
pytest tests/ -v
```

### Database Migrations

Create a new migration:
```bash
alembic revision --autogenerate -m "Description of changes"
```

Apply migrations:
```bash
alembic upgrade head
```

### Code Structure

```
backend/
├── app/
│   ├── api/           # API endpoints
│   ├── core/          # Core configuration
│   ├── models/        # SQLAlchemy models
│   ├── schemas/       # Pydantic schemas
│   ├── services/      # Business logic
│   ├── tasks/         # Celery tasks
│   └── main.py        # FastAPI application
├── alembic/           # Database migrations
├── tests/             # Test suite
└── requirements.txt   # Dependencies
```

## Frontend (To Be Implemented)

The React frontend will provide:
- Dashboard with inventory overview
- Advanced search interface
- Price delta visualization
- Dealer management UI
- Scraping job monitoring
- Export functionality

## Scaling Considerations

For large-scale deployments (100+ dealers):

1. **Database Optimization**
   - Add appropriate indexes on frequently queried columns
   - Implement database partitioning by dealer_id
   - Use read replicas for search queries

2. **Caching**
   - Implement Redis caching for frequently accessed data
   - Cache search results and price calculations

3. **Async Processing**
   - Use multiple Celery workers for parallel scraping
   - Implement rate limiting per dealer domain
   - Add retry logic with exponential backoff

4. **Monitoring**
   - Set up application monitoring (e.g., Sentry)
   - Implement health checks and alerting
   - Track scraping success rates and errors

## Troubleshooting

### Common Issues

1. **Database Connection Error**
   - Verify PostgreSQL is running
   - Check DATABASE_URL in .env file
   - Ensure database exists: `createdb vehicle_inventory`

2. **Import Failures**
   - Check spreadsheet column names match expected format
   - Verify VINs are valid 17-character strings
   - Check logs for specific error messages

3. **Scraping Issues**
   - Verify Firecrawl API key is valid
   - Check dealer URL configuration
   - Review scraping logs in database

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

This project is proprietary software. All rights reserved.

## Support

For issues and questions, please create an issue in the project repository.
