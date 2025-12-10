import os
from typing import Optional, List


class Config:
    """Configuration class for FIPE client settings."""
    
    def __init__(self):
        self.max_retries = int(os.getenv('MAX_RETRIES', '3'))
        self.allowed_brands = self._parse_allowed_brands(os.getenv('ALLOWED_BRANDS'))
        self.request_delay = 1.0  # Default delay between requests in seconds
    
    def _parse_allowed_brands(self, brands_str: Optional[str]) -> Optional[List[str]]:
        """Parse comma-separated allowed brands from environment variable."""
        if not brands_str:
            return None
        return [brand.strip() for brand in brands_str.split(',') if brand.strip()]
    
    def set_request_delay(self, delay: float) -> None:
        """Set the delay between requests in seconds."""
        self.request_delay = delay


# Global configuration instance
config = Config()