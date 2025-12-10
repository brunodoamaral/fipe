from dataclasses import dataclass
from typing import List, Optional


@dataclass
class ReferenceTable:
    """Reference table data model."""
    Codigo: int
    Mes: str


@dataclass
class Brand:
    """Brand data model."""
    Label: str
    Value: str


@dataclass
class Model:
    """Model data model."""
    Label: str
    Value: int


@dataclass
class Year:
    """Year data model with format: "2020-1" (year-fuelCode)."""
    Label: str
    Value: str


@dataclass
class ModelsResponse:
    """Models response containing both models and optional years."""
    Modelos: List[Model]
    Anos: Optional[List[Year]] = None


@dataclass
class Price:
    """Complete price response data model."""
    Valor: str
    Marca: str
    Modelo: str
    AnoModelo: int
    Combustivel: str
    CodigoFipe: str
    MesReferencia: str
    Autenticacao: str
    TipoVeiculo: int
    SiglaCombustivel: str
    DataConsulta: str


@dataclass
class FipeError:
    """FIPE error response data model."""
    codigo: str
    erro: str


@dataclass
class PriceParams:
    """Parameters for price query."""
    referenceCode: int
    brandCode: str
    modelCode: str
    year: str
    fuelCode: int