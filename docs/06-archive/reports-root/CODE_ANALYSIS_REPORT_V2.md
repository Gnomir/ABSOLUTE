# Code Analysis Report v2

## Summary

- **Critical:** 0
- **High:** 79
- **Medium:** 7
- **Low:** 510
- **Total:** 596

## Score: 0.0/10

## HIGH Issues (79)

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:193
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: elapsed)
- **Recommendation:** Add check: if elapsed != 0:
- **Code:** `ops_per_sec = operations / elapsed if elapsed > 0 else 0`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:214
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: rust_native_target)
- **Recommendation:** Add check: if rust_native_target != 0:
- **Code:** `"performance_ratio_vs_rust": ops_per_sec / rust_native_target if rust_native_target > 0 else 0,`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:329
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: eps)
- **Recommendation:** Add check: if eps != 0:
- **Code:** `grad_eps = (2.0 / eps) * p_fail`

### D:\A.B.S.O.L.U.T.E\core\absolute_optimizer.py:70
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: denom)
- **Recommendation:** Add check: if denom != 0:
- **Code:** `return _GRAD_C * (_GRAD_DELTA - eps_sq) / denom`

### D:\A.B.S.O.L.U.T.E\core\absolute_optimizer.py:212
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: curvature_modulator)
- **Recommendation:** Add check: if curvature_modulator != 0:
- **Code:** `effective_lr = lr / curvature_modulator if curvature_modulator > 0 else lr`

### D:\A.B.S.O.L.U.T.E\core\absolute_optimizer.py:263
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: bias_correction1)
- **Recommendation:** Add check: if bias_correction1 != 0:
- **Code:** `m_hat = exp_avg / bias_correction1 if bias_correction1 > 0 else exp_avg`

### D:\A.B.S.O.L.U.T.E\core\absolute_optimizer.py:264
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: bias_correction2)
- **Recommendation:** Add check: if bias_correction2 != 0:
- **Code:** `v_hat = exp_avg_sq / bias_correction2 if bias_correction2 > 0 else exp_avg_sq`

### D:\A.B.S.O.L.U.T.E\core\absolute_optimizer.py:328
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: geodesic_factor)
- **Recommendation:** Add check: if geodesic_factor != 0:
- **Code:** `corrected_grad = grad / geodesic_factor`

### D:\A.B.S.O.L.U.T.E\core\adjoint_state.py:117
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: epsilon)
- **Recommendation:** Add check: if epsilon != 0:
- **Code:** `gradient = (f_plus - f_current) / epsilon if epsilon != 0 else 0`

### D:\A.B.S.O.L.U.T.E\core\adjoint_state.py:58
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: num_anchors)
- **Recommendation:** Add check: if num_anchors != 0:
- **Code:** `anchor_idx = int(i * dimension / num_anchors) if num_anchors > 0 else 0`

### D:\A.B.S.O.L.U.T.E\core\adjoint_state.py:157
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: span)
- **Recommendation:** Add check: if span != 0:
- **Code:** `t = (j - lo) / span if span > 0 else 0`

### D:\A.B.S.O.L.U.T.E\core\adjoint_state.py:179
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: full_gradients)
- **Recommendation:** Add check: if full_gradients != 0:
- **Code:** `savings = (1 - num_anchors / full_gradients) * 100 if full_gradients > 0 else 0`

### D:\A.B.S.O.L.U.T.E\core\ai_weight_optimizer.py:174
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: household_kwh_yr)
- **Recommendation:** Add check: if household_kwh_yr != 0:
- **Code:** `households = saved_kwh / household_kwh_yr`

### D:\A.B.S.O.L.U.T.E\core\ai_weight_optimizer.py:177
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: car_co2_tonne_yr)
- **Recommendation:** Add check: if car_co2_tonne_yr != 0:
- **Code:** `cars = co2_saved_t / car_co2_tonne_yr`

### D:\A.B.S.O.L.U.T.E\core\ai_weight_optimizer.py:291
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: param_budget)
- **Recommendation:** Add check: if param_budget != 0:
- **Code:** `"param_utilization": round(estimated_params / param_budget * 100, 2) if param_budget > 0 else 0,`

### D:\A.B.S.O.L.U.T.E\core\aqinn_trainer.py:414
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: temperature)
- **Recommendation:** Add check: if temperature != 0:
- **Code:** `next_logits = next_logits / temperature`

### D:\A.B.S.O.L.U.T.E\core\aqinn_transformer.py:123
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: total_seen)
- **Recommendation:** Add check: if total_seen != 0:
- **Code:** `return 1.0 - self.active_count / total_seen if total_seen > 0 else 0.0`

### D:\A.B.S.O.L.U.T.E\core\aqua_generator.py:109
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: range_val)
- **Recommendation:** Add check: if range_val != 0:
- **Code:** `relative_deviation = (best_val - scaled_safe) / range_val  # ∈ [0, 1]`

