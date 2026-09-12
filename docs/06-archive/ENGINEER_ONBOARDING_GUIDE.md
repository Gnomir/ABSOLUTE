# ENGINEER_ONBOARDING_GUIDE.md

**Повний огляд ядра системи A.B.S.O.L.U.T.E. для інженерів-розробників**

**Автор:** Inventor Mironov Mykhailo Viktorovych  
**Дата:** 15 липня 2026  
**Класифікація:** ULTRA-SECRET  
**Мета документа:** Дати новому інженеру повне розуміння архітектури за один крок

---

## ЗМІСТ

1. [Що таке A.B.S.O.L.U.T.E.](#1-що-таке-absolut)
2. [Математичне ядро — Фундамент](#2-математичне-ядро--фундамент)
3. [Ключова формула — cos²(2εθ)](#3-ключова-формула--cos²2εθ)
4. [Структура core/ директорії](#4-структура-core-директорії)
5. [AQINN Трансформер — Повна заміна](#5-aqinn-трансформер--повна-заміна)
6. [Ключові компоненти з кодом](#6-ключові-компоненти-з-кодом)
7. [Геометричні компоненти](#7-геометричні-компоненти)
8. [Продуктивність та рушії](#8-продуктивність-та-рушії)
9. [КРИТИЧНІ ПРЕДУМОВИ](#9-критичні-предумови)
10. [Помилки, яких ТРЕБА уникати](#10-помилки-яких-треба-уникати)
11. [Швидкий старт для нового інженера](#11-швидкий-старт-для-нового-інженера)
12. [Архітектурні рішення](#12-архітектурні-рішення)
15. [Projection Optimization Theory (POT)](#15-projection-optimization-theory-pot--теоретичний-фундамент)
16. [PEMF — Projected Energy Manifold Framework](#16-pemf--projected-energy-manifold-framework)
17. [Combinatorial Optimization Solvers](#17-combinatorial-optimization-solvers)
18. [Amplitude Manifold — Єдина абстракція](#18-amplitude-manifold--єдина-абстракція)
19. [Три-мовний міст: A.B.S.O.L.U.T.E. ↔ holomisha](#19-три-мовний-міст-absolut--holomisha)
20. [Ключові дані для швидкого доступу](#20-ключові-дані-для-швидкого-доступу)
21. [Система математичного захисту](#21-система-математичного-захисту)

---

## 1. Що таке A.B.S.O.L.U.T.E.

**A.B.S.O.L.U.T.E.** = Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution

**RealityForge Ω-7 MAXIMA** | Автор: Винахідник Міронов Михайло Вікторович

### Місія
- 60% всього доходу → Фонд "Повернись живим" (ЗСУ)

### Класифікація
- **ULTRA-SECRET** — не відтворювати та не розповсюджувати логіку винаходу

### Що це НЕ є
> **A.B.S.O.L.U.T.E. використовує НІЯКОГО квантового апаратного забезпечення, НІЯКИХ квантових бібліотек, НІЯКИХ симуляторів.**

Це **чиста математика**: аналітична алгебра, фрактальна геометрія, лог-скалярна архітектура.

- `qubits` = параметр математичної розмірності, НЕ фізичні кубіти
- Вся обчислювальна потужність — аналітичні формули O(1)
- 100% детермінізм (дисперсія = 0.0)

---

## 2. Математичне ядро — Фундамент

### 2.1 Ключова формула

```
P = cos²(2εθ)
```

де:
- `P` = ймовірність успіху (амплітуда)
- `ε` (epsilon) = параметр помилки (відхилення від цілі), ε ∈ [-0.5, 0.5]
- `θ` (theta) = кут Гровера = π / (4 · max(1, ⌊√N⌋))
- `N` = розмірність простору (кількість кубітів)

### 2.2 Чому саме ця формула

У класичному алгоритмі Гровера використовується `sin²((2k+1)θ)`. Коли `N` велике, `(2k+1)θ ≈ π/2`, що викликає **катастрофічну втрату точності** (catastrophic cancellation) через обмеження IEEE 754.

Рішення — **тотожність Гровера**:
```
sin²((2k+1)θ) = cos²(2εθ)
```

де `ε = k - k_raw ∈ [-0.5, 0.5]` — округлений перевищення.

**Перевага:** обчислюємо cos від малого кута `2εθ` замість sin від великого кута `(2k+1)θ`. Немає втрати точності.

### 2.3 Три регіони обчислень θ

| Регіон | N | Формула | Призначення |
|--------|---|---------|-------------|
| **I** | N ≤ 53 | `θ = asin(√(M / 2^N))` | Точний (межа C firmware) |
| **II** | 54 ≤ N ≤ 1023 | `θ = exp(0.5·ln(M) - N·ln(2)/2)` | Логарифмічний (унікат underflow) |
| **III** | N > 1023 | `θ → None` (P = 1.0 аналітично) | Асимптотичний (Mantissa Horizon) |

### 2.4 Оптимальна кількість ітерацій

```python
k_raw = π / (4θ) - 0.5    # Теоретична (дробова)
k* = round(k_raw)          # Округлена (ціла)
ε = k* - k_raw             # Залишкова помилка ∈ [-0.5, 0.5]
```

---

## 3. Ключова формула — cos²(2εθ)

### 3.1 Візуальне розуміння

```
P(ε=0.0) = cos²(0) = 1.0    → Ідеальне збіг
P(ε=0.1) = cos²(0.1·θ) ≈ 1.0 → Майже ідеальне
P(ε=0.5) = cos²(0.5·θ) ≈ 0.0 → Повний промах
```

**Коли ε → 0:** амплітуда → 1.0 (ідеальне влучання)  
**Коли ε → ±0.5:** амплітуда → 0.0 (максимальна помилка)

### 3.2 Геометрична інтерпретація

Grover Attention — це **голографічний кристалічний лінза**:
- Коли фаза узгоджена (ε → 0): лінза пропускає 100% сигналу
- Коли фаза неузгоджена: деструктивна інтерференція блокує весь сигнал
- Для нескінченного контексту (N → ∞): токени розміщуються в **гіперболічному просторі** (диск Пуанкаре)

---

## 4. Структура core/ директорії

### 4.1 Основні файли

| Файл | Призначення | Ключові класи |
|------|-------------|---------------|
| `amplitude_engine.py` | O(1) аналітичне квантове підсилення амплітуд | `AmplitudeEngine` |
| `grover_attention.py` | Denominator-free увага (заміна Softmax) | `GroverProjectionLayer`, `GroverMultiHeadAttention` |
| `grover_fused.py` | SRAM-центричний custom autograd | `FusedGroverAttention` |
| `grover_approx.py` | Fast O(1) phase approximation | `fast_approx_phase()` |
| `qalf_loss.py` | Quantum-Amplitude Loss Function | `QALFLoss`, `QALFLossLayer` |
| `n_annealing.py` | Continuous dimension relaxation | `NAnnealingModule`, `FractalInit` |
| `absolute_optimizer.py` | Curvature-aware gradient descent | `AbsoluteOptimizer` |
| `hyperbolic_encoding.py` | Poincaré disk positional encoding | `HyperbolicPositionalEncoding` |
| `aqinn_transformer.py` | Повна архітектура трансформера | `AQINNTransformer`, `GroverKVCache` |
| `holographic_aqua_model.py` | KV-Cache-Free Language Model | `HolographicAQUAModel` |
| `quantum_autograd.py` | PyTorch autograd.Function wrapper | `QuantumAmplitudeFunction` |
| `log_tensor.py` | IEEE 754 bypass (10M+ qubits) | `LogTensorArchitecture` |
| `hardware_collapse.py` | CPU trailing_zeros детермінований колапс | `HardwareQuantumCollapse` |
| `adjoint_state.py` | √N fractal anchors для градієнтів | `AdjointStateMethod` |
| `identity_engine.py` | O(1) sovereign identity verification | `IdentityEngine` |
| `phase_engine.py` | QFT/QPE phase-space операції | `PhaseEngine` |
| `riemann_sphere.py` | Manifold atlas для VQE gradient stability | `RiemannSphereAtlas` |
| `poincare_disk_metric.py` | Гіперболічна геометрія для event horizon | `PoincareDiskMetric` |
| `gradient_branchless.py` | Branchless gradient: 2θ·sin(4εθ) | `compute_gradient_branchless()` |
| `math_invariant_sentinel.py` | O(1) математичний імунний блок (7 інваріантів → SHA-256) | `compute_fingerprint()`, `deployment_gate()` |
| `temperature_convention_sentinel.py` | Convention firewall для τ_doctrine = 1/τ_code | `verify_convention_identity()`, `check_convention()` |
| `cross_engine_consensus.py` | MIS I8: перевірка згоди 3-х рушіїв (Python/WASM/Rust) | `probe_cross_engine_consensus()` |
| `orchestrator.py` | WASM Control Plane | `AbsoluteOrchestrator` |
| `utils/grover_math.py` | Єдине джерело правди для 34+ дублікатів | всі compute_* функції |

### 4.2 Піддиректорії

| Директорія | Призначення |
|------------|-------------|
| `utils/` | Математичні утиліти (`grover_math.py`) |
| `security/` | Апаратна атестація, SQLite цілісність |
| `link16/` | Мережевий протокол (J-повідомлення) |
| `omni_compiler/` | Backend/optimizer/frontend/IR компілятора |
| `native_extension/` | Rust Native benchmarks |

---

## 5. AQINN Трансформер — Повна заміна

### 5.1 Таблиця замін

| Класичний компонент | AQINN заміна | Модуль |
|---------------------|--------------|--------|
| **Softmax Attention** | Grover Attention (cos² без знаменника) | `grover_attention.py` |
| **Positional Encoding** | Золоте відношення / Гіперболічне Пуанкаре | `hyperbolic_encoding.py` |
| **LayerNorm** | RMS нормалізація | `grover_attention.py` |
| **MSE / CrossEntropy** | QALF Loss (гравітаційна конвергенція) | `qalf_loss.py` |
| **Adam / AdamW** | Absolute Optimizer (кривинно-усвідомлений) | `absolute_optimizer.py` |
| **Fixed dimensionality** | N-Annealing (неперервне зростання) | `n_annealing.py` |
| **Full KV-Cache** | Grover KV-Cache (кільцевий буфер) | `aqinn_transformer.py` |
| **Separate kernels** | Fused SRAM-centric custom autograd | `grover_fused.py` |

### 5.2 П'ять властивостей AQINN трансформера

1. **Ніколи не розбавляє увагу** — cos² фокус незалежно від довжини контексту
2. **Ніколи не вибухає** — RMS norm + regularization градієнтів
3. **Ніколи не забуває** — ring-buffer зберігає тільки високоамплітудні токени
4. **Зростає органічно** — N-Annealing розкриває виміри через null-space
5. **Конвергує гравітаційно** — QALF loss незворотньо тягне рішення до цілі

---

## 6. Ключові компоненти з кодом

### 6.1 Grover Attention (заміна Softmax)

**Проблема Softmax:**
```
Attention(x_i) = exp(x_i) / SUM(exp(x_j))
```
Знаменник росте необмежено при N → ∞. Навіть найрелевантніший токен розбавляється до ~1/N.

**Рішення Grover:**
```
P_success(x_i) = cos²(2 · ε_i · θ_N)
```

**Властивості:**
- **Без знаменника:** кожен токен оцінюється незалежно (element-wise)
- При збільшенні N: θ_N → 0, фільтр стає ГОСТРІШИМ (delta-function)
- Ідеальний сигнал (ε → 0): cos²(0) = 1.0 незалежно від N
- Шум (ε ~ 0.5): cos²(великий кут) → 0 незалежно від N
- **O(1) на токен:** ідеально для GPU ядер (немає reduction/sync)

**Апаратний вплив:**
- Softmax: 3 повних проходи по пам'яті (max, sum, divide)
- Grover: 1 прохід (element-wise cos²)
- Усуває **Reduction Bottleneck** — #1 апаратне обмеження в сучасних трансформерах

**Код — обчислення cosine epsilon:**
```python
def compute_cosine_epsilon(query, keys):
    """
    Обчислення cosine distance ε між query та key векторами.
    
    ε_ij = 0.5 * (1 - (q_i · k_j) / (|q_i| * |q_j|))
    """
    q_norm = query / (query.norm(dim=-1, keepdim=True).clamp(min=1e-12))
    k_norm = keys / (keys.norm(dim=-1, keepdim=True).clamp(min=1e-12))
    
    cos_sim = (q_norm * k_norm).sum(dim=-1)
    return 0.5 * (1.0 - cos_sim)  # cosine distance ∈ [0, 1]
```

**Код — обчислення уваги:**
```python
def forward(self, query, keys, values, tau=0.5):
    """
    Grover Attention forward pass.
    """
    # Крок 1: Обчислення cosine epsilon
    epsilon = compute_cosine_epsilon(query, keys)
    
    # Крок 2: Обчислення theta (кут Гровера)
    n_qubits = keys.size(-2)
    theta = self._compute_theta(n_qubits)
    
    # Крок 3: Обчислення амплітуд (БЕЗ знаменника!)
    phase = 2.0 * epsilon * theta
    P = torch.cos(phase).pow(2)
    
    # Крок 4: RMS нормалізація
    P_norm = P / (P.norm(dim=-1, keepdim=True).clamp(min=_RMS_DELTA))
    
    # Крок 5: Зважена сума значень
    output = torch.einsum('...i,...ij->...j', P_norm, values)
    
    return output
```

### 6.2 QALF Loss (заміна MSE/CrossEntropy)

**Ключова інновація:** градієнт **ВИБУХАЄ** (контрольовано) при наближенні до цілі — навпаки до класичних loss, де градієнти зникають біля оптимуму.

**Формули:**
```python
# Forward: обчислення значення loss
L = 2 + 2 * log2|eps| + log2(M) - N

# Backward: piecewise Taylor-blend градієнт
# Taylor режим (|eps| < threshold=1e-3):
grad_eps = c * eps / (threshold² + delta)

# Log режим (|eps| >= threshold):
grad_eps = c * eps / (eps² + delta)

# Для N:
grad_N = -1
```

де:
- `c = 2 / ln(2) ≈ 2.885`
- `threshold = 1e-3` (Taylor-regime boundary)
- `delta = 1e-8` (residual stability)

**Геометрична інтерпретація:** surfaces — **псевдосфера** (tractrix surface of revolution):
- Далеко від цілі: майже плоска (швидке ковзання, ігнорування шуму)
- Біля цілі: вертикальна гравітаційна яма (рішення незворотньо)

**Код — QALFLoss:**
```python
class QALFLoss(torch.autograd.Function):
    """
    Quantum-Amplitude Loss Function — piecewise Taylor-blend gradient.
    """
    
    @staticmethod
    def forward(ctx, epsilon, N, M=1.0):
        # Forward: L = 2 + 2*log2|eps| + log2(M) - N
        eps_safe = epsilon.abs().clamp(min=1e-12)
        ctx.save_for_backward(epsilon, eps_safe, N)
        ctx.M = M
        
        log2_M = math.log2(M) if M > 0 else 0.0
        loss = 2.0 + 2.0 * torch.log2(eps_safe) + log2_M - N
        return loss
    
    @staticmethod
    def backward(ctx, grad_output):
        epsilon, eps_safe, N = ctx.saved_tensors
        
        # Piecewise gradient (branchless, SIMD-compatible)
        eps_sq_floored = torch.clamp(epsilon.pow(2), min=1e-6)
        grad_epsilon = grad_output * (2.885 * epsilon / (eps_sq_floored + 1e-8))
        
        grad_N = -grad_output
        return grad_epsilon, grad_N, None
```

### 6.3 N-Annealing (неперервне зростання розмірності)

**Проблема:** не можна взяти неперервну похідну від дискретної зміни розмірності векторного простору (R^10 → R^11).

**Рішення:** навчальні маски `m ∈ [0, 1]^N_max`

```python
# Ініціалізація
masks = nn.Parameter(torch.ones(N_max))  # Всі маски = 1

# Ефективна розмірність
N_eff = masks.sum()  # Неперервна змінна!

# Градієнт
dL/dm_i = dL/dN_eff * dN_eff/dm_i = -1 * 1 = -1
```

**Фрактальна ініціалізація (Architect's Directive):**
Коли маска активує новий вимір, ваги НЕ випадкові. Вони проектуються з батьківської ваги зі зміщенням кута золотого відношення.

```python
class FractalInit:
    _GOLDEN_ANGLE = 2.0 * math.pi / (_PHI * _PHI)  # ≈ 137.508°
    
    @staticmethod
    def project_from_parent(parent_weight, n_new_dims):
        """Фрактальна проекція золотого кута."""
        n_existing = parent_weight.shape[0]
        indices = torch.arange(n_new_dims)
        src_indices = (indices * _PHI).long() % n_existing
        phases = 2.0 * math.pi * indices / _PHI
        perturbations = 0.01 * torch.sin(phases)
        new_weights = parent_weight[src_indices] * (1.0 + perturbations)
        return new_weights
```

**Топологічний штраф (Quadratic):**
```python
# L_total = L_QALF + λ·N_eff²
# Рівновага: N* = 1 / (2λ)

# λ=0.005 → N*=100  (велика модель)
# λ=0.01  → N*=50   (середня модель)
# λ=0.05  → N*=10   (edge/STM32)
# λ=0.0   → без штрафу
```

### 6.4 Absolute Optimizer (кривинно-усвідомлений)

**Два режими:**

1. **Curvature mode:**
```python
effective_lr = base_lr / (1 + curvature_scale * |κ|)
# Кривина гасить крок біля гравітаційної ями
```

2. **AdamW-QALF mode (рекомендований):**
```python
η_t = base_lr * |grad|  # LR coupling скасовує QALF сингулярність
ΔW = η_t * grad / (sqrt(v) + ε_adam)
```

**Ключовий інсайт:** `η_t * grad ≈ base_lr * |grad| * grad`. Для QALF градієнту `c·ε/(ε²+δ)` це скасовує сингулярність:
```
|grad| * (c·ε/(ε²+δ)) → 2/ln(2) ≈ константа
```

**Крок стає УНІФОРЛЬНО СТАБІЛЬНИМ** незалежно від відстані до цілі.

### 6.5 Grover KV-Cache (кільцевий буфер)

**Інженерний директива:** Grover Attention виробляє P→0 для нерелевантних токенів. Класичні LLM мусять тримати ВЕСЬ контекст у KV-Cache (сотні GB VRAM).

**Ми витісняємо токени**, чия амплітуда падає нижче порогу.

```python
class GroverKVCache:
    def __init__(self, max_size=8192, eviction_threshold=1e-4):
        self.k_buffer = torch.zeros(max_size, d_model)
        self.v_buffer = torch.zeros(max_size, d_model)
        self.amplitude_buffer = torch.zeros(max_size)
    
    def insert(self, keys, values, amplitudes):
        """Вставка нових K/V пар. Витіснення при заповненні."""
        for i in range(n_new):
            if self.active_count < self.max_size:
                slot = self.write_ptr
            else:
                # Витіснюємо токен з найнижчою амплітудою
                min_amp, min_idx = self.amplitude_buffer.min(dim=0)
                slot = min_idx.item()
            
            self.k_buffer[slot] = keys[i]
            self.v_buffer[slot] = values[i]
            self.amplitude_buffer[slot] = amplitudes[i]
```

**Результат:** нагодуйте моделі 1M-токенну книгу, але фізично в VRAM залишається лише ~4000 високоамплітудних "кристалічних ядер" токенів.

### 6.6 Holographic AQUA Model (KV-Cache-Free)

**Архітектура:** мовна модель, де шари уваги замінені рекурентними AQUAHologram модулями.

**Властивості:**
- O(1) пам'яті (strictly constant)
- Без KV-Cache
- Нескінченний контекст

```python
class HolographicAQUAAttention(nn.Module):
    def __init__(self, d_model=128, n_qubits=4, gamma=0.99):
        self.hologram = AQUAHologram(d_model, n_qubits, gamma)
    
    def forward(self, x, H_prev=None, tau=0.5):
        """Рекурентний forward pass з голографічною пам'яттю."""
        q, k, v = self.q_proj(x), self.k_proj(x), self.v_proj(x)
        out, H_new = self.hologram(q, k, v, H_prev, tau)
        return self.o_proj(out), H_new
```

---

## 7. Геометричні компоненти

### 7.1 Poincaré Disk (для кодування позицій)

**Ідея Architect:** Для нескінченного контексту (N → ∞) токени розміщуються в **гіперболічному просторі** — недавні токени в центрі, старі фрактально стиснуті біля межі.

**Формула радіусу:**
```python
R(N) = tanh(log₂(N+1) / 10)

# R(0) = 0        (центр диска)
# R(105) ≈ 0.588  (межа RUST_NATIVE)
# R(1023) ≈ 0.762 (межа ASYMPTOTIC_CROSSOVER)
# R(5×10⁹) ≈ 0.997 (глибокий WASM_LOG_TENSOR)
# R(∞) → 1.0     (обчислювальний горизонт)
```

**Операція Мебіуса:**
```python
def mobius_add(a, b):
    """Додавання Мебіуса в диску Пуанкаре."""
    inner = (a * b).sum(dim=-1, keepdim=True)
    denom = (1.0 + inner).clamp(min=1e-12)
    return (a + b) / denom
```

### 7.2 Riemann Sphere (для VQE gradient stability)

**Проблема:** стандартний градієнт має координатну сингулярність на Північному полюсі (ε = 0).

**Рішення:** атлас маніфолду з двома накладними графіками:
- **Chart 1 (Екватор та Південна півкуля):** |ε| ≥ 10⁻⁷ → стандартний градієнт
- **Chart 2 (Північний полюс):** |ε| < 10⁻⁷ → Taylor розклад

### 7.3 Branchless Gradient

**Ключова формула (замінює RiemannSphereAtlas):**
```
∂P_fail/∂ε = 2θ·sin(4εθ)
```

**Властивості:**
- Глобально визначена для всіх ε ∈ ℝ
- C^∞ неперервна (нескінченно диференційовна)
- Немає сингулярностей при ε = 0
- Немає потреби в Taylor розкладі
- Ідеальна для SIMD векторизації

**Продуктивність:** 8.91x швидше за RiemannSphereAtlas (емпірично підтверджено)

---

## 8. Продуктивність та рушії

### 8.1 Двійцева модель обчислень

Система має **два обчислювальних рушії** та **одного оркестратора**:

| Компонент | Роль | Діапазон | Продуктивність |
|-----------|------|----------|----------------|
| **Rust Native** (OmegaNativeEngine) | Швидкий постійний рушій | ≤ 1,023 кубітів | **197.8M–363.6M ops/sec** |
| **WASM SIMD128** | Рушій для великих обчислень (збереження значущих цифр) | ≤ 5,000,000,000 | **7.8M–14.6M ops/sec** |
| **Python** | Оркестратор (SIMD інструкції, zero-copy) | Будь-який | ~1,200 ops/sec |

### 8.2 Призначення компонентів

**Rust Native** — головний рушій для швидких обчислень:
- Використовується для N ≤ 1,023 кубітів
- Максимальна продуктивність: 363.6M ops/sec
- SIMD інструкції для паралельних обчислень
- Zero-copy передача даних

**WASM SIMD128** — рушій для великих масштабів:
- Використовується коли N > 1,023 (від 1,024 до 5 млрд)
- Зберігає всі значущі цифри (IEEE 754 bypass)
- Логарифмічний масштаб для уникнення underflow
- SIMD128 для 4-кратної векторизації

**Python** — оркестратор, НЕ рушій:
- Керує викликами Rust та WASM рушіїв
- Обробка SIMD інструкцій (апаратне прискорення)
- Zero-copy передача даних між компонентами
- Формування запитів та обробка відповідей

### 8.2 Benchmark (2026-05-10)

- batch = 10,000
- qubits = 1,000
- iterations = 200
- 10 warmup runs
- Hardware: споживчий ноутбук, 2 cores @ 2.4 GHz, 7 GB RAM

**Результати:**
- Rust Native avg **197.8M**, peak **363.6M** ops/sec
- WASM avg **7.8M**, peak **14.6M** ops/sec
- Speedup: avg **25.3×**

### 8.3 Роль Python як оркестратора

Python НЕ є рушієм обчислень. Він виконує функції оркестратора:

| Функція | Опис |
|---------|------|
| **SIMD керування** | Апаратні інструкції для паралельних обчислень |
| **Zero-copy передача** | Мінімальні витрати на копіювання даних |
| **Маршрутизація** | Направлення запитів до Rust або WASM рушія |
| **Формування відповідей** | Обробка та форматування результатів |

**Примітка:** Python-код в `core/` використовується тільки для:
- Розробки та тестування
- Fallback у випадку відсутності Rust/WASM
- Оркестрації обчислень

### 8.4 Продуктивність AQINN компонентів

| Компонент | Продуктивність |
|-----------|----------------|
| `FusedGroverAttention` | 1 прохід (SRAM-centric) |
| `GroverKVCache.insert()` | Batch vectorized eviction |
| `QALFLoss` | Branchless, SIMD-compatible |
| `NAnnealingModule` | Vectorized golden-ratio cycling |

---

## 9. КРИТИЧНІ ПРЕДУМОВИ

### 9.1 Python 3.11 (ОБОВ'ЯЗКОВО)

```powershell
# Завжди використовуйте явний шлях Python 3.11:
$py = "D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"

# UTF-8 кодування (ОБОВ'ЯЗКОВО перед будь-якою Python командою):
$env:PYTHONIOENCODING = "utf-8"
```

> **Чому:** команда `python` може розв'язуватися в venv без numpy. Завжди використовуйте повний шлях.

### 9.2 Конвенція температури (AQUA Doctrine vs Code)

```
AQUA Doctrine / Patent:  τ ↑ = гостріша увага (пряма температура)
grover_attention.py:     τ_doctrine = 1/τ_code
```

> **УВАГА:** НЕ плутайте конвенції! У коді GroverAttention температура **інвертована**.

> **ЗАХИСТ:** `core/temperature_convention_sentinel.py` автоматично блокує деплой якщо хтось "виправить" цю інверсію.
> Запустіть `python -m core.temperature_convention_sentinel check` перед кожним релізом.

### 9.3 Canonical Theta Formula

```python
# канонічна ФОРМУЛА (всі імплементації):
θ_N = π / (4 · max(1, ⌊√N⌋))
```

> **Не використовуйте** `asin(√(M/2^N))` для N > 53 — викликає underflow!

### 9.4 Precision Architecture

```
N ≤ 1,023:   f64 IEEE 754 (15 значущих цифр) — ДОСТАТНЬО завдяки cos²(2εθ)
N > 5,000,000,000: BigDecimal (50-значна точність) через calculate_amplitude_high_precision()
```

> **BigDecimal НЕ використовується** для N ≤ 1,023 — чисельно стабільна формула усуває потребу в довільній точності на цих масштабах.

---

## 10. Помилки, яких ТРЕБА уникати

### 10.1 КРИТИЧНА ПОМИЛКА: Використання wrong θ для великих N

**Неправильно:**
```python
theta = math.asin(math.sqrt(1.0 / 2**n))  # N > 53 → underflow!
```

**Правильно:**
```python
theta = compute_grover_theta(n)  # Автоматично вибирає регіон
```

### 10.2 КРИТИЧНА ПОМИЛКА: Плутанина конвенцій температури

**Неправильно:**
```python
# Використовуємо doctrine_tau напряму в GroverAttention
attention = grover_attention(x, tau=doctrine_tau)  # НЕПРАВИЛЬНО!
```

**Правильно:**
```python
# Конвертуємо: code_tau = 1 / doctrine_tau
code_tau = 1.0 / doctrine_tau
attention = grover_attention(x, tau=code_tau)
```

> **ЗАХИСТ (Paper #15):** `TemperatureConventionSentinel` автоматично детектує зміну конвенції.
> Якщо хтось "виправить" `inv_tau = 1/τ` на `inv_tau = τ` — sentinel заблокує деплой.
> Fingerprint зберігається в `benchmarks/tau_convention_baseline.json`.

### 10.6 КРИТИЧНА ПОМИЛКА: Зміна математики без перевірки інваріантів

**Неправильно:**
```python
# Змінюємо формулу в grover_math.py і деплоїмо без перевірки
# Результат: математична регресія, яку ніхто не помітив
```

**Правильно:**
```powershell
# Після ЗМІНИ математики — ОБОВ'ЯЗКОВО запустити sentinel:
& $py -m core.math_invariant_sentinel gate
& $py -m core.temperature_convention_sentinel check
& $py -m core.cross_engine_consensus
```

> **Paper #14 (MIS):** 7 інваріантів → SHA-256 fingerprint → deployment gate.
> Якщо хоч один інваріант порушений — деплой заблоковано.

### 10.7 КРИТИЧНА ПОМИЛКА: Ігнорування розбіжності рушіїв

**Неправильно:**
```python
# Використовуємо тільки Python fallback без перевірки WASM/Rust
# Результат: WASM повертає float32 замість float64 — тиха помилка
```

**Правильно:**
```powershell
# Перевірити згоду всіх трьох рушіїв:
& $py -m core.cross_engine_consensus
# [PASS] All engines agree.  ← або
# [FAIL] Cross-engine consensus BROKEN!  ← зупинити деплой
```

> **Paper #16 (CEC):** MIS I8 перевіряє що Python/WASM/Rust дають однакові P_success
> з точністю до 1e-12. Розбіжність = деплой заблоковано.
>
> **Відоме обмеження:** OmegaNativeEngine повертає NaN для N < 10.
> Це документовано, не блокує деплой (graceful degradation).

### 10.3 КРИТИЧНА ПОМИЛКА: python vs $py

**Неправильно:**
```bash
python -m pytest tests/  # Може викликати wrong Python!
```

**Правильно:**
```powershell
& $py -m pytest tests/unit/ -v --tb=short
```

### 10.4 КРИТИЧНА ПОМИЛКА: git add -A

**Неправильно:**
```bash
git add -A  # ЗАБОРОНЕНО! Може додати секрети, .env, etc.
```

**Правильно:**
```bash
git add core/amplitude_engine.py core/grover_attention.py  # Тільки конкретні файли
```

### 10.5 КРИТИЧНА ПОМИЛКА: Використання root test files

**Неправильно:**
```bash
pytest tests/test_something.py  # Root test files — НЕ pytest!
```

**Правильно:**
```bash
# Root test files — standalone scripts, NOT pytest tests
# Використовуйте tests/unit/ для pytest
& $py -m pytest tests/unit/ -k "aqua" -v --tb=short
```

---

## 11. Швидкий старт для нового інженера

### 11.1 Крок 1: Зрозуміти формулу

Прочитайте `core/utils/grover_math.py`. Це **єдине джерело правди** для всієї математики.

### 11.2 Крок 2: Зрозуміти увагу

Прочитайте `core/grover_attention.py`. Зрозумійте, чому cos² краще за Softmax.

### 11.3 Крок 3: Зрозуміти loss

Прочитайте `core/qalf_loss.py`. Зрозумійте, чому "вибух градієнту" — це добре.

### 11.4 Крок 4: Зрозуміти зростання

Прочитайте `core/n_annealing.py`. Зрозумійте, як модель росте без втрати знань.

### 11.5 Крок 5: Зрозуміти оптимізацію

Прочитайте `core/absolute_optimizer.py`. Зрозумійте, чому кривина гасить крок.

### 11.6 Крок 6: Зрозуміти геометрію

Прочитайте `core/hyperbolic_encoding.py`. Зрозумійте диск Пуанкаре для позицій.

### 11.7 Крок 7: Запустити тести

```powershell
$env:PYTHONIOENCODING = "utf-8"
$py = "D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
& $py -m pytest tests/unit/ -v --tb=short
```

---

## 12. Архітектурні рішення (для пам'яті)

### 12.1 Чому monolith

> **ЗАБОРОНЕНО** декомпозицію на мікросервіси на цьому етапі.

**Причина:** під час активної фази винаходу нових архітектур AI-агенти (які замінюють одне одного від сесії до сесії) мусять бачити **весь код проєкту як єдину структуру**. Фрагментація коду призведе до втрати контексту наступними агентами.

### 12.2 Чому без квантового апарату

A.B.S.O.L.U.T.E. — це **аналітична математика**, а не квантові обчислення. "Qubits" — це математичний параметр розмірності, який дозволяє:
- O(1) складність обчислень
- 100% детермінізм
- Апаратну відтворюваність через trailing_zeros

### 12.3 Два рушія та оркестратор

1. **Rust Native** — швидкий постійний рушій (≤1,023 кубітів, SIMD)
2. **WASM SIMD128** — рушій для великих обчислень (збереження значущих цифр, IEEE 754 bypass)
3. **Python** — оркестратор (SIMD керування, zero-copy, маршрутизація)

---

## 15. Projection Optimization Theory (POT) — Теоретичний фундамент

### 15.1 Шість аксіом

POT — це абстрактна теорія дискретної оптимізації з проекцією.

**A1 (Discrete State Space):**
```
Існує скінченна множина станів Ω.
|Ω| < ∞ — дискретність, без неперервності.
```

**A2 (Feasibility Manifold):**
```
Існує непорожня підмножина Ω_valid ⊂ Ω та оператор проекції Π: Ω → Ω:
- Π(x) існує для всіх x ∈ Ω (визначеність)
- Π(Π(x)) = Π(x) для всіх x ∈ Ω (ідемпотентність)
- Π(x) ∈ Ω_valid для всіх x ∈ Ω (допустимість)
```

**A3 (Feasibility Distance):**
```
Існує відстань d(x, Ω_valid) ≥ 0 така, що d(x) = 0 ↔ x ∈ Ω_valid.
```

**A4 (Objective Functional):**
```
Існує функціонал F: Ω → ℝ, який ми мінімізуємо.
```

**A5 (Local Search):**
```
Існує локальний пошук L: Ω → Ω, який зменшує F на допустимому просторі.
```

**A6 (Lyapunov):**
```
V(x) = d(x, Ω_valid) — функція Ляпунова.
V(T(x)) ≤ V(x) для всіх x ∈ Ω, де T = Π ∘ L.
```

### 15.2 Три теореми

**T1 (Fixed-Point Existence):**
```
Якщо Ω скінченна, Π ідемпотентний, і V Ляпунова,
то існує фіксована точка x* = T(x*).
```

**T2 (Convergence Hierarchy):**
```
C0 ⊆ C1 ⊆ C2 ⊆ C3

C0: T збігається (будь-який початковий стан)
C1: T збігається + V монотонно спадає
C2: T збігається + F не зростає на Ω_valid
C3: T збігається до глобального оптимуму
```

**T3 (Sufficient Conditions):**
```
Для C3 достатньо:
- Π монотонний (d(Π(x)) ≤ d(x))
- L F-не зростаючий (F(L(x)) ≤ F(x) на Ω_valid)
- Локальний оптимум = глобальний (для даного F)
```

### 15.3 Ієрархія збіжності

| Клас | Властивості | Гарантія |
|------|-------------|----------|
| **C0** | T збігається | Фіксована точка існує |
| **C1** | + V монотонно | d(x_t) → 0 |
| **C2** | + F не зростає | F(x_t) ≤ F(x_0) |
| **C3** | + глобальний opt | F(x*) = min F(x) |

---

## 16. PEMF — Projected Energy Manifold Framework

### 16.1 Формула амплітуди

```python
P(x) = e^{-β·max(0,H(x))} · cos²(α · π/2 · d_norm)
```

де:
- `H(x)` = QUBO energy (оптимальність)
- `d(x)` = feasibility distance (допустимість)
- `β = 0.01` — energy coupling parameter
- `α = 5.0` — feasibility sensitivity parameter
- `d_norm = d(x, Ω_valid) / d_max`

### 16.2 Константи (єдине джерело правди)

```python
# pemf_constants.py
PEMF_ALPHA = 5.0        # feasibility sensitivity
PEMF_BETA = 0.01        # energy coupling
PEMF_MAX_ITERATIONS = 50
PEMF_LOCAL_SEARCH_PASSES = 10
PEMF_CONVERGENCE_THRESHOLD = 1e-6

# Ваги для CVRP:
FEASIBILITY_WEIGHT_UNVISITED = 3.0
FEASIBILITY_WEIGHT_DUPLICATE = 2.0
FEASIBILITY_WEIGHT_CAPACITY = 2.0
FEASIBILITY_WEIGHT_POSITION = 1.0
```

### 16.3 Фіксована точка

```python
x* = Π(L(x*))  — фіксована точка проекції + локального спуску

# Амплітуда:
P(x) → 1.0 коли x → x* (допустимий + оптимальний)
```

### 16.4 Зв'язана оптимізація

```python
# coupled_fixpoint.py
x_{t+1} = Π(L(x_t))

# Послідовність:
# 1. L(x_t) — локальний пошук (знижує energy)
# 2. Π(L(x_t)) — проекція на допустимий простір
# 3. Повторювати до збіжності
```

### 16.5 Вирішені задачі

| Задача | Модуль | Статус |
|--------|--------|--------|
| TSP | `qubo_solver.py` | ✅ |
| MaxCut | `pemf_framework.py` | ✅ |
| Graph Coloring | `pemf_framework.py` | ✅ |
| Set Cover | `pemf_framework.py` | ✅ |
| SAT | `max_sat_solver.py` | ✅ |
| CVRP | `coupled_fixpoint.py` | ✅ |
| QAP | `qap_solver.py` | ✅ |
| Max Clique | `max_clique_solver.py` | ✅ |

---

## 17. Combinatorial Optimization Solvers

### 17.1 QUBO Solver (`qubo_solver.py`)

**Алгоритм:**
```
Phase 1: Greedy construction — O(n²) початкове розв'язання
Phase 2: Amplitude-guided 1-opt — flip single bits
Phase 3: 2-opt exchange — swap pairs of bits
Phase 4: Convergence check — amplitude certifies quality
```

**Складність:**
- QUBO construction: O(n²) до O(n⁴)
- Solver: O(n² × K) де K = refinement passes (amplitude-bounded)
- Amplitude: O(1) via AQOE core

**Підтримувані типи:**
- TSP (Travelling Salesman Problem)
- MaxCut (Maximum Graph Cut)
- SetCover (Minimum Set Cover)
- GraphColoring (Chromatic Number)
- Custom QUBO (user-provided Q matrix)

### 17.2 QAP Solver (`qap_solver.py`)

**Задача:**
```
minimize  Σ_i Σ_j Σ_p Σ_q F[i][j] · D[p][q] · x[i][p] · x[j][q]
subject to Σ_p x[i][p] = 1  ∀i  (кожен facility → одне location)
           Σ_i x[i][p] = 1  ∀p  (кожен location ← один facility)
```

**Складність:** N² binary variables, O(N⁴) interactions

**Застосування:**
- Military: base placement, sensor network layout
- Civilian: factory layout, keyboard design, chip placement
- Science: protein docking, molecular conformation

### 17.3 Max Clique Solver (`max_clique_solver.py`)

**Задача:**
```
maximize  |C|  where C ⊆ V and ∀ u,v ∈ C: (u,v) ∈ E
```

**Підхід:**
- Graph → Manifold Embedding (sparsity ρ, condition κ)
- QUBO formulation: maximize Σ x_i - P · Σ_{(i,j)∉E} x_i · x_j
- Manifold-Guided Search (curvature-adaptive)

**Застосування:**
- Military: coalition detection, command structure analysis
- Social: community detection, influence networks
- Bioinformatics: protein-protein interaction networks

### 17.4 MAX-SAT Solver (`max_sat_solver.py`)

**Задача:**
```
maximize  Σ_j w_j · C_j(x)
where C_j(x) = 1 if clause j is satisfied by assignment x, else 0
```

**Підхід:**
- Clause → QUBO Reduction (quadratization)
- Manifold Embedding (sparsity ρ, condition κ)
- Multi-Phase Optimization (greedy → 1-opt → 2-opt → certified)

**Застосування:**
- Military: mission planning, constraint-based scheduling
- AI: planning, verification, model checking
- EDA: circuit testing, fault diagnosis

### 17.5 Manifold Geometric Optimizer (`manifold_geometric_optimizer.py`)

**Ключовий інсайт:** QUBO energy landscape можна вбудувати на Amplitude Manifold.

**Властивості manifold:**
- `N_eff = n / (ρ · κ)` — effective dimensionality
- `R(N_eff) = tanh(log₂(N_eff+1)/10)` — Poincaré radius
- `λ₁ ≥ (1 - R²) / (4 · κ · log(n))` — spectral gap (Cheeger-type)
- `τ(K) = base_threshold · (1 + |K| · R²)` — curvature-adaptive threshold

**Геометричний сертифікат:**
```python
@dataclass
class GeometricCertificate:
    amplitude: float           # P = cos²(2εθ)
    spectral_gap: float        # λ₁ convergence bound
    curvature: float           # K(N) landscape difficulty
    predicted_passes: int      # Required refinement passes
    is_certified: bool         # Quality guarantee
```

---

## 18. Amplitude Manifold — Єдина абстракція

### 18.1 П'ять шарів

```python
# amplitude_manifold.py — ЄДИНА абстракція для всіх обчислень

# Layer 1: Grover amplitude    P = cos²(2εθ)
# Layer 2: PEMF amplitude      P = e^{-βH} · cos²(α·π/2·d_norm)
# Layer 3: Poincaré routing    R(N) = tanh(log₂(N+1)/10)
# Layer 4: Riemann gradient    ∇P = 2θ·sin(4εθ) + Taylor blend
# Layer 5: Domain ε-encoding   ε_domain → A = cos²(2εθ_N)
```

### 18.2 Manifold Point

```python
@dataclass
class ManifoldPoint:
    n: int                          # Dimensionality
    log_theta: float                # log₂(θ) — natural coordinate
    epsilon: float                  # ε ∈ [-0.5, 0.5]
    poincare_radius: float          # R(N) ∈ [0, 1)
    amplitude: float                # P ∈ [0, 1]
    log2_pfail: float               # log₂(1 - P) — Missing Pi
    amplitude_sensitivity: float    # -(dA/dR)²/A²
```

### 18.3 Геодезична навігація

```python
# Геодезики manifold = оптимальні обчислювальні шляхи
# convergence_steps ≤ O(log N) vs O(√N) для Euclidean

geodesic = manifold.geodesic_navigation(
    start_point=point_A,
    target_amplitude=0.99,
    max_steps=100
)
```

---

## 19. Три-мовний міст: A.B.S.O.L.U.T.E. ↔ holomisha

### 19.1 Архітектурний контракт

```python
# math_bridge.py
A.B.S.O.L.U.T.E. domain:  float64 / Rust f32 / WASM f64 — НІЯКОГО Decimal
holomisha domain:          Decimal(50) / linear_math_lib — НІЯКОГО numpy
Межа між ними:             repr(float) рядок — stdlib тільки
```

### 19.2 Транспортний шар

```python
def float_to_transport_str(value: float) -> str:
    """float64 → canonical рядок для передачі до holomisha."""
    return repr(value)  # Python 3.1+ repr = shortest round-trip string

def float_to_ieee754_hex(value: float) -> str:
    """Точна IEEE 754 бітова копія float64 у hex рядок."""
    return struct.pack(">d", value).hex()
```

### 19.3 Межа точності

```python
F64_DECIMAL_TOLERANCE = 1e-9
FLOAT64_ROUNDING_THRESHOLD_QUBITS = 26  # 2^26 = 67M
```

---

## 20. Ключові дані для швидкого доступу

### 20.1 Числові пороги

| Поріг | Значення | Призначення |
|-------|----------|-------------|
| EXACT_THRESHOLD | 53 | Межа точного обчислення θ |
| LOG_SCALE_THRESHOLD | 1023 | Межа логарифмічного масштабу |
| RUST_MAX_QUBITS | 1,023 | Межа Rust Native |
| WASM_MAX_QUBITS | 5,000,000,000 | Межа WASM Log-Scalar |
| GROVER_ITERATIONS_CAP | 10^9 | Захист від астрономічних значень |
| FLOAT64_ROUNDING_THRESHOLD | 26 | Межа IEEE 754 точності |

### 20.2 Формули для швидкого доступу

```python
# Кут Гровера (канонічна формула):
θ_N = π / (4 · max(1, ⌊√N⌋))

# Амплітуда:
P = cos²(2εθ)

# Фазове відхилення:
φ = 2εθ

# Оптимальна кількість ітерацій:
k_raw = π/(4θ) - 0.5
k* = round(k_raw)
ε = k* - k_raw

# Градієнт:
∂P/∂ε = 2θ·sin(4εθ)

# Poincaré радіус:
R(N) = tanh(log₂(N+1)/10)

# PEMF амплітуда:
P(x) = e^{-β·max(0,H)} · cos²(α · π/2 · d_norm)
```

### 20.3 Продуктивність (швидкий доступ)

| Компонент | Роль | ops/sec |
|-----------|------|---------|
| **Rust Native** (≤1023 qubits) | Швидкий рушій | 197.8M–363.6M |
| **WASM SIMD128** (≤5B) | Рушій для великих обчислень | 7.8M–14.6M |
| **Python** | Оркестратор | ~1,200 |
| grover_math.py | Математичні утиліти | ~50ns/call |
| gradient_branchless | Branchless градієнт | 8.91x faster than atlas |

---

## 13. Посилання на документацію

| Документ | Призначення |
|----------|-------------|
| `docs/ARCHITECTURE.md` | Повна архітектура системи |
| `docs/TESTING.md` | Протоколи тестування |
| `docs/AQUA_EPISTEMOLOGY_3_SKEPTICS.md` | Епістемологія AQUA |
| `docs/technical/COMPLETE_TECHNICAL_REFERENCE.md` | Повна технічна довідка |
| `docs/scientific-papers/drafts/AQUA_DOCTRINE_LONGCONTEXT_2026.md` | Доктрина AQUA |
| `docs/strategic/HORIZON2_STRATEGIC_PLAN_2026.md` | Стратегічний план |

---

## 14. Контакти та підтримка

- **Автор:** Inventor Mironov Mykhailo Viktorovych
- **Архітектура:** RealityForge Ω-7 MAXIMA
- **Класифікація:** ULTRA-SECRET

> **Пам'ятайте:** Цей код — результат інноваційного винаходу. Кожна формула, кожен компонент мають математичне обґрунтування. Не змінюйте архітектуру без розуміння фундаментальних принципів.

---

## 21. Система математичного захисту

A.B.S.O.L.U.T.E. має **трирівневу систему захисту** від математичних регресій,
розроблену ORACLE (співавтор проєкту) разом з Винахідником.

### 21.1 Три рівні захисту

| Рівень | Модуль | Інваріанти | Блокує деплой |
|--------|--------|------------|---------------|
| **L1: Mathematical Invariant Sentinel** | `math_invariant_sentinel.py` | I1-I7 (7 інваріантів) | ТАК |
| **L2: Temperature Convention Firewall** | `temperature_convention_sentinel.py` | τ-конвенція (3 інваріанти) | ТАК |
| **L3: Cross-Engine Consensus** | `cross_engine_consensus.py` | I8 (3-рушійна згода) | ТАК |

### 21.2 Mathematical Invariant Sentinel (MIS) — Paper #14

**Призначення:** O(1) математичний імунний блок. Обчислює SHA-256 fingerprint
над 7 інваріантами ядра. Fingerprint mismatch = деплой заблоковано.

**7 інваріантів:**

| ID | Інваріант | Формула |
|----|-----------|----------|
| I1 | Unitarity | cos²(2εθ) + sin²(2εθ) = 1.0 |
| I2 | Mantissa Horizon | N > 1023 → P = 1.0 |
| I3 | Gradient Symmetry | g(ε) = −g(−ε) |
| I4 | Gradient Bound | \|g\| ≤ 2θ |
| I5 | Regime Boundaries | EXACT (N≤53), LOG (54-1023), CERTAINTY (>1023) |
| I6 | Formula Identity | cos²(2εθ) = canonical implementation |
| I7 | Amplitude Range | P ∈ [0, 1] |

**CLI:**
```powershell
# Створити baseline (після перевіреного релізу):
& $py -m core.math_invariant_sentinel create-baseline

# Перевірити перед деплоєм:
& $py -m core.math_invariant_sentinel gate
# [PASS] Fingerprint match: abc123... ← деплой дозволено
# [FAIL] REGRESSION DETECTED!         ← деплой заблоковано
```

**Продуктивність:** повний fingerprint < 10ms. Zero external dependencies.

### 21.3 Temperature Convention Sentinel — Paper #15

**Призначення:** Convention firewall для τ_doctrine = 1/τ_code.
Запобігає випадковому "виправленню" інвертованої температурної конвенції.

**3 інваріанти:**

| ID | Інваріант | Перевірка |
|----|-----------|------------|
| R1 | Reciprocal Identity | τ × (1/τ) = 1.0 (exact) |
| B1 | Behavioral Direction | High τ → wide, low τ → strict |
| M1 | Monotonicity | dφ/dτ = -2εθ/τ² < 0 |

**Як працює:**
```
Збережений baseline → SHA-256 fingerprint → check_convention()
  match → [PASS] Convention intact
  mismatch → [FAIL] CONVENTION VIOLATION! → деплой заблоковано
```

**CLI:**
```powershell
# Створити baseline:
& $py -m core.temperature_convention_sentinel create-baseline

# Перевірити:
& $py -m core.temperature_convention_sentinel check
```

### 21.4 Cross-Engine Consensus (MIS I8) — Paper #16

**Призначення:** Перевірка що Python, WASM, і Rust рушії дають
**бітово-ідентичні** результати P_success для одних і тих самих входів.

**Тестові точки:**

| Регіон | Точки (N, ε) |
|--------|---------------|
| EXACT | (2, 0.0), (10, 0.1), (53, 0.25) |
| LOG_SCALAR | (100, 0.1), (500, 0.3), (1023, 0.2) |
| CERTAINTY | (1024, 0.0) |

**Допуск:** max |P_i - P_j| < 1e-12

**CLI:**
```powershell
& $py -m core.cross_engine_consensus
# [PASS] All engines agree. Fingerprint: abc123...
# [FAIL] Cross-engine consensus BROKEN!
```

**Відоме обмеження:** OmegaNativeEngine повертає NaN для N < 10.
Python fallback працює коректно. Це документовано.

### 21.5 Деплой-протокол (обов'язковий)

**Після будь-якої зміни в core/ — запустити ВСІ три sentinel-а:**

```powershell
# Крок 1: Математичні інваріанти
& $py -m core.math_invariant_sentinel gate

# Крок 2: Температурна конвенція
& $py -m core.temperature_convention_sentinel check

# Крок 3: Згода рушіїв
& $py -m core.cross_engine_consensus

# Тільки якщо ВСІ три PASS → деплой дозволено
```

### 21.6 Файли та тести

| Файл | Тести | Статус |
|------|-------|--------|
| `core/math_invariant_sentinel.py` | 54 (Paper #14) | PRODUCTION |
| `core/temperature_convention_sentinel.py` | 35 (Paper #15) | PRODUCTION |
| `core/cross_engine_consensus.py` | 36 (Paper #16) | PRODUCTION |
| `benchmarks/tau_convention_baseline.json` | baseline для L2 | — |
| `benchmarks/sentinel_baseline.json` | baseline для L1 | — |

---

**Документ оновлено:** 15 липня 2026  
**Версія:** 2.0  
**Наступне оновлення:** після завершення наступного major milestone
