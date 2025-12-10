import time
import requests
import urllib3
from typing import List, Dict, Any, Optional
import re
import logging
from .config import config
from .data_models import (
    ReferenceTable, Brand, Model, ModelsResponse, Year, Price,
    FipeError, PriceParams
)

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)


BASE_URL = 'https://veiculos.fipe.org.br/api/veiculos'
VEHICLE_TYPE_CAR = 1


class FipeClientError(Exception):
    """Custom exception for FIPE client errors."""
    pass


class FipeClient:
    """FIPE API client with rate limiting and retry logic."""
    
    def __init__(self):
        self.last_request_time = 0.0
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'FIPE-Python-Client/1.0'
        })
    
    def _throttle(self) -> None:
        """Apply rate limiting between requests."""
        now = time.time()
        elapsed = now - self.last_request_time
        if elapsed < config.request_delay:
            time.sleep(config.request_delay - elapsed)
        self.last_request_time = time.time()
    
    def _request(self, endpoint: str, body: Dict[str, Any], retries: Optional[int] = None) -> Any:
        """Make a request to the FIPE API with retry logic."""
        if retries is None:
            retries = config.max_retries
        
        self._throttle()
        
        url = f"{BASE_URL}/{endpoint}"
        
        try:
            response = self.session.post(url, json=body, timeout=30, verify=False)
            
            if not response.ok:
                if retries > 0:
                    # Exponential backoff for 429 errors, starting with 5 seconds
                    if response.status_code == 429:
                        wait_time = 5.0 * (config.max_retries - retries + 1)  # 5s, 10s, 15s
                    else:
                        wait_time = 1.0
                    
                    logger.info(f"Waiting {wait_time}s before retry (attempt {config.max_retries - retries + 1}/{config.max_retries})")
                    time.sleep(wait_time)
                    return self._request(endpoint, body, retries - 1)
                raise FipeClientError(f"HTTP {response.status_code}: {response.reason}")
            
            data = response.json()
            
            # Check for FIPE error response
            if isinstance(data, dict) and 'erro' in data and 'codigo' in data:
                raise FipeClientError(f"FIPE error: {data['erro']}")
            
            return data
            
        except requests.exceptions.RequestException as e:
            if retries > 0:
                time.sleep(1.0)
                return self._request(endpoint, body, retries - 1)
            raise FipeClientError(f"Request failed: {str(e)}")
    
    def _parse_reference_tables(self, data: List[Dict[str, Any]]) -> List[ReferenceTable]:
        """Parse reference tables from API response."""
        return [ReferenceTable(Codigo=item['Codigo'], Mes=item['Mes']) for item in data]
    
    def _parse_brands(self, data: List[Dict[str, Any]]) -> List[Brand]:
        """Parse brands from API response."""
        return [Brand(Label=item['Label'], Value=item['Value']) for item in data]
    
    def _parse_models_response(self, data: Dict[str, Any]) -> ModelsResponse:
        """Parse models response from API response."""
        models = [Model(Label=item['Label'], Value=item['Value']) for item in data['Modelos']]
        years = None
        if 'Anos' in data and data['Anos']:
            years = [Year(Label=item['Label'], Value=item['Value']) for item in data['Anos']]
        return ModelsResponse(Modelos=models, Anos=years)
    
    def _parse_years(self, data: List[Dict[str, Any]]) -> List[Year]:
        """Parse years from API response."""
        return [Year(Label=item['Label'], Value=item['Value']) for item in data]
    
    def _parse_price(self, data: Dict[str, Any]) -> Price:
        """Parse price from API response."""
        return Price(
            Valor=data['Valor'],
            Marca=data['Marca'],
            Modelo=data['Modelo'],
            AnoModelo=data['AnoModelo'],
            Combustivel=data['Combustivel'],
            CodigoFipe=data['CodigoFipe'],
            MesReferencia=data['MesReferencia'],
            Autenticacao=data['Autenticacao'],
            TipoVeiculo=data['TipoVeiculo'],
            SiglaCombustivel=data['SiglaCombustivel'],
            DataConsulta=data['DataConsulta']
        )
    
    def get_reference_tables(self) -> List[ReferenceTable]:
        """Get all available reference tables."""
        data = self._request('ConsultarTabelaDeReferencia', {})
        return self._parse_reference_tables(data)
    
    def get_reference_tables_2025(self) -> List[ReferenceTable]:
        """Get reference tables for 2025 only."""
        all_tables = self.get_reference_tables()
        return [table for table in all_tables if '2025' in table.Mes]
    
    def get_brands(self, reference_code: int) -> List[Brand]:
        """Get all brands for a given reference table."""
        data = self._request('ConsultarMarcas', {
            'codigoTipoVeiculo': VEHICLE_TYPE_CAR,
            'codigoTabelaReferencia': reference_code
        })
        return self._parse_brands(data)
    
    def get_models(self, reference_code: int, brand_code: str) -> ModelsResponse:
        """Get all models for a given reference table and brand."""
        data = self._request('ConsultarModelos', {
            'codigoTipoVeiculo': VEHICLE_TYPE_CAR,
            'codigoTabelaReferencia': reference_code,
            'codigoMarca': brand_code
        })
        return self._parse_models_response(data)
    
    def get_years(self, reference_code: int, brand_code: str, model_code: str) -> List[Year]:
        """Get all years for a given reference table, brand, and model."""
        data = self._request('ConsultarAnoModelo', {
            'codigoTipoVeiculo': VEHICLE_TYPE_CAR,
            'codigoTabelaReferencia': reference_code,
            'codigoMarca': brand_code,
            'codigoModelo': model_code
        })
        return self._parse_years(data)
    
    def get_price(self, params: PriceParams) -> Price:
        """Get price for specific vehicle parameters."""
        data = self._request('ConsultarValorComTodosParametros', {
            'codigoTipoVeiculo': VEHICLE_TYPE_CAR,
            'codigoTabelaReferencia': params.referenceCode,
            'codigoMarca': params.brandCode,
            'codigoModelo': params.modelCode,
            'anoModelo': params.year,
            'codigoTipoCombustivel': params.fuelCode,
            'tipoConsulta': 'tradicional'
        })
        return self._parse_price(data)
    
    @staticmethod
    def parse_year_value(year_value: str) -> tuple[int, int]:
        """Parse year value from "2020-1" format to (year, fuel_code)."""
        parts = year_value.split('-')
        if len(parts) != 2:
            raise ValueError(f"Invalid year format: {year_value}")
        return int(parts[0]), int(parts[1])
    
    @staticmethod
    def parse_price_value(price_str: str) -> float:
        """Parse price from "R$ 4.147,00" format to float 4147.00."""
        # Remove currency symbol and spaces
        clean_price = price_str.replace('R$', '').strip()
        # Replace dots (thousands separator) and comma (decimal separator)
        clean_price = clean_price.replace('.', '').replace(',', '.')
        return float(clean_price)
    
    @staticmethod
    def parse_reference_month(month_str: str) -> tuple[int, int]:
        """Parse reference month from "dezembro/2025" to (month, year)."""
        months = {
            'janeiro': 1, 'fevereiro': 2, 'março': 3, 'abril': 4,
            'maio': 5, 'junho': 6, 'julho': 7, 'agosto': 8,
            'setembro': 9, 'outubro': 10, 'novembro': 11, 'dezembro': 12
        }
        
        parts = month_str.lower().split('/')
        if len(parts) != 2:
            raise ValueError(f"Invalid month format: {month_str}")
        
        month_name, year_str = parts
        if month_name not in months:
            raise ValueError(f"Unknown month: {month_name}")
        
        return months[month_name], int(year_str)


# Global client instance
fipe_client = FipeClient()