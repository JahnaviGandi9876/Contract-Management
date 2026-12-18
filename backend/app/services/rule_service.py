"""
Rule Service for executing brand-specific business rules.

This service implements the rule engine logic for Inntravel flag rules,
Solmar auto-approval/rejection rules, and Kuoni checklist rules.
"""
import logging
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime

from sqlalchemy.orm import Session

from ..models.brand import Brand
from ..models.contract import Contract
from ..models.rule import (
    BrandRule, 
    ChecklistItem, 
    RuleType, 
    ComparisonOperator,
    RuleExecutionLog
)
from ..schemas.contract import ContractResponse
from ..schemas.rule import (
    RuleExecutionResult,
    FlagResult,
    AutoApprovalResult,
    ChecklistResult,
    RuleValidationInput
)

logger = logging.getLogger(__name__)


class RuleService:
    """Service for executing brand-specific business rules."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_brand_rules(self, brand_code: str, rule_type: Optional[RuleType] = None) -> List[BrandRule]:
        """Get all active rules for a specific brand."""
        query = self.db.query(BrandRule).filter(
            BrandRule.brand_code == brand_code,
            BrandRule.is_active == True
        )
        
        if rule_type:
            query = query.filter(BrandRule.rule_type == rule_type)
        
        return query.order_by(BrandRule.priority.asc()).all()
    
    def execute_rules_for_contract(
        self, 
        contract: ContractResponse,
        extracted_data: Dict[str, Any],
        brand_code: str
    ) -> Dict[str, Any]:
        """
        Execute all applicable rules for a contract and return results.
        
        Args:
            contract: The contract being evaluated
            extracted_data: Data extracted from the contract document
            brand_code: The brand code (INNTRAVEL, SOLMAR, KUONI)
        
        Returns:
            Dictionary containing execution results by rule type
        """
        brand_code_upper = brand_code.upper()
        
        # Get all active rules for this brand
        brand_rules = self.get_brand_rules(brand_code_upper)
        
        results = {
            "flags": [],
            "auto_approvals": [],
            "checklist_results": []
        }
        
        for rule in brand_rules:
            try:
                rule_result = self._execute_single_rule(rule, contract, extracted_data)
                
                if rule_result is None:
                    continue
                
                # Categorize results by rule type
                if rule.rule_type == RuleType.FLAG:
                    results["flags"].append(rule_result)
                elif rule.rule_type in [RuleType.AUTO_APPROVAL, RuleType.AUTO_REJECTION]:
                    results["auto_approvals"].append(rule_result)
                elif rule.rule_type == RuleType.CHECKLIST:
                    results["checklist_results"].append(rule_result)
                    
                # Log the execution
                self._log_rule_execution(rule, contract.id, rule_result)
                
            except Exception as e:
                logger.error(f"Error executing rule {rule.id}: {e}")
        
        return results
    
    def _execute_single_rule(
        self,
        rule: BrandRule,
        contract: ContractResponse,
        extracted_data: Dict[str, Any]
    ) -> Optional[RuleExecutionResult]:
        """Execute a single rule and return the result."""
        # Get the value to compare based on field_path
        target_value = self._extract_value(extracted_data, rule.field_path)
        
        # Compare based on operator
        comparison_result = self._compare_values(target_value, rule.comparison_value, rule.comparison_operator)
        
        if not comparison_result:
            return None
        
        # Create appropriate result based on rule type
        if rule.rule_type == RuleType.FLAG:
            return FlagResult(
                rule_id=rule.id,
                rule_name=rule.name,
                rule_code=rule.code,
                flag_type=rule.additional_params.get("flag_type", "WARNING"),
                severity=rule.additional_params.get("severity", "MEDIUM"),
                message=rule.message_template.format(
                    field=rule.field_path,
                    expected=rule.comparison_value,
                    actual=target_value
                ),
                requires_attention=True
            )
        elif rule.rule_type in [RuleType.AUTO_APPROVAL, RuleType.AUTO_REJECTION]:
            return AutoApprovalResult(
                rule_id=rule.id,
                rule_name=rule.name,
                rule_code=rule.code,
                approved=rule.rule_type == RuleType.AUTO_APPROVAL,
                message=rule.message_template.format(
                    field=rule.field_path,
                    expected=rule.comparison_value,
                    actual=target_value
                ),
                condition_met=True
            )
        elif rule.rule_type == RuleType.CHECKLIST:
            # For checklist items, check if any checklist items are associated
            checklist_items = self.db.query(ChecklistItem).filter(
                ChecklistItem.rule_id == rule.id,
                ChecklistItem.is_active == True
            ).all()
            
            checklist_results = []
            for item in checklist_items:
                # Evaluate checklist item condition
                item_value = self._extract_value(extracted_data, item.field_path)
                item_met = self._compare_values(item_value, item.expected_value, item.comparison_operator)
                
                checklist_results.append({
                    "item_id": item.id,
                    "item_code": item.code,
                    "item_name": item.name,
                    "description": item.description,
                    "condition_met": item_met,
                    "expected": item.expected_value,
                    "actual": item_value
                })
            
            return ChecklistResult(
                rule_id=rule.id,
                rule_name=rule.name,
                rule_code=rule.code,
                checklist_items=checklist_results,
                all_conditions_met=all(r["condition_met"] for r in checklist_results) if checklist_results else False,
                message=rule.message_template if checklist_results else "No checklist items configured"
            )
        
        return None
    
    def _extract_value(self, data: Dict[str, Any], field_path: str) -> Any:
        """Extract a value from nested dictionary using dot notation."""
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
    
    def _compare_values(self, actual: Any, expected: Any, operator: ComparisonOperator) -> bool:
        """Compare values based on the specified operator."""
        if actual is None or expected is None:
            return False
        
        try:
            # Try to convert to appropriate types for comparison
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
                # String comparison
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
                elif operator == ComparisonOperator.STARTS_WITH:
                    return actual_str.startswith(expected_str)
                elif operator == ComparisonOperator.ENDS_WITH:
                    return actual_str.endswith(expected_str)
        
        except (ValueError, TypeError):
            logger.warning(f"Failed to compare values: actual={actual}, expected={expected}, operator={operator}")
        
        return False
    
    def _log_rule_execution(self, rule: BrandRule, contract_id: int, result: RuleExecutionResult):
        """Log the execution of a rule."""
        execution_log = RuleExecutionLog(
            rule_id=rule.id,
            contract_id=contract_id,
            brand_code=rule.brand_code,
            rule_type=rule.rule_type,
            execution_time=datetime.utcnow(),
            success=True,
            result_data={
                "rule_code": rule.code,
                "rule_name": rule.name,
                "message": getattr(result, "message", "No message"),
                "condition_met": getattr(result, "condition_met", False),
                "requires_attention": getattr(result, "requires_attention", False),
                "approved": getattr(result, "approved", None)
            }
        )
        
        self.db.add(execution_log)
        self.db.commit()
    
    def get_rule_execution_history(self, contract_id: int) -> List[RuleExecutionLog]:
        """Get execution history for a contract."""
        return self.db.query(RuleExecutionLog).filter(
            RuleExecutionLog.contract_id == contract_id
        ).order_by(RuleExecutionLog.execution_time.desc()).all()
    
    def get_checklist_items_for_rule(self, rule_id: int) -> List[ChecklistItem]:
        """Get all checklist items for a rule."""
        return self.db.query(ChecklistItem).filter(
            ChecklistItem.rule_id == rule_id,
            ChecklistItem.is_active == True
        ).order_by(ChecklistItem.order.asc()).all()
    
    # Brand-specific execution methods
    def execute_inntravel_rules(self, contract: ContractResponse, extracted_data: Dict[str, Any]) -> List[FlagResult]:
        """Execute Inntravel flag rules."""
        results = self.execute_rules_for_contract(contract, extracted_data, "INNTRAVEL")
        return results.get("flags", [])
    
    def execute_solmar_rules(self, contract: ContractResponse, extracted_data: Dict[str, Any]) -> List[AutoApprovalResult]:
        """Execute Solmar auto-approval/rejection rules."""
        results = self.execute_rules_for_contract(contract, extracted_data, "SOLMAR")
        return results.get("auto_approvals", [])
    
    def execute_kuoni_rules(self, contract: ContractResponse, extracted_data: Dict[str, Any]) -> List[ChecklistResult]:
        """Execute Kuoni checklist rules."""
        results = self.execute_rules_for_contract(contract, extracted_data, "KUONI")
        return results.get("checklist_results", [])