# Dataset Profiling Workflow Engine

A comprehensive Python workflow engine for analyzing CSV datasets and automatically classifying columns into **numerical, categorical, temporal, and other types**. The engine generates detailed reports with tabular statistics in professional PDF format.

## 🚀 Features

- **4-Category Classification**: Automatically categorizes columns into numerical, categorical, temporal, and other types
- **Temporal Data Analysis**: Advanced date/time detection with comprehensive temporal statistics
- **Tabular Statistics**: Clean, organized tables for numerical and temporal statistics in reports
- **Intelligent Detection**: Strict validation to prevent false positives (e.g., age classified as temporal)
- **Modular Architecture**: Separate report generation module for better code organization
- **Professional Reports**: PDF reports with statistical tables, frequency analysis, and temporal insights
- **Configurable Workflow**: YAML-based configuration with temporal detection settings

## 📊 Column Classification

The engine classifies columns into **four categories** with temporal-first priority:

### ⏰ Temporal Columns (Priority 1)
- Date patterns (YYYY-MM-DD, MM/DD/YYYY, ISO 8601, etc.)
- Timestamp data with time components
- Strict validation to avoid false positives with numerical data
- Comprehensive temporal statistics: date ranges, formats, granularity, frequency analysis

### 🔢 Numerical Columns (Priority 2)  
- Numeric data types (int, float)
- Text convertible to numbers
- Processed after temporal to avoid conflicts
- **Comprehensive statistical analysis**: mean, median, mode, min, max, std dev, variance
- **Advanced outlier detection**: IQR, Z-score, and Modified Z-score methods
- **Outlier analysis**: Detection, counting, and reporting of anomalous values

### 📋 Categorical Columns (Priority 3)
- Low unique value ratio (< 10% by default)
- Limited distinct values (< 50 by default)
- Boolean-like values (true/false, yes/no, 0/1)
- Complete frequency distribution analysis

### � Other Columns (Priority 4)
- High-cardinality text data
- ID-like columns (high uniqueness)
- Data that doesn't fit other patterns

## 🛠️ Installation

1. **Clone or download the project**
2. **Install dependencies:**
   ```bash
   uv add pandas numpy pyyaml reportlab
   ```
   or with pip:
   ```bash
   pip install pandas numpy pyyaml reportlab
   ```

## 📁 Project Structure

```
Profile_Module/
├── main.py                 # Main workflow engine
├── main_new.py            # Updated main with temporal features
├── report_generator.py    # Modular report generation
├── workflow_config.yaml   # Enhanced configuration with temporal settings
├── pyproject.toml         # Project dependencies
├── README.md              # This file
├── Datasets/              # Your CSV files go here
│   ├── dataset1.csv
│   └── dataset2.csv
└── Output/                # Generated PDF reports
    ├── dataset1_analysis.pdf
    └── dataset2_analysis.pdf
```

## 🎯 Usage

### Basic Usage - Interactive Mode

```python
from main_new import DatasetProfiler
from report_generator import ReportGenerator

# Initialize profiler and report generator
profiler = DatasetProfiler()
report_gen = ReportGenerator()

# Process dataset (will prompt for file path)
report = profiler.process_dataset()

# Generate and save reports
dataset_name = report['dataset_info']['file_name']
reports = {dataset_name: report}
saved_files = report_gen.save_reports(reports)
```

### Command Line Usage

```bash
python main_new.py
```
*Will prompt for dataset path and generate PDF report*

### Process Specific Dataset

```python
# Process a specific file
report = profiler.process_dataset("Datasets/your_data.csv")

# Generate reports with all statistics
report_gen = ReportGenerator()
saved_files = report_gen.save_reports({"your_data.csv": report})
```

## ⚙️ Enhanced Configuration

Edit `workflow_config.yaml` to customize temporal and other detection:

### Temporal Detection Settings
```yaml
temporal_analysis:
  detection:
    enabled: true
    min_success_rate: 0.8        # 80% of values must be parseable as dates
    strict_validation: true      # Enable strict validation to avoid false positives
  
  validation:
    exclude_simple_integers: true    # Exclude simple integers like age (25, 30, 45)
    exclude_simple_decimals: true    # Exclude simple decimals like prices (25.99, 30.50)
    require_date_separators: true    # Require date separators (-, /, :, space, T)
    min_year: 1900                   # Minimum valid year
    max_year: 2100                   # Maximum valid year
```

### Classification Priority Order
```yaml
classification:
  priority_order:
    temporal: 1                    # Check temporal first with strict validation
    binary_categorical: 2          # Check for 0/1 binary values
    numerical: 3                   # Check numerical after temporal is ruled out
    categorical: 4                 # Check categorical patterns
    other: 5                       # Default for remaining columns
```

