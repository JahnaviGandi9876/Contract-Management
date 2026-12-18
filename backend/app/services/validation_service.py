"""
Validation Service for price-checking and contract comparison.

This service implements validation logic for comparing contract terms,
prices, and other metadata against existing contracts and brand rules.
"""

import logging
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from ..models.contract import Contract
from ..models.contract_document import ContractDocument
from ..models.brand import Brand
from ..models.rule import BrandRule, ComparisonOperator
from ..schemas.contract import ContractResponse

logger = logging.getLogger(__name__)


class ValidationService:
    """Service for validating contracts against existing data and rules."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_price_deviation(
        self, 
        contract: ContractResponse,
        extracted_data: Dict[str, Any],
        brand_code: str,
        max_deviation_percent: float = 10.0
    ) -> Dict[str, Any]:
        """
        Validate if contract prices deviate significantly from historical averages.
        
        Args:
            contract: The contract being validated
            extracted_data: Data extracted from the contract document
            brand_code: Brand code (INNTRAVEL, SOLMAR, KUONI)
            max_deviation_percent: Maximum allowed price deviation percentage
        
        Returns:
            Dictionary with validation results
        """
        # Extract price information
        price_data = self._extract_price_data(extracted_data)
        
        if not price_data or "amount" not in price_data:
            return {
                "valid": True,
                "deviation_found": False,
                "message": "No price data available for comparison",
                "details": {}
            }
        
        current_price = price_data["amount"]
        currency = price_data.get("currency", "EUR")
        
        # Get historical contracts for comparison
        historical_data = self._get_historical_price_data(brand_code, currency)
        
        if not historical_data:
            return {
                "valid": True,
                "deviation_found": False,
                "message": "No historical data available for comparison",
                "details": {}
            }
        
        # Calculate average and deviation
        avg_price = historical_data["average"]
        deviation_percent = abs((current_price - avg_price) / avg_price * 100) if avg_price > 0 else 0
        
        # Check if deviation exceeds threshold
        deviation_exceeds = deviation_percent > max_deviation_percent
        
        return {
            "valid": not deviation_exceeds,
            "deviation_found": deviation_exceeds,
            "current_price": current_price,
            "average_price": avg_price,
            "deviation_percent": deviation_percent,
            "max_allowed_deviation": max_deviation_percent,
            "currency": currency,
            "comparison_count": historical_data["count"],
            "message": (
                f"Price deviation {deviation_percent:.2f}% exceeds allowed {max_deviation_percent}%"
                if deviation_exceeds else
                f"Price deviation {deviation_percent:.2f}% within allowed range"
            ),
            "details": {
                "historical_min": historical_data.get("min"),
                "historical_max": historical_data.get("max"),
                "historical_std": historical_data.get("std_dev"),
                "price_data_source": price_data.get("source", "extracted")
            }
        }
    
    def validate_contract_terms(
        self,
        contract: ContractResponse,
        extracted_data: Dict[str, Any],
        brand_code: str
    ) -> Dict[str, Any]:
        """
        Validate contract terms against brand-specific requirements.
        
        Args:
            contract: The contract being validated
            extracted_data: Data extracted from the contract document
            brand_code: Brand code
        
        Returns:
            Dictionary with term validation results
        """
        validation_results = {
            "valid": True,
            "issues": [],
            "warnings": [],
            "requirements_met": []
        }
        
        # Brand-specific term validation
        if brand_code.upper() == "SOLMAR":
            solmar_validation = self._validate_solmar_terms(extracted_data)
            validation_results["issues"].extend(solmar_validation.get("issues", []))
            validation_results["warnings"].extend(solmar_validation.get("warnings", []))
            validation_results["requirements_met"].extend(solmar_validation.get("requirements_met", []))
        
        elif brand_code.upper() == "KUONI":
            kuoni_validation = self._validate_kuoni_terms(extracted_data)
            validation_results["issues"].extend(kuoni_validation.get("issues", []))
            validation_results["warnings"].extend(kuoni_validation.get("warnings", []))
            validation_results["requirements_met"].extend(kuoni_validation.get("requirements_met", []))
        
        elif brand_code.upper() == "INNTRAVEL":
            inntravel_validation = self._validate_inntravel_terms(extracted_data)
            validation_results["issues"].extend(inntravel_validation.get("issues", []))
            validation_results["warnings"].extend(inntravel_validation.get("warnings", []))
            validation_results["requirements_met"].extend(inntravel_validation.get("requirements_met", []))
        
        # Update overall validity
        if validation_results["issues"]:
            validation_results["valid"] = False
        
        return validation_results
    
    def compare_with_existing_contracts(
        self,
        contract: ContractResponse,
        extracted_data: Dict[str, Any],
        brand_code: str,
        supplier_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Compare contract with existing contracts from the same supplier.
        
        Args:
            contract: The contract being compared
            extracted_data: Data extracted from the contract document
            brand_code: Brand code
            supplier_id: Optional supplier ID to filter comparisons
        
        Returns:
            Dictionary with comparison results
        """
        comparison_results = {
            "similar_contracts_found": 0,
            "closest_matches": [],
            "key_differences": [],
            "similarity_score": 0.0
        }
        
        try:
            # Get similar contracts (same supplier, same brand, similar terms)
            similar_contracts = self._find_similar_contracts(
                contract, brand_code, supplier_id
            )
            
            comparison_results["similar_contracts_found"] = len(similar_contracts)
            
            # Analyze key differences
            if similar_contracts:
                closest_match = similar_contracts[0]
                comparison_results["closest_matches"] = [
                    {
                        "contract_id": match.id,
                        "contract_number": match.contract_number,
                        "similarity_score": match.similarity_score if hasattr(match, 'similarity_score') else 0.8,
                        "effective_date": match.effective_date.isoformat() if match.effective_date else None
                    }
                    for match in similar_contracts[:3]  # Top 3 matches
                ]
                
                # Calculate key differences
                key_diffs = self._calculate_key_differences(extracted_data, closest_match)
                comparison_results["key_differences"] = key_diffs
                
                # Calculate overall similarity score
                comparison_results["similarity_score"] = self._calculate_similarity_score(
                    extracted_data, similar_contracts
                )
        
        except Exception as e:
            logger.error(f"Error comparing contracts: {e}")
            comparison_results["error"] = str(e)
        
        return comparison_results
    
    def _extract_price_data(self, extracted_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract price information from extracted data."""
        price_keys = ["price", "amount", "total_amount", "total_price", "value"]
        
        for key in price_keys:
            if key in extracted_data:
                amount = extracted_data[key]
                if isinstance(amount, (int, float, str)):
                    try:
                        price_amount = float(amount) if isinstance(amount, str) else float(amount)
                        return {
                            "amount": price_amount,
                            "currency": extracted_data.get("currency", "EUR"),
                            "source": key,
                            "unit": extracted_data.get("unit", None)
                        }
                    except (ValueError, TypeError):
                        continue
        
        # Check nested structures
        for key, value in extracted_data.items():
            if isinstance(value, dict):
                nested_price = self._extract_price_data(value)
                if nested_price:
                    nested_price["source"] = f"{key}.{nested_price.get('source', 'price')}"
                    return nested_price
        
        return None
    
    def _get_historical_price_data(self, brand_code: str, currency: str) -> Optional[Dict[str, Any]]:
        """Get historical price data for a brand and currency."""
        try:
            # Query contracts for the brand with price information
            contracts = self.db.query(Contract).filter(
                Contract.brand_code == brand_code,
                Contract.status.in_(["APPROVED", "ACTIVE", "COMPLETED"]),
                Contract.deleted_at.is_(None)
            ).limit(100).all()
            
            if not contracts:
                return None
            
            prices = []
            for contract in contracts:
                # Extract price from metadata or documents
                if hasattr(contract, 'metadata') and contract.metadata:
                    # Try to get price from metadata
                    metadata = contract.metadata
                    if isinstance(metadata, dict):
                        price = metadata.get("price") or metadata.get("total_amount") or metadata.get("amount")
                        if price:
                            try:
                                prices.append(float(price))
                            except (ValueError, TypeError):
                                continue
            
            if not prices:
                return None
            
            # Calculate statistics
            import statistics
            return {
                "count": len(prices),
                "average": statistics.mean(prices),
                "min": min(prices),
                "max": max(prices),
                "std_dev": statistics.stdev(prices) if len(prices) > 1 else 0
            }
            
        except Exception as e:
            logger.error(f"Error getting historical price data: {e}")
            return None
    
    def _validate_solmar_terms(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate Solmar-specific contract terms."""
        issues = []
        warnings = []
        requirements_met = []
        
        # S-01: Payment terms validation
        payment_terms = extracted_data.get("payment_terms", "")
        if not payment_terms or "30 days" not in str(payment_terms).lower():
            issues.append({
                "code": "S-01",
                "description": "Payment terms must include '30 days'",
                "severity": "BLOCKER",
                "field": "payment_terms"
            })
        else:
            requirements_met.append("S-01")
        
        # S-02: Cancellation policy validation
        cancellation_policy = extracted_data.get("cancellation_policy", "")
        if not cancellation_policy:
            warnings.append({
                "code": "S-02",
                "description": "Cancellation policy not specified",
                "severity": "WARNING",
                "field": "cancellation_policy"
            })
        
        # S-03: Price validity period check
        price_validity = extracted_data.get("price_validity", "")
        if price_validity:
            requirements_met.append("S-03")
        
        return {
            "issues": issues,
            "warnings": warnings,
            "requirements_met": requirements_met
        }
    
    def _validate_kuoni_terms(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate Kuoni-specific contract terms."""
        issues = []
        warnings = []
        requirements_met = []
        
        # K-01: Quality assurance clause
        quality_clause = extracted_data.get("quality_assurance", "")
        if not quality_clause:
            warnings.append({
                "code": "K-01",
                "description": "Quality assurance clause missing",
                "severity": "WARNING",
                "field": "quality_assurance"
            })
        else:
            requirements_met.append("K-01")
        
        # K-02: Service level agreement
        sla = extracted_data.get("service_level_agreement", "")
        if not sla:
            issues.append({
                "code": "K-02",
                "description": "Service level agreement missing",
                "severity": "BLOCKER",
                "field": "service_level_agreement"
            })
        
        return {
            "issues": issues,
            "warnings": warnings,
            "requirements_met": requirements_met
        }
    
    def _validate_inntravel_terms(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate Inntravel-specific contract terms."""
        issues = []
        warnings = []
        requirements_met = []
        
        # Check for sustainability clause
        sustainability = extracted_data.get("sustainability", "")
        if not sustainability:
            warnings.append({
                "code": "INNT-01",
                "description": "Sustainability clause not specified",
                "severity": "WARNING",
                "field": "sustainability"
            })
        
        # Check for local sourcing commitment
        local_sourcing = extracted_data.get("local_sourcing", "")
        if local_sourcing:
            requirements_met.append("INNT-02")
        
        return {
            "issues": issues,
            "warnings": warnings,
            "requirements_met": requirements_met
        }
    
    def _find_similar_contracts(
        self, 
        contract: ContractResponse,
        brand_code: str,
        supplier_id: Optional[int] = None
    ) -> List[Contract]:
        """Find contracts similar to the given one."""
        query = self.db.query(Contract).filter(
            Contract.brand_code == brand_code,
            Contract.id != contract.id,
            Contract.deleted_at.is_(None)
        )
        
        if supplier_id:
            query = query.filter(Contract.supplier_id == supplier_id)
        
        # Add more similarity criteria here
        similar_contracts = query.order_by(
            Contract.created_at.desc()
        ).limit(10).all()
        
        return similar_contracts
    
    def _calculate_key_differences(
        self,
        extracted_data: Dict[str, Any],
        existing_contract: Contract
    ) -> List[Dict[str, Any]]:
        """Calculate key differences between new and existing contract."""
        differences = []
        
        # Compare key fields
        key_fields = ["payment_terms", "delivery_terms", "validity_period", "price_structure"]
        
        for field in key_fields:
            new_value = extracted_data.get(field)
            old_value = None
            
            if hasattr(existing_contract, 'metadata') and existing_contract.metadata:
                metadata = existing_contract.metadata
                if isinstance(metadata, dict):
                    old_value = metadata.get(field)
            
            if new_value != old_value:
                differences.append({
                    "field": field,
                    "new_value": new_value,
                    "old_value": old_value,
                    "type": "updated" if old_value else "added"
                })
        
        return differences
    
    def _calculate_similarity_score(
        self,
        extracted_data: Dict[str, Any],
        similar_contracts: List[Contract]
    ) -> float:
        """Calculate similarity score based on matched contracts."""
        if not similar_contracts:
            return 0.0
        
        # Simple scoring - more similar contracts mean higher similarity
        score = min(len(similar_contracts) / 10, 1.0)
        
        # Adjust based on recency
        now = datetime.utcnow()
        for contract in similar_contracts[:3]:
            if contract.created_at:
                days_old = (now - contract.created_at).days
                if days_old < 30:
                    score += 0.1  # Bonus for recent matches
        
        return min(score, 1.0)
    
    def validate_against_rules(
        self,
        contract: ContractResponse,
        extracted_data: Dict[str, Any],
        rules: List[BrandRule]
    ) -> Dict[str, Any]:
        """
        Validate contract against a list of specific rules.
        
        Args:
            contract: The contract being validated
            extracted_data: Data extracted from contract
            rules: List of BrandRule objects to check against
        
        Returns:
            Dictionary with rule validation results
        """
        results = {
            "passed_rules": [],
            "failed_rules": [],
            "warning_rules": [],
            "total_rules_evaluated": len(rules)
        }
        
        for rule in rules:
            if not rule.is_active:
                continue
                
            try:
                # Extract value based on field path
                value = self._extract_value_from_path(extracted_data, rule.field_path)
                
                # Compare based on operator
                comparison_result = self._compare_rule_values(
                    value, rule.comparison_value, rule.comparison_operator
                )
                
                rule_result = {
                    "rule_id": rule.id,
                    "rule_code": rule.code,
                    "rule_name": rule.name,
                    "field": rule.field_path,
                    "expected": rule.comparison_value,
                    "actual": value,
                    "passed": comparison_result
                }
                
                if comparison_result:
                    results["passed_rules"].append(rule_result)
                else:
                    if rule.rule_type in ["FLAG", "WARNING"]:
                        results["warning_rules"].append(rule_result)
                    else:
                        results["failed_rules"].append(rule_result)
                        
            except Exception as e:
                logger.error(f"Error evaluating rule {rule.id}: {e}")
                results["failed_rules"].append({
                    "rule_id": rule.id,
                    "rule_code": rule.code,
                    "rule_name": rule.name,
                    "error": str(e),
                    "passed": False
                })
        
        return results
    
    def _extract_value_from_path(self, data: Dict[str, Any], field_path: str) -> Any:
        """Extract value from nested dictionary using dot notation."""
        if not field_path or not data:
            return None
        
        keys = field_path.split('.')
        current = data
        
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return None
        
        return current
    
    def _compare_rule_values(self, actual: Any, expected: Any, operator: ComparisonOperator) -> bool:
        """Compare values based on rule operator."""
        if actual is None or expected is None:
            return False
        
        try:
            # Handle numeric comparisons
            if isinstance(expected, (int, float)) or (isinstance(expected, str) and expected.replace('.', '').isdigit()):
                actual_num = float(actual) if isinstance(actual, (int, float, str)) else None
                expected_num = float(expected)
                
                if actual_num is None:
                    return False
                
                if operator == ComparisonOperator.EQUALS:
                    return actual_num == expected_num
                elif operator == ComparisonOperator.NOT_EQUALS:
                    return actual_num != expected_num
                elif operator == ComparisonOperator.GREATER_THAN:
                    return actual_num > expected_num
                elif operator == ComparisonOperator.GREATER_THAN_OR_EQUALS:
                    return actual_num >= expected_num
                elif operator == ComparisonOperator.LESS_THAN:
                    return actual_num < expected_num
                elif operator == ComparisonOperator.LESS_THAN_OR_EQUALS:
                    return actual_num <= expected_num
            else:
                # String comparisons
                actual_str = str(actual).lower()
                expected_str = str(expected).lower()
                
                if operator == ComparisonOperator.EQUALS:
                    return actual_str == expected_str
                elif operator == ComparisonOperator.NOT_EQUALS:
                    return actual_str != expected_str
                elif operator == ComparisonOperator.CONTAINS:
                    return expected_str in actual_str
                elif operator == ComparisonOperator.NOT_CONTAINS:
                    return expected_str not in actual_str
        
        except (ValueError, TypeError):
            return False
        
        return False