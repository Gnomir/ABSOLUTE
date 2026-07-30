#!/usr/bin/env python3
"""
RealityForge Pricing Module
Handles service pricing and catalog integration for RealityForge chat assistant
"""

import hashlib
import logging
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Union


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


class RealityForgePricingCatalog:
    """RealityForge pricing catalog with service information and pricing"""
    
    def __init__(self, catalog_path: Optional[str] = None):
        """Initialize the pricing catalog"""
        if catalog_path is None:
            # Default to the pricing catalog in the project root
            catalog_path = Path(__file__).parent / "pricing_catalog.json"
        
        self.catalog_path = Path(catalog_path)
        self.catalog_data = self._load_catalog()
    
    def _load_catalog(self) -> Dict:
        """Load the pricing catalog from JSON file"""
        try:
            with open(self.catalog_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data
        except FileNotFoundError:
            raise FileNotFoundError(f"Pricing catalog not found at {self.catalog_path}")
        except json.JSONDecodeError:
            raise ValueError(f"Invalid JSON in pricing catalog at {self.catalog_path}")
    
    def get_service_by_id(self, service_id: str) -> Optional[Dict]:
        """Get service information by service ID"""
        for segment in self.catalog_data['segments']:
            for service in segment['services']:
                if service['service_id'] == service_id:
                    return service
        return None
    
    def get_service_by_code(self, service_code: str) -> Optional[Dict]:
        """Get service information by service code"""
        for segment in self.catalog_data['segments']:
            for service in segment['services']:
                if service['service_code'] == service_code:
                    return service
        return None
    
    def search_services_by_keyword(self, keyword: str) -> List[Dict]:
        """Search services by keyword in name, description, or tags"""
        keyword_lower = keyword.lower()
        matching_services = []
        
        for segment in self.catalog_data['segments']:
            for service in segment['services']:
                # Check name, description, and tags for keyword
                name_match = keyword_lower in service['name'].lower()
                desc_match = keyword_lower in service['description'].lower()
                tag_match = any(keyword_lower in tag.lower() for tag in service.get('tags', []))
                
                if name_match or desc_match or tag_match:
                    matching_services.append(service)
        
        return matching_services
    
    def get_services_by_segment(self, segment_name: str) -> List[Dict]:
        """Get all services in a specific segment"""
        for segment in self.catalog_data['segments']:
            if segment['segment_name'].lower() == segment_name.lower():
                return segment['services']
        return []
    
    def get_all_segments(self) -> List[Dict]:
        """Get all segments in the catalog"""
        return self.catalog_data['segments']
    
    def calculate_total_price(self, service_ids: List[str]) -> float:
        """Calculate total price for a list of service IDs"""
        total = 0.0
        for service_id in service_ids:
            service = self.get_service_by_id(service_id)
            if service:
                total += service['price']
        return total
    
    def format_service_description(self, service: Dict) -> str:
        """Format service description for chat display"""
        alternative_price = ""
        if 'price_alternative' in service:
            alt = service['price_alternative']
            alternative_price = f"\nAlternative: ${alt['price']} per {alt['unit']}"
        
        return (f"Service: {service['name']}\n"
                f"Code: {service['service_code']}\n"
                f"Price: ${service['price']} per {service['unit']}{alternative_price}\n"
                f"Description: {service['description']}\n"
                f"Complexity: {service['complexity']}\n"
                f"Mathematical Certainty: {service['mathematical_certainty'] * 100}%\n"
                f"Tags: {', '.join(service.get('tags', []))}")
    
    def get_recommendations(self, query: str) -> List[Dict]:
        """Get service recommendations based on query"""
        # First try exact matches for common terms
        query_lower = query.lower()
        
        # Define mappings for common queries to specific services
        common_queries = {
            'slow': ['FR-005', 'TM-006'],  # Fractal Refactoring, Transcendent Processing
            'security': ['SV-001', 'MS-008', 'PA-004'],  # Audit, Sentinel, PQC
            'verify': ['SV-001', 'MC-003'],  # Logical Audit, Matrix Verification
            'optimize': ['FR-005', 'TM-006', 'RO-007'],  # Various optimizations
            'vulnerability': ['MS-008', 'VA-016', 'SC-018'],  # Security scans
            'matrix': ['MC-003'],  # Matrix computation
            'refactor': ['FR-005'],  # Fractal refactoring
            'pqc': ['PA-004'],  # PQC audit
            'nists': ['PA-004'],  # PQC audit
            'compliance': ['PA-004', 'CC-019'],  # Compliance checks
            'ai': ['AM-023', 'BD-024', 'FD-025'],  # AI/ML services
            'ml': ['AM-023', 'BD-024', 'FD-025'],  # AI/ML services
            'performance': ['PB-020', 'SO-021', 'LC-022'],  # Performance services
            'scalability': ['SO-021'],  # Scalability
            'benchmark': ['PB-020'],  # Benchmarking
            'audit': ['SV-001', 'PA-004', 'VA-016'],  # Various audits
            'patch': ['AQ-009'],  # Quantum patch
            'dependence': ['SD-010'],  # Dependencies
            'protect': ['HB-011', 'SW-012'],  # Protection services
            'privacy': ['SW-012', 'TS-013'],  # Privacy services
            'seclusion': ['TS-013'],  # Total seclusion
            'consult': ['IO-014', 'RA-015'],  # Consulting
            'architect': ['RA-015'],  # Architectural design
        }
        
        # Check if query matches any common terms
        recommendations = []
        for term, service_ids in common_queries.items():
            if term in query_lower:
                for service_id in service_ids:
                    service = self.get_service_by_id(service_id)
                    if service and service not in recommendations:
                        recommendations.append(service)
        
        # If no specific matches, search by keyword
        if not recommendations:
            recommendations = self.search_services_by_keyword(query)
        
        return recommendations[:5]  # Return top 5 recommendations


class RealityForgePricingAssistant:
    """Chat assistant interface for RealityForge pricing system"""
    
    def __init__(self, catalog_path: Optional[str] = None):
        """Initialize the pricing assistant"""
        self.pricing_catalog = RealityForgePricingCatalog(catalog_path)
    
    def handle_pricing_query(self, query: str) -> str:
        """Handle pricing-related queries from chat"""
        query_lower = query.lower()
        
        # Handle specific query types
        if 'catalog' in query_lower or 'services' in query_lower or 'list' in query_lower:
            return self._handle_catalog_query()
        elif 'recommend' in query_lower or 'suggest' in query_lower or 'need' in query_lower:
            return self._handle_recommendation_query(query)
        elif any(code in query_upper for query_upper in [query_upper.upper() for query_upper in query.split()] 
                 for code in ['SV-', 'MP-', 'MC-', 'PA-', 'FR-', 'TM-', 'RO-', 'MS-', 'AQ-', 'SD-', 'HB-', 'SW-', 'TS-', 'IO-', 'RA-', 'VA-', 'PE-', 'SC-', 'CC-', 'PB-', 'SO-', 'LC-', 'AM-', 'BD-', 'FD-']):
            # Extract service codes from query
            service_codes = [word.upper() for word in query.split() if '-' in word and len(word) > 3]
            if service_codes:
                return self._handle_service_code_query(service_codes[0])
        
        # Default: try to find recommendations
        recommendations = self.pricing_catalog.get_recommendations(query)
        
        if recommendations:
            response = "Based on your query, here are relevant RealityForge services:\n\n"
            for i, service in enumerate(recommendations, 1):
                response += f"{i}. {self.pricing_catalog.format_service_description(service)}\n\n"
            
            # Calculate bundle suggestion if multiple services suggested
            if len(recommendations) > 1:
                total_price = sum(s['price'] for s in recommendations)
                response += f"Bundle Price Suggestion: ${total_price} for all recommended services\n"
                response += f"Mathematical Advantage: RealityForge's O(√N) complexity provides 50-65% acceleration over traditional approaches."
        else:
            response = (
                "RealityForge offers comprehensive services across multiple segments:\n\n"
                "1. Formal Verification - Core security services\n"
                "2. Quantum Optimization - Performance acceleration\n"
                "3. Digital Specnaz Agents - Autonomous operations\n"
                "4. Data Protection & Privacy - Intellectual property safeguards\n"
                "5. Expert Support - Consulting services\n\n"
                "Please specify your needs or ask about specific services like 'security audit', 'performance optimization', or 'AI safety'."
            )
        
        return response
    
    def _handle_catalog_query(self) -> str:
        """Handle catalog/service listing queries"""
        segments = self.pricing_catalog.get_all_segments()
        response = "RealityForge Service Catalog:\n\n"
        
        for segment in segments:
            response += f"📊 {segment['segment_name']}: {segment['segment_description']}\n"
            for service in segment['services'][:3]:  # Show first 3 services per segment
                response += f"  • {service['name']}: ${service['price']} per {service['unit']} ({service['service_code']})\n"
            if len(segment['services']) > 3:
                response += f"  • And {len(segment['services']) - 3} more services...\n"
            response += "\n"
        
        return response
    
    def _handle_recommendation_query(self, query: str) -> str:
        """Handle recommendation queries"""
        recommendations = self.pricing_catalog.get_recommendations(query)
        
        if not recommendations:
            return "I couldn't find specific services matching your query. Please provide more details about your needs."
        
        response = "Recommended RealityForge Services:\n\n"
        for i, service in enumerate(recommendations, 1):
            response += f"{i}. {self.pricing_catalog.format_service_description(service)}\n\n"
        
        # Add bundle pricing if multiple services
        if len(recommendations) > 1:
            total_price = sum(s['price'] for s in recommendations)
            discounted_price = total_price * 0.9  # 10% bundle discount
            response += f"💡 Bundle Offer: ${total_price} → ${discounted_price:.2f} ({len(recommendations)} services)\n"
            response += f"🚀 Mathematical Advantage: O(√N) complexity delivers 50-65% performance gains.\n"
        
        return response
    
    def _handle_service_code_query(self, service_code: str) -> str:
        """Handle specific service code queries"""
        service = self.pricing_catalog.get_service_by_code(service_code.upper())
        
        if not service:
            return f"Service code '{service_code}' not found. Please check the code and try again."
        
        return f"RealityForge Service Details:\n\n{self.pricing_catalog.format_service_description(service)}"
    
    def calculate_bundle_price(self, service_codes: List[str]) -> Dict[str, Union[float, List[Dict]]]:
        """Calculate bundle price for multiple services"""
        services = []
        total_regular = 0.0
        total_discounted = 0.0
        
        for code in service_codes:
            service = self.pricing_catalog.get_service_by_code(code.upper())
            if service:
                services.append(service)
                total_regular += service['price']
        
        # Apply volume discount
        discount_rate = min(len(services) * 0.05, 0.25)  # Up to 25% discount
        total_discounted = total_regular * (1 - discount_rate)
        
        return {
            'services': services,
            'regular_price': total_regular,
            'discounted_price': total_discounted,
            'discount_rate': discount_rate,
            'savings': total_regular - total_discounted
        }


def main():
    """Demo of the pricing module functionality"""
    print("🔧 LOADING REALITYFORGE PRICING CATALOG")
    print("=" * 50)
    
    # Initialize pricing assistant
    assistant = RealityForgePricingAssistant()
    
    # Demo queries
    demo_queries = [
        "My software slows down on large matrices",
        "Need security audit for my system",
        "Optimize performance",
        "AI model safety verification",
        "Show me formal verification services"
    ]
    
    for query in demo_queries:
        print(f"\n❓ Query: {query}")
        print("-" * 30)
        response = assistant.handle_pricing_query(query)
        print(response[:500] + "..." if len(response) > 500 else response)  # Truncate long responses
        print()
    
    print("🎯 BUNDLE CALCULATION DEMO")
    print("-" * 30)
    bundle_result = assistant.calculate_bundle_price(["SV-001", "FR-005", "MS-008"])
    print(f"Services: {[s['name'] for s in bundle_result['services']]}")
    print(f"Regular Price: ${bundle_result['regular_price']:.2f}")
    print(f"Discounted Price: ${bundle_result['discounted_price']:.2f}")
    print(f"Discount: {bundle_result['discount_rate']*100:.1f}%")
    print(f"Savings: ${bundle_result['savings']:.2f}")


if __name__ == "__main__":
    main()