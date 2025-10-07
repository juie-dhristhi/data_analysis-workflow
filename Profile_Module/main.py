import pandas as pd
import numpy as np
import yaml
import os
import json
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Tuple
import re
from report_generator import ReportGenerator


class DatasetProfiler:
    """A class to profile datasets and classify columns into numerical, categorical, and other types."""
    
    def __init__(self):
        """Initialize the profiler with configuration."""
        # Simple hardcoded settings
        self.categorical_max_unique_ratio = 0.1  # 10%
        self.categorical_max_unique_count = 50
        self.id_uniqueness_threshold = 0.95
        self.temporal_success_threshold = 0.8  # 80% of values must be parseable as dates
        
    def extract_dataset(self, dataset_path: str = None) -> str:
        """Step 1: Extract/locate the dataset."""
        if dataset_path is None:
            # Ask user for dataset path during runtime
            print("Please provide the path to your dataset:")
            dataset_path = input("Dataset path: ").strip()
            
            # Handle empty input
            if not dataset_path:
                raise ValueError("Dataset path cannot be empty. Please provide a valid path.")
        
        print(f"Extracting dataset: {dataset_path}")
        if not os.path.exists(dataset_path):
            raise FileNotFoundError(f"Dataset not found: {dataset_path}")
        print(f"Dataset found: {dataset_path}")
        return dataset_path
    
    def read_dataset(self, dataset_path: str) -> pd.DataFrame:
        """Step 2: Read the dataset into a pandas DataFrame."""
        print(f"Reading dataset: {dataset_path}")
        try:
            df = pd.read_csv(dataset_path)
            print(f"Dataset loaded successfully. Shape: {df.shape}")
            return df
        except Exception as e:
            raise Exception(f"Error reading dataset: {str(e)}")
    
    def analyze_columns(self, df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """Step 3: Analyze each column's characteristics."""
        print("Analyzing column characteristics...")
        
        column_analysis = {}
        
        for column in df.columns:
            non_null_series = df[column].dropna()
            
            analysis = {
                'name': column,
                'dtype': str(df[column].dtype),
                'null_count': df[column].isnull().sum(),
                'null_percentage': (df[column].isnull().sum() / len(df)) * 100,
                'unique_count': df[column].nunique(),
                'unique_percentage': (df[column].nunique() / len(df)) * 100,
                'sample_values': non_null_series.head(5).tolist() if len(non_null_series) > 0 else [],
                'unique_values': non_null_series.unique().tolist() if len(non_null_series) > 0 else []
            }
            
            # Additional analysis for non-null values
            if len(non_null_series) > 0:
                is_numeric = pd.api.types.is_numeric_dtype(non_null_series)
                numeric_convertible = self._check_numeric_convertible(non_null_series)
                
                is_temporal = self._check_temporal_pattern(non_null_series)
                
                analysis.update({
                    'is_numeric': is_numeric,
                    'has_date_pattern': self._check_date_pattern(non_null_series),
                    'is_temporal': is_temporal,
                    'numeric_convertible': numeric_convertible,
                    'is_boolean_like': self._check_boolean_like(non_null_series),
                    'is_id_like': self._check_id_like(non_null_series)
                })
                
                # Add statistical analysis for numerical columns
                if is_numeric or numeric_convertible:
                    analysis['numerical_statistics'] = self._calculate_numerical_statistics(non_null_series)
                else:
                    analysis['numerical_statistics'] = None
                
                # Add temporal analysis for date/time columns
                if is_temporal:
                    analysis['temporal_statistics'] = self._calculate_temporal_statistics(non_null_series)
                else:
                    analysis['temporal_statistics'] = None
                
                # Add frequency analysis for potential categorical columns
                # We'll calculate this for all non-numeric columns and some numeric ones
                if not (is_numeric or numeric_convertible or is_temporal) or self._check_boolean_like(non_null_series):
                    analysis['categorical_statistics'] = self._calculate_categorical_statistics(non_null_series)
                else:
                    analysis['categorical_statistics'] = None
            else:
                analysis.update({
                    'is_numeric': False,
                    'has_date_pattern': False,
                    'is_temporal': False,
                    'numeric_convertible': False,
                    'is_boolean_like': False,
                    'is_id_like': False,
                    'numerical_statistics': None,
                    'temporal_statistics': None,
                    'categorical_statistics': None
                })
            
            column_analysis[column] = analysis
            
        print(f"Analyzed {len(column_analysis)} columns")
        return column_analysis
    
    def _check_date_pattern(self, series: pd.Series) -> bool:
        """Check if series contains date values using pandas (fallback method)."""
        if len(series) == 0:
            return False
        
        # Try to convert sample values to datetime
        sample = series.dropna().head(20)
        
        # Pre-screening: simple numbers are not dates
        sample_str = sample.astype(str)
        if all(val.isdigit() and len(val) <= 4 for val in sample_str.head(5)):
            return False
        
        try:
            # Suppress pandas datetime parsing warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                converted = pd.to_datetime(sample, errors='coerce')
            
            success_rate = converted.notna().sum() / len(sample)
            
            # If success rate is high, do additional validation
            if success_rate > 0.8:
                valid_dates = converted.dropna()
                if len(valid_dates) > 0:
                    # Check for reasonable year range
                    years = valid_dates.dt.year
                    if len(years) > 0 and (years.min() < 1900 or years.max() > 2100):
                        return False
                return True
            return False
        except:
            return False
    
    def _check_temporal_pattern(self, series: pd.Series) -> bool:
        """Enhanced temporal detection with strict validation to avoid false positives."""
        if len(series) == 0:
            return False
        
        # Sample a reasonable amount of data for testing
        sample_size = min(100, len(series))
        sample = series.dropna().head(sample_size)
        
        if len(sample) == 0:
            return False
        
        # Pre-screening: Check if data looks like it could be temporal
        sample_str = sample.astype(str)
        first_few = sample_str.head(10)
        
        # Rule out obvious non-temporal patterns:
        # 1. Simple integers without separators (like age: 25, 30, 45)
        if all(val.isdigit() and len(val) <= 3 for val in first_few):
            return False
        
        # 2. Simple decimal numbers (like 25.5, 30.2)
        if all(val.replace('.', '').isdigit() and val.count('.') <= 1 for val in first_few):
            return False
        
        # 3. Check for date-like separators or patterns
        has_date_separators = any(
            any(sep in val for sep in ['-', '/', ':', ' ', 'T']) 
            for val in first_few
        )
        
        # If no date separators found, likely not temporal
        if not has_date_separators:
            return False
        
        # Define common date formats to try
        date_formats = [
            "%Y-%m-%d",              # 2023-12-25
            "%Y/%m/%d",              # 2023/12/25
            "%m/%d/%Y",              # 12/25/2023
            "%d/%m/%Y",              # 25/12/2023
            "%Y-%m-%d %H:%M:%S",     # 2023-12-25 14:30:00
            "%Y/%m/%d %H:%M:%S",     # 2023/12/25 14:30:00
            "%m/%d/%Y %H:%M:%S",     # 12/25/2023 14:30:00
            "%Y-%m-%dT%H:%M:%S",     # ISO format
            "%Y-%m-%dT%H:%M:%SZ",    # ISO format with Z
            "%Y-%m-%d %H:%M",        # Without seconds
            "%B %d, %Y",             # December 25, 2023
            "%b %d, %Y",             # Dec 25, 2023
        ]
        
        success_count = 0
        
        # Try pandas datetime parsing first (most flexible)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                converted = pd.to_datetime(sample, errors='coerce')
            pandas_success = converted.notna().sum()
            success_count = max(success_count, pandas_success)
        except:
            pass
        
        # Try specific formats if pandas parsing didn't work well
        if success_count / len(sample) < self.temporal_success_threshold:
            for fmt in date_formats:
                try:
                    format_success = 0
                    for value in sample:
                        try:
                            datetime.strptime(str(value), fmt)
                            format_success += 1
                        except (ValueError, TypeError):
                            continue
                    success_count = max(success_count, format_success)
                    
                    # Early exit if we found a good format
                    if success_count / len(sample) >= self.temporal_success_threshold:
                        break
                except:
                    continue
        
        # Check if success rate meets threshold AND additional validation
        success_rate = success_count / len(sample)
        
        if success_rate >= self.temporal_success_threshold:
            # Additional strict validation for temporal data
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    converted_dates = pd.to_datetime(sample.head(10), errors='coerce')
                    
                valid_dates = converted_dates.dropna()
                if len(valid_dates) == 0:
                    return False
                
                # Check 1: Reasonable year range (1900-2100)
                years = valid_dates.dt.year
                if len(years) > 0 and (years.min() < 1900 or years.max() > 2100):
                    return False
                
                # Check 2: If we have multiple dates, they should span some time
                if len(valid_dates) > 1:
                    date_range = (valid_dates.max() - valid_dates.min()).days
                    # If all dates are identical or span less than a day, be suspicious
                    if date_range < 1 and len(set(valid_dates.dt.date)) == 1:
                        return False
                
                # Check 3: Dates should have reasonable day/month values
                months = valid_dates.dt.month
                days = valid_dates.dt.day
                if len(months) > 0 and (months.min() < 1 or months.max() > 12):
                    return False
                if len(days) > 0 and (days.min() < 1 or days.max() > 31):
                    return False
                
                return True
                
            except Exception:
                return False
        
        return False
    
    def _calculate_temporal_statistics(self, series: pd.Series) -> Dict[str, Any]:
        """Calculate temporal statistics for date/time columns."""
        try:
            # Convert to datetime
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                datetime_series = pd.to_datetime(series, errors='coerce')
            
            # Remove null/invalid dates
            clean_series = datetime_series.dropna()
            
            if len(clean_series) == 0:
                return {
                    'count': 0,
                    'valid_dates': 0,
                    'null_count': len(series),
                    'min_date': None,
                    'max_date': None,
                    'date_range': None,
                    'date_format': 'Unknown',
                    'granularity': 'Unknown',
                    'frequency_analysis': {},
                    'error': 'No valid dates found'
                }
            
            # Basic statistics
            min_date = clean_series.min()
            max_date = clean_series.max()
            date_range = (max_date - min_date).days if min_date and max_date else 0
            
            # Detect date format from original data
            detected_format = self._detect_date_format(series.dropna().head(10))
            
            # Detect granularity (year, month, day, hour, minute, second)
            granularity = self._detect_temporal_granularity(clean_series)
            
            # Frequency analysis
            frequency_analysis = self._analyze_temporal_frequency(clean_series)
            
            stats = {
                'count': int(len(clean_series)),
                'valid_dates': int(len(clean_series)),
                'null_count': int(len(series) - len(clean_series)),
                'min_date': min_date.strftime('%Y-%m-%d %H:%M:%S') if min_date else None,
                'max_date': max_date.strftime('%Y-%m-%d %H:%M:%S') if max_date else None,
                'date_range_days': int(date_range),
                'date_format': detected_format,
                'granularity': granularity,
                'frequency_analysis': frequency_analysis
            }
            
            return stats
            
        except Exception as e:
            return {
                'count': 0,
                'valid_dates': 0,
                'null_count': len(series),
                'min_date': None,
                'max_date': None,
                'date_range_days': 0,
                'date_format': 'Unknown',
                'granularity': 'Unknown',
                'frequency_analysis': {},
                'error': str(e)
            }
    
    def _detect_date_format(self, sample: pd.Series) -> str:
        """Detect the most likely date format from sample data."""
        if len(sample) == 0:
            return 'Unknown'
        
        # Common format patterns to check
        formats = {
            r'^\d{4}-\d{2}-\d{2}$': 'YYYY-MM-DD',
            r'^\d{4}/\d{2}/\d{2}$': 'YYYY/MM/DD',
            r'^\d{2}/\d{2}/\d{4}$': 'MM/DD/YYYY or DD/MM/YYYY',
            r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$': 'YYYY-MM-DD HH:MM:SS',
            r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}': 'ISO 8601',
            r'^\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}$': 'YYYY/MM/DD HH:MM:SS',
            r'^\w+ \d{1,2}, \d{4}$': 'Month DD, YYYY'
        }
        
        sample_str = str(sample.iloc[0]) if len(sample) > 0 else ''
        
        for pattern, format_name in formats.items():
            if re.match(pattern, sample_str):
                return format_name
        
        return 'Mixed or Custom Format'
    
    def _detect_temporal_granularity(self, datetime_series: pd.Series) -> str:
        """Detect the temporal granularity of the datetime series."""
        if len(datetime_series) < 2:
            return 'Unknown'
        
        # Check if all times are midnight (date-only data)
        if all(dt.time() == datetime.min.time() for dt in datetime_series.head(10)):
            # Check if all dates are first of month
            if all(dt.day == 1 for dt in datetime_series.head(10)):
                # Check if all dates are January 1st
                if all(dt.month == 1 and dt.day == 1 for dt in datetime_series.head(10)):
                    return 'Yearly'
                return 'Monthly'
            return 'Daily'
        else:
            # Has time component - check granularity
            time_diffs = datetime_series.diff().dropna()
            if len(time_diffs) == 0:
                return 'Unknown'
            
            # Get the most common time difference
            min_diff = time_diffs.min()
            
            if min_diff >= timedelta(days=365):
                return 'Yearly'
            elif min_diff >= timedelta(days=30):
                return 'Monthly'
            elif min_diff >= timedelta(days=1):
                return 'Daily'
            elif min_diff >= timedelta(hours=1):
                return 'Hourly'
            elif min_diff >= timedelta(minutes=1):
                return 'Minutely'
            else:
                return 'Secondly'
    
    def _analyze_temporal_frequency(self, datetime_series: pd.Series) -> Dict[str, Any]:
        """Analyze temporal frequency patterns."""
        try:
            if len(datetime_series) == 0:
                return {}
            
            # Year distribution
            years = datetime_series.dt.year.value_counts().sort_index()
            
            # Month distribution
            months = datetime_series.dt.month.value_counts().sort_index()
            month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                          'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
            month_dist = {month_names[i-1]: int(count) for i, count in months.items()}
            
            # Day of week distribution
            days = datetime_series.dt.day_name().value_counts()
            
            # Hour distribution (if time data available)
            hour_dist = {}
            if not all(dt.time() == datetime.min.time() for dt in datetime_series.head(10)):
                hours = datetime_series.dt.hour.value_counts().sort_index()
                hour_dist = {int(hour): int(count) for hour, count in hours.items()}
            
            return {
                'year_distribution': {int(year): int(count) for year, count in years.items()},
                'month_distribution': month_dist,
                'day_of_week_distribution': {day: int(count) for day, count in days.items()},
                'hour_distribution': hour_dist
            }
            
        except Exception as e:
            return {'error': str(e)}
    
    def _check_numeric_convertible(self, series: pd.Series) -> bool:
        """Check if non-numeric series can be converted to numeric."""
        if series.dtype in ['int64', 'float64', 'int32', 'float32']:
            return True
        
        # Sample a reasonable amount of data for testing
        sample_size = min(100, len(series))
        sample = series.head(sample_size)
        
        try:
            pd.to_numeric(sample, errors='raise')
            return True
        except (ValueError, TypeError):
            return False
    
    def _check_boolean_like(self, series: pd.Series) -> bool:
        """Check if series contains boolean-like values using smart detection."""
        if series.dtype == 'bool':
            return True
        
        # Get unique values (max 10 to avoid performance issues)
        unique_values = series.dropna().unique()
        if len(unique_values) > 10:
            return False
        
        # Convert to lowercase strings for comparison
        str_values = set(str(val).lower().strip() for val in unique_values)
        
        # Smart boolean detection logic
        if len(str_values) == 2:
            # Exactly 2 unique values - check if they're opposites
            values_list = list(str_values)
            val1, val2 = values_list[0], values_list[1]
            
            # Check for common boolean pairs
            if (val1 in ['true', 'yes', 'y', '1', 'on', 'active', 'enabled'] and 
                val2 in ['false', 'no', 'n', '0', 'off', 'inactive', 'disabled']) or \
               (val2 in ['true', 'yes', 'y', '1', 'on', 'active', 'enabled'] and 
                val1 in ['false', 'no', 'n', '0', 'off', 'inactive', 'disabled']):
                return True
                
        # Check for single boolean values (all True or all False)
        elif len(str_values) == 1:
            single_val = list(str_values)[0]
            if single_val in ['true', 'false', 'yes', 'no', 'y', 'n', '1', '0', 
                             'on', 'off', 'active', 'inactive', 'enabled', 'disabled']:
                return True
        
        return False
    
    def _check_id_like(self, series: pd.Series) -> bool:
        """Check if series appears to be an ID column."""
        # High uniqueness suggests ID-like behavior
        uniqueness_ratio = series.nunique() / len(series)
        
        # Check for UUID patterns, sequential numbers, or high uniqueness
        if uniqueness_ratio > 0.95:  # 95% or more unique values
            return True
        
        # Check for UUID-like patterns in string data
        if series.dtype == 'object':
            sample = series.astype(str).head(10)
            uuid_pattern = r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$'
            if any(re.match(uuid_pattern, str(val), re.IGNORECASE) for val in sample):
                return True
        
        return False
    
    def _calculate_numerical_statistics(self, series: pd.Series) -> Dict[str, Any]:
        """Calculate statistical measures for numerical columns with outlier detection."""
        try:
            # Convert to numeric if needed
            if not pd.api.types.is_numeric_dtype(series):
                numeric_series = pd.to_numeric(series, errors='coerce')
            else:
                numeric_series = series
            
            # Remove null values for calculations
            clean_series = numeric_series.dropna()
            
            if len(clean_series) == 0:
                return {
                    'count': 0,
                    'mean': None,
                    'median': None,
                    'mode': None,
                    'min': None,
                    'max': None,
                    'std': None,
                    'variance': None,
                    'outliers': {
                        'iqr_outliers': {'count': 0, 'percentage': 0, 'values': []},
                        'zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                        'modified_zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                        'summary': {'total_outliers': 0, 'outlier_percentage': 0}
                    }
                }
            
            # Calculate mode (most frequent value)
            mode_result = clean_series.mode()
            mode_value = mode_result.iloc[0] if len(mode_result) > 0 else None
            
            # Calculate basic statistics
            stats = {
                'count': int(len(clean_series)),
                'mean': float(clean_series.mean()),
                'median': float(clean_series.median()),
                'mode': float(mode_value) if mode_value is not None else None,
                'min': float(clean_series.min()),
                'max': float(clean_series.max()),
                'std': float(clean_series.std()),
                'variance': float(clean_series.var())
            }
            
            # Add outlier detection
            outlier_analysis = self._detect_outliers(clean_series)
            stats['outliers'] = outlier_analysis
            
            return stats
            
        except Exception as e:
            # Return empty stats if calculation fails
            return {
                'count': 0,
                'mean': None,
                'median': None,
                'mode': None,
                'min': None,
                'max': None,
                'std': None,
                'variance': None,
                'outliers': {
                    'iqr_outliers': {'count': 0, 'percentage': 0, 'values': []},
                    'zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                    'modified_zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                    'summary': {'total_outliers': 0, 'outlier_percentage': 0}
                },
                'error': str(e)
            }
    
    def _detect_outliers(self, series: pd.Series) -> Dict[str, Any]:
        """Detect outliers using multiple methods: IQR, Z-score, and Modified Z-score."""
        try:
            if len(series) < 4:  # Need at least 4 values for meaningful outlier detection
                return {
                    'iqr_outliers': {'count': 0, 'percentage': 0, 'values': []},
                    'zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                    'modified_zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                    'summary': {'total_outliers': 0, 'outlier_percentage': 0, 'method_used': 'insufficient_data'}
                }
            
            # Method 1: IQR (Interquartile Range) Method
            iqr_outliers = self._detect_iqr_outliers(series)
            
            # Method 2: Z-Score Method (using 3 standard deviations)
            zscore_outliers = self._detect_zscore_outliers(series)
            
            # Method 3: Modified Z-Score Method (using median absolute deviation)
            modified_zscore_outliers = self._detect_modified_zscore_outliers(series)
            
            # Combine outliers from all methods (union of all outlier sets)
            all_outliers = set()
            if iqr_outliers['values']:
                all_outliers.update(iqr_outliers['values'])
            if zscore_outliers['values']:
                all_outliers.update(zscore_outliers['values'])
            if modified_zscore_outliers['values']:
                all_outliers.update(modified_zscore_outliers['values'])
            
            total_outliers = len(all_outliers)
            outlier_percentage = (total_outliers / len(series)) * 100
            
            return {
                'iqr_outliers': iqr_outliers,
                'zscore_outliers': zscore_outliers,
                'modified_zscore_outliers': modified_zscore_outliers,
                'summary': {
                    'total_outliers': total_outliers,
                    'outlier_percentage': round(outlier_percentage, 2),
                    'unique_outlier_values': sorted(list(all_outliers)),
                    'methods_used': ['IQR', 'Z-Score', 'Modified Z-Score']
                }
            }
            
        except Exception as e:
            return {
                'iqr_outliers': {'count': 0, 'percentage': 0, 'values': []},
                'zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                'modified_zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                'summary': {'total_outliers': 0, 'outlier_percentage': 0, 'error': str(e)}
            }
    
    def _detect_iqr_outliers(self, series: pd.Series) -> Dict[str, Any]:
        """Detect outliers using the IQR (Interquartile Range) method."""
        try:
            Q1 = series.quantile(0.25)
            Q3 = series.quantile(0.75)
            IQR = Q3 - Q1
            
            # Define outlier bounds
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            # Find outliers
            outliers = series[(series < lower_bound) | (series > upper_bound)]
            outlier_values = outliers.tolist()
            
            return {
                'count': len(outliers),
                'percentage': round((len(outliers) / len(series)) * 100, 2),
                'values': outlier_values,
                'bounds': {
                    'lower_bound': float(lower_bound),
                    'upper_bound': float(upper_bound),
                    'Q1': float(Q1),
                    'Q3': float(Q3),
                    'IQR': float(IQR)
                }
            }
        except Exception as e:
            return {'count': 0, 'percentage': 0, 'values': [], 'error': str(e)}
    
    def _detect_zscore_outliers(self, series: pd.Series, threshold: float = 3.0) -> Dict[str, Any]:
        """Detect outliers using Z-score method (values beyond 3 standard deviations)."""
        try:
            mean = series.mean()
            std = series.std()
            
            if std == 0:  # No variation in data
                return {'count': 0, 'percentage': 0, 'values': [], 'note': 'No variation in data'}
            
            # Calculate Z-scores
            z_scores = abs((series - mean) / std)
            
            # Find outliers (Z-score > threshold)
            outliers = series[z_scores > threshold]
            outlier_values = outliers.tolist()
            
            return {
                'count': len(outliers),
                'percentage': round((len(outliers) / len(series)) * 100, 2),
                'values': outlier_values,
                'threshold': threshold,
                'statistics': {
                    'mean': float(mean),
                    'std': float(std)
                }
            }
        except Exception as e:
            return {'count': 0, 'percentage': 0, 'values': [], 'error': str(e)}
    
    def _detect_modified_zscore_outliers(self, series: pd.Series, threshold: float = 3.5) -> Dict[str, Any]:
        """Detect outliers using Modified Z-score method (using median and MAD)."""
        try:
            median = series.median()
            # Calculate Median Absolute Deviation (MAD)
            mad = np.median(abs(series - median))
            
            if mad == 0:  # No variation around median
                return {'count': 0, 'percentage': 0, 'values': [], 'note': 'No variation around median'}
            
            # Calculate Modified Z-scores
            modified_z_scores = 0.6745 * (series - median) / mad
            
            # Find outliers (Modified Z-score > threshold)
            outliers = series[abs(modified_z_scores) > threshold]
            outlier_values = outliers.tolist()
            
            return {
                'count': len(outliers),
                'percentage': round((len(outliers) / len(series)) * 100, 2),
                'values': outlier_values,
                'threshold': threshold,
                'statistics': {
                    'median': float(median),
                    'mad': float(mad)
                }
            }
        except Exception as e:
            return {'count': 0, 'percentage': 0, 'values': [], 'error': str(e)}
    
    def _calculate_categorical_statistics(self, series: pd.Series) -> Dict[str, Any]:
        """Calculate frequency analysis for categorical columns."""
        try:
            # Remove null values for calculations
            clean_series = series.dropna()
            
            if len(clean_series) == 0:
                return {
                    'count': 0,
                    'unique': 0,
                    'top': None,
                    'top_frequency': 0,
                    'frequency': {},
                    'value_counts': {}
                }
            
            # Calculate value counts
            value_counts = clean_series.value_counts()
            
            # Calculate frequency percentages
            frequency_percentages = clean_series.value_counts(normalize=True) * 100
            
            # Get top value (mode) and its frequency
            top_value = value_counts.index[0] if len(value_counts) > 0 else None
            top_frequency = value_counts.iloc[0] if len(value_counts) > 0 else 0
            
            # Create frequency dictionary with percentages
            frequency_dict = {}
            for value, count in value_counts.items():
                frequency_dict[str(value)] = {
                    'count': int(count),
                    'percentage': float(frequency_percentages[value])
                }
            
            # Create value_counts dictionary
            value_counts_dict = {str(k): int(v) for k, v in value_counts.items()}
            
            stats = {
                'count': int(len(clean_series)),
                'unique': int(clean_series.nunique()),
                'top': str(top_value) if top_value is not None else None,
                'top_frequency': int(top_frequency),
                'frequency': frequency_dict,
                'value_counts': value_counts_dict
            }
            
            return stats
            
        except Exception as e:
            # Return empty stats if calculation fails
            return {
                'count': 0,
                'unique': 0,
                'top': None,
                'top_frequency': 0,
                'frequency': {},
                'value_counts': {},
                'error': str(e)
            }
    
    def _get_classification_reason(self, analysis: Dict[str, Any], category: str) -> str:
        """Get human-readable reason for classification decision."""
        if analysis['null_percentage'] > 90:
            return "Too many null values (>90%)"
        
        if analysis.get('is_temporal', False):
            return "Contains temporal/date patterns"
        
        if analysis.get('has_date_pattern', False):
            return "Contains date patterns (fallback detection)"
        
        if analysis.get('is_id_like', False):
            return "Appears to be an ID column (high uniqueness)"
        
        if category == 'numerical':
            if analysis['is_numeric']:
                return f"Numeric data type ({analysis['dtype']})"
            elif analysis['numeric_convertible']:
                return "String data convertible to numeric"
        
        elif category == 'categorical':
            if analysis.get('is_boolean_like', False):
                return "Boolean-like values detected"
            elif analysis['unique_percentage'] <= 10:
                return f"Low uniqueness ({analysis['unique_percentage']:.1f}% unique)"
            elif analysis['unique_count'] <= 50:
                return f"Limited categories ({analysis['unique_count']} unique values)"
        
        elif category == 'temporal':
            return "Date/time patterns detected"
        
        elif category == 'other':
            if analysis['dtype'] == 'object' and analysis['unique_percentage'] > 50:
                return "High-cardinality text data"
            else:
                return "Does not fit numerical, categorical, or temporal patterns"
        
        return "Default classification"
    
    def classify_columns(self, column_analysis: Dict[str, Dict[str, Any]]) -> Dict[str, List[str]]:
        """Step 4: Classify columns into numerical, categorical, temporal, and other types."""
        print("Classifying columns...")
        
        classification = {
            'numerical': [],
            'categorical': [], 
            'temporal': [],
            'other': []
        }
        
        for column, analysis in column_analysis.items():
            # Skip columns with too many null values
            if analysis['null_percentage'] > 90:
                classification['other'].append(column)
                continue
            
            # Check for temporal data FIRST (with improved validation to avoid false positives)
            if analysis.get('is_temporal', False):
                classification['temporal'].append(column)
                continue
            
            # Check for binary (0,1) columns SECOND - treat as categorical
            unique_vals = analysis['unique_values']
            if len(unique_vals) == 2 and set(unique_vals) == {0, 1}:
                classification['categorical'].append(column)
                continue

            # Check if it's numerical THIRD (easier after temporal is ruled out)
            if analysis['is_numeric'] or analysis['numeric_convertible']:
                # Additional check: if it looks like an ID but is numeric, check the column name
                if analysis.get('is_id_like', False):
                    # If column name suggests it's an ID, classify as other
                    column_lower = column.lower()
                    if any(id_term in column_lower for id_term in ['id', 'uuid', 'guid', 'key']):
                        classification['other'].append(column)
                        continue
                # Otherwise, it's numerical
                classification['numerical'].append(column)
                continue
            
            # Check for date patterns (fallback for dates not caught by temporal detection)
            if analysis.get('has_date_pattern', False):
                classification['temporal'].append(column)
                continue
            
            # Check for ID-like columns (only for non-numeric, non-temporal data)
            if analysis.get('is_id_like', False):
                classification['other'].append(column)
                continue
            
            # Check for boolean-like columns
            if analysis.get('is_boolean_like', False):
                classification['categorical'].append(column)
                continue
            
            # Check if it's categorical based on uniqueness
            unique_ratio = analysis['unique_percentage'] / 100
            unique_count = analysis['unique_count']
            
            # Categorical if:
            # 1. Low uniqueness ratio (many repeated values)
            # 2. Low absolute unique count
            # 3. String data with reasonable number of categories
            if (unique_ratio <= self.categorical_max_unique_ratio or 
                (unique_count <= self.categorical_max_unique_count and analysis['dtype'] == 'object')):
                classification['categorical'].append(column)
                continue
            
            # Default to 'other' for high-cardinality text, long text, etc.
            classification['other'].append(column)
        
        # Add detailed breakdown to the output
        details = {}
        for column, analysis in column_analysis.items():
            if column in classification['numerical']:
                category = 'numerical'
            elif column in classification['categorical']:
                category = 'categorical'
            elif column in classification['temporal']:
                category = 'temporal'
            else:
                category = 'other'
            
            reason = self._get_classification_reason(analysis, category)
            details[column] = {'category': category, 'reason': reason}
        
        print(f"Classification complete:")
        print(f"   Numerical: {len(classification['numerical'])} columns")
        print(f"   Categorical: {len(classification['categorical'])} columns") 
        print(f"   Temporal: {len(classification['temporal'])} columns")
        print(f"   Other: {len(classification['other'])} columns")
        
        classification['details'] = details
        return classification
    
    def process_numerical_columns(self, df: pd.DataFrame, column_analysis: Dict[str, Dict[str, Any]], 
                                 numerical_columns: List[str]) -> Dict[str, Dict[str, Any]]:
        """Process ALL numerical columns with statistical analysis and outlier detection."""
        print("Processing numerical columns...")
        
        numerical_stats = {}
        for column in numerical_columns:
            if column in column_analysis:
                # Check if numerical statistics already exist
                if column_analysis[column].get('numerical_statistics'):
                    numerical_stats[column] = column_analysis[column]['numerical_statistics']
                    print(f"   Using existing numerical statistics for: {column}")
                else:
                    # Calculate numerical statistics for columns that were classified as numerical but don't have stats yet
                    # This ensures ALL numerical columns get comprehensive analysis including outlier detection
                    non_null_series = df[column].dropna()
                    if len(non_null_series) > 0:
                        print(f"   Calculating numerical statistics with outlier detection for: {column}")
                        numerical_stats[column] = self._calculate_numerical_statistics(non_null_series)
                        # Update the column_analysis to maintain consistency
                        column_analysis[column]['numerical_statistics'] = numerical_stats[column]
                        print(f"   ✓ Numerical statistics and outliers calculated for: {column}")
                    else:
                        print(f"   ⚠️ Skipped numerical statistics for {column}: no non-null values")
                        # Still create empty numerical statistics structure for consistency
                        numerical_stats[column] = {
                            'count': 0,
                            'mean': None,
                            'median': None,
                            'mode': None,
                            'min': None,
                            'max': None,
                            'std': None,
                            'variance': None,
                            'outliers': {
                                'iqr_outliers': {'count': 0, 'percentage': 0, 'values': []},
                                'zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                                'modified_zscore_outliers': {'count': 0, 'percentage': 0, 'values': []},
                                'summary': {'total_outliers': 0, 'outlier_percentage': 0}
                            },
                            'error': 'No non-null values found'
                        }
                        column_analysis[column]['numerical_statistics'] = numerical_stats[column]
            else:
                print(f"   ⚠️ Column {column} not found in analysis - skipping")
        
        # Verify all numerical columns have statistics with outliers
        missing_stats = [col for col in numerical_columns if col not in numerical_stats]
        if missing_stats:
            print(f"   ⚠️ Warning: {len(missing_stats)} numerical columns missing statistics: {missing_stats}")
        
        # Count columns with outliers for summary
        columns_with_outliers = sum(1 for stats in numerical_stats.values() 
                                  if stats.get('outliers', {}).get('summary', {}).get('total_outliers', 0) > 0)
        
        print(f"✓ Completed processing {len(numerical_stats)} numerical columns")
        print(f"   - {columns_with_outliers} columns have detected outliers")
        return numerical_stats
    
    def process_categorical_columns(self, df: pd.DataFrame, column_analysis: Dict[str, Dict[str, Any]], 
                                   categorical_columns: List[str]) -> Dict[str, Dict[str, Any]]:
        """Process categorical columns with frequency analysis (as per YAML workflow)."""
        print("Processing categorical columns...")
        
        categorical_stats = {}
        for column in categorical_columns:
            # Calculate categorical statistics if not already done
            if column in column_analysis:
                if column_analysis[column].get('categorical_statistics'):
                    categorical_stats[column] = column_analysis[column]['categorical_statistics']
                else:
                    # Calculate categorical statistics for columns that were classified as categorical
                    non_null_series = df[column].dropna()
                    if len(non_null_series) > 0:
                        categorical_stats[column] = self._calculate_categorical_statistics(non_null_series)
                        # Also update the column_analysis
                        column_analysis[column]['categorical_statistics'] = categorical_stats[column]
                
                print(f"   Processed categorical statistics for: {column}")
        
        print(f"Completed processing {len(categorical_stats)} categorical columns")
        return categorical_stats
    
    def process_temporal_columns(self, df: pd.DataFrame, column_analysis: Dict[str, Dict[str, Any]], 
                                temporal_columns: List[str]) -> Dict[str, Dict[str, Any]]:
        """Process temporal columns with date/time analysis - ENSURE ALL temporal columns get statistics."""
        print("Processing temporal columns...")
        
        temporal_stats = {}
        for column in temporal_columns:
            if column in column_analysis:
                # ALWAYS ensure temporal statistics exist for ALL temporal columns
                if column_analysis[column].get('temporal_statistics'):
                    temporal_stats[column] = column_analysis[column]['temporal_statistics']
                    print(f"   Using existing temporal statistics for: {column}")
                else:
                    # FORCE calculation of temporal statistics for ALL columns classified as temporal
                    # This ensures comprehensive temporal analysis regardless of detection method
                    non_null_series = df[column].dropna()
                    if len(non_null_series) > 0:
                        print(f"   Calculating temporal statistics for classified temporal column: {column}")
                        temporal_stats[column] = self._calculate_temporal_statistics(non_null_series)
                        # Update the column_analysis to maintain consistency
                        column_analysis[column]['temporal_statistics'] = temporal_stats[column]
                        print(f"   ✓ Temporal statistics calculated for: {column}")
                    else:
                        print(f"   ⚠️ Skipped temporal statistics for {column}: no non-null values")
                        # Still create empty temporal statistics structure for consistency
                        temporal_stats[column] = {
                            'count': 0,
                            'valid_dates': 0,
                            'null_count': len(df[column]),
                            'min_date': None,
                            'max_date': None,
                            'date_range_days': 0,
                            'date_format': 'Unknown',
                            'granularity': 'Unknown',
                            'frequency_analysis': {},
                            'error': 'No non-null values found'
                        }
                        column_analysis[column]['temporal_statistics'] = temporal_stats[column]
            else:
                print(f"   ⚠️ Column {column} not found in analysis - skipping")
        
        # Verify all temporal columns have statistics
        missing_stats = [col for col in temporal_columns if col not in temporal_stats]
        if missing_stats:
            print(f"   ⚠️ Warning: {len(missing_stats)} temporal columns missing statistics: {missing_stats}")
        
        print(f"✓ Completed processing {len(temporal_stats)} temporal columns with statistics")
        return temporal_stats
    
    def process_other_column_types(self, df: pd.DataFrame, column_analysis: Dict[str, Dict[str, Any]], 
                                  other_columns: List[str]) -> Dict[str, Dict[str, Any]]:
        """Basic processing for other column types (as per YAML workflow)."""
        print("Processing other column types...")
        
        # No specific analysis for other columns as per YAML configuration
        other_info = {}
        for column in other_columns:
            if column in column_analysis:
                other_info[column] = {
                    'column_type': 'other',
                    'data_type': column_analysis[column]['dtype'],
                    'null_count': column_analysis[column]['null_count'],
                    'unique_count': column_analysis[column]['unique_count']
                }
                print(f"   Processed basic info for: {column}")
        
        print(f"Completed processing {len(other_info)} other columns")
        return other_info
    
    def generate_report(self, dataset_path: str, df: pd.DataFrame, 
                       column_analysis: Dict[str, Dict[str, Any]], 
                       classification: Dict[str, List[str]]) -> Dict[str, Any]:
        """Step 5: Generate a comprehensive report."""
        print("Generating report...")
        
        # Process columns according to YAML workflow
        numerical_stats = self.process_numerical_columns(df, column_analysis, classification['numerical'])
        categorical_stats = self.process_categorical_columns(df, column_analysis, classification['categorical'])
        temporal_stats = self.process_temporal_columns(df, column_analysis, classification['temporal'])
        other_info = self.process_other_column_types(df, column_analysis, classification['other'])
        
        report = {
            'dataset_info': {
                'file_name': os.path.basename(dataset_path),
                'shape': df.shape,
                'total_columns': len(df.columns),
                'total_rows': len(df)
            },
            'classification_summary': {
                'numerical_columns': {
                    'count': len(classification['numerical']),
                    'columns': classification['numerical'],
                    'statistics': numerical_stats
                },
                'categorical_columns': {
                    'count': len(classification['categorical']),
                    'columns': classification['categorical'],
                    'statistics': categorical_stats
                },
                'temporal_columns': {
                    'count': len(classification['temporal']),
                    'columns': classification['temporal'],
                    'statistics': temporal_stats
                },
                'other_columns': {
                    'count': len(classification['other']),
                    'columns': classification['other'],
                    'info': other_info
                }
            },
            'detailed_analysis': column_analysis
        }
        
        print("Report generated successfully")
        return report
    
    def process_dataset(self, dataset_path: str = None) -> Dict[str, Any]:
        """Execute the complete workflow for a single dataset."""
        if dataset_path is None:
            print(f"\n{'='*60}")
            print(f"Starting workflow for user-provided dataset")
            print(f"{'='*60}")
        else:
            print(f"\n{'='*60}")
            print(f"Starting workflow for: {os.path.basename(dataset_path)}")
            print(f"{'='*60}")
        
        try:
            # Execute workflow steps
            extracted_path = self.extract_dataset(dataset_path)
            df = self.read_dataset(extracted_path)
            column_analysis = self.analyze_columns(df)
            classification = self.classify_columns(column_analysis)
            report = self.generate_report(extracted_path, df, column_analysis, classification)
            
            print(f"\nWorkflow completed successfully for: {os.path.basename(extracted_path)}")
            return report
            
        except Exception as e:
            dataset_name = dataset_path if dataset_path else "user-provided dataset"
            print(f"\nWorkflow failed for {dataset_name}: {str(e)}")
            raise

def main():
    """Main function to run the workflow engine."""
    print("Dataset Profile Workflow Engine")
    print("=" * 50)
    
    # Initialize the profiler and report generator
    profiler = DatasetProfiler()
    report_gen = ReportGenerator()
    
    # Process single dataset with user input
    try:
        report = profiler.process_dataset()  # Will ask user for path
        
        # Create reports dictionary for consistency
        dataset_name = report['dataset_info']['file_name']
        reports = {dataset_name: report}
        
        report_gen.print_summary(reports)
        
        # Save reports in configured formats
        saved_files = report_gen.save_reports(reports)
        print(f"\nReports saved in {len(saved_files)} format(s)")
        
    except Exception as e:
        print(f"Error processing dataset: {str(e)}")


if __name__ == "__main__":
    main()