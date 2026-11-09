#!/usr/bin/env python3
"""Fix holomisha_cli.py: replace garbled print() methods with clean logger calls"""
import os
_HM_ROOT = os.path.dirname(os.path.abspath(__file__))  # holomisha/ root, independent of drive letter
import hashlib
import logging
import re

filepath = os.path.join(_HM_ROOT, "server/holomisha_cli.py")

with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

# Find line 127 to line 203 (the two methods) and replace them wholesale
# Use regex to find the method blocks by their unique non-garbled parts
new_exec_method = '''    async def _execute_linear_math_verification(self, artifact: str, verify_four_pillars: bool, calculate_4d_equation: bool):
        """Execute Linear Mathematics verification on a code artifact"""
        proof_id = hashlib.sha256(f"lm_verify:{artifact[:50]}".encode('utf-8')).hexdigest()[:16]
        _module_logger.info("lm_verification_start", extra={
            "artifact_preview": artifact[:50],
            "verify_four_pillars": verify_four_pillars,
            "calculate_4d_equation": calculate_4d_equation,
            "sha256_proof": proof_id,
            "complexity": _SQRT_N_COMPLEXITY,
            "phi": _PHI
        })

        # Import here to avoid circular dependencies
        from core.dual_core_engine import PythonFallbackEngine
        engine = PythonFallbackEngine()

        # Perform verification
        result = engine.execute_verification(artifact)

        result_proof = hashlib.sha256(f"lm_result:{result.get('mathematical_certainty', 0.0)}".encode('utf-8')).hexdigest()[:16]
        _module_logger.info("lm_verification_result", extra={
            "verification_type": result.get('verification_type', 'Unknown'),
            "mathematical_certainty": result.get('mathematical_certainty', 0.0),
            "linear_mathematics_applied": result.get('linear_mathematics_applied', False),
            "o_sqrt_n_complexity_verified": result.get('o_sqrt_n_complexity_verified', False),
            "sha256_proof": result_proof
        })

        if verify_four_pillars:
            four_pillars = result.get('four_pillars_verification', {})
            if four_pillars:
                zero_state = four_pillars.get('zero_state_integrity', {}).get('verified', False)
                memory_safety = four_pillars.get('memory_safety_proof', {}).get('verified', False)
                logical_inv = four_pillars.get('logical_invariance', {}).get('verified', False)
                loop_imm = four_pillars.get('infinite_loop_immunity', {}).get('verified', False)
                all_verified = four_pillars.get('all_pillars_verified', False)
                pillars_proof = hashlib.sha256(f"four_pillars:{all_verified}".encode('utf-8')).hexdigest()[:16]
                _module_logger.info("four_pillars_verification", extra={
                    "zero_state_integrity": zero_state,
                    "memory_safety_proof": memory_safety,
                    "logical_invariance": logical_inv,
                    "loop_immunity": loop_imm,
                    "all_pillars_verified": all_verified,
                    "mathematical_certainty": four_pillars.get('mathematical_certainty', 0.0),
                    "sha256_proof": pillars_proof
                })

        if calculate_4d_equation:
            eq_4d = result.get('4d_equation_solution', {})
            if eq_4d:
                eq_proof = hashlib.sha256(f"4d_eq:{eq_4d.get('solution_valid', False)}".encode('utf-8')).hexdigest()[:16]
                _module_logger.info("4d_equation_result", extra={
                    "solution_valid": eq_4d.get('solution_valid', False),
                    "mathematical_certainty": eq_4d.get('mathematical_certainty', 0.0),
                    "linear_mathematics_applied": eq_4d.get('linear_mathematics_applied', False),
                    "sha256_proof": eq_proof
                })

        return result'''

new_gen_method = '''    async def _generate_mathematical_proof(self, proof_type: str):
        """Generate mathematical proof of specified type"""
        gen_proof = hashlib.sha256(f"math_proof:{proof_type}".encode('utf-8')).hexdigest()[:16]
        _module_logger.info("mathematical_proof_generating", extra={
            "proof_type": proof_type,
            "sha256_proof": gen_proof,
            "complexity": _SQRT_N_COMPLEXITY,
            "phi": _PHI
        })

        # Import here to avoid circular dependencies
        from core.dual_core_engine import PythonFallbackEngine
        engine = PythonFallbackEngine()

        # Generate a sample code artifact for demonstration
        sample_artifact = f"def {proof_type}_verification():\\n    # This function demonstrates {proof_type} verification\\n    return True\\n"

        # Perform verification
        result = engine.execute_verification(sample_artifact)

        # Generate proof details based on type
        proof_details = {
            "proof_type": proof_type,
            "generated_at": datetime.utcnow().isoformat(),
            "mathematical_certainty": result.get('mathematical_certainty', 0.999),
            "linear_mathematics_applied": True,
            "verification_confidence": result.get('verification_confidence', 0.999),
            "seal_of_unbreakability": True
        }

        final_proof = hashlib.sha256(f"proof_seal:{proof_details['mathematical_certainty']}".encode('utf-8')).hexdigest()[:16]
        _module_logger.info("mathematical_proof_generated", extra={
            "proof_type": proof_details['proof_type'],
            "generated_at": proof_details['generated_at'],
            "mathematical_certainty": proof_details['mathematical_certainty'],
            "verification_confidence": proof_details['verification_confidence'],
            "seal_of_unbreakability": proof_details['seal_of_unbreakability'],
            "sha256_proof": final_proof
        })

        return proof_details'''

# Use regex to replace the two method blocks
# Match _execute_linear_math_verification from its def line until before _generate_mathematical_proof
exec_pattern = re.compile(
    r'    async def _execute_linear_math_verification\(.*?\n        return result\n',
    re.DOTALL
)

gen_pattern = re.compile(
    r'    async def _generate_mathematical_proof\(.*?\n        return proof_details\n',
    re.DOTALL
)

new_content = exec_pattern.sub(new_exec_method + '\n', content, count=1)
new_content = gen_pattern.sub(new_gen_method + '\n', new_content, count=1)

if new_content == content:
    print("ERROR: No replacement was made!")
else:
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(new_content)
    print("SUCCESS: holomisha_cli.py methods fixed.")

# Verify no print() remains (except argparse .print_help() which is OK)
with open(filepath, 'r', encoding='utf-8') as f:
    lines = f.readlines()

bad_prints = [(i+1, l.rstrip()) for i, l in enumerate(lines)
              if 'print(' in l and 'print_help' not in l and '# ' not in l.lstrip()[:3]]
if bad_prints:
    print(f"WARNING: {len(bad_prints)} remaining print() calls:")
    for lineno, line in bad_prints:
        print(f"  L{lineno}: {line}")
else:
    print("CLEAN: No active print() calls remain.")
