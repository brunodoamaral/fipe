import os
import pandas as pd
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class CSVManager:
    """Manages CSV files for FIPE data with monthly partitioning."""
    
    def __init__(self, data_dir: str = "dataset"):
        """Initialize CSV manager with data directory."""
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Define CSV columns for denormalized structure
        self.columns = [
            'codigoFipe',
            'marca', 
            'modelo',
            'anoModelo',
            'mesReferencia',
            'anoReferencia',
            'valor'
        ]
    
    def _get_csv_path(self, year: int, month: int) -> Path:
        """Get CSV file path for a specific year and month."""
        filename = f"fipe-{year:04d}-{month:02d}.csv"
        return self.data_dir / filename
    
    def _ensure_csv_exists(self, year: int, month: int) -> Path:
        """Ensure CSV file exists with proper headers."""
        csv_path = self._get_csv_path(year, month)
        
        if not csv_path.exists():
            # Create empty DataFrame with proper columns
            empty_df = pd.DataFrame(columns=self.columns)
            empty_df.to_csv(csv_path, index=False)
            logger.info(f"Created new CSV file: {csv_path}")
        
        return csv_path
    
    def read_existing_data(self, year: int, month: int) -> pd.DataFrame:
        """Read existing data from CSV file."""
        csv_path = self._get_csv_path(year, month)
        
        if not csv_path.exists():
            return pd.DataFrame(columns=self.columns)
        
        try:
            df = pd.read_csv(csv_path)
            # Ensure all required columns exist
            for col in self.columns:
                if col not in df.columns:
                    df[col] = None
            return df[self.columns]  # Reorder columns
        except Exception as e:
            logger.error(f"Error reading CSV {csv_path}: {e}")
            return pd.DataFrame(columns=self.columns)
    
    def upsert_records(self, year: int, month: int, records: List[Dict[str, Any]]) -> int:
        """
        Insert or update records in the CSV file.
        Returns the number of records processed.
        """
        if not records:
            return 0
        
        csv_path = self._ensure_csv_exists(year, month)
        
        # Read existing data
        existing_df = self.read_existing_data(year, month)
        
        # Convert new records to DataFrame
        new_df = pd.DataFrame(records)
        
        # Ensure all columns exist in new data
        for col in self.columns:
            if col not in new_df.columns:
                new_df[col] = None
        
        # Reorder columns to match schema
        new_df = new_df[self.columns]
        
        if existing_df.empty:
            # No existing data, just write new records
            result_df = new_df
        else:
            # Merge with existing data, avoiding duplicates based on (codigoFipe, anoModelo)
            # Create composite keys for comparison
            def create_key(row):
                return f"{row['codigoFipe']}_{row['anoModelo']}"
            
            existing_df['_key'] = existing_df.apply(create_key, axis=1)
            new_df['_key'] = new_df.apply(create_key, axis=1)
            
            new_keys = set(new_df['_key'])
            
            # Keep existing records that are not in the new batch
            keep_existing = existing_df[~existing_df['_key'].isin(new_keys)].drop(columns=['_key'])
            new_df = new_df.drop(columns=['_key'])
            
            # Combine with new records
            result_df = pd.concat([keep_existing, new_df], ignore_index=True)
        
        # Sort by codigoFipe for consistent ordering
        result_df = result_df.sort_values(['codigoFipe', 'anoModelo'], na_position='last')
        
        # Write back to CSV
        result_df.to_csv(csv_path, index=False)
        
        logger.info(f"Upserted {len(records)} records to {csv_path}")
        return len(records)
    
    def append_record(self, year: int, month: int, record: Dict[str, Any]) -> bool:
        """
        Append a single record to the CSV file immediately.
        Returns True if record was added, False if it already exists.
        """
        csv_path = self._ensure_csv_exists(year, month)
        
        # Check if record already exists using specific (code + year) key
        existing_keys = self.get_existing_records_key_set(year, month)
        record_key = f"{record.get('codigoFipe')}_{record.get('anoModelo')}"
        
        if record_key in existing_keys:
            return False
        
        # Ensure all columns exist in record
        complete_record = {}
        for col in self.columns:
            complete_record[col] = record.get(col)
        
        # Append to CSV file with proper line termination
        df = pd.DataFrame([complete_record])
        df.to_csv(csv_path, mode='a', header=False, index=False, lineterminator='\n')
        
        logger.debug(f"Appended record {record.get('codigoFipe')} to {csv_path}")
        return True
    
    def get_existing_records_key_set(self, year: int, month: int) -> set:
        """
        Get set of existing record keys (codigoFipe + anoModelo combination) for efficient checking.
        This is used for incremental crawling to avoid duplicate API calls.
        """
        existing_df = self.read_existing_data(year, month)
        if existing_df.empty:
            return set()
        
        # Create composite keys from codigoFipe and anoModelo
        keys = set()
        for _, row in existing_df.iterrows():
            if pd.notna(row['codigoFipe']) and pd.notna(row['anoModelo']):
                key = f"{row['codigoFipe']}_{int(row['anoModelo'])}"
                keys.add(key)
        
        logger.debug(f"Loaded {len(keys)} existing record keys for {year}-{month:02d}")
        return keys
    
    def get_existing_codes(self, year: int, month: int) -> set:
        """Get set of existing FIPE codes for a specific month."""
        existing_df = self.read_existing_data(year, month)
        return set(existing_df['codigoFipe'].dropna())
    
    def get_record_count(self, year: int, month: int) -> int:
        """Get total number of records in a CSV file."""
        existing_df = self.read_existing_data(year, month)
        return len(existing_df)
    
    def list_csv_files(self) -> List[Dict[str, Any]]:
        """List all CSV files with their metadata."""
        files = []
        
        for csv_file in self.data_dir.glob("fipe-*.csv"):
            try:
                # Parse filename to extract year and month
                name_parts = csv_file.stem.split('-')
                if len(name_parts) == 3 and name_parts[0] == 'fipe':
                    year = int(name_parts[1])
                    month = int(name_parts[2])
                    
                    record_count = self.get_record_count(year, month)
                    
                    files.append({
                        'filename': csv_file.name,
                        'path': str(csv_file),
                        'year': year,
                        'month': month,
                        'record_count': record_count
                    })
            except (ValueError, IndexError):
                logger.warning(f"Skipping invalid filename: {csv_file.name}")
        
        return sorted(files, key=lambda x: (x['year'], x['month']))
    
    def create_denormalized_record(
        self,
        codigo_fipe: str,
        marca: str,
        modelo: str,
        ano_modelo: int,
        mes_referencia: int,
        ano_referencia: int,
        valor: float
    ) -> Dict[str, Any]:
        """Create a denormalized record for CSV storage."""
        return {
            'codigoFipe': codigo_fipe,
            'marca': marca,
            'modelo': modelo,
            'anoModelo': ano_modelo,
            'mesReferencia': mes_referencia,
            'anoReferencia': ano_referencia,
            'valor': valor
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about all CSV files."""
        files = self.list_csv_files()
        
        total_records = sum(f['record_count'] for f in files)
        total_files = len(files)
        
        years = set(f['year'] for f in files)
        months_per_year = {}
        
        for f in files:
            year = f['year']
            if year not in months_per_year:
                months_per_year[year] = set()
            months_per_year[year].add(f['month'])
        
        return {
            'total_files': total_files,
            'total_records': total_records,
            'years_covered': sorted(years),
            'months_per_year': {year: sorted(months) for year, months in months_per_year.items()},
            'files': files
        }