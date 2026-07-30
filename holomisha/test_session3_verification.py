"""Session 3 verification: Designer, DevOps, 8th Level Zakartovanist"""
import sys
sys.path.insert(0, '.')

print('=== HOLOMISHA REALITYFORGE — SESSION 3 VERIFICATION ===')
errors = 0

# Test 1: SecurityLevel.TRANSCENDENT = 8
try:
    from server.core.i_security import SecurityLevel, FlexibleSecurityManager
    assert SecurityLevel.TRANSCENDENT.value == 8
    mgr = FlexibleSecurityManager()
    mgr.set_security_level(SecurityLevel.TRANSCENDENT)
    result = mgr.apply_security_hardening()
    assert result['zakartovanist_active'] == True
    assert result['security_level'] == 'TRANSCENDENT'
    assert 'zakartovanist_permanent_hardening' in result['measures_applied']
    assert result['complexity'] == 'O(sqrt(N))' or result['complexity'] == 'O(\u221aN)'
    assert result['mathematical_certainty'] == 1.0
    n = len(result['measures_applied'])
    print(f'[PASS] SecurityLevel.TRANSCENDENT=8, Zakartovanist active, measures={n}')
except Exception as e:
    print(f'[FAIL] SecurityLevel.TRANSCENDENT: {e}')
    errors += 1

# Test 2: DevOpsBridge Linear Mathematics
try:
    from server.core.devops_bridge import DevOpsBridge, _PHI, _SQRT_N_COMPLEXITY
    assert abs(_PHI - 1.618033988749895) < 1e-10
    bridge = DevOpsBridge()
    metrics = bridge.get_devops_metrics()
    assert metrics['linear_mathematics_applied'] == True
    assert metrics['sha256_audit_trail'] == True
    assert metrics['phi_scaling_factor'] == _PHI
    assert metrics['mathematical_certainty'] == 1.0
    print(f'[PASS] DevOpsBridge: phi={_PHI:.6f}, complexity={metrics["complexity"]}, SHA-256 audit trail')
except Exception as e:
    print(f'[FAIL] DevOpsBridge: {e}')
    errors += 1

# Test 3: DesignAgent Linear Mathematics
try:
    from server.core.design_agent import DesignAgent, _PHI as DA_PHI, _SQRT_N_COMPLEXITY as DA_COMP
    assert abs(DA_PHI - 1.618033988749895) < 1e-10
    agent = DesignAgent()
    assert hasattr(agent, 'palette_integrity_hash')
    assert len(agent.palette_integrity_hash) == 64
    assert hasattr(agent, '_operations_count')
    print(f'[PASS] DesignAgent: phi={DA_PHI:.6f}, palette_hash={agent.palette_integrity_hash[:16]}..., complexity={DA_COMP}')
except Exception as e:
    print(f'[FAIL] DesignAgent: {e}')
    errors += 1

# Test 4: LinearMathCoordinator O(sqrt N) strings clean
try:
    with open('server/core/linear_math_coordinator.py', 'r', encoding='utf-8') as f:
        content = f.read()
    # Check for garbled encoding
    garbled = '\u0432\u20ac\u0459'
    count = content.count(garbled)
    assert count == 0, f'Still {count} garbled strings'
    clean_count = content.count('O(\u221aN)')
    print(f'[PASS] LinearMathCoordinator: 0 garbled strings, {clean_count} clean O(sqrt(N)) occurrences')
except Exception as e:
    print(f'[FAIL] LinearMathCoordinator: {e}')
    errors += 1

# Test 5: Hardening proof hash is SHA-256 deterministic for Level 8
try:
    from server.core.i_security import FlexibleSecurityManager, SecurityLevel
    m = FlexibleSecurityManager()
    m.set_security_level(SecurityLevel.TRANSCENDENT)
    r1 = m.apply_security_hardening()
    r2 = m.apply_security_hardening()
    assert r1['hardening_proof_hash'] == r2['hardening_proof_hash'], 'Hash not deterministic!'
    assert len(r1['hardening_proof_hash']) == 64
    assert r1['security_level_value'] == 8
    print(f'[PASS] L8 hardening proof deterministic, SHA-256: {r1["hardening_proof_hash"][:16]}...')
except Exception as e:
    print(f'[FAIL] Hardening determinism: {e}')
    errors += 1

print()
passed = 5 - errors
print(f'RESULT: {passed}/5 PASSED, {errors} FAILED')
print(f'Mathematical certainty: {100*passed//5}%')
