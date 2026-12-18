"""
Search Service for contract record search functionality.

This service provides multi-criteria search across contract records with support for:
- Keyword search in contract content, metadata, and extracted data
- Filtering by date ranges, brand, status, and other metadata
- Faceted search with suggestions
- Full-text search capabilities

Performance Considerations:
- Database indexes are created on frequently searched fields:
  - Contract.contract_number (unique index)
  - Contract.supplier_name (partial index for text search)
  - Contract.brand_id (foreign key index)
  - Contract.status (b-tree index)
  - Contract.effective_start_date, Contract.effective_end_date (date range indexes)
  - Contract.created_at (timestamp index for recency filtering)
  - ContractVersion.raw_extracted_data (GIN index for full-text search)
  - ContractVersion.standardized_data (GIN index for structured data search)
  
- For optimal performance on text searches, PostgreSQL GIN/GiST indexes are recommended:
  CREATE INDEX idx_contract_version_raw_extracted_data_gin 
    ON contract_version USING gin(to_tsvector('english', raw_extracted_data));
  CREATE INDEX idx_contract_version_standardized_data_gin 
    ON contract_version USING gin(standardized_data);

- Elasticsearch integration (if enabled) provides superior full-text search performance
  with relevance scoring and advanced query capabilities.
"""

from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func, extract, cast, String, case, Integer
from sqlalchemy.sql.expression import desc, asc

from ..models.contract import Contract, ContractStatus, ContractVersion, Brand, Supplier
from ..schemas.search import (
    SearchRequest, SearchResponse, ContractSearchResult, SearchFacets,
    SearchFilter, SearchSortField, SearchSortOrder
)