### D:\A.B.S.O.L.U.T.E\core\aqua_generator.py:129
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: amp_sum)
- **Recommendation:** Add check: if amp_sum != 0:
- **Code:** `return amplitudes / amp_sum`

### D:\A.B.S.O.L.U.T.E\core\aqua_triton_kernel.py:112
- **Category:** Division by Zero
- **Description:** Potential division by zero (variable: N_eff_analytic)
- **Recommendation:** Add check: if N_eff_analytic != 0:
- **Code:** `local_scale = math.sqrt(d_head / N_eff_analytic)`

## MEDIUM Issues (7)

### D:\A.B.S.O.L.U.T.E\core\backup_manager.py:399
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `with gzip.open(gz_path, 'rb') as f:`

### D:\A.B.S.O.L.U.T.E\core\backup_manager.py:401
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `while f.read(8192):`

### D:\A.B.S.O.L.U.T.E\core\backup_manager.py:313
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `with gzip.open(resolved_backup_path, 'wb') as f_out:`

### D:\A.B.S.O.L.U.T.E\core\backup_manager.py:329
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `while chunk := f.read(8192):`

### D:\A.B.S.O.L.U.T.E\core\backup_manager.py:440
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `with gzip.open(backup_path, 'rb') as f_in:`

### D:\A.B.S.O.L.U.T.E\core\orchestrator.py:60
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `self.module = Module(self.store.engine, f.read())`

### D:\A.B.S.O.L.U.T.E\core\security\hardware_attestation.py:101
- **Category:** Error Handling
- **Description:** File operation without error handling
- **Recommendation:** Wrap in try/except block
- **Code:** `hw["machine_id"] = f.read().strip()`

## LOW Issues (510)

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:202
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable
- **Recommendation:** Consider using public API
- **Code:** `self._learnable = learnable_theta`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:203
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable_tau
- **Recommendation:** Consider using public API
- **Code:** `self._learnable_tau = learnable_tau`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:204
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable_eta
- **Recommendation:** Consider using public API
- **Code:** `self._learnable_eta = learnable_eta`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:222
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable
- **Recommendation:** Consider using public API
- **Code:** `if self._learnable:`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:229
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable_tau
- **Recommendation:** Consider using public API
- **Code:** `if self._learnable_tau:`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:236
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable_eta
- **Recommendation:** Consider using public API
- **Code:** `if self._learnable_eta:`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:180
- **Category:** Code Style
- **Description:** Access to private attribute: __init__
- **Recommendation:** Consider using public API
- **Code:** `super().__init__()`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:224
- **Category:** Code Style
- **Description:** Access to private attribute: _theta
- **Recommendation:** Consider using public API
- **Code:** `return cast(torch.Tensor, self._theta)`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:231
- **Category:** Code Style
- **Description:** Access to private attribute: _inv_tau
- **Recommendation:** Consider using public API
- **Code:** `return cast(torch.Tensor, self._inv_tau)`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:238
- **Category:** Code Style
- **Description:** Access to private attribute: _eta
- **Recommendation:** Consider using public API
- **Code:** `return cast(torch.Tensor, self._eta)`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:433
- **Category:** Code Style
- **Description:** Access to private attribute: __init__
- **Recommendation:** Consider using public API
- **Code:** `super().__init__()`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:592
- **Category:** Code Style
- **Description:** Access to private attribute: __init__
- **Recommendation:** Consider using public API
- **Code:** `super().__init__()`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:644
- **Category:** Code Style
- **Description:** Access to private attribute: _aqua_phase_map
- **Recommendation:** Consider using public API
- **Code:** `psi_q = self._aqua_phase_map(q, tau)`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:645
- **Category:** Code Style
- **Description:** Access to private attribute: _aqua_phase_map
- **Recommendation:** Consider using public API
- **Code:** `psi_k = self._aqua_phase_map(k, tau)`

### D:\A.B.S.O.L.U.T.E\core\grover_attention.py:396
- **Category:** Code Style
- **Description:** Access to private attribute: _learnable
- **Recommendation:** Consider using public API
- **Code:** `f"learnable={self._learnable}"`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:120
- **Category:** Code Style
- **Description:** Access to private attribute: _theta
- **Recommendation:** Consider using public API
- **Code:** `self._theta = compute_grover_theta(qubit_count)`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:128
- **Category:** Code Style
- **Description:** Access to private attribute: _optimal_iterations
- **Recommendation:** Consider using public API
- **Code:** `self._optimal_iterations = compute_optimal_iterations(self._theta)`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:148
- **Category:** Code Style
- **Description:** Access to private attribute: _optimal_iterations
- **Recommendation:** Consider using public API
- **Code:** `k = self._optimal_iterations`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:149
- **Category:** Code Style
- **Description:** Access to private attribute: _theta
- **Recommendation:** Consider using public API
- **Code:** `theta = self._theta`

### D:\A.B.S.O.L.U.T.E\core\amplitude_engine.py:122
- **Category:** Code Style
- **Description:** Access to private attribute: _theta
- **Recommendation:** Consider using public API
- **Code:** `if self._theta is None:`
