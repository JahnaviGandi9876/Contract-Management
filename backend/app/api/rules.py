"""
CRUD API endpoints for brand rule configuration.

This module provides endpoints for business users to manage configurable
business rules for Inntravel, Solmar, and Kuoni brands.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..models.brand import Brand
from ..models.rule import (
    BrandRule, 
    ChecklistItem, 
    RuleType, 
    ComparisonOperator,
    RuleExecutionLog
)
from ..schemas.rule import (
    BrandRuleCreate,
    BrandRuleUpdate,
    BrandRuleResponse,
    ChecklistItemCreate,
    ChecklistItemResponse,
    RuleExecutionResult,
    RuleValidationInput
)
from ..services.rule_service import RuleService
from ..services.validation_service import ValidationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/brands/rules", tags=["brand-rules"])


@router.get("", response_model=List[BrandRuleResponse])
def get_brand_rules(
    brand_code: Optional[str] = Query(None, description="Filter by brand code"),
    rule_type: Optional[RuleType] = Query(None, description="Filter by rule type"),
    is_active: Optional[bool] = Query(True, description="Filter by active status"),
    db: Session = Depends(get_db)
):
    """
    Get all brand rules with optional filtering.
    """
    query = db.query(BrandRule)
    
    if brand_code:
        query = query.filter(BrandRule.brand_code == brand_code.upper())
    
    if rule_type:
        query = query.filter(BrandRule.rule_type == rule_type)
    
    if is_active is not None:
        query = query.filter(BrandRule.is_active == is_active)
    
    rules = query.order_by(
        BrandRule.brand_code,
        BrandRule.rule_type,
        BrandRule.priority.asc()
    ).all()
    
    return rules


@router.get("/{rule_id}", response_model=BrandRuleResponse)
def get_rule_by_id(
    rule_id: int,
    db: Session = Depends(get_db)
):
    """
    Get a specific rule by ID.
    """
    rule = db.query(BrandRule).filter(BrandRule.id == rule_id).first()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rule with ID {rule_id} not found"
        )
    
    return rule


@router.post("", response_model=BrandRuleResponse, status_code=status.HTTP_201_CREATED)
def create_rule(
    rule_data: BrandRuleCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new brand rule.
    """
    # Validate brand exists
    brand = db.query(Brand).filter(Brand.code == rule_data.brand_code.upper()).first()
    if not brand:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Brand '{rule_data.brand_code}' not found"
        )
    
    # Check if rule code already exists for this brand
    existing_rule = db.query(BrandRule).filter(
        BrandRule.brand_code == rule_data.brand_code.upper(),
        BrandRule.code == rule_data.code
    ).first()
    
    if existing_rule:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rule code '{rule_data.code}' already exists for brand '{rule_data.brand_code}'"
        )
    
    # Create new rule
    new_rule = BrandRule(**rule_data.dict(exclude_unset=True))
    new_rule.brand_code = rule_data.brand_code.upper()
    
    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)
    
    logger.info(f"Created new rule ID {new_rule.id} for brand {rule_data.brand_code}")
    
    return new_rule


@router.put("/{rule_id}", response_model=BrandRuleResponse)
def update_rule(
    rule_id: int,
    rule_data: BrandRuleUpdate,
    db: Session = Depends(get_db)
):
    """
    Update an existing rule.
    """
    rule = db.query(BrandRule).filter(BrandRule.id == rule_id).first()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rule with ID {rule_id} not found"
        )
    
    # Update fields
    update_data = rule_data.dict(exclude_unset=True)
    
    # Don't allow changing brand code
    if "brand_code" in update_data:
        del update_data["brand_code"]
    
    # Don't allow changing code
    if "code" in update_data:
        del update_data["code"]
    
    for field, value in update_data.items():
        setattr(rule, field, value)
    
    db.commit()
    db.refresh(rule)
    
    logger.info(f"Updated rule ID {rule_id}")
    
    return rule


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    rule_id: int,
    db: Session = Depends(get_db)
):
    """
    Soft delete a rule (deactivate).
    """
    rule = db.query(BrandRule).filter(BrandRule.id == rule_id).first()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rule with ID {rule_id} not found"
        )
    
    rule.is_active = False
    db.commit()
    
    logger.info(f"Deactivated rule ID {rule_id}")


@router.post("/{rule_id}/activate", response_model=BrandRuleResponse)
def activate_rule(
    rule_id: int,
    db: Session = Depends(get_db)
):
    """
    Activate a previously deactivated rule.
    """
    rule = db.query(BrandRule).filter(BrandRule.id == rule_id).first()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rule with ID {rule_id} not found"
        )
    
    rule.is_active = True
    db.commit()
    db.refresh(rule)
    
    logger.info(f"Activated rule ID {rule_id}")
    
    return rule


