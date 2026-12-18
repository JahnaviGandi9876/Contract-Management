"""
Standardization service for normalizing raw AI-extracted data into canonical contract schema.
This service transforms unstructured or partially structured data from AI extraction
into standardized formats suitable for database storage and querying.

Key features:
- Date normalization to ISO 8601 format
- Currency formatting with ISO 4217 codes and decimal standardization
- Rate band normalization for accommodation rates
- Text field standardization (uppercase/lowercase, whitespace trimming)
- Unit conversion where applicable
"""

import re
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass


@dataclass
class StandardizationResult:
    """Result of data standardization process."""
    standardized_data: Dict[str, Any]
    normalization_log: List[Dict[str, Any]]
    confidence_score: float  # 0.0-1.0 overall confidence in standardized data


@dataclass
class FieldNormalization:
    """Details of a single field normalization."""
    original_value: Any
    normalized_value: Any
    field_name: str
    normalization_type: str  # 'date', 'currency', 'rate', 'text', 'unit'
    confidence: float
    notes: Optional[str] = None


class StandardizationService:
    """Service for standardizing extracted contract data."""
    
    # ISO 8601 date patterns
    DATE_PATTERNS = [
        r'\d{4}-\d{2}-\d{2}',  # YYYY-MM-DD
        r'\d{2}/\d{2}/\d{4}',  # DD/MM/YYYY
        r'\d{2}/\d{2}/\d{2}',  # DD/MM/YY
        r'\d{2}-\d{2}-\d{4}',  # DD-MM-YYYY
        r'\d{2}-\d{2}-\d{2}',  # DD-MM-YY
        r'\d{2}\.\d{2}\.\d{4}',  # DD.MM.YYYY
        r'\d{2}\.\d{2}\.\d{2}',  # DD.MM.YY
        r'\d{4}\.\d{2}\.\d{2}',  # YYYY.MM.DD
    ]
    
    # Currency symbols and codes
    CURRENCY_SYMBOLS = {
        '€': 'EUR',
        '$': 'USD',
        '£': 'GBP',
        '¥': 'JPY',
        '₹': 'INR',
        '₩': 'KRW',
        '₽': 'RUB',
        '₺': 'TRY',
        '₴': 'UAH',
        'R$': 'BRL',
        'C$': 'CAD',
        'A$': 'AUD',
        'CHF': 'CHF',
        'DKK': 'DKK',
        'NOK': 'NOK',
        'SEK': 'SEK',
        'PLN': 'PLN',
    }
    
    def __init__(self, default_currency: str = 'EUR'):
        self.default_currency = default_currency
        self.logger = logging.getLogger(__name__)
    
    def standardize_extraction(self, ai_extraction: Dict[str, Any]) -> StandardizationResult:
        """
        Standardize AI-extracted contract data into canonical schema.
        
        Args:
            ai_extraction: Raw AI extraction result with fields and citations
            
        Returns:
            StandardizationResult with normalized data and confidence scores
        """
        normalization_log = []
        standardized_data = {}
        
        # Process each field from AI extraction
        for field_name, field_data in ai_extraction.items():
            if isinstance(field_data, dict) and 'value' in field_data:
                # AI extraction with confidence and citations
                value = field_data.get('value')
                confidence = field_data.get('confidence', 0.5)
                citations = field_data.get('citations', [])
                
                # Determine field type and normalize
                normalized_result = self._normalize_field(field_name, value, confidence)
                
                if normalized_result:
                    standardization_log_entry = {
                        'field': field_name,
                        'original_value': value,
                        'normalized_value': normalized_result.normalized_value,
                        'normalization_type': normalized_result.normalization_type,
                        'confidence': normalized_result.confidence,
                        'citations': citations
                    }
                    normalization_log.append(standardization_log_entry)
                    
                    standardized_data[field_name] = {
                        'value': normalized_result.normalized_value,
                        'confidence': normalized_result.confidence,
                        'original_value': str(value),
                        'normalization_applied': normalized_result.normalization_type,
                        'citations': citations
                    }
            else:
                # Simple value (no AI metadata)
                value = field_data
                confidence = 0.3  # Lower confidence for unvalidated data
                
                normalized_result = self._normalize_field(field_name, value, confidence)
                
                if normalized_result:
                    standardization_log_entry = {
                        'field': field_name,
                        'original_value': value,
                        'normalized_value': normalized_result.normalized_value,
                        'normalization_type': normalized_result.normalization_type,
                        'confidence': normalized_result.confidence
                    }
                    normalization_log.append(standardization_log_entry)
                    
                    standardized_data[field_name] = {
                        'value': normalized_result.normalized_value,
                        'confidence': normalized_result.confidence,
                        'original_value': str(value),
                        'normalization_applied': normalized_result.normalization_type
                    }
        
        # Calculate overall confidence score
        overall_confidence = self._calculate_overall_confidence(normalization_log)
        
        return StandardizationResult(
            standardized_data=standardized_data,
            normalization_log=normalization_log,
            confidence_score=overall_confidence
        )
    
    def _normalize_field(self, field_name: str, value: Any, base_confidence: float) -> Optional[FieldNormalization]:
        """Normalize a single field based on its name and value."""
        if value is None:
            return None
        
        field_name_lower = field_name.lower()
        
        # Check for date fields
        if any(date_keyword in field_name_lower for date_keyword in ['date', 'valid', 'period', 'start', 'end', 'expiry']):
            return self._normalize_date(value, field_name, base_confidence)
        
        # Check for currency/price fields
        if any(price_keyword in field_name_lower for price_keyword in ['price', 'cost', 'rate', 'amount', 'fee', 'charge', 'total']):
            return self._normalize_currency(value, field_name, base_confidence)
        
        # Check for rate bands
        if any(rate_keyword in field_name_lower for rate_keyword in ['band', 'tier', 'category', 'level', 'grade']):
            return self._normalize_rate_band(value, field_name, base_confidence)
        
        # Default: text normalization
        return self._normalize_text(value, field_name, base_confidence)
    
    def _normalize_date(self, value: Any, field_name: str, confidence: float) -> Optional[FieldNormalization]:
        """Normalize date values to ISO 8601 format."""
        if isinstance(value, str):
            # Try to parse as ISO date first
            try:
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                return FieldNormalization(
                    original_value=value,
                    normalized_value=dt.isoformat(),
                    field_name=field_name,
                    normalization_type='date',
                    confidence=confidence,
                    notes='Already in ISO format'
                )
            except (ValueError, AttributeError):
                pass
            
            # Try common date patterns
            for pattern in self.DATE_PATTERNS:
                match = re.search(pattern, value)
                if match:
                    date_str = match.group()
                    try:
                        # Try to parse with various formats
                        for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%Y.%m.%d', '%d/%m/%y', '%d-%m-%y']:
                            try:
                                dt = datetime.strptime(date_str, fmt)
                                return FieldNormalization(
                                    original_value=value,
                                    normalized_value=dt.isoformat(),
                                    field_name=field_name,
                                    normalization_type='date',
                                    confidence=confidence * 0.9,  # Slightly lower confidence for parsed dates
                                    notes=f'Parsed from pattern: {pattern}'
                                )
                            except ValueError:
                                continue
                    except Exception as e:
                        self.logger.debug(f"Failed to parse date '{date_str}': {e}")
        
        # Return None if normalization fails
        self.logger.warning(f"Failed to normalize date field '{field_name}' with value: {value}")
        return None
    
    def _normalize_currency(self, value: Any, field_name: str, confidence: float) -> Optional[FieldNormalization]:
        """Normalize currency values to standardized format."""
        if isinstance(value, (int, float, Decimal)):
            # Numeric value, assume default currency
            normalized_value = {
                'amount': float(value),
                'currency': self.default_currency,
                'formatted': f"{value:,.2f} {self.default_currency}"
            }
            return FieldNormalization(
                original_value=value,
                normalized_value=normalized_value,
                field_name=field_name,
                normalization_type='currency',
                confidence=confidence,
                notes=f'Assumed {self.default_currency} currency'
            )
        
        if isinstance(value, str):
            # Extract numeric value and currency symbol
            # Remove thousands separators (commas, spaces)
            cleaned_value = re.sub(r'[,\s]', '', value)
            
            # Extract numeric part
            numeric_match = re.search(r'[-+]?\d*\.?\d+', cleaned_value)
            if numeric_match:
                numeric_str = numeric_match.group()
                try:
                    amount = float(numeric_str)
                    
                    # Extract currency symbol/code
                    currency = self.default_currency
                    for symbol, code in self.CURRENCY_SYMBOLS.items():
                        if symbol in value:
                            currency = code
                            break
                    
                    # Check for currency codes (3 letters)
                    currency_code_match = re.search(r'\b[A-Z]{3}\b', value)
                    if currency_code_match:
                        currency = currency_code_match.group()
                    
                    normalized_value = {
                        'amount': amount,
                        'currency': currency,
                        'formatted': f"{amount:,.2f} {currency}"
                    }
                    
                    return FieldNormalization(
                        original_value=value,
                        normalized_value=normalized_value,
                        field_name=field_name,
                        normalization_type='currency',
                        confidence=confidence,
                        notes=f'Extracted {currency} currency'
                    )
                except ValueError as e:
                    self.logger.debug(f"Failed to parse numeric value '{numeric_str}': {e}")
        
        self.logger.warning(f"Failed to normalize currency field '{field_name}' with value: {value}")
        return None
    
    def _normalize_rate_band(self, value: Any, field_name: str, confidence: float) -> Optional[FieldNormalization]:
        """Normalize rate band values to standardized format."""
        if isinstance(value, str):
            # Clean and standardize text
            cleaned = value.strip().upper()
            
            # Map common rate band patterns
            band_mapping = {
                'STANDARD': 'STANDARD',
                'STD': 'STANDARD',
                'BASIC': 'BASIC',
                'ECONOMY': 'ECONOMY',
                'ECO': 'ECONOMY',
                'PREMIUM': 'PREMIUM',
                'PREMIUM': 'PREMIUM',
                'DELUXE': 'DELUXE',
                'LUXURY': 'LUXURY',
                'SUPERIOR': 'SUPERIOR',
                'SUP': 'SUPERIOR',
                'SUITE': 'SUITE',
                'EXECUTIVE': 'EXECUTIVE',
                'EXEC': 'EXECUTIVE',
                'FIRST CLASS': 'FIRST_CLASS',
                'BUSINESS': 'BUSINESS',
                'BUS': 'BUSINESS',
                'FAMILY': 'FAMILY',
                'FAM': 'FAMILY',
                'DOUBLE': 'DOUBLE',
                'TWIN': 'TWIN',
                'SINGLE': 'SINGLE',
                'TRIPLE': 'TRIPLE',
                'QUAD': 'QUADRUPLE',
            }
            
            # Find best match
            normalized_band = cleaned
            for pattern, standard in band_mapping.items():
                if pattern in cleaned:
                    normalized_band = standard
                    break
            
            # If numeric, keep as is
            if cleaned.isdigit():
                normalized_band = f"BAND_{cleaned}"
            
            return FieldNormalization(
                original_value=value,
                normalized_value=normalized_band,
                field_name=field_name,
                normalization_type='rate',
                confidence=confidence,
                notes='Rate band standardization'
            )
        
        elif isinstance(value, (int, float)):
            # Numeric rate band
            normalized_band = f"BAND_{int(value)}"
            return FieldNormalization(
                original_value=value,
                normalized_value=normalized_band,
                field_name=field_name,
                normalization_type='rate',
                confidence=confidence,
                notes='Numeric rate band'
            )
        
        self.logger.warning(f"Failed to normalize rate band field '{field_name}' with value: {value}")
        return None
    
    def _normalize_text(self, value: Any, field_name: str, confidence: float) -> Optional[FieldNormalization]:
        """Normalize text values (trimming, case standardization)."""
        if isinstance(value, str):
            # Basic text cleaning
            cleaned = value.strip()
            
            # Apply case rules based on field type
            field_name_lower = field_name.lower()
            
            if any(name_field in field_name_lower for name_field in ['name', 'supplier', 'company', 'vendor']):
                # Proper noun fields - title case
                normalized = cleaned.title()
            elif any(code_field in field_name_lower for code_field in ['code', 'id', 'reference', 'ref']):
                # Code fields - uppercase
                normalized = cleaned.upper()
            else:
                # Default - preserve original
                normalized = cleaned
            
            return FieldNormalization(
                original_value=value,
                normalized_value=normalized,
                field_name=field_name,
                normalization_type='text',
                confidence=confidence,
                notes='Text cleaning and case standardization'
            )
        
        # For non-string values, convert to string
        normalized_str = str(value).strip()
        return FieldNormalization(
            original_value=value,
            normalized_value=normalized_str,
            field_name=field_name,
            normalization_type='text',
            confidence=confidence * 0.8,  # Lower confidence for conversion
            notes='Converted to string'
        )
    
    def _calculate_overall_confidence(self, normalization_log: List[Dict[str, Any]]) -> float:
        """Calculate overall confidence score from normalization log."""
        if not normalization_log:
            return 0.0
        
        total_confidence = sum(entry.get('confidence', 0.0) for entry in normalization_log)
        return total_confidence / len(normalization_log)
    
    def create_canonical_contract_schema(self, standardized_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create canonical contract schema from standardized data.
        Maps standardized fields to ContractVersion model fields.
        """
        canonical_schema = {
            'contract_data': {},
            'rate_rows': [],
            'validation_results': []
        }
        
        # Map common contract fields
        field_mapping = {
            'supplier_name': 'supplier_name',
            'contract_date': 'contract_date',
            'valid_from': 'valid_from_date',
            'valid_to': 'valid_to_date',
            'contract_value': 'total_value',
            'currency': 'currency',
            'contract_type': 'contract_type',
            'payment_terms': 'payment_terms',
            'termination_clause': 'termination_conditions'
        }
        
        for source_field, target_field in field_mapping.items():
            if source_field in standardized_data:
                canonical_schema['contract_data'][target_field] = standardized_data[source_field]
        
        # Extract rate rows if present
        if 'rate_bands' in standardized_data:
            rate_data = standardized_data['rate_bands']
            if isinstance(rate_data, dict) and 'value' in rate_data:
                rate_value = rate_data['value']
                if isinstance(rate_value, list):
                    for rate_item in rate_value:
                        if isinstance(rate_item, dict):
                            rate_row = {
                                'band': rate_item.get('band', ''),
                                'rate': rate_item.get('rate', 0.0),
                                'currency': rate_item.get('currency', self.default_currency),
                                'valid_from': rate_item.get('valid_from', ''),
                                'valid_to': rate_item.get('valid_to', ''),
                                'conditions': rate_item.get('conditions', '')
                            }
                            canonical_schema['rate_rows'].append(rate_row)
        
        return canonical_schema