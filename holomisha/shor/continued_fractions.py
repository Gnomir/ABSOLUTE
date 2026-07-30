#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HOLOMISHA-SHOR: Continued Fractions for Period Extraction

Implements continued fraction expansion to extract period r from
QFT measurement results in Shor's algorithm.

Mathematical Foundation:
========================
After QFT and measurement, we obtain integer c such that:
  c/N ≈ k/r  for some integer k

where:
- N = 2^n (QFT size)
- r = period we want to find
- k = unknown integer (0 ≤ k < r)

Continued fraction expansion of c/N gives convergents p/q.
One of these convergents will have q = r (the period).

Algorithm:
1. Compute continued fraction expansion of c/N
2. Generate convergents p_0/q_0, p_1/q_1, ..., p_m/q_m
3. Check each denominator q_i as candidate period
4. Verify: a^q_i ≡ 1 (mod N)
"""

from typing import List, Tuple, Optional


class ContinuedFractions:
    """
    Continued fraction expansion and convergent generation.
    
    Usage:
        cf = ContinuedFractions()
        convergents = cf.convergents(numerator, denominator)
    """
    
    def expand(self, numerator: int, denominator: int) -> List[int]:
        """
        Compute continued fraction expansion of numerator/denominator.
        
        numerator/denominator = a_0 + 1/(a_1 + 1/(a_2 + ...))
        
        Args:
            numerator: Numerator
            denominator: Denominator
            
        Returns:
            List of coefficients [a_0, a_1, a_2, ..., a_m]
        """
        if denominator == 0:
            raise ValueError("Denominator cannot be zero")
        
        coefficients = []
        a = numerator
        b = denominator
        
        while b != 0:
            q = a // b
            coefficients.append(q)
            a, b = b, a - q * b
        
        return coefficients
    
    def convergents(self, numerator: int, denominator: int) -> List[Tuple[int, int]]:
        """
        Generate convergents from continued fraction expansion.
        
        Convergents: p_0/q_0, p_1/q_1, ..., p_m/q_m
        where p_i/q_i ≈ numerator/denominator
        
        Args:
            numerator: Numerator
            denominator: Denominator
            
        Returns:
            List of (p, q) tuples representing convergents
        """
        coefficients = self.expand(numerator, denominator)
        
        convergents = []
        
        # Initial convergents
        if len(coefficients) == 0:
            return convergents
        
        # p_0/q_0 = a_0/1
        p_prev2, q_prev2 = 0, 1
        p_prev1, q_prev1 = coefficients[0], 1
        
        convergents.append((p_prev1, q_prev1))
        
        # Generate subsequent convergents
        for i in range(1, len(coefficients)):
            a_i = coefficients[i]
            
            p_curr = a_i * p_prev1 + p_prev2
            q_curr = a_i * q_prev1 + q_prev2
            
            convergents.append((p_curr, q_curr))
            
            p_prev2, q_prev2 = p_prev1, q_prev1
            p_prev1, q_prev1 = p_curr, q_curr
        
        return convergents
    
    def extract_period(self, c: int, N: int, a: int, modulus: int) -> Optional[int]:
        """
        Extract period r from QFT measurement c.
        
        Given c/N ≈ k/r, find r using continued fractions.
        Verify candidate: a^r ≡ 1 (mod modulus)
        
        Args:
            c: Measurement result from QFT
            N: QFT size (2^n)
            a: Base used in f(x) = a^x mod modulus
            modulus: Number being factored
            
        Returns:
            Period r, or None if extraction fails
        """
        convergents = self.convergents(c, N)
        
        for numerator, denominator in convergents:
            r = denominator
            
            # Skip trivial periods
            if r <= 1 or r >= modulus:
                continue
            
            # Verify: a^r ≡ 1 (mod modulus)
            if pow(a, r, modulus) == 1:
                return r
        
        return None
    
    def approximate_rational(self, value: float, max_denominator: int = 1000000) -> Tuple[int, int]:
        """
        Approximate floating point value as rational number.
        
        Args:
            value: Floating point value
            max_denominator: Maximum denominator size
            
        Returns:
            (numerator, denominator) approximation
        """
        # Simple continued fraction for float
        coefficients = []
        x = value
        remaining = max_denominator
        
        for _ in range(20):  # Limit iterations
            if remaining <= 1:
                break
            
            a = int(x)
            coefficients.append(a)
            
            frac = x - a
            if abs(frac) < 1e-12:
                break
            
            x = 1.0 / frac
            remaining = max(1, remaining // max(1, a))
        
        # Convert to rational
        if not coefficients:
            return (0, 1)
        
        # Build convergent
        p_prev2, q_prev2 = 0, 1
        p_prev1, q_prev1 = coefficients[0], 1
        
        for i in range(1, len(coefficients)):
            a_i = coefficients[i]
            p_curr = a_i * p_prev1 + p_prev2
            q_curr = a_i * q_prev1 + q_prev2
            p_prev2, q_prev2 = p_prev1, q_prev1
            p_prev1, q_prev1 = p_curr, q_curr
        
        return (p_prev1, q_prev1)


def demo_continued_fractions():
    """Demonstrate continued fraction expansion."""
    print("=" * 80)
    print("HOLOMISHA-SHOR: Continued Fractions Demonstration")
    print("=" * 80)
    print()
    
    cf = ContinuedFractions()
    
    # Test 1: Simple fraction
    print("Test 1: Continued fraction of 7/3")
    coefficients = cf.expand(7, 3)
    print(f"  7/3 = {coefficients}")
    print(f"  Verification: 7/3 = {7/3:.4f}")
    print(f"  Expansion: {coefficients[0]} + 1/({coefficients[1]} + ...) = ", end="")
    print(f"{coefficients[0]} + 1/{coefficients[1]} = {coefficients[0] + 1/coefficients[1]:.4f}")
    print()
    
    # Test 2: Convergents
    print("Test 2: Convergents of 7/3")
    convergents = cf.convergents(7, 3)
    print(f"  Convergents: {convergents}")
    for i, (p, q) in enumerate(convergents):
        print(f"  Convergent {i}: {p}/{q} = {p/q:.4f}")
    print()
    
    # Test 3: Period extraction
    print("Test 3: Period extraction from QFT measurement")
    print("  Scenario: c=512, N=1024, a=2, modulus=15")
    print("  (Period should be 4 since 2^4 ≡ 1 mod 15)")
    
    c, N, a, modulus = 512, 1024, 2, 15
    period = cf.extract_period(c, N, a, modulus)
    
    if period:
        print(f"  ✅ Extracted period: r={period}")
        print(f"  Verification: 2^{period} mod 15 = {pow(2, period, 15)}")
    else:
        print(f"  ❌ Failed to extract period")
    print()
    
    # Test 4: Another example
    print("Test 4: Period extraction (N=21, period=6)")
    print("  Scenario: c=256, N=1024, a=2, modulus=21")
    print("  (Period should be 6 since 2^6 ≡ 1 mod 21)")
    
    c, N, a, modulus = 256, 1024, 2, 21
    period = cf.extract_period(c, N, a, modulus)
    
    if period:
        print(f"  ✅ Extracted period: r={period}")
        print(f"  Verification: 2^{period} mod 21 = {pow(2, period, 21)}")
    else:
        print(f"  ❌ Failed to extract period")
    print()
    
    print("=" * 80)
    print("Continued fractions demonstration complete")
    print("=" * 80)


if __name__ == "__main__":
    demo_continued_fractions()