@router.get("/{rule_id}/checklist-items", response_model=List[ChecklistItemResponse])
def get_checklist_items_for_rule(
    rule_id: int,
    db: Session = Depends(get_db)
):
    """
    Get all checklist items for a specific rule.
    """
    rule = db.query(BrandRule).filter(BrandRule.id == rule_id).first()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rule with ID {rule_id} not found"
        )
    
    if rule.rule_type != RuleType.CHECKLIST:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rule {rule_id} is not a checklist rule"
        )
    
    items = db.query(ChecklistItem).filter(
        ChecklistItem.rule_id == rule_id,
        ChecklistItem.is_active == True
    ).order_by(ChecklistItem.order.asc()).all()
    
    return items


@router.post("/{rule_id}/checklist-items", response_model=ChecklistItemResponse, status_code=status.HTTP_201_CREATED)
def add_checklist_item(
    rule_id: int,
    item_data: ChecklistItemCreate,
    db: Session = Depends(get_db)
):
    """
    Add a checklist item to a rule.
    """
    rule = db.query(BrandRule).filter(BrandRule.id == rule_id).first()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rule with ID {rule_id} not found"
        )
    
    if rule.rule_type != RuleType.CHECKLIST:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rule {rule_id} is not a checklist rule"
        )
    
    # Check if item code already exists for this rule
    existing_item = db.query(ChecklistItem).filter(
        ChecklistItem.rule_id == rule_id,
        ChecklistItem.code == item_data.code
    ).first()
    
    if existing_item:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Checklist item code '{item_data.code}' already exists for rule {rule_id}"
        )
    
    # Create new item
    new_item = ChecklistItem(**item_data.dict(exclude_unset=True))
    new_item.rule_id = rule_id
    
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    
    logger.info(f"Added checklist item ID {new_item.id} to rule {rule_id}")
    
    return new_item


@router.post("/validate", response_model=List[RuleExecutionResult])
def validate_contract_with_rules(
    validation_input: RuleValidationInput,
    db: Session = Depends(get_db)
):
    """
    Validate a contract against brand rules.
    
    This endpoint executes all applicable rules for a contract and returns
    the results (flags, auto-approvals/rejections, checklist results).
    """
    rule_service = RuleService(db)
    
    # Execute rules for the contract
    results = rule_service.execute_rules_for_contract(
        contract=validation_input.contract,
        extracted_data=validation_input.extracted_data,
        brand_code=validation_input.brand_code
    )
    
    # Combine all results
    all_results = []
    all_results.extend(results.get("flags", []))
    all_results.extend(results.get("auto_approvals", []))
    all_results.extend(results.get("checklist_results", []))
    
    return all_results


@router.post("/validate/price")
def validate_price_deviation(
    validation_input: RuleValidationInput,
    max_deviation_percent: float = Query(10.0, description="Maximum allowed price deviation percentage"),
    db: Session = Depends(get_db)
):
    """
    Validate contract price deviation from historical averages.
    """
    validation_service = ValidationService(db)
    
    result = validation_service.validate_price_deviation(
        contract=validation_input.contract,
        extracted_data=validation_input.extracted_data,
        brand_code=validation_input.brand_code,
        max_deviation_percent=max_deviation_percent
    )
    
    return result


@router.post("/validate/compare")
def compare_with_existing_contracts(
    validation_input: RuleValidationInput,
    supplier_id: Optional[int] = Query(None, description="Optional supplier ID for comparison"),
    db: Session = Depends(get_db)
):
    """
    Compare contract with existing contracts from same supplier.
    """
    validation_service = ValidationService(db)
    
    result = validation_service.compare_with_existing_contracts(
        contract=validation_input.contract,
        extracted_data=validation_input.extracted_data,
        brand_code=validation_input.brand_code,
        supplier_id=supplier_id
    )
    
    return result


@router.get("/execution-history/{contract_id}")
def get_rule_execution_history(
    contract_id: int,
    db: Session = Depends(get_db)
):
    """
    Get execution history for a contract.
    """
    rule_service = RuleService(db)
    
    history = rule_service.get_rule_execution_history(contract_id)
    
    return history


@router.get("/brands/available", response_model=List[str])
def get_available_brands(
    db: Session = Depends(get_db)
):
    """
    Get list of available brand codes.
    """
    brands = db.query(Brand.code).all()
    return [brand[0] for brand in brands]


@router.get("/rule-types/available", response_model=List[str])
def get_available_rule_types():
    """
    Get list of available rule types.
    """
    return [rt.value for rt in RuleType]


@router.get("/operators/available", response_model=List[str])
def get_available_comparison_operators():
    """
    Get list of available comparison operators.
    """
    return [op.value for op in ComparisonOperator]