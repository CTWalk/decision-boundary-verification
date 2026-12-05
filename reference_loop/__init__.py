"""S0B synthetic reference loop for DRH lifecycle experiments."""

from .emg import SyntheticEmgAdapter, SyntheticEmgWindow, generate_window
from .guards import action_authorization_errors, authorize_simulated_effect
from .pipeline import ReferenceLoop
from .reasoning import ContextReasonerStub, FixedReasonerStub
from .routing import RoutingPolicy

__all__ = [
    "ContextReasonerStub",
    "FixedReasonerStub",
    "ReferenceLoop",
    "RoutingPolicy",
    "SyntheticEmgAdapter",
    "SyntheticEmgWindow",
    "action_authorization_errors",
    "authorize_simulated_effect",
    "generate_window",
]