### Outlier Detection Configuration
```yaml
numerical_analysis:
  outlier_detection:
    enabled: true
    methods:
      iqr:
        enabled: true
        multiplier: 1.5      # IQR multiplier (1.5 is standard)
      zscore:
        enabled: true
        threshold: 3.0       # Z-score threshold (3.0 is standard)
      modified_zscore:
        enabled: true
        threshold: 3.5       # Modified Z-score threshold (3.5 is standard)
    
    reporting:
      max_outliers_to_show: 10     # Maximum outliers to display in report
      show_outlier_methods: true   # Show comparison of different methods
```
```yaml
### Advanced Temporal Formats
```yaml
temporal_analysis:
  date_formats:
    - "%Y-%m-%d"                 # 2023-12-25
    - "%Y/%m/%d"                 # 2023/12/25
    - "%m/%d/%Y"                 # 12/25/2023
    - "%Y-%m-%d %H:%M:%S"        # 2023-12-25 14:30:00
    - "%Y-%m-%dT%H:%M:%S"        # ISO format
    - "%B %d, %Y"                # December 25, 2023
```

## 📄 Enhanced PDF Report Features

The PDF reports now include **tabular statistics** and comprehensive analysis:

### **Tabular Numerical Statistics**
```
Column               Count    Mean        Median      Mode        Min         Max         Std Dev     Variance    
------------------------------------------------------------------------------------------------------------
age                  1000     35.50       34.00       25.00       18.00       85.00       12.45       155.00      
income               950      58750.25    55000.00    50000.00    25000.00    150000.00   18250.75    333090625.50
years_experience     980      8.30        7.50        5.00        0.00        35.00       6.20        38.44       
```

### **Tabular Temporal Statistics**
```
Column               Count    Min Date     Max Date     Range(Days)  Format           Granularity  
------------------------------------------------------------------------------------------------
transaction_date     1000     2023-01-01   2023-12-31   364         YYYY-MM-DD       Daily        
timestamp            950      2023-01-01   2023-12-30   363         ISO 8601         Hourly       
birth_date           980      1980-01-15   2000-12-30   7685        MM/DD/YYYY       Daily        
```

### **Advanced Outlier Detection**
```
Outlier Analysis:
================

Column: age
  Total Outliers: 5 (5.0% of data)
  
  Method              Outliers Found    Percentage    Description
  -------------------------------------------------------------------------
  IQR Method          4                 4.0%          Values beyond Q1-1.5*IQR or Q3+1.5*IQR
  Z-Score Method      5                 5.0%          Values beyond 3 standard deviations  
  Modified Z-Score    3                 3.0%          Using median and MAD (threshold=3.5)
  
  Outlier Values: -20.00, -10.00, 120.00, 150.00, 200.00
```

### **Complete Categorical Frequency Analysis**
- Shows **ALL** value frequencies (no truncation)
- Complete percentage breakdown
- No "... and X more values" limitations

### **Temporal Analysis Features**
- **Date Range Analysis**: Min/max dates, total span
- **Format Detection**: Automatic date format identification
- **Granularity Detection**: Yearly, monthly, daily, hourly, etc.
- **Frequency Analysis**: Year, month, day-of-week, hour distributions
- **Data Quality**: Valid date counts, null handling

### Sample PDF Report Structure

```
Dataset Analysis Report
=======================

Dataset: customer_transactions.csv
├── File: customer_transactions.csv
├── Rows: 10,000
├── Columns: 12

Column Classification:
├── Numerical: 4 columns (amount, quantity, discount, tax)
├── Categorical: 3 columns (category, status, payment_method)  
├── Temporal: 3 columns (transaction_date, created_at, updated_at)
└── Other: 2 columns (customer_id, transaction_uuid)

[Tabular Numerical Statistics Table]
[Tabular Temporal Statistics Table]  
[Complete Categorical Frequency Analysis]
```

## 🔍 Example Output

```bash
🎯 Dataset Profile Workflow Engine
==================================================
📁 Extracting dataset: Datasets/customer_transactions.csv
✅ Dataset found: Datasets/customer_transactions.csv
📖 Reading dataset: Datasets/customer_transactions.csv
✅ Dataset loaded successfully. Shape: (10000, 12)
🔍 Analyzing column characteristics...
✅ Analyzed 12 columns
🏷️  Classifying columns...
✅ Classification complete:
   ⏰ Temporal: 3 columns
   📊 Numerical: 4 columns
   📋 Categorical: 3 columns
   � Other: 2 columns

📋 Processing temporal columns...
   ✓ Temporal statistics calculated for: transaction_date
   ✓ Temporal statistics calculated for: created_at
   ✓ Temporal statistics calculated for: updated_at
✓ Completed processing 3 temporal columns with statistics

