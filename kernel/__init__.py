"""
A.B.S.O.L.U.T.E. Kernel
Core orchestration foundation for the A.B.S.O.L.U.T.E. system

Coordinates:
- License validation
- Resource management
- Engine routing
- Session tracking
- Performance monitoring
- Error handling

Author: Inventor Mironov Mykhailo Viktorovych
Architect: Chief Architect (AI)
"""

__version__ = "1.0.0"
__author__ = "Inventor Mironov Mykhailo Viktorovych"

# Core kernel modules (ALL IMPLEMENTED)
from .core_processor import CoreProcessor
from .engine_router import EngineRouter
from .license_orchestrator import LicenseOrchestrator
from .resource_manager import ResourceManager
from .error_handler import ErrorHandler
from .monitor import KernelMonitor
from .session_manager import SessionManager
from .types import (
    EngineType,
    LicenseTier,
    EngineSelection,
    ValidationResult,
    ComputationResult,
    ResourceStatus
)

__all__ = [
    # Core orchestrator
    "CoreProcessor",
    # Routing
    "EngineRouter",
    "EngineType",
    "EngineSelection",
    # License management
    "LicenseOrchestrator",
    "LicenseTier",
    "ValidationResult",
    # Resource management
    "ResourceManager",
    "ResourceStatus",
    # Monitoring
    "KernelMonitor",
    # Error handling
    "ErrorHandler",
    # Session management
    "SessionManager",
    # Types
    "ComputationResult",
]
