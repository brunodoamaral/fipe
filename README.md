# FIPE Python Client

A Python client for the FIPE (Fundação Instituto de Pesquisas Econômicas) API that provides vehicle pricing information in Brazil.

## Features

- **Rate Limiting**: Configurable delay between requests (default 200ms)
- **Retry Logic**: Exponential backoff with configurable retry attempts (default 3 retries)
- **Error Handling**: Proper handling of FIPE-specific error responses
- **Type Safety**: Full type hints and dataclasses for all data models
- **Environment Configuration**: Configurable via environment variables

## Installation

1. Install the required dependencies:
```bash
pip install -r requirements.txt
```

2. Import and use the client:
```python
from src import fipe_client, PriceParams
```

## Configuration

The client can be configured using environment variables:

- `RATE_LIMIT_MS`: Delay between requests in milliseconds (default: 200)
- `MAX_RETRIES`: Maximum number of retry attempts (default: 3)
- `ALLOWED_BRANDS`: Comma-separated list of allowed brand codes (optional)

Example:
```bash
export RATE_LIMIT_MS=300
export MAX_RETRIES=5
export ALLOWED_BRANDS="1,2,3"
```

## Usage

### Basic Usage

```python
from src import fipe_client, PriceParams

# Get reference tables
tables = fipe_client.get_reference_tables()
latest_table = tables[0]

# Get brands
brands = fipe_client.get_brands(latest_table.Codigo)

# Get models for a specific brand
models_response = fipe_client.get_models(latest_table.Codigo, brands[0].Value)

# Get years for a specific model
years = fipe_client.get_years(
    latest_table.Codigo, 
    brands[0].Value, 
    str(models_response.Modelos[0].Value)
)

# Get price for specific vehicle
year_num, fuel_code = fipe_client.parse_year_value(years[0].Value)
price_params = PriceParams(
    referenceCode=latest_table.Codigo,
    brandCode=brands[0].Value,
    modelCode=str(models_response.Modelos[0].Value),
    year=str(year_num),
    fuelCode=fuel_code
)

price = fipe_client.get_price(price_params)
print(f"Price: {price.Valor}")
```

### Utility Functions

The client provides utility functions for parsing FIPE data:

```python
# Parse year value from "2020-1" format
year, fuel_code = fipe_client.parse_year_value("2020-1")

# Parse price from "R$ 4.147,00" format to float
price_float = fipe_client.parse_price_value("R$ 4.147,00")  # Returns 4147.0

# Parse reference month from "dezembro/2025" format
month, year = fipe_client.parse_reference_month("dezembro/2025")  # Returns (12, 2025)
```

## API Methods

### `get_reference_tables() -> List[ReferenceTable]`
Get all available reference tables.

### `get_reference_tables_2025() -> List[ReferenceTable]`
Get reference tables for 2025 only.

### `get_brands(reference_code: int) -> List[Brand]`
Get all brands for a given reference table.

### `get_models(reference_code: int, brand_code: str) -> ModelsResponse`
Get all models for a given reference table and brand.

### `get_years(reference_code: int, brand_code: str, model_code: str) -> List[Year]`
Get all years for a given reference table, brand, and model.

### `get_price(params: PriceParams) -> Price`
Get price for specific vehicle parameters.

## Data Models

The client uses dataclasses for type safety:

- `ReferenceTable`: Reference table information
- `Brand`: Brand information
- `Model`: Model information
- `Year`: Year and fuel code information
- `ModelsResponse`: Response containing models and optional years
- `Price`: Complete price information
- `PriceParams`: Parameters for price queries

## Error Handling

The client raises `FipeClientError` for API-related errors:

```python
from src import fipe_client, FipeClientError

try:
    tables = fipe_client.get_reference_tables()
except FipeClientError as e:
    print(f"FIPE API error: {e}")
```

## Example

Run the example script to see the client in action:

```bash
python -m src.example
```

## API Endpoints

The client uses the following FIPE API endpoints:

- Base URL: `https://veiculos.fipe.org.br/api/veiculos`
- Vehicle Type: Cars (hardcoded to 1)
- Endpoints:
  - `ConsultarTabelaDeReferencia`: Get reference tables
  - `ConsultarMarcas`: Get brands
  - `ConsultarModelos`: Get models
  - `ConsultarAnoModelo`: Get years
  - `ConsultarValorComTodosParametros`: Get price

## License

This project is provided as-is for educational and research purposes.