📋 Processing numerical columns...
✓ Completed processing 4 numerical columns

📋 Processing categorical columns...
✓ Completed processing 3 categorical columns

� Generating report...
✅ Report generated successfully

PROCESSING SUMMARY
==================
customer_transactions.csv:
   Shape: 10000x12
   Numerical: 4
   Categorical: 3
   Temporal: 3
   Other: 2

📄 Generating PDF report: Output/customer_transactions_analysis.pdf
✅ PDF report generated successfully: Output/customer_transactions_analysis.pdf

Reports saved in 1 format(s)
```

## 🎨 Advanced Customization

### Temporal Detection Tuning
```yaml
temporal_analysis:
  detection:
    sample_size: 100             # Number of values to test for date patterns
    min_success_rate: 0.8        # 80% must be parseable as dates
    
  validation:
    min_year: 1900               # Reject dates before 1900
    max_year: 2100               # Reject dates after 2100
    require_valid_months: true   # Months must be 1-12
    require_valid_days: true     # Days must be 1-31
```

### Custom Classification Rules
```yaml
classification:
  categorical_max_unique_ratio: 0.05    # Stricter categorical threshold (5%)
  id_uniqueness_threshold: 0.98         # Higher ID detection threshold
  temporal_success_threshold: 0.9       # Stricter temporal detection (90%)
```

### Report Customization
```python
# Customize report generation
from report_generator import ReportGenerator

report_gen = ReportGenerator()
# Modify PDF styling, add charts, etc.
saved_files = report_gen.save_reports(reports, custom_filename="my_analysis")
```

## 🚨 Troubleshooting

### Common Issues

1. **Temporal Detection Issues**
   ```yaml
   # If age columns are being classified as temporal, adjust validation
   temporal_analysis:
     validation:
       exclude_simple_integers: true  # Prevents age (25, 30) from being temporal
       require_date_separators: true  # Requires -, /, :, space in dates
   ```

2. **PDF Generation Fails**
   ```bash
   pip install --upgrade reportlab pillow
   ```

3. **Memory Issues with Large Datasets**
   ```yaml
   # Reduce sample sizes for analysis
   temporal_analysis:
     detection:
       sample_size: 50  # Reduce from default 100
   ```

4. **False Positive Temporal Detection**
   ```yaml
   # Increase strictness
   classification:
     temporal_success_threshold: 0.9  # Require 90% date parsing success
   ```

### Temporal Detection Edge Cases

- **Numeric IDs**: High uniqueness IDs won't be classified as temporal
- **Age Columns**: Simple integers (25, 30, 45) are excluded from temporal detection
- **Price Data**: Decimal numbers (25.99, 30.50) are excluded from temporal detection
- **Year-only Data**: Single 4-digit years may need custom handling

### Error Handling

The engine handles common errors gracefully:
- **Missing files**: Clear error messages with file path validation
- **Corrupted CSV data**: Graceful handling of malformed data
- **Invalid dates**: Proper null handling and error statistics
- **Memory limitations**: Chunked processing for large files
- **PDF generation issues**: Fallback error reporting

## 📋 Requirements

- Python 3.12+
- pandas >= 2.0.0
- numpy >= 1.24.0
- pyyaml >= 6.0.0
- reportlab >= 4.0.0

## 🚀 Recent Updates

### Version 2.1 Features
- 🔍 **Advanced Outlier Detection**: IQR, Z-score, and Modified Z-score methods for numerical columns
- 📊 **Outlier Analysis Reports**: Comprehensive outlier comparison and reporting in PDF
- ⚙️ **Configurable Detection**: Customizable thresholds and methods for outlier detection
- 📈 **Multi-Method Comparison**: Shows results from different outlier detection approaches

### Version 2.0 Features
- ⏰ **Temporal Data Classification**: Advanced date/time detection and analysis
- 📊 **Tabular Statistics**: Clean tables for numerical and temporal statistics  
- 🔍 **Strict Validation**: Prevents false positives (age as temporal)
- 🏗️ **Modular Architecture**: Separate report generation module
- 📈 **Enhanced Analysis**: Complete frequency distributions, temporal patterns
- ⚙️ **Improved Configuration**: Comprehensive YAML settings for all features

## 🤝 Contributing

Extend the workflow engine by:
- **Adding new temporal formats**: Extend date pattern recognition
- **Custom validation rules**: Add domain-specific column detection
- **Enhanced visualizations**: Add charts and graphs to PDF reports
- **Performance optimizations**: Improve large dataset handling
- **New output formats**: Add Excel, HTML, or interactive report formats

## 📜 License

This project is open source and available under standard licensing terms.

---

**Happy Data Profiling with Temporal Intelligence! 📊⏰✨**