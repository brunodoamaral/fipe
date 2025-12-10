import os
import time
import logging
from dataclasses import dataclass
from typing import Optional, Callable, Set, List, Dict, Any
from .fipe_client import fipe_client, FipeClientError
from .csv_manager import CSVManager
from .data_models import PriceParams

logger = logging.getLogger(__name__)


@dataclass
class CrawlOptions:
    """Configuration options for the crawler."""
    reference_code: Optional[int] = None
    year: Optional[int] = None
    month: Optional[int] = None
    brand_code: Optional[str] = None
    model_code: Optional[str] = None
    classify: bool = False
    on_progress: Optional[Callable[[str], None]] = None
    output_dir: str = "dataset"
    delay: float = 1.0


class CrawlerProcessor:
    """Main crawler processor that converts TypeScript logic to use CSV files."""
    
    def __init__(self, csv_manager: Optional[CSVManager] = None, output_dir: str = "dataset"):
        """Initialize crawler processor."""
        self.csv_manager = csv_manager or CSVManager(data_dir=output_dir)
        
        # Parse ALLOWED_BRANDS from env (comma-separated brand codes)
        # If not set, all brands are crawled
        allowed_brands_env = os.getenv('ALLOWED_BRANDS')
        self.allowed_brands: Optional[Set[str]] = (
            set(allowed_brands_env.split(',')) if allowed_brands_env 
            else None
        )
    
    def parse_year_value(self, value: str) -> tuple[int, int]:
        """Parse year value from "2020-1" format to (year, fuel_code)."""
        parts = value.split('-')
        if len(parts) != 2:
            raise ValueError(f"Invalid year format: {value}")
        return int(parts[0]), int(parts[1])
    
    def parse_price(self, valor: str) -> float:
        """Parse price from "R$ 4.147,00" format to float."""
        # "R$ 4.147,00" -> 4147.00
        clean_price = valor.replace('R$ ', '').replace('.', '').replace(',', '.')
        return float(clean_price)
    
    def parse_reference_month(self, mes: str) -> tuple[int, int]:
        """Parse reference month from "dezembro/2025" to (month, year)."""
        months = {
            'janeiro': 1, 'fevereiro': 2, 'março': 3, 'abril': 4,
            'maio': 5, 'junho': 6, 'julho': 7, 'agosto': 8,
            'setembro': 9, 'outubro': 10, 'novembro': 11, 'dezembro': 12
        }
        
        month_name, year_str = mes.strip().lower().split('/')
        month = months.get(month_name, 0)
        year = int(year_str)
        
        return month, year
    
    def crawl(self, options: CrawlOptions = None) -> None:
        """
        Main crawl function that processes FIPE data and saves to CSV files.
        Implements incremental crawling to avoid duplicate API calls.
        """
        if options is None:
            options = CrawlOptions()
        
        # Set the request delay in the global config
        from .config import config
        config.set_request_delay(options.delay)
        
        log = options.on_progress or print
        
        # Statistics for progress reporting
        total_skipped = 0
        total_downloaded = 0
        
        # Get reference tables (2025 only, or specific one)
        log('Fetching reference tables...')
        try:
            all_refs = fipe_client.get_reference_tables()
        except FipeClientError as e:
            log(f'Error fetching reference tables: {e}')
            return
        
        # Filter to specific reference, year/month, or default to current year
        target_year = options.year or time.gmtime().tm_year
        
        if options.reference_code:
            refs = [ref for ref in all_refs if ref.Codigo == options.reference_code]
        else:
            refs = [ref for ref in all_refs if str(target_year) in ref.Mes]
        
        # Further filter by month if specified
        if options.month and not options.reference_code:
            filtered_refs = []
            for ref in refs:
                try:
                    month, _ = self.parse_reference_month(ref.Mes)
                    if month == options.month:
                        filtered_refs.append(ref)
                except (ValueError, IndexError):
                    continue
            refs = filtered_refs
        
        if not refs:
            log('No reference tables found to process')
            return
        
        log(f'Found {len(refs)} reference tables to process')
        
        start_time = time.time()
        
        # Pre-load existing data for all reference months to enable efficient checking
        existing_data_cache = {}
        for ref in refs:
            try:
                month, year = self.parse_reference_month(ref.Mes)
                existing_data_cache[(year, month)] = self.csv_manager.get_existing_records_key_set(year, month)
                existing_count = len(existing_data_cache[(year, month)])
                if existing_count > 0:
                    log(f'  Found {existing_count} existing records for {year}-{month:02d}')
            except (ValueError, IndexError):
                continue
        
        for ref in refs:
            try:
                month, year = self.parse_reference_month(ref.Mes)
            except (ValueError, IndexError):
                log(f'Skipping reference {ref.Codigo} - invalid month format: {ref.Mes}')
                continue
            
            log(f'\nProcessing reference {ref.Codigo} ({ref.Mes.strip()})...')
            
            # Get brands (filtered to allowlist unless specific brand requested)
            try:
                all_brands = fipe_client.get_brands(ref.Codigo)
            except FipeClientError as e:
                log(f'Error fetching brands for reference {ref.Codigo}: {e}')
                continue
            
            if options.brand_code:
                brands = [b for b in all_brands if b.Value == options.brand_code]
            elif self.allowed_brands:
                brands = [b for b in all_brands if b.Value in self.allowed_brands]
            else:
                brands = all_brands
            
            log(f'  Found {len(brands)} brands')
            
            # Get existing records for this month to enable incremental crawling
            existing_records = existing_data_cache.get((year, month), set())
            
            for brand in brands:
                log(f'  Processing brand: {brand.Label}')
                
                try:
                    models_response = fipe_client.get_models(ref.Codigo, brand.Value)
                    models = (
                        [m for m in models_response.Modelos if str(m.Value) == options.model_code]
                        if options.model_code
                        else models_response.Modelos
                    )
                    
                    for model in models:
                        try:
                            years = fipe_client.get_years(ref.Codigo, brand.Value, str(model.Value))
                            
                            for year_data in years:
                                try:
                                    model_year, fuel_code = self.parse_year_value(year_data.Value)
                                    
                                    # Create composite key for incremental checking
                                    # We'll use a temporary key based on available info before API call
                                    temp_key = f"temp_{brand.Value}_{model.Value}_{model_year}_{fuel_code}"
                                    
                                    # Check if we might already have this record
                                    # We'll do a more precise check after getting the FIPE code
                                    should_fetch = True
                                    
                                    # Get price for this specific combination
                                    price_params = PriceParams(
                                        referenceCode=ref.Codigo,
                                        brandCode=brand.Value,
                                        modelCode=str(model.Value),
                                        year=str(model_year),
                                        fuelCode=fuel_code
                                    )
                                    
                                    price = fipe_client.get_price(price_params)
                                    
                                    # Now check if this exact record already exists
                                    record_key = f"{price.CodigoFipe}_{model_year}"
                                    if record_key in existing_records:
                                        total_skipped += 1
                                        logger.debug(f"Record already exists in cache: {record_key}")
                                        logger.debug(f"  Cache contains {len(existing_records)} keys for {year}-{month:02d}")
                                        logger.debug(f"  FIPE code: {price.CodigoFipe}, Year: {model_year}")
                                        logger.debug(f"  Cache keys with same FIPE code: {[k for k in existing_records if k.startswith(price.CodigoFipe)]}")
                                        continue
                                    
                                    # Create denormalized record
                                    record = self.csv_manager.create_denormalized_record(
                                        codigo_fipe=price.CodigoFipe,
                                        marca=brand.Label,
                                        modelo=model.Label,
                                        ano_modelo=model_year,
                                        mes_referencia=month,
                                        ano_referencia=year,
                                        valor=self.parse_price(price.Valor)
                                    )
                                    
                                    # Write record immediately (streaming write)
                                    if self.csv_manager.append_record(year, month, record):
                                        total_downloaded += 1
                                        # Update cache to avoid duplicate checks in same session
                                        existing_records.add(record_key)
                                        logger.debug(f"Downloaded and saved: {price.CodigoFipe} for {model_year}")
                                        logger.debug(f"  Added to cache: {record_key}")
                                    else:
                                        total_skipped += 1
                                        logger.debug(f"Record already exists in CSV: {record_key}")
                                        logger.debug(f"  FIPE code: {price.CodigoFipe}, Year: {model_year}")
                                    
                                except FipeClientError:
                                    # Price fetch failed - skip this year
                                    continue
                                except (ValueError, IndexError):
                                    # Invalid year format - skip
                                    continue
                        
                        except FipeClientError:
                            # Years fetch failed - skip this model
                            continue
                
                except FipeClientError as e:
                    # Models fetch failed - skip this brand
                    log(f'    Error fetching models for {brand.Label}: {e}')
                    continue
            
            log(f'  Completed reference {ref.Codigo}')
        
        duration = int(time.time() - start_time)
        log(f'\nCrawl complete: {total_downloaded} new records downloaded, {total_skipped} existing records skipped in {duration}s')
    
    def get_status(self) -> Dict[str, Any]:
        """Get status information about CSV files and data."""
        stats = self.csv_manager.get_stats()
        
        return {
            'csv_files': stats['total_files'],
            'total_records': stats['total_records'],
            'years_covered': stats['years_covered'],
            'months_per_year': stats['months_per_year'],
            'files': stats['files']
        }
    
    def print_status(self) -> None:
        """Print status information to console."""
        status = self.get_status()
        
        print('\nCSV Data Status:')
        print(f'  CSV Files: {status["csv_files"]}')
        print(f'  Total Records: {status["total_records"]}')
        print(f'  Years Covered: {status["years_covered"]}')
        
        for year, months in status['months_per_year'].items():
            print(f'  {year}: {len(months)} months ({months})')
        
        print('\nFile Details:')
        for file_info in status['files']:
            print(f'  {file_info["filename"]}: {file_info["record_count"]} records')


# Convenience functions for backward compatibility
def crawl(options: CrawlOptions = None) -> None:
    """Convenience function to crawl with default processor."""
    processor = CrawlerProcessor()
    processor.crawl(options)


def status() -> None:
    """Convenience function to print status with default processor."""
    processor = CrawlerProcessor()
    processor.print_status()