"""
FIPE Python Client

A Python client for the FIPE (Fundação Instituto de Pesquisas Econômicas) API
that provides vehicle pricing information in Brazil.
"""

from .config import config
from .data_models import (
    ReferenceTable, Brand, Model, ModelsResponse, Year, Price, 
    FipeError, PriceParams
)
from .fipe_client import FipeClient, FipeClientError, fipe_client

__version__ = "1.0.0"
__all__ = [
    "config",
    "ReferenceTable", "Brand", "Model", "ModelsResponse", "Year", "Price",
    "FipeError", "PriceParams",
    "FipeClient", "FipeClientError", "fipe_client"
]