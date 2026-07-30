"""
STM32H7 Edge AI Module — DMA Ping-Pong + DTCM Layout + FHSS MAC Filter
=======================================================================
Rusty's Final Hardware Directive (Rev. 3): Edge AI on $5 Silicon

Implements Rusty's STM32H7 edge AI architecture:
  - DTCM radio buffers (single-cycle CPU access, 128KB)
  - DMA Ping-Pong for zero-CPU SPI/UART radio packet reception
  - Hardware MAC filter spec for FHSS frequency-hop sequence
  - AQPU cos²(2εθ) inference in 3–5 ms CPU window

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""
from .dma_pingpong import (
    STM32H7MemLayout,
    DMAPingPongConfig,
    FHSSMACFilter,
    PhiFHSSFilter,
    AQPUEdgeProfile,
    build_edge_profile,
)

__all__ = [
    "STM32H7MemLayout",
    "DMAPingPongConfig",
    "FHSSMACFilter",
    "PhiFHSSFilter",
    "AQPUEdgeProfile",
    "build_edge_profile",
]