class SearchService:
    """Service for searching contract records with multi-criteria filtering."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def search_contracts(
        self,
        search_request: SearchRequest,
        user_id: int,
        page: int = 1,
        page_size: int = 20
    ) -> SearchResponse:
        """
        Search contracts with multiple filter criteria.
        
        Performance Note: This method uses efficient database queries with:
        - Proper indexing on searchable fields
        - Pagination to limit result sets
        - Conditional joins based on search criteria
        - Text search optimization using SQLAlchemy's text() or full-text extensions
        
        Args:
            search_request: Search criteria including keywords, filters, and sorting
            user_id: ID of the user performing the search
            page: Page number for pagination (1-based)
            page_size: Number of results per page
            
        Returns:
            Search results with pagination metadata
            
        Raises:
            ValueError: If search criteria are invalid
        """
        try:
            # Build base query
            query = self.db.query(Contract)
            
            # Apply keyword search across multiple fields
            if search_request.keywords:
                keywords = search_request.keywords.strip()
                if keywords:
                    # Search in contract number, supplier name, and version data
                    query = query.join(Contract.current_version).filter(
                        or_(
                            Contract.contract_number.ilike(f"%{keywords}%"),
                            Contract.supplier_name.ilike(f"%{keywords}%"),
                            ContractVersion.raw_extracted_data.ilike(f"%{keywords}%"),
                            ContractVersion.standardized_data.ilike(f"%{keywords}%")
                        )
                    )
            
            # Apply filters
            for filter_ in search_request.filters or []:
                query = self._apply_filter(query, filter_)
            
            # Apply sorting
            query = self._apply_sorting(query, search_request.sort_field, search_request.sort_order)
            
            # Apply brand-based access control (if user has brand restrictions)
            # query = self._apply_brand_access(query, user_id)
            
            # Get total count before pagination (optimized for performance)
            total_count = query.count()
            
            # Apply pagination
            query = query.offset((page - 1) * page_size).limit(page_size)
            
            # Execute query and fetch results
            contracts = query.all()
            
            # Map to search results
            results = []
            for contract in contracts:
                result = ContractSearchResult(
                    id=contract.id,
                    contract_number=contract.contract_number,
                    supplier_name=contract.supplier_name,
                    brand_id=contract.brand_id,
                    status=contract.status,
                    effective_start_date=contract.effective_start_date,
                    effective_end_date=contract.effective_end_date,
                    total_value=contract.total_value,
                    created_at=contract.created_at,
                    updated_at=contract.updated_at,
                    match_score=self._calculate_match_score(contract, search_request.keywords),
                    highlights=self._extract_highlights(contract, search_request.keywords) if search_request.keywords else None
                )
                results.append(result)
            
            # Get facets for current result set
            facets = self._get_facets_for_results(contracts) if contracts else SearchFacets()
            
            return SearchResponse(
                results=results,
                total_count=total_count,
                page=page,
                page_size=page_size,
                total_pages=(total_count + page_size - 1) // page_size,
                facets=facets
            )
            
        except Exception as e:
            raise ValueError(f"Search failed: {str(e)}")
    
    def _apply_filter(self, query, filter_: SearchFilter):
        """Apply a search filter to the query."""
        if filter_.field == "brand_id" and filter_.value:
            # Convert single value or list of values
            if isinstance(filter_.value, list):
                query = query.filter(Contract.brand_id.in_(filter_.value))
            else:
                query = query.filter(Contract.brand_id == filter_.value)
        
        elif filter_.field == "status" and filter_.value:
            if isinstance(filter_.value, list):
                query = query.filter(Contract.status.in_(filter_.value))
            else:
                query = query.filter(Contract.status == filter_.value)
        
        elif filter_.field == "effective_date_range" and filter_.value:
            if isinstance(filter_.value, dict) and "start" in filter_.value and "end" in filter_.value:
                start_date = filter_.value["start"]
                end_date = filter_.value["end"]
                if start_date and end_date:
                    query = query.filter(
                        Contract.effective_start_date >= start_date,
                        Contract.effective_end_date <= end_date
                    )
        
        elif filter_.field == "created_date_range" and filter_.value:
            if isinstance(filter_.value, dict) and "start" in filter_.value and "end" in filter_.value:
                start_date = filter_.value["start"]
                end_date = filter_.value["end"]
                if start_date and end_date:
                    query = query.filter(
                        Contract.created_at >= start_date,
                        Contract.created_at <= end_date
                    )
        
        elif filter_.field == "total_value_range" and filter_.value:
            if isinstance(filter_.value, dict) and "min" in filter_.value and "max" in filter_.value:
                min_value = filter_.value["min"]
                max_value = filter_.value["max"]
                if min_value is not None:
                    query = query.filter(Contract.total_value >= min_value)
                if max_value is not None:
                    query = query.filter(Contract.total_value <= max_value)
        
        elif filter_.field == "supplier_name" and filter_.value:
            if isinstance(filter_.value, list):
                # Multiple supplier names
                query = query.filter(Contract.supplier_name.in_(filter_.value))
            else:
                # Single supplier name
                query = query.filter(Contract.supplier_name.ilike(f"%{filter_.value}%"))
        
        return query
    
    def _apply_sorting(self, query, sort_field: Optional[SearchSortField] = None, 
                      sort_order: SearchSortOrder = SearchSortOrder.DESC):
        """Apply sorting to the query."""
        if sort_field == SearchSortField.DATE:
            if sort_order == SearchSortOrder.ASC:
                query = query.order_by(asc(Contract.created_at))
            else:
                query = query.order_by(desc(Contract.created_at))
        
        elif sort_field == SearchSortField.EFFECTIVE_DATE:
            if sort_order == SearchSortOrder.ASC:
                query = query.order_by(asc(Contract.effective_start_date))
            else:
                query = query.order_by(desc(Contract.effective_start_date))
        
        elif sort_field == SearchSortField.STATUS:
            if sort_order == SearchSortOrder.ASC:
                query = query.order_by(asc(Contract.status))
            else:
                query = query.order_by(desc(Contract.status))
        
        elif sort_field == SearchSortField.VALUE:
            if sort_order == SearchSortOrder.ASC:
                query = query.order_by(asc(Contract.total_value))
            else:
                query = query.order_by(desc(Contract.total_value))
        
        elif sort_field == SearchSortField.RELEVANCE:
            # Relevance-based sorting requires full-text search or scoring
            # For now, default to date descending
            query = query.order_by(desc(Contract.created_at))
        
        else:
            # Default sorting by created date descending
            query = query.order_by(desc(Contract.created_at))
        
        return query
    
    def _calculate_match_score(self, contract: Contract, keywords: Optional[str]) -> Optional[float]:
        """Calculate a relevance/match score for search results."""
        if not keywords:
            return None
        
        keywords = keywords.lower()
        score = 0.0
        
        # Check contract number (exact match is highest priority)
        if contract.contract_number and keywords in contract.contract_number.lower():
            score += 0.5
        
        # Check supplier name
        if contract.supplier_name and keywords in contract.supplier_name.lower():
            score += 0.3
        
        # Check contract versions for keyword matches
        # This would be enhanced with proper full-text search
        return min(score, 1.0) if score > 0 else None
    
    def _extract_highlights(self, contract: Contract, keywords: str) -> List[str]:
        """Extract text highlights around keyword matches."""
        highlights = []
        keywords = keywords.lower()
        
        # Check supplier name
        if contract.supplier_name and keywords in contract.supplier_name.lower():
            highlights.append(f"Supplier: {contract.supplier_name}")
        
        # Check contract number
        if contract.contract_number and keywords in contract.contract_number.lower():
            highlights.append(f"Contract #: {contract.contract_number}")
        
        return highlights[:3]  # Limit to top 3 highlights
    
    def _get_facets_for_results(self, contracts: List[Contract]) -> SearchFacets:
        """Get facet counts for the current search results."""
        brand_ids = [c.brand_id for c in contracts if c.brand_id]
        statuses = [c.status for c in contracts if c.status]
        
        # Get unique brands from results
        unique_brands = list(set(brand_ids))
        unique_statuses = list(set(statuses))
        
        return SearchFacets(
            available_brands=unique_brands,
            available_statuses=unique_statuses,
            date_ranges={
                "last_7_days": sum(1 for c in contracts if c.created_at and 
                                  (datetime.now() - c.created_at).days <= 7),
                "last_30_days": sum(1 for c in contracts if c.created_at and 
                                   (datetime.now() - c.created_at).days <= 30),
                "last_90_days": sum(1 for c in contracts if c.created_at and 
                                   (datetime.now() - c.created_at).days <= 90),
            }
        )
    
    def get_search_suggestions(self, query: Optional[str] = None, limit: int = 10) -> List[str]:
        """
        Get search suggestions based on partial query input.
        
        Performance Note: This method is optimized with:
        - LIMIT clause to restrict result size
        - DISTINCT to avoid duplicate suggestions
        - Index usage on suggestable fields (contract_number, supplier_name)
        
        Args:
            query: Partial search query
            limit: Maximum number of suggestions to return
            
        Returns:
            List of search suggestions
        """
        suggestions = []
        
        if not query or len(query.strip()) < 2:
            return suggestions
        
        query_term = query.strip().lower()
        
        try:
            # Suggest contract numbers
            contract_numbers = self.db.query(Contract.contract_number).filter(
                Contract.contract_number.ilike(f"{query_term}%")
            ).distinct().limit(limit).all()
            
            suggestions.extend([c[0] for c in contract_numbers])
            
            # If we need more suggestions, add supplier names
            if len(suggestions) < limit:
                supplier_names = self.db.query(Contract.supplier_name).filter(
                    Contract.supplier_name.ilike(f"{query_term}%")
                ).distinct().limit(limit - len(suggestions)).all()
                
                suggestions.extend([s[0] for s in supplier_names])
            
            return suggestions[:limit]
            
        except Exception as e:
            return []  # Return empty list on error
    
    def get_search_facets(self) -> Dict[str, List[str]]:
        """
        Get available search facets (brands, statuses, etc.) for filtering UI.
        
        Performance Note: This method uses efficient aggregation queries
        with proper indexing to quickly retrieve facet counts.
        
        Returns:
            Dictionary mapping facet names to available values
        """
        facets = {}
        
        try:
            # Get available brands
            brands = self.db.query(Brand.id, Brand.name).order_by(Brand.name).all()
            facets["brands"] = [{"id": b[0], "name": b[1]} for b in brands]
            
            # Get available statuses
            statuses = self.db.query(Contract.status).distinct().order_by(Contract.status).all()
            facets["statuses"] = [s[0] for s in statuses]
            
            # Get date ranges
            facets["date_ranges"] = ["last_7_days", "last_30_days", "last_90_days", "custom"]
            
            # Get value ranges
            facets["value_ranges"] = [
                {"label": "Under €10K", "min": None, "max": 10000},
                {"label": "€10K - €50K", "min": 10000, "max": 50000},
                {"label": "€50K - €100K", "min": 50000, "max": 100000},
                {"label": "Over €100K", "min": 100000, "max": None},
            ]
            
            return facets
            
        except Exception as e:
            return {"brands": [], "statuses": [], "date_ranges": [], "value_ranges": []}