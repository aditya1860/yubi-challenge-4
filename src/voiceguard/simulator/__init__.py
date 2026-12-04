"""Synthetic call simulator and fault injector."""

from voiceguard.simulator.generator import (
    FAULT_TYPES,
    SimulatedCall,
    generate_call,
    generate_dataset,
)

__all__ = ["FAULT_TYPES", "SimulatedCall", "generate_call", "generate_dataset"]
