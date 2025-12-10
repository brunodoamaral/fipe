#!/usr/bin/env python3
"""
FIPE Data Crawler - Main CLI Entry Point

This script provides a command-line interface for crawling FIPE vehicle price data
and managing CSV files. It's the Python equivalent of the TypeScript index.ts file.
"""

import argparse
import sys
import time
import logging
from typing import Optional

from .crawler_processor import CrawlerProcessor, CrawlOptions


def setup_logging(verbose: bool = False) -> None:
    """Configure logging based on verbosity level."""
    level = logging.DEBUG if verbose else logging.INFO
    format_str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s' if verbose else '%(message)s'
    
    logging.basicConfig(
        level=level,
        format=format_str,
        datefmt='%Y-%m-%d %H:%M:%S'
    )


def create_progress_callback(verbose: bool = False) -> callable:
    """Create a progress callback function for the crawler."""
    def progress_callback(message: str) -> None:
        if verbose:
            print(f"[{time.strftime('%H:%M:%S')}] {message}")
        else:
            print(message)
    
    return progress_callback


def cmd_crawl(args) -> int:
    """Execute the crawl command."""
    try:
        setup_logging(args.verbose)
        
        # Create crawler options from command line arguments
        options = CrawlOptions(
            reference_code=args.reference_code,
            year=args.year,
            month=args.month,
            brand_code=args.brand_code,
            model_code=args.model_code,
            classify=False,  # Classification not implemented in Python version yet
            on_progress=create_progress_callback(args.verbose),
            output_dir=args.output_dir,
            delay=args.delay
        )
        
        # Validate model_code requires brand_code
        if options.model_code and not options.brand_code:
            print("Error: --model-code requires --brand-code to be specified", file=sys.stderr)
            return 1
        
        # Validate month range
        if options.month and not (1 <= options.month <= 12):
            print("Error: --month must be between 1 and 12", file=sys.stderr)
            return 1
        
        # Create and run crawler
        processor = CrawlerProcessor(output_dir=args.output_dir)
        
        print("Starting FIPE data crawl...")
        if args.verbose:
            print(f"Options: reference_code={options.reference_code}, year={options.year}, "
                  f"month={options.month}, brand_code={options.brand_code}, "
                  f"model_code={options.model_code}")
        
        processor.crawl(options)
        
        print("\nCrawl completed successfully!")
        return 0
        
    except KeyboardInterrupt:
        print("\nCrawl interrupted by user", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"Crawl failed: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


def cmd_status(args) -> int:
    """Execute the status command."""
    try:
        setup_logging(args.verbose)
        
        processor = CrawlerProcessor(output_dir=getattr(args, 'output_dir', 'dataset'))
        processor.print_status()
        
        return 0
        
    except Exception as e:
        print(f"Status failed: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


def create_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    parser = argparse.ArgumentParser(
        prog='fipe-crawler',
        description='FIPE vehicle price data crawler - Python implementation',
        epilog='''
Examples:
  %(prog)s crawl                           # Crawl all data for current year
  %(prog)s crawl --year 2024 --month 12    # Crawl specific month
  %(prog)s crawl --brand-code 1            # Crawl specific brand
  %(prog)s crawl --reference-code 123      # Crawl specific reference table
  %(prog)s status                          # Show CSV file statistics
  %(prog)s crawl --verbose                 # Enable detailed logging
        ''',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # Global options
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging and detailed output'
    )
    
    # Create subcommands
    subparsers = parser.add_subparsers(
        dest='command',
        help='Available commands',
        metavar='COMMAND'
    )
    
    # Crawl command
    crawl_parser = subparsers.add_parser(
        'crawl',
        help='Crawl FIPE data and store in CSV files',
        description='Crawl FIPE vehicle price data and save to monthly CSV files'
    )
    
    crawl_parser.add_argument(
        '--reference-code', '-r',
        type=int,
        metavar='CODE',
        help='Specific reference table code to crawl'
    )
    
    crawl_parser.add_argument(
        '--year', '-y',
        type=int,
        metavar='YEAR',
        help='Year to crawl (default: current year)'
    )
    
    crawl_parser.add_argument(
        '--month', '-M',
        type=int,
        metavar='MONTH',
        help='Specific month to crawl (1-12)'
    )
    
    crawl_parser.add_argument(
        '--brand-code', '-b',
        type=str,
        metavar='CODE',
        help='Specific brand code to crawl'
    )
    
    crawl_parser.add_argument(
        '--model-code', '-m',
        type=str,
        metavar='CODE',
        help='Specific model code to crawl (requires --brand-code)'
    )
    
    crawl_parser.add_argument(
        '--output-dir', '-o',
        type=str,
        default='dataset',
        metavar='DIR',
        help='Output directory for CSV files (default: dataset)'
    )
    
    crawl_parser.add_argument(
        '--delay', '-d',
        type=float,
        default=1.0,
        metavar='SECONDS',
        help='Delay between requests in seconds (default: 1.0)'
    )
    
    crawl_parser.set_defaults(func=cmd_crawl)
    
    # Status command
    status_parser = subparsers.add_parser(
        'status',
        help='Show CSV file statistics',
        description='Display statistics about stored CSV files and data coverage'
    )
    
    status_parser.add_argument(
        '--output-dir', '-o',
        type=str,
        default='dataset',
        metavar='DIR',
        help='Output directory for CSV files (default: dataset)'
    )
    
    status_parser.set_defaults(func=cmd_status)
    
    return parser


def main() -> int:
    """Main entry point for the CLI application."""
    parser = create_parser()
    args = parser.parse_args()
    
    # Show help if no command specified
    if not hasattr(args, 'func'):
        parser.print_help()
        return 1
    
    # Execute the selected command
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())