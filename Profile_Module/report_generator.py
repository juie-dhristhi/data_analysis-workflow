"""Report Generator Module for Dataset Profiling
Handles PDF report generation, saving, and summary printing
"""

import os
from datetime import datetime
from typing import Dict, List, Any
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors


class ReportGenerator:
    """A class to handle all reporting functionali            ('FONTSIZE', (0, 1), (-1, -1), 9),\n            ('GRID', (0, 0), (-1, -1), 1, colors.black),\n            ('VALIGN', (0, 0), (-1, -1), 'TOP'),       ('FONTSIZE', (0, 0), (-1, 0), 10),\n            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),\n            ('LEFTPADDING', (0, 0), (-1, -1), 2),\n            ('RIGHTPADDING', (0, 0), (-1, -1), 2),\n            ('TOPPADDING', (0, 0), (-1, -1), 4),r dataset profiling."""
    
    def __init__(self):
        """Initialize the report generator."""
        self.styles = getSampleStyleSheet()
        self.page_width = 7.5 * inch  # Available width for tables
    
    def _calculate_dynamic_widths(self, data, min_widths=None, max_widths=None):
        """Calculate optimal column widths based on actual content."""
        if not data or len(data) == 0:
            return []
        
        num_cols = len(data[0]) if data[0] else 0
        if num_cols == 0:
            return []
        
        # Set default min and max widths if not provided
        if min_widths is None:
            min_widths = [0.5 * inch] * num_cols
        if max_widths is None:
            max_widths = [2.5 * inch] * num_cols
        
        # Calculate content-based requirements
        col_requirements = []
        for col_idx in range(num_cols):
            max_content_length = 0
            for row in data:
                if col_idx < len(row):
                    content = str(row[col_idx])
                    # Estimate width based on character count (rough approximation)
                    max_content_length = max(max_content_length, len(content))
            
            # Convert character length to approximate width (8 points per character)
            estimated_width = max_content_length * 8 / 72 * inch  # Convert points to inches
            
            # Apply min/max constraints
            optimal_width = max(min_widths[col_idx], 
                              min(estimated_width, max_widths[col_idx]))
            col_requirements.append(optimal_width)
        
        # Scale to fit available width
        total_required = sum(col_requirements)
        if total_required > self.page_width:
            # Scale down proportionally
            scale_factor = self.page_width / total_required
            col_requirements = [w * scale_factor for w in col_requirements]
        elif total_required < self.page_width:
            # Distribute extra space proportionally
            extra_space = self.page_width - total_required
            for i in range(num_cols):
                col_requirements[i] += extra_space / num_cols
        
        return col_requirements
    
    def _wrap_long_content(self, data, col_char_limits):
        """Wrap long content in Paragraph objects based on column limits."""
        wrapped_data = []
        for i, row in enumerate(data):
            if i == 0:  # Header row - no wrapping
                wrapped_data.append(row)
            else:
                wrapped_row = []
                for j, cell in enumerate(row):
                    # Ensure cell is a string and strip whitespace
                    cell_str = str(cell).strip()
                    
                    if j < len(col_char_limits) and len(cell_str) > col_char_limits[j]:
                        wrapped_row.append(Paragraph(cell_str, self.styles['Normal']))
                    else:
                        wrapped_row.append(cell_str)
                wrapped_data.append(wrapped_row)
        return wrapped_data
    
    def print_summary(self, reports: Dict[str, Any]):
        """Print a summary of all processed datasets including outlier information."""
        print(f"\n{'='*80}")
        print("PROCESSING SUMMARY")
        print(f"{'='*80}")
        
        successful = 0
        failed = 0
        
        for dataset_name, report in reports.items():
            if 'error' in report:
                print(f"{dataset_name}: FAILED - {report['error']}")
                failed += 1
            else:
                info = report['dataset_info']
                classification = report['classification_summary']
                print(f"{dataset_name}:")
                print(f"   Shape: {info['shape'][0]}x{info['shape'][1]}")
                print(f"   Numerical: {classification['numerical_columns']['count']}")
                print(f"   Categorical: {classification['categorical_columns']['count']}")
                print(f"   Temporal: {classification['temporal_columns']['count']}")
                print(f"   Other: {classification['other_columns']['count']}")
                
                # Add outlier summary for numerical columns
                if classification['numerical_columns']['count'] > 0 and 'statistics' in classification['numerical_columns']:
                    outlier_summary = self._get_outlier_summary(classification['numerical_columns']['statistics'])
                    if outlier_summary['columns_with_outliers'] > 0:
                        print(f"   🔍 Outliers detected in {outlier_summary['columns_with_outliers']}/{classification['numerical_columns']['count']} numerical columns")
                        print(f"      Total outliers: {outlier_summary['total_outliers']} ({outlier_summary['avg_outlier_percentage']:.1f}% avg)")
                    else:
                        print(f"   ✓ No significant outliers detected in numerical columns")
                
                successful += 1
        
        print(f"\nTotal: {len(reports)} datasets")
        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
    
    def _get_outlier_summary(self, numerical_stats: Dict[str, Any]) -> Dict[str, Any]:
        """Get summary statistics about outliers across all numerical columns."""
        columns_with_outliers = 0
        total_outliers = 0
        total_outlier_percentages = []
        
        for col_name, col_stats in numerical_stats.items():
            if col_stats and 'outliers' in col_stats and 'error' not in col_stats:
                outlier_info = col_stats['outliers'].get('summary', {})
                outlier_count = outlier_info.get('total_outliers', 0)
                outlier_pct = outlier_info.get('outlier_percentage', 0)
                
                if outlier_count > 0:
                    columns_with_outliers += 1
                    total_outliers += outlier_count
                    total_outlier_percentages.append(outlier_pct)
        
        avg_outlier_percentage = sum(total_outlier_percentages) / len(total_outlier_percentages) if total_outlier_percentages else 0
        
        return {
            'columns_with_outliers': columns_with_outliers,
            'total_outliers': total_outliers,
            'avg_outlier_percentage': avg_outlier_percentage
        }
    
    def generate_pdf_report(self, reports: Dict[str, Any], output_filename: str):
        """Generate a comprehensive PDF report from the analysis results."""
        print(f"Generating PDF report: {output_filename}")
        
        # Create the PDF document
        doc = SimpleDocTemplate(output_filename, pagesize=A4)
        story = []
        
        # Title
        story.append(Paragraph("Dataset Analysis Report", self.styles['Title']))
        story.append(Spacer(1, 0.5*inch))
        
        # Process each dataset
        for dataset_name, report in reports.items():
            if 'error' in report:
                story.append(Paragraph(f"Dataset: {dataset_name} - FAILED", self.styles['Heading2']))
                story.append(Paragraph(f"Error: {report['error']}", self.styles['Normal']))
                story.append(Spacer(1, 0.3*inch))
                continue
            
            # Dataset info
            info = report['dataset_info']
            classification = report['classification_summary']
            
            story.append(Paragraph(f"Dataset: {dataset_name}", self.styles['Heading2']))
            story.append(Spacer(1, 0.1*inch))
            
            # Basic information
            story.append(Paragraph(f"File: {info['file_name']}", self.styles['Normal']))
            story.append(Paragraph(f"Rows: {info['shape'][0]:,}", self.styles['Normal']))
            story.append(Paragraph(f"Columns: {info['shape'][1]:,}", self.styles['Normal']))
            story.append(Spacer(1, 0.2*inch))
            
            # Classification results
            self._add_classification_section(story, classification)
            
            # Numerical Statistics Section
            self._add_numerical_statistics_section(story, classification)
            
            # Temporal Statistics Section
            self._add_temporal_statistics_section(story, classification)
            
            # Categorical Statistics Section
            self._add_categorical_statistics_section(story, classification)
            
            story.append(Spacer(1, 0.3*inch))
        
        # Build the PDF
        doc.build(story)
        print(f"PDF report generated successfully: {output_filename}")
    
    def _add_classification_section(self, story: List, classification: Dict[str, Any]):
        """Add column classification section to the report as a 2x4 table."""
        story.append(Paragraph("Column Classification:", self.styles['Heading3']))
        
        # Create a 2x4 table for column classification with consistent cell formatting
        table_data = [
            ['Column Type', 'Count', 'Column Names'],  # Header row
            [
                'Numerical',
                str(classification['numerical_columns']['count']),
                ', '.join(classification['numerical_columns']['columns']) if classification['numerical_columns']['columns'] else 'None'
            ],
            [
                'Categorical', 
                str(classification['categorical_columns']['count']),
                ', '.join(classification['categorical_columns']['columns']) if classification['categorical_columns']['columns'] else 'None'
            ],
            [
                'Temporal',
                str(classification['temporal_columns']['count']),
                ', '.join(classification['temporal_columns']['columns']) if classification['temporal_columns']['columns'] else 'None'
            ],
            [
                'Other',
                str(classification['other_columns']['count']),
                ', '.join(classification['other_columns']['columns']) if classification['other_columns']['columns'] else 'None'
            ]
        ]
        
        # Ensure consistent cell content formatting
        formatted_table_data = []
        for i, row in enumerate(table_data):
            if i == 0:  # Header row - keep as is
                formatted_table_data.append(row)
            else:
                formatted_row = [
                    str(row[0]).strip(),  # Column Type - ensure string and trim
                    str(row[1]).strip(),  # Count - ensure string and trim  
                    str(row[2]).strip()   # Column Names - ensure string and trim
                ]
                formatted_table_data.append(formatted_row)
        
        # Create and style the classification table with dynamic sizing
        # Define content-based limits and constraints
        min_widths = [1.0*inch, 0.5*inch, 1.5*inch]
        max_widths = [1.5*inch, 0.8*inch, 4.5*inch]
        char_limits = [20, 5, 60]  # Character limits for wrapping
        
        # Calculate optimal widths based on formatted content
        optimal_widths = self._calculate_dynamic_widths(formatted_table_data, min_widths, max_widths)
        
        # Wrap long content based on calculated widths
        wrapped_table_data = self._wrap_long_content(formatted_table_data, char_limits)
        
        classification_table = Table(wrapped_table_data, colWidths=optimal_widths)
        classification_table.setStyle(self._get_classification_table_style())
        story.append(classification_table)
        story.append(Spacer(1, 0.2*inch))
    
    def _add_numerical_statistics_section(self, story: List, classification: Dict[str, Any]):
        """Add numerical statistics section with table format and outlier analysis."""
        if classification['numerical_columns']['count'] > 0 and 'statistics' in classification['numerical_columns']:
            story.append(Paragraph("Numerical Column Statistics:", self.styles['Heading3']))
            stats = classification['numerical_columns']['statistics']
            
            # Create a table with all numerical statistics
            table_data = []
            # Header row
            table_data.append(['Column', 'Count', 'Mean', 'Median', 'Mode', 'Min', 'Max', 'Std Dev', 'Variance'])
            
            # Add data rows for each numerical column
            for col_name, col_stats in stats.items():
                if col_stats and 'error' not in col_stats:
                    # Format statistics with proper handling of None values
                    count_val = str(col_stats['count']) if col_stats['count'] is not None else "N/A"
                    mean_val = f"{col_stats['mean']:.2f}" if col_stats['mean'] is not None else "N/A"
                    median_val = f"{col_stats['median']:.2f}" if col_stats['median'] is not None else "N/A"
                    mode_val = f"{col_stats['mode']:.2f}" if col_stats['mode'] is not None else "N/A"
                    min_val = f"{col_stats['min']:.2f}" if col_stats['min'] is not None else "N/A"
                    max_val = f"{col_stats['max']:.2f}" if col_stats['max'] is not None else "N/A"
                    std_val = f"{col_stats['std']:.2f}" if col_stats['std'] is not None else "N/A"
                    var_val = f"{col_stats['variance']:.2f}" if col_stats['variance'] is not None else "N/A"
                    
                    table_data.append([col_name, count_val, mean_val, median_val, mode_val, min_val, max_val, std_val, var_val])
                else:
                    # Handle error case
                    error_msg = col_stats.get('error', 'Unknown error') if col_stats else 'No data'
                    table_data.append([col_name, 'Error', error_msg, '', '', '', '', '', ''])
            
            # Create and style the table with dynamic sizing based on content
            if len(table_data) > 1:  # Only create table if we have data rows
                # Define constraints for numerical statistics
                min_widths = [0.8*inch, 0.4*inch, 0.5*inch, 0.5*inch, 0.5*inch, 0.4*inch, 0.4*inch, 0.6*inch, 0.6*inch]
                max_widths = [1.5*inch, 0.8*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.8*inch, 0.8*inch, 1.0*inch, 1.0*inch]
                char_limits = [15, 8, 10, 10, 10, 8, 8, 12, 12]
                
                # Calculate optimal widths
                optimal_widths = self._calculate_dynamic_widths(table_data, min_widths, max_widths)
                
                # Wrap long content
                wrapped_table_data = self._wrap_long_content(table_data, char_limits)
                
                table = Table(wrapped_table_data, colWidths=optimal_widths)
                table.setStyle(self._get_table_style())
                story.append(table)
                story.append(Spacer(1, 0.2*inch))
                
                # Add outlier analysis section
                self._add_outlier_analysis_section(story, stats)
            else:
                story.append(Paragraph("No numerical columns found or all had errors.", self.styles['Normal']))
                story.append(Spacer(1, 0.1*inch))
    
    def _add_outlier_analysis_section(self, story: List, numerical_stats: Dict[str, Any]):
        """Add detailed outlier analysis for numerical columns."""
        story.append(Paragraph("Outlier Analysis:", self.styles['Heading3']))
        
        has_outliers = False
        
        for col_name, col_stats in numerical_stats.items():
            if col_stats and 'outliers' in col_stats and 'error' not in col_stats:
                outliers = col_stats['outliers']
                
                # Check if there are any outliers detected
                if outliers['summary'].get('total_outliers', 0) > 0:
                    has_outliers = True
                    story.append(Paragraph(f"Column: {col_name}", self.styles['Heading4']))
                    
                    # Summary information
                    total_outliers = outliers['summary']['total_outliers']
                    outlier_percentage = outliers['summary']['outlier_percentage']
                    story.append(Paragraph(f"  Total Outliers: {total_outliers} ({outlier_percentage}% of data)", self.styles['Normal']))
                    
                    # Create outlier methods comparison table
                    outlier_table_data = [
                        ['Method', 'Outliers Found', 'Percentage', 'Description']
                    ]
                    
                    # IQR Method
                    iqr_data = outliers.get('iqr_outliers', {})
                    iqr_count = iqr_data.get('count', 0)
                    iqr_pct = iqr_data.get('percentage', 0)
                    outlier_table_data.append(['IQR Method', str(iqr_count), f"{iqr_pct}%", "Values beyond Q1-1.5*IQR or Q3+1.5*IQR"])
                    
                    # Z-Score Method
                    zscore_data = outliers.get('zscore_outliers', {})
                    zscore_count = zscore_data.get('count', 0)
                    zscore_pct = zscore_data.get('percentage', 0)
                    outlier_table_data.append(['Z-Score Method', str(zscore_count), f"{zscore_pct}%", "Values beyond 3 standard deviations"])
                    
                    # Modified Z-Score Method
                    mod_zscore_data = outliers.get('modified_zscore_outliers', {})
                    mod_zscore_count = mod_zscore_data.get('count', 0)
                    mod_zscore_pct = mod_zscore_data.get('percentage', 0)
                    outlier_table_data.append(['Modified Z-Score', str(mod_zscore_count), f"{mod_zscore_pct}%", "Using median and MAD (threshold=3.5)"])
                    
                    # Create and style the outlier methods table with dynamic sizing
                    min_widths = [1.0*inch, 0.8*inch, 0.6*inch, 1.5*inch]
                    max_widths = [1.8*inch, 1.2*inch, 1.0*inch, 3.5*inch]
                    char_limits = [20, 15, 10, 50]
                    
                    # Calculate optimal widths
                    optimal_widths = self._calculate_dynamic_widths(outlier_table_data, min_widths, max_widths)
                    
                    # Wrap long content
                    wrapped_outlier_data = self._wrap_long_content(outlier_table_data, char_limits)
                    
                    outlier_table = Table(wrapped_outlier_data, colWidths=optimal_widths)
                    outlier_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 9),  # Standardized header font size
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                        ('LEFTPADDING', (0, 0), (-1, -1), 2),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 2),
                        ('TOPPADDING', (0, 0), (-1, -1), 4),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.lightcyan),
                        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
                        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 1), (-1, -1), 9),  # Standardized data font size
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ]))
                    
                    story.append(outlier_table)
                    story.append(Spacer(1, 0.1*inch))
                    
                    # Show unique outlier values (limit to first 10 for readability)
                    unique_outliers = outliers['summary'].get('unique_outlier_values', [])
                    if unique_outliers:
                        display_outliers = unique_outliers[:10]  # Show first 10
                        outlier_text = ', '.join([f"{val:.2f}" if isinstance(val, (int, float)) else str(val) for val in display_outliers])
                        if len(unique_outliers) > 10:
                            outlier_text += f", ... and {len(unique_outliers) - 10} more"
                        story.append(Paragraph(f"  Outlier Values: {outlier_text}", self.styles['Normal']))
                    
                    story.append(Spacer(1, 0.2*inch))
        
        if not has_outliers:
            story.append(Paragraph("No significant outliers detected in any numerical columns.", self.styles['Normal']))
            story.append(Spacer(1, 0.1*inch))
    
    def _add_temporal_statistics_section(self, story: List, classification: Dict[str, Any]):
        """Add temporal statistics section with table format."""
        if classification['temporal_columns']['count'] > 0 and 'statistics' in classification['temporal_columns']:
            story.append(Paragraph("Temporal Column Statistics:", self.styles['Heading3']))
            stats = classification['temporal_columns']['statistics']
            
            # Create a table with all temporal statistics
            table_data = []
            # Header row
            table_data.append(['Column', 'Count', 'Min Date', 'Max Date', 'Range (Days)', 'Format', 'Granularity'])
            
            # Add data rows for each temporal column
            for col_name, col_stats in stats.items():
                if col_stats and 'error' not in col_stats:
                    # Format statistics with proper handling of None values
                    count_val = str(col_stats['count']) if col_stats['count'] is not None else "N/A"
                    min_date_val = col_stats['min_date'][:10] if col_stats['min_date'] else "N/A"  # Date only
                    max_date_val = col_stats['max_date'][:10] if col_stats['max_date'] else "N/A"  # Date only
                    range_val = str(col_stats['date_range_days']) if col_stats['date_range_days'] is not None else "N/A"
                    format_val = col_stats['date_format'] if col_stats['date_format'] else "N/A"
                    granularity_val = col_stats['granularity'] if col_stats['granularity'] else "N/A"
                    
                    table_data.append([col_name, count_val, min_date_val, max_date_val, range_val, format_val, granularity_val])
                else:
                    # Handle error case
                    error_msg = col_stats.get('error', 'Unknown error') if col_stats else 'No data'
                    table_data.append([col_name, 'Error', error_msg, '', '', '', ''])
            
            # Create and style the table with dynamic sizing
            if len(table_data) > 1:  # Only create table if we have data rows
                # Define constraints for temporal statistics
                min_widths = [0.8*inch, 0.4*inch, 0.8*inch, 0.8*inch, 0.6*inch, 0.7*inch, 0.7*inch]
                max_widths = [1.5*inch, 0.8*inch, 1.3*inch, 1.3*inch, 1.0*inch, 1.2*inch, 1.2*inch]
                char_limits = [15, 8, 12, 12, 10, 15, 15]
                
                # Calculate optimal widths
                optimal_widths = self._calculate_dynamic_widths(table_data, min_widths, max_widths)
                
                # Wrap long content
                wrapped_table_data = self._wrap_long_content(table_data, char_limits)
                
                table = Table(wrapped_table_data, colWidths=optimal_widths)
                table.setStyle(self._get_temporal_table_style())
                story.append(table)
                story.append(Spacer(1, 0.2*inch))
            else:
                story.append(Paragraph("No temporal columns found or all had errors.", self.styles['Normal']))
                story.append(Spacer(1, 0.1*inch))
    
    def _add_categorical_statistics_section(self, story: List, classification: Dict[str, Any]):
        """Add categorical statistics section with table format."""
        if classification['categorical_columns']['count'] > 0 and 'statistics' in classification['categorical_columns']:
            story.append(Paragraph("Categorical Column Statistics:", self.styles['Heading3']))
            stats = classification['categorical_columns']['statistics']
            
            # Create a table with categorical statistics
            table_data = []
            # Header row
            table_data.append(['Column', 'Count', 'Unique Values', 'Most Frequent', 'Top Frequency'])
            
            # Add data rows for each categorical column
            for col_name, col_stats in stats.items():
                if col_stats and 'error' not in col_stats:
                    count_val = str(col_stats['count']) if col_stats['count'] is not None else "N/A"
                    unique_val = str(col_stats['unique']) if col_stats['unique'] is not None else "N/A"
                    top_val = str(col_stats['top']) if col_stats['top'] is not None else "N/A"
                    top_freq_val = str(col_stats['top_frequency']) if col_stats['top_frequency'] is not None else "N/A"
                    
                    table_data.append([col_name, count_val, unique_val, top_val, top_freq_val])
                else:
                    # Handle error case
                    error_msg = col_stats.get('error', 'Unknown error') if col_stats else 'No data'
                    table_data.append([col_name, 'Error', error_msg, '', ''])
            
            # Create and style the table with dynamic sizing
            if len(table_data) > 1:  # Only create table if we have data rows
                # Define constraints for categorical statistics
                min_widths = [0.8*inch, 0.4*inch, 0.6*inch, 1.0*inch, 0.6*inch]
                max_widths = [1.5*inch, 0.8*inch, 1.0*inch, 2.5*inch, 1.0*inch]
                char_limits = [15, 8, 10, 25, 10]
                
                # Calculate optimal widths
                optimal_widths = self._calculate_dynamic_widths(table_data, min_widths, max_widths)
                
                # Wrap long content
                wrapped_table_data = self._wrap_long_content(table_data, char_limits)
                
                categorical_table = Table(wrapped_table_data, colWidths=optimal_widths)
                categorical_table.setStyle(self._get_categorical_table_style())
                story.append(categorical_table)
                story.append(Spacer(1, 0.2*inch))
                
                # Add value frequencies section separately
                self._add_value_frequencies_section(story, stats)
            else:
                story.append(Paragraph("No categorical columns found or all had errors.", self.styles['Normal']))
                story.append(Spacer(1, 0.1*inch))
    
    def _get_table_style(self):
        """Get standard table style for numerical statistics with consistent font sizing."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),  # Standardized header font size
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            
            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),  # Standardized data font size
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.beige, colors.lightgrey]),
        ])
    
    def _get_temporal_table_style(self):
        """Get table style for temporal statistics with consistent font sizing."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),  # Standardized header font size
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            
            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),  # Standardized data font size
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.beige, colors.lightgrey]),
        ])
    
    def _get_classification_table_style(self):
        """Get table style for column classification with consistent formatting."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),  # Standardized header font
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            
            # Data rows styling - consistent formatting
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),  # Standardized data font
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            
            # Ensure consistent cell appearance
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.darkblue),  # Header border
            ('LINEBEFORE', (0, 0), (0, -1), 1, colors.black),   # Left border
            ('LINEAFTER', (-1, 0), (-1, -1), 1, colors.black),  # Right border
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lightblue, colors.lightcyan]),
        ])
    
    def _get_frequency_table_style(self):
        """Get table style for value frequency tables with text wrapping support."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.purple),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            
            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.lavender),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lavender, colors.lightgrey]),
        ])
    
    def _get_categorical_table_style(self):
        """Get table style for categorical statistics with text wrapping support."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            
            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lightgreen, colors.lightyellow]),
        ])
    
    def _add_value_frequencies_section(self, story: List, stats: Dict[str, Any]):
        """Add value frequencies section as tables for each categorical column."""
        story.append(Paragraph("Value Frequencies by Column:", self.styles['Heading3']))
        
        for col_name, col_stats in stats.items():
            if col_stats and 'error' not in col_stats and 'frequency' in col_stats and col_stats['frequency']:
                story.append(Paragraph(f"Column: {col_name}", self.styles['Heading4']))
                
                # Create frequency table for this column
                freq_table_data = [
                    ['Value', 'Count', 'Percentage']
                ]
                
                # Add frequency data rows
                for value, freq_info in col_stats['frequency'].items():
                    percentage = freq_info['percentage']
                    count = freq_info['count']
                    freq_table_data.append([str(value), str(count), f"{percentage:.1f}%"])
                
                # Create and style the frequency table
                if len(freq_table_data) > 1:  # Only create table if we have data rows
                    freq_table = Table(freq_table_data, colWidths=[2.5*inch, 1.0*inch, 1.0*inch])
                    freq_table.setStyle(self._get_frequency_table_style())
                    story.append(freq_table)
                
                story.append(Spacer(1, 0.15*inch))
    
    def _get_frequency_table_style(self):
        """Get table style for value frequency tables with left alignment."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.purple),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            
            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.lavender),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lavender, colors.lightgrey]),
        ])
    
    def _add_value_frequencies_section(self, story: List, stats: Dict[str, Any]):
        """Add value frequencies section as tables for each categorical column."""
        story.append(Paragraph("Value Frequencies by Column:", self.styles['Heading3']))
        
        for col_name, col_stats in stats.items():
            if col_stats and 'error' not in col_stats and 'frequency' in col_stats and col_stats['frequency']:
                story.append(Paragraph(f"Column: {col_name}", self.styles['Heading4']))
                
                # Create frequency table for this column
                freq_table_data = [
                    ['Value', 'Count', 'Percentage']
                ]
                
                # Add frequency data rows
                for value, freq_info in col_stats['frequency'].items():
                    percentage = freq_info['percentage']
                    count = freq_info['count']
                    freq_table_data.append([str(value), str(count), f"{percentage:.1f}%"])
                
                # Create and style the frequency table
                if len(freq_table_data) > 1:  # Only create table if we have data rows
                    freq_table = Table(freq_table_data, colWidths=[2.5*inch, 1.0*inch, 1.0*inch])
                    freq_table.setStyle(self._get_frequency_table_style())
                    story.append(freq_table)
                
                story.append(Spacer(1, 0.15*inch))
    
    def _get_frequency_table_style(self):
        """Get table style for value frequency tables with consistent font sizing."""
        return TableStyle([
            # Header row styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.purple),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),  # Standardized header font size
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            
            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.lavender),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),  # Standardized data font size
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            
            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lavender, colors.lightgrey]),
        ])
    
    def save_reports(self, reports: Dict[str, Any], base_filename: str = None):
        """Save report in PDF format to Output folder."""
        if base_filename is None:
            # Use the dataset name as the filename
            dataset_names = list(reports.keys())
            if dataset_names:
                # Remove file extension and use just the name
                dataset_name = dataset_names[0]
                if '.' in dataset_name:
                    base_filename = dataset_name.rsplit('.', 1)[0]  # Remove extension
                else:
                    base_filename = dataset_name
                base_filename = f"{base_filename}_analysis"
            else:
                base_filename = f"analysis_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create Output folder if it doesn't exist
        output_folder = "Output"
        if not os.path.exists(output_folder):
            os.makedirs(output_folder)
            print(f"Created Output folder: {output_folder}")
        
        # Save PDF in Output folder
        filename = os.path.join(output_folder, f"{base_filename}.pdf")
        try:
            self.generate_pdf_report(reports, filename)
            print(f"PDF report saved: {filename}")
            return [filename]
        except Exception as e:
            print(f"Error generating PDF report: {str(e)}")
            return []