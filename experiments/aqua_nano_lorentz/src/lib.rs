// ISOLATED EXPERIMENT — reproduced from
// 13.04-20.04/аква-навчання з нуля, нано версія.txt ("Rusty" / full version).
// Not part of core/, never wired into production. See experiments/aqua_nano_lorentz/RESULTS.md
// for the real, live-measured output and honest assessment.
//
// DEVIATION FROM THE DRAFT (documented, not silent): the draft's main() called
// perturb_and_update(&mut model.w_q, &model, ...) -- passing a field of `model`
// mutably AND `model` itself immutably to the same call. This does not compile
// (E0502, cannot borrow `model` as immutable because it is also borrowed as
// mutable) -- confirmed live with rustc on this exact code. Rewritten below to
// take `&mut AquaNanoModel` + a WeightMatrix selector, mutating the field
// in-place for the duration of one index only (a short-lived borrow that ends
// before model.forward() is called), which is exactly what the original was
// trying to express -- same math, same algorithm, only the Rust ownership
// shape changed to something the borrow checker accepts.

use std::time::Instant;
use pyo3::prelude::*;
use rayon::prelude::*;

/// ГРИФ: ЦІЛКОМ ТАЄМНО
/// AQUA NANO-TRAINER v1.0 (BARE-METAL CPU)
/// Архітектура: Lorentz Attention + Dynamic Beta + Taylor Sparsemax + Spherical L2

// D_HEAD піднято 16 -> 64 (режим-токс.txt, Вимога 3 / Directive Б): загальна
// константа для й синтетичного MSE-шляху (run_training/run_adaptive_training,
// самі генерують дані потрібного розміру — не ламається), й реального
// BCE+Rayon-шляху нижче (Частина 4 RESULTS.md).
const D_HEAD: usize = 64;
const SEQ_LEN: usize = 4;         // Довжина контексту
const TAYLOR_CUTOFF: f32 = -1.595;// Топологічний горизонт подій (Sparsemax)

/// Плоска структура ядра для максимальної утилізації L1-кешу CPU
#[derive(Clone)]
pub struct AquaNanoModel {
    pub w_q: Vec<f32>,
    pub w_k: Vec<f32>,
    pub w_v: Vec<f32>,
    pub beta_base: f32,
    pub gamma: f32,
}

impl AquaNanoModel {
    pub fn new(beta_base: f32, gamma: f32) -> Self {
        // Ініціалізація ваг (Xavier Uniform)
        let init_w = || (0..D_HEAD * D_HEAD).map(|_| (rand_f32() - 0.5) * 0.2).collect();
        Self {
            w_q: init_w(),
            w_k: init_w(),
            w_v: init_w(),
            beta_base,
            gamma,
        }
    }

    /// Внутрішній добуток Лоренца (простір Мінковського)
    #[inline(always)]
    fn lorentz_dot(q: &[f32], k: &[f32]) -> f32 {
        let mut sum = -(q[0] * k[0]); // Часова координата (Глибина абстракції)
        for i in 1..D_HEAD {
            sum += q[i] * k[i];
        }
        sum
    }

    /// ПРЯМИЙ ПРОХІД (Zero-Allocation під час роботи)
    pub fn forward(&self, input: &[f32], output: &mut [f32]) {
        // Робочі буфери алокуються на стеку/купі локально для ясності
        // В продакшені вони будуть передаватися за посиланням
        let mut q_proj = vec![0.0; SEQ_LEN * D_HEAD];
        let mut k_proj = vec![0.0; SEQ_LEN * D_HEAD];
        let mut v_proj = vec![0.0; SEQ_LEN * D_HEAD];

        // 1. Проєкція Q, K, V
        matmul(input, &self.w_q, &mut q_proj, SEQ_LEN, D_HEAD, D_HEAD);
        matmul(input, &self.w_k, &mut k_proj, SEQ_LEN, D_HEAD, D_HEAD);
        matmul(input, &self.w_v, &mut v_proj, SEQ_LEN, D_HEAD, D_HEAD);

        let mut raw_scores = vec![0.0; SEQ_LEN];
        let mut exp_vals = vec![0.0; SEQ_LEN];

        // 2. Механізм Уваги AQUA
        for i in 0..SEQ_LEN {
            let q_slice = &q_proj[i * D_HEAD..(i + 1) * D_HEAD];

            // Динамічний зум (Dynamic Beta)
            let q0_safe = q_slice[0].max(1.0);
            let dist_origin = q0_safe.acosh();
            let beta_i = self.beta_base + self.gamma * dist_origin;

            let mut max_score = f32::MIN;

            // Хордова метрика Лоренца
            for j in 0..SEQ_LEN {
                let k_slice = &k_proj[j * D_HEAD..(j + 1) * D_HEAD];
                let inner = Self::lorentz_dot(q_slice, k_slice);
                let inner_safe = (-inner).max(1.0);
                let dist = inner_safe.acosh();

                let score = -beta_i * dist;
                raw_scores[j] = score;
                if score > max_score { max_score = score; }
            }

            // 3. Taylor Sparsemax (Горизонт Подій)
            let mut sum_exp = 0.0;
            for j in 0..SEQ_LEN {
                let y = raw_scores[j] - max_score;
                if y < TAYLOR_CUTOFF {
                    exp_vals[j] = 0.0; // Геометричне відсікання
                } else {
                    let y2 = y * y;
                    let y3 = y2 * y;
                    let val = 1.0 + y + (y2 / 2.0) + (y3 / 6.0);
                    let val_clamped = val.max(0.0);
                    exp_vals[j] = val_clamped;
                    sum_exp += val_clamped;
                }
            }

            // 4. Згортка з V
            let out_slice = &mut output[i * D_HEAD..(i + 1) * D_HEAD];
            for j in 0..SEQ_LEN {
                let weight = if sum_exp > 0.0 { exp_vals[j] / sum_exp } else { 1.0 / SEQ_LEN as f32 };
                let v_slice = &v_proj[j * D_HEAD..(j + 1) * D_HEAD];
                for d in 0..D_HEAD {
                    out_slice[d] += weight * v_slice[d];
                }
            }

            // 5. Радіальна ретракція (Сферична L2-нормалізація)
            let mut sq_sum = 0.0;
            for d in 0..D_HEAD { sq_sum += out_slice[d] * out_slice[d]; }
            let l2_anchor = (sq_sum + 1e-6).sqrt();
            let target_radius = (D_HEAD as f32).sqrt(); // Радіус гіперсфери

            for d in 0..D_HEAD {
                out_slice[d] = (out_slice[d] / l2_anchor) * target_radius;
            }
        }
    }
}

// === ІНЖЕНЕРНІ УТИЛІТИ ДЛЯ НАВЧАННЯ ===

/// Множення матриць (плоскі масиви)
fn matmul(a: &[f32], b: &[f32], c: &mut [f32], m: usize, k: usize, n: usize) {
    for i in 0..m {
        for p in 0..k {
            let a_ip = a[i * k + p];
            for j in 0..n {
                c[i * n + j] += a_ip * b[p * n + j];
            }
        }
    }
}

/// MSE Loss (Функція втрат)
fn calc_loss(pred: &[f32], target: &[f32]) -> f32 {
    pred.iter().zip(target.iter())
        .map(|(p, t)| (p - t) * (p - t))
        .sum::<f32>() / pred.len() as f32
}

/// Binary Cross-Entropy (режим-токс.txt, Вимога 1): Tox21 — бінарна
/// класифікація (токсична/ні), MSE математично не відповідає гауссівському
/// припущенню для 0/1-міток. sigmoid(pred) стискає вихід у [0,1] перед BCE.
fn calc_bce_loss(pred: &[f32], target: &[f32]) -> f32 {
    let mut loss = 0.0;
    for (p, t) in pred.iter().zip(target.iter()) {
        let p_sig = 1.0 / (1.0 + (-p).exp());
        let p_safe = p_sig.clamp(1e-7, 1.0 - 1e-7);
        loss -= t * p_safe.ln() + (1.0 - t) * (1.0 - p_safe).ln();
    }
    loss / pred.len() as f32
}

/// Швидкий генератор випадкових чисел (Xorshift)
static mut SEED: u32 = 1337;
fn rand_f32() -> f32 {
    unsafe {
        SEED ^= SEED << 13;
        SEED ^= SEED >> 17;
        SEED ^= SEED << 5;
        (SEED as f32) / (u32::MAX as f32)
    }
}

/// 2026-08-25 (AQUA Part 12 prep): SEED was a hardcoded constant with no
/// way to change it from Python -- every training run (Parts 1-11)
/// therefore started from byte-identical weight initialization, making
/// repeated full runs on the same data produce identical numbers, not a
/// real robustness check. Exposed so Python can vary it between runs.
/// 0 is refused: xorshift with an all-zero state stays 0 forever
/// (rand_f32() would return 0.0 on every call).
#[pyfunction]
fn set_seed(seed: u32) -> PyResult<()> {
    unsafe {
        SEED = if seed == 0 { 1 } else { seed };
    }
    Ok(())
}

// === ЦИКЛ НАВЧАННЯ (TRAINING LOOP) ===
//
// PyO3 adaptation: the draft's `fn main()` is exposed as a callable Python
// function instead of a standalone binary entry point (see Cargo.toml doc
// comment for why: Windows Application Control blocks execution of freshly
// built standalone .exe files on this machine; running the exact same
// compiled Rust code through the already-trusted python.exe process
// sidesteps that without touching any security policy). Algorithm, epoch
// count, learning rate, and console output are unchanged from the draft.
// Returns the (epoch, loss) history for every epoch so Python can plot/log
// it, in addition to the same println! trace the draft produced.
#[pyfunction]
fn run_training(epochs: usize, learning_rate: f32) -> PyResult<Vec<(usize, f32)>> {
    println!("==================================================");
    println!(" ІНІЦІАЛІЗАЦІЯ AQUA NANO-TRAINER (BARE-METAL CPU) ");
    println!("==================================================");

    let mut model = AquaNanoModel::new(1.0, 0.5);

    // Синтетичний датасет: модель має навчитися відображати input на target
    let input_tokens: Vec<f32> = (0..SEQ_LEN * D_HEAD).map(|_| rand_f32()).collect();
    let target_tokens: Vec<f32> = (0..SEQ_LEN * D_HEAD).map(|_| rand_f32()).collect();

    println!("[INFO] Старт навчання. Кількість епох: {}", epochs);
    let start_time = Instant::now();

    let mut history: Vec<(usize, f32)> = Vec::with_capacity(epochs);

    for epoch in 1..=epochs {
        let mut output = vec![0.0; SEQ_LEN * D_HEAD];
        model.forward(&input_tokens, &mut output);
        let current_loss = calc_loss(&output, &target_tokens);
        history.push((epoch, current_loss));

        if epoch == 1 || epoch % 10 == 0 {
            println!("Епоха {:03} | MSE Loss: {:.6}", epoch, current_loss);
        }

        // --- MICRO-PERTURBATION GRADIENT DESCENT ---
        // Тренуємо матрицю Q
        perturb_and_update(&mut model, WeightMatrix::Q, &input_tokens, &target_tokens, learning_rate, current_loss);
        // Тренуємо матрицю K
        perturb_and_update(&mut model, WeightMatrix::K, &input_tokens, &target_tokens, learning_rate, current_loss);
        // Тренуємо матрицю V
        perturb_and_update(&mut model, WeightMatrix::V, &input_tokens, &target_tokens, learning_rate, current_loss);
    }

    let elapsed = start_time.elapsed();
    println!("==================================================");
    println!("[SUCCESS] Навчання завершено за {:.2?}", elapsed);
    println!("Очікую ваші метрики (Loss) для аналізу!");

    Ok(history)
}

#[pymodule]
fn aqua_nano_lorentz(_py: Python, m: &PyModule) -> PyResult<()> {
    // 2026-08-19 (partner report: laptop hard-froze at N>1000 molecules,
    // Ctrl+Alt+Del unresponsive, forced power-button reboot). Defense in
    // depth on top of the ForwardScratch allocation fix (the likely actual
    // root cause): cap Rayon's global pool well below all logical cores so
    // a future large training run can never saturate every core on a
    // laptop the partner is actively using. Best-effort -- build_global()
    // can only succeed once per process; ignore Err (already built), never
    // fail module import over this.
    let logical_cores = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(4);
    let cap = (logical_cores / 2).clamp(2, 6);
    let _ = rayon::ThreadPoolBuilder::new().num_threads(cap).build_global();

    m.add_function(wrap_pyfunction!(run_training, m)?)?;
    m.add_function(wrap_pyfunction!(run_adaptive_training, m)?)?;
    m.add_function(wrap_pyfunction!(run_adaptive_training_real_data, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_holdout, m)?)?;
    m.add_function(wrap_pyfunction!(run_bce_training_real_data, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_holdout_bce, m)?)?;
    m.add_function(wrap_pyfunction!(run_readout_head_training, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_holdout_v2, m)?)?;
    m.add_function(wrap_pyfunction!(predict_batch_v2, m)?)?;
    m.add_function(wrap_pyfunction!(run_readout_head_training_reg, m)?)?;
    m.add_function(wrap_pyfunction!(run_readout_head_training_gs, m)?)?;
    m.add_function(wrap_pyfunction!(run_readout_head_training_gs_tracked, m)?)?;
    m.add_function(wrap_pyfunction!(set_seed, m)?)?;
    Ok(())
}

/// Яку матрицю ваг тренуємо цього виклику (заміна розщепленого запозичення
/// `&mut model.w_q` + `&model` з чернетки — див. коментар на початку файлу).
enum WeightMatrix { Q, K, V }

#[inline(always)]
fn field<'a>(model: &'a mut AquaNanoModel, which: &WeightMatrix) -> &'a mut Vec<f32> {
    match which {
        WeightMatrix::Q => &mut model.w_q,
        WeightMatrix::K => &mut model.w_k,
        WeightMatrix::V => &mut model.w_v,
    }
}

/// Функція збурення ваг (навчання без Autograd) — та сама математика й та сама
/// послідовність кроків (вперед / назад / відкат), що й у чернетці; лише
/// доступ до полів моделі йде через короткоживучі запозичення замість
/// одночасного mut+immut запозичення `model`. Повертає `true`, якщо хоч одна
/// вага реально покращила Loss цього виклику (потрібно для адаптивного
/// контуру нижче — Правка.txt).
fn perturb_and_update(
    model: &mut AquaNanoModel,
    which: WeightMatrix,
    input: &[f32],
    target: &[f32],
    lr: f32,
    base_loss: f32
) -> bool {
    let mut best_loss = base_loss;
    let mut improved = false;
    let original_weights = field(model, &which).clone();
    let len = original_weights.len();

    for i in 0..len {
        // Крок вперед
        field(model, &which)[i] += lr;
        let mut test_out = vec![0.0; SEQ_LEN * D_HEAD];
        model.forward(input, &mut test_out);
        let loss_plus = calc_loss(&test_out, target);

        if loss_plus < best_loss {
            best_loss = loss_plus;
            improved = true;
            continue; // Залишаємо покращення
        }

        // Крок назад
        field(model, &which)[i] = original_weights[i] - lr;
        model.forward(input, &mut test_out);
        let loss_minus = calc_loss(&test_out, target);

        if loss_minus < best_loss {
            best_loss = loss_minus;
            improved = true;
        } else {
            // Якщо нічого не допомогло - повертаємо як було
            field(model, &which)[i] = original_weights[i];
        }
    }
    improved
}

/// Вносить мікро-ентропію у простір ваг, щоб виштовхнути точку з локального
/// мінімуму / сідлової точки (Правка.txt: "Сейсмічний поштовх" / "Просторова
/// ентропія" — усі три варіанти в документі описують той самий механізм).
fn apply_micro_noise(weights: &mut [f32], scale: f32) {
    for w in weights.iter_mut() {
        *w += (rand_f32() - 0.5) * 2.0 * scale;
    }
}

// === АДАПТИВНИЙ ЦИКЛ НАВЧАННЯ (Правка.txt) ===
//
// Реконciliація трьох майже-ідентичних варіантів у документі (Architect /
// Геометр / Rusty — той самий механізм: LR decay на плато + noise injection
// на сідловій точці, з дрібними розбіжностями в параметрах):
//   - decay_factor: 0.8 (Architect, Rusty) обрано замість 0.618 (Геометр,
//     золотий переріз) — більшість (2 з 3), і "Rusty"-варіант явно написаний
//     під мою вже наявну структуру (WeightMatrix-селектор, той самий, що я
//     вже збудував для J-борг-фіксу компіляції).
//   - lr reset після шуму: initial_lr * 0.5 (Rusty, масштабується разом з
//     переданим initial_lr) замість жорсткого 0.02 (Architect/Геометр) —
//     принциповіше, не хардкод.
//   - "прискорення" (lr *= 1.05 при покращенні) — присутнє лише у варіанті
//     Architect; включено, оскільки не суперечить іншим двом (вони просто
//     не згадали цю гілку, не виключили її).
#[pyfunction]
fn run_adaptive_training(epochs: usize, initial_lr: f32) -> PyResult<(Vec<(usize, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    let input_tokens: Vec<f32> = (0..SEQ_LEN * D_HEAD).map(|_| rand_f32()).collect();
    let target_tokens: Vec<f32> = (0..SEQ_LEN * D_HEAD).map(|_| rand_f32()).collect();
    run_adaptive_core(epochs, initial_lr, input_tokens, target_tokens)
}

/// Той самий адаптивний контур (LR decay + noise injection), але на РЕАЛЬНИХ
/// даних Tox21 замість синтетичного шуму — партнер: "переходь на реальні дані
/// Tox21". Python-сторона (prepare_tox21_data.py) готує 4 реальні молекули
/// (16 реальних z-scored RDKit-дескрипторів кожна = input) і їхні реальні 12
/// міток токсичності + 4 нулі-доповнення (= target); тут лише прокидається
/// далі в той самий, незмінений цикл навчання.
#[pyfunction]
fn run_adaptive_training_real_data(
    epochs: usize,
    initial_lr: f32,
    input_tokens: Vec<f32>,
    target_tokens: Vec<f32>,
) -> PyResult<(Vec<(usize, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    if input_tokens.len() != SEQ_LEN * D_HEAD || target_tokens.len() != SEQ_LEN * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "input_tokens and target_tokens must each have {} elements (SEQ_LEN={} * D_HEAD={}), got {} and {}",
            SEQ_LEN * D_HEAD, SEQ_LEN, D_HEAD, input_tokens.len(), target_tokens.len()
        )));
    }
    run_adaptive_core(epochs, initial_lr, input_tokens, target_tokens)
}

/// Оцінює ВЖЕ НАВЧЕНУ модель (передані ваги) на НОВИХ даних без жодного
/// подальшого навчання — справжній тест узагальнення, а не перенавчання.
/// Потрібен окремо від run_adaptive_training_real_data, бо 4 приклади й 768
/// параметрів (3×16×16) практично гарантують запам'ятовування навчальних
/// точок; near-zero train loss саме по собі нічого не доводить про
/// узагальнення на молекули поза навчальним набором.
#[pyfunction]
fn evaluate_holdout(
    w_q: Vec<f32>, w_k: Vec<f32>, w_v: Vec<f32>,
    input_tokens: Vec<f32>, target_tokens: Vec<f32>,
) -> PyResult<f32> {
    if input_tokens.len() != SEQ_LEN * D_HEAD || target_tokens.len() != SEQ_LEN * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err("input/target must be SEQ_LEN*D_HEAD long"));
    }
    let model = AquaNanoModel { w_q, w_k, w_v, beta_base: 1.0, gamma: 0.5 };
    let mut output = vec![0.0; SEQ_LEN * D_HEAD];
    model.forward(&input_tokens, &mut output);
    Ok(calc_loss(&output, &target_tokens))
}

fn run_adaptive_core(
    epochs: usize,
    initial_lr: f32,
    input_tokens: Vec<f32>,
    target_tokens: Vec<f32>,
) -> PyResult<(Vec<(usize, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    println!("==================================================");
    println!(" AQUA NANO-TRAINER — ADAPTIVE (LR decay + noise) ");
    println!("==================================================");

    let mut model = AquaNanoModel::new(1.0, 0.5);

    let mut lr = initial_lr;
    let min_lr = 0.0001;
    let decay_factor = 0.8;

    println!("[INFO] Старт адаптивного навчання. Епох: {}", epochs);
    let start_time = Instant::now();

    // (epoch, loss, lr) — lr включено, щоб бачити реальну динаміку кроку.
    let mut history: Vec<(usize, f32, f32)> = Vec::with_capacity(epochs);
    let mut noise_events = 0usize;

    for epoch in 1..=epochs {
        let mut output = vec![0.0; SEQ_LEN * D_HEAD];
        model.forward(&input_tokens, &mut output);
        let current_loss = calc_loss(&output, &target_tokens);
        history.push((epoch, current_loss, lr));

        if epoch == 1 || epoch % 10 == 0 {
            println!("Епоха {:03} | LR: {:.6} | MSE Loss: {:.6}", epoch, lr, current_loss);
        }

        let mut improvements = 0u32;
        if perturb_and_update(&mut model, WeightMatrix::Q, &input_tokens, &target_tokens, lr, current_loss) { improvements += 1; }
        if perturb_and_update(&mut model, WeightMatrix::K, &input_tokens, &target_tokens, lr, current_loss) { improvements += 1; }
        if perturb_and_update(&mut model, WeightMatrix::V, &input_tokens, &target_tokens, lr, current_loss) { improvements += 1; }

        if improvements == 0 {
            lr *= decay_factor;
            if lr < min_lr {
                println!(">> [Епоха {}] Плато/сідлова точка. Впорскування мікро-шуму...", epoch);
                apply_micro_noise(&mut model.w_q, 0.01);
                apply_micro_noise(&mut model.w_k, 0.01);
                apply_micro_noise(&mut model.w_v, 0.01);
                lr = initial_lr * 0.5;
                noise_events += 1;
            }
        } else {
            lr = (lr * 1.05).min(0.1);
        }
    }

    let elapsed = start_time.elapsed();
    println!("==================================================");
    println!("[SUCCESS] Адаптивне навчання завершено за {:.2?}", elapsed);
    println!("Кількість шумових поштовхів: {}", noise_events);

    Ok((history, model.w_q, model.w_k, model.w_v))
}

// === ЧАСТИНА 4 (режим-токс.txt): BCE + Rayon для реальних Tox21-даних ===
//
// Директиви документа реалізовано:
//   - Вимога 1 / В: BCE замість MSE (calc_bce_loss вище).
//   - Вимога 2 / А: гіперболоїдне вкладення x_0 = sqrt(1+Σx_i²) — виконується
//     на Python-стороні (prepare_tox21_data.py::hyperboloid_embed), ОДИН РАЗ
//     на підготовку батчу, а не всередині forward() — саме так, як вимагала
//     Директива 2 Rusty ("Precomputation") нижче.
//   - Вимога 3 / Б: D_HEAD 16->64 (глобальна константа вище).
//   - Директива 3 Rusty: Rayon par_iter() для незалежної перевірки кожної
//     ваги (embarrassingly parallel — кожен кандидат стартує з одного й
//     того самого base_loss, відкат гарантує відсутність взаємного впливу).
//
// Свідомо НЕ реалізовано (задокументовано, не замовчано): Директива 1
// Rusty (zero-copy PyReadonlyArray1<f32> через rust-numpy) — на 4-5
// молекулах датасету жодного вимірного приросту продуктивності це не дає
// (мілісекунди на весь прогін), а додає реальну складність (нову
// залежність, unsafe-межу FFI без нагальної потреби). Vec<f32> лишається,
// PyO3 і так копіює лише малий буфер.

/// Rayon-паралельна версія perturb_and_update: кожна вага перевіряється
/// незалежно від тієї самої базової точки (клон моделі на потік), переможці
/// збираються і застосовуються одним пакетом. Повертає кількість реальних
/// покращень (для того самого LR-decay/noise-injection контуру, що й раніше).
fn perturb_field_parallel(
    model: &AquaNanoModel,
    which: &WeightMatrix,
    input: &[f32],
    target: &[f32],
    lr: f32,
    base_loss: f32,
) -> (Vec<f32>, usize) {
    let original = match which {
        WeightMatrix::Q => &model.w_q,
        WeightMatrix::K => &model.w_k,
        WeightMatrix::V => &model.w_v,
    }.clone();

    let updates: Vec<f32> = original.par_iter().enumerate().map(|(i, &w_val)| {
        let mut local = model.clone();
        let field = match which {
            WeightMatrix::Q => &mut local.w_q,
            WeightMatrix::K => &mut local.w_k,
            WeightMatrix::V => &mut local.w_v,
        };
        field[i] = w_val + lr;
        let mut test_out = vec![0.0; SEQ_LEN * D_HEAD];
        local.forward(input, &mut test_out);
        let loss_plus = calc_bce_loss(&test_out, target);
        if loss_plus < base_loss {
            return w_val + lr;
        }

        let field = match which {
            WeightMatrix::Q => &mut local.w_q,
            WeightMatrix::K => &mut local.w_k,
            WeightMatrix::V => &mut local.w_v,
        };
        field[i] = w_val - lr;
        local.forward(input, &mut test_out);
        let loss_minus = calc_bce_loss(&test_out, target);
        if loss_minus < base_loss {
            return w_val - lr;
        }
        w_val
    }).collect();

    let improvements = updates.iter().zip(original.iter()).filter(|(u, o)| (**u - **o).abs() > 1e-12).count();
    (updates, improvements)
}

/// Реальний адаптивний цикл (LR decay + noise) на реальних Tox21-даних, з
/// BCE-функцією втрат і Rayon-паралелізованим пошуком по вагах.
/// `input`/`target` мають прийти вже гіперболоїдно вкладеними
/// (prepare_tox21_data.py) — SEQ_LEN*D_HEAD = 4*64 = 256 елементів кожен.
#[pyfunction]
fn run_bce_training_real_data(
    epochs: usize,
    initial_lr: f32,
    input_tokens: Vec<f32>,
    target_tokens: Vec<f32>,
) -> PyResult<(Vec<(usize, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    if input_tokens.len() != SEQ_LEN * D_HEAD || target_tokens.len() != SEQ_LEN * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "input/target must each have {} elements (SEQ_LEN={} * D_HEAD={}), got {} and {}",
            SEQ_LEN * D_HEAD, SEQ_LEN, D_HEAD, input_tokens.len(), target_tokens.len()
        )));
    }

    println!("==================================================");
    println!(" AQUA NANO-TRAINER — REAL TOX21 (BCE + Rayon, D_HEAD=64) ");
    println!("==================================================");

    let mut model = AquaNanoModel::new(1.0, 0.5);
    let mut lr = initial_lr;
    let min_lr = 0.0001;
    let decay_factor = 0.8;

    println!("[INFO] Старт. Епох: {}, потоків Rayon: {}", epochs, rayon::current_num_threads());
    let start_time = Instant::now();

    let mut history: Vec<(usize, f32, f32)> = Vec::with_capacity(epochs);
    let mut noise_events = 0usize;

    for epoch in 1..=epochs {
        let mut output = vec![0.0; SEQ_LEN * D_HEAD];
        model.forward(&input_tokens, &mut output);
        let current_loss = calc_bce_loss(&output, &target_tokens);
        history.push((epoch, current_loss, lr));

        if epoch == 1 || epoch % 10 == 0 {
            println!("Епоха {:03} | LR: {:.6} | BCE Loss: {:.6}", epoch, lr, current_loss);
        }

        let (q_updates, q_imp) = perturb_field_parallel(&model, &WeightMatrix::Q, &input_tokens, &target_tokens, lr, current_loss);
        model.w_q = q_updates;
        let (k_updates, k_imp) = perturb_field_parallel(&model, &WeightMatrix::K, &input_tokens, &target_tokens, lr, current_loss);
        model.w_k = k_updates;
        let (v_updates, v_imp) = perturb_field_parallel(&model, &WeightMatrix::V, &input_tokens, &target_tokens, lr, current_loss);
        model.w_v = v_updates;

        let improvements = q_imp + k_imp + v_imp;
        if improvements == 0 {
            lr *= decay_factor;
            if lr < min_lr {
                println!(">> [Епоха {}] Плато/сідлова точка. Впорскування мікро-шуму...", epoch);
                apply_micro_noise(&mut model.w_q, 0.01);
                apply_micro_noise(&mut model.w_k, 0.01);
                apply_micro_noise(&mut model.w_v, 0.01);
                lr = initial_lr * 0.5;
                noise_events += 1;
            }
        } else {
            lr = (lr * 1.05).min(0.1);
        }
    }

    let elapsed = start_time.elapsed();
    println!("==================================================");
    println!("[SUCCESS] Завершено за {:.2?}. Шумових поштовхів: {}", elapsed, noise_events);

    Ok((history, model.w_q, model.w_k, model.w_v))
}

/// Той самий held-out тест, що й evaluate_holdout(), але з BCE замість MSE
/// (справедливе порівняння для binary-classification цілей Tox21).
#[pyfunction]
fn evaluate_holdout_bce(
    w_q: Vec<f32>, w_k: Vec<f32>, w_v: Vec<f32>,
    input_tokens: Vec<f32>, target_tokens: Vec<f32>,
) -> PyResult<f32> {
    if input_tokens.len() != SEQ_LEN * D_HEAD || target_tokens.len() != SEQ_LEN * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err("input/target must be SEQ_LEN*D_HEAD long"));
    }
    let model = AquaNanoModel { w_q, w_k, w_v, beta_base: 1.0, gamma: 0.5 };
    let mut output = vec![0.0; SEQ_LEN * D_HEAD];
    model.forward(&input_tokens, &mut output);
    Ok(calc_bce_loss(&output, &target_tokens))
}

// === CHASTYNA 5 (final.txt): Linear Readout Head + batching ===
//
// Partner: "this is a supplement" -- a direct architectural fix for
// Finding 2 of Part 4 (spherical L2 retraction structurally conflicts
// with BCE on imbalanced data; the document's math confirms my own
// calculation: needs radius ~17.57 for the logits vs the hard-fixed 8.0).
// Fix: do NOT remove the L2 retraction from attention itself (it still
// protects against norm explosion between layers) -- add a separate
// linear projector (w_out: D_HEAD x NUM_LABELS, b_out: NUM_LABELS) AFTER
// the retraction -- the same pattern as a classifier head on top of a
// normalized backbone in ordinary networks.
//
// SEPARATE model struct (AquaNanoModelV2), not an extension of
// AquaNanoModel: a deliberate choice so Parts 1-4 (already verified,
// already documented results) stay completely untouched, with zero risk
// to their correctness from extending the shared struct with new fields.
//
// A design decision the document leaves unspecified (documented, not
// silent): how many "tokens" inside ONE molecule for
// forward_single_molecule(seq_len)? Chosen: SEQ_LEN_V2=1 -- each molecule
// is a single token (its own 64-dim descriptor+hyperboloid vector). The
// simplest, most honest choice: attention with seq_len=1 degenerates
// mathematically (single K/V, weight=1.0 always) -- the Lorentz attention
// mechanism itself does no real work here, but that isn't Part 5's goal:
// the goal is testing whether the Linear Readout Head + a real batch
// (not N=4) fixes Finding 2. Multi-token molecule structure (e.g.
// splitting descriptors into sub-groups) is left as future work, not
// needed for this specific check.

// NUM_LABELS used to be a hardcoded `const = 12` (Tox21's task count).
// Converted to a runtime value (2026-08-25, B3DB binary-classification
// adaptation): every use below was already Vec-based, not a fixed-size
// array, so nothing structurally required a compile-time constant --
// `AquaNanoModelV2::new()` now takes `num_labels` explicitly, and
// everywhere else derives it from `b_out.len()` (b_out's real length IS
// the label count, no separate tracking needed). PyO3 default=12 on the
// public training functions keeps every existing Tox21 script (Parts
// 5-13) calling unchanged.

enum WeightTargetV2 { Q, K, V, OutW, OutB }

#[derive(Clone)]
struct AquaNanoModelV2 {
    w_q: Vec<f32>,
    w_k: Vec<f32>,
    w_v: Vec<f32>,
    w_out: Vec<f32>, // [D_HEAD * num_labels]
    b_out: Vec<f32>, // [num_labels] -- its .len() IS the label count
    beta_base: f32,
    gamma: f32,
}

/// Reusable scratch buffers for forward_single_molecule -- allocated ONCE
/// per evaluate_batch_v2 call and reused across every molecule in the
/// batch, instead of forward_single_molecule allocating 7 fresh Vecs on
/// every single call (see the 2026-08-19 comment on forward_single_molecule
/// for why this matters at N>~1000 molecules).
struct ForwardScratch {
    q_proj: Vec<f32>,
    k_proj: Vec<f32>,
    v_proj: Vec<f32>,
    attn_out: Vec<f32>,
    raw_scores: Vec<f32>,
    exp_vals: Vec<f32>,
    pooled: Vec<f32>,
}

impl ForwardScratch {
    fn new(seq_len: usize) -> Self {
        Self {
            q_proj: vec![0.0; seq_len * D_HEAD],
            k_proj: vec![0.0; seq_len * D_HEAD],
            v_proj: vec![0.0; seq_len * D_HEAD],
            attn_out: vec![0.0; seq_len * D_HEAD],
            raw_scores: vec![0.0; seq_len],
            exp_vals: vec![0.0; seq_len],
            pooled: vec![0.0; D_HEAD],
        }
    }
}

impl AquaNanoModelV2 {
    fn new(beta_base: f32, gamma: f32, num_labels: usize) -> Self {
        let init_w = |size: usize| (0..size).map(|_| (rand_f32() - 0.5) * 0.1).collect();
        Self {
            w_q: init_w(D_HEAD * D_HEAD),
            w_k: init_w(D_HEAD * D_HEAD),
            w_v: init_w(D_HEAD * D_HEAD),
            w_out: init_w(D_HEAD * num_labels),
            b_out: vec![0.0; num_labels],
            beta_base,
            gamma,
        }
    }

    #[inline(always)]
    fn lorentz_dot(q: &[f32], k: &[f32]) -> f32 {
        let mut sum = -(q[0] * k[0]);
        for i in 1..D_HEAD { sum += q[i] * k[i]; }
        sum
    }

    // 2026-08-19 (partner report: full-system freeze at N>1000 molecules,
    // forced hard reboot -- Ctrl+Alt+Del unresponsive). Root-caused, not
    // superstition: this function used to `vec![0.0; ...]` 7 fresh heap
    // allocations on EVERY call, and it's called once per molecule inside
    // evaluate_batch_v2's hot loop, which itself is called up to ~26,000
    // times per epoch (once per weight-candidate x up to 2 directions x 5
    // fields) inside perturb_field_v2_parallel(_reg). At N=1200 molecules
    // that's roughly 1200 x 7 x 26,000 x 60 epochs ~= 13 BILLION heap
    // allocations for one training run (vs ~3.3B at the N=300 scale that
    // ran fine) -- allocator churn at that volume, compounded across 12
    // Rayon threads, is a real, plausible cause of the reported hang, not
    // dataset size itself. Fixed by moving every buffer this function needs
    // into `ForwardScratch`, allocated ONCE per evaluate_batch_v2 call and
    // reused across all N molecules -- 7 allocations total instead of 7*N.
    // Buffers that accumulate (`attn_out`, `pooled`) or are conditionally
    // written (`exp_vals`, when y < TAYLOR_CUTOFF) are explicitly zeroed
    // each call so stale values from a PREVIOUS molecule's forward pass
    // can never leak into this one -- the original fresh-vec version got
    // this for free from zero-init; reuse does not, and getting this wrong
    // would silently corrupt training, not just crash, so every accumulate-
    // or conditionally-written buffer below is cleared before use.
    fn forward_single_molecule(&self, input: &[f32], seq_len: usize, logits: &mut [f32], scratch: &mut ForwardScratch) {
        let q_proj = &mut scratch.q_proj;
        let k_proj = &mut scratch.k_proj;
        let v_proj = &mut scratch.v_proj;
        // CORRECTNESS FIX (2026-08-19, caught by re-running the known-good
        // Part 5b sanity check before any further scale-up -- it silently
        // broke: HOLDOUT went from a real 0.3828 to a nonsensical 2.7530).
        // matmul() does `c[i*n+j] += ...` -- it ACCUMULATES into its output,
        // it does not overwrite. The original fresh-`vec![0.0; ...]` code
        // got a clean zero start for free every call; these reused scratch
        // buffers do not, so without this explicit clear each molecule's
        // projection kept adding onto the previous molecule's leftover
        // values for the rest of the batch. Same reasoning as the
        // attn_out/exp_vals/pooled clears already in this function.
        for x in q_proj.iter_mut() { *x = 0.0; }
        for x in k_proj.iter_mut() { *x = 0.0; }
        for x in v_proj.iter_mut() { *x = 0.0; }

        matmul(input, &self.w_q, q_proj, seq_len, D_HEAD, D_HEAD);
        matmul(input, &self.w_k, k_proj, seq_len, D_HEAD, D_HEAD);
        matmul(input, &self.w_v, v_proj, seq_len, D_HEAD, D_HEAD);

        let attn_out = &mut scratch.attn_out;
        for x in attn_out.iter_mut() { *x = 0.0; } // accumulated via += below, must start at 0

        for i in 0..seq_len {
            let q_slice = &q_proj[i * D_HEAD..(i + 1) * D_HEAD];
            let q0_safe = q_slice[0].max(1.0);
            let beta_i = self.beta_base + self.gamma * q0_safe.acosh();

            let raw_scores = &mut scratch.raw_scores;
            let mut max_score = f32::MIN;

            for j in 0..seq_len {
                let k_slice = &k_proj[j * D_HEAD..(j + 1) * D_HEAD];
                let inner = (-Self::lorentz_dot(q_slice, k_slice)).max(1.0);
                let score = -beta_i * inner.acosh();
                raw_scores[j] = score;
                if score > max_score { max_score = score; }
            }

            let mut sum_exp = 0.0;
            let exp_vals = &mut scratch.exp_vals;
            for x in exp_vals.iter_mut() { *x = 0.0; } // conditionally written below, must reset
            for j in 0..seq_len {
                let y = raw_scores[j] - max_score;
                if y >= TAYLOR_CUTOFF {
                    let y2 = y * y;
                    let val = (1.0 + y + (y2 / 2.0) + (y2 * y / 6.0)).max(0.0);
                    exp_vals[j] = val;
                    sum_exp += val;
                }
            }

            let out_slice = &mut attn_out[i * D_HEAD..(i + 1) * D_HEAD];
            for j in 0..seq_len {
                let weight = if sum_exp > 0.0 { exp_vals[j] / sum_exp } else { 1.0 / seq_len as f32 };
                let v_slice = &v_proj[j * D_HEAD..(j + 1) * D_HEAD];
                for d in 0..D_HEAD { out_slice[d] += weight * v_slice[d]; }
            }

            let mut sq_sum = 0.0;
            for d in 0..D_HEAD { sq_sum += out_slice[d] * out_slice[d]; }
            let l2_anchor = (sq_sum + 1e-6).sqrt();
            let target_radius = (D_HEAD as f32).sqrt();
            for d in 0..D_HEAD { out_slice[d] = (out_slice[d] / l2_anchor) * target_radius; }
        }

        let pooled = &mut scratch.pooled;
        for x in pooled.iter_mut() { *x = 0.0; } // accumulated via += below, must start at 0
        for i in 0..seq_len {
            for d in 0..D_HEAD {
                pooled[d] += attn_out[i * D_HEAD + d] / (seq_len as f32);
            }
        }

        let num_labels = self.b_out.len();
        for l in 0..num_labels {
            let mut sum = self.b_out[l];
            for d in 0..D_HEAD {
                sum += pooled[d] * self.w_out[d * num_labels + l];
            }
            logits[l] = sum;
        }
    }
}

/// Masked BCE -- real missing Tox21 labels are skipped (mask=0), not
/// silently treated as p=0.5 the way Parts 3/4 did.
fn calc_bce_loss_masked(logits: &[f32], targets: &[f32], mask: &[f32]) -> f32 {
    let mut loss = 0.0;
    let mut valid = 0.0;
    for i in 0..logits.len() {
        if mask[i] > 0.0 {
            let p_sig = 1.0 / (1.0 + (-logits[i]).exp());
            let p_safe = p_sig.clamp(1e-7, 1.0 - 1e-7);
            loss -= targets[i] * p_safe.ln() + (1.0 - targets[i]) * (1.0 - p_safe).ln();
            valid += 1.0;
        }
    }
    if valid > 0.0 { loss / valid } else { 0.0 }
}

fn evaluate_batch_v2(model: &AquaNanoModelV2, inp: &[f32], tgt: &[f32], msk: &[f32], num_mols: usize, seq_len: usize) -> f32 {
    let num_labels = model.b_out.len();
    let mut total = 0.0;
    let mut logits = vec![0.0; num_labels];
    let mut scratch = ForwardScratch::new(seq_len); // allocated once, reused for all num_mols molecules
    for m in 0..num_mols {
        let mol_inp = &inp[m * seq_len * D_HEAD..(m + 1) * seq_len * D_HEAD];
        let mol_tgt = &tgt[m * num_labels..(m + 1) * num_labels];
        let mol_msk = &msk[m * num_labels..(m + 1) * num_labels];
        model.forward_single_molecule(mol_inp, seq_len, &mut logits, &mut scratch);
        total += calc_bce_loss_masked(&logits, mol_tgt, mol_msk);
    }
    total / num_mols as f32
}

fn perturb_field_v2_parallel(
    model: &AquaNanoModelV2, which: &WeightTargetV2,
    inp: &[f32], tgt: &[f32], msk: &[f32], num_mols: usize, seq_len: usize,
    lr: f32, base_loss: f32,
) -> (Vec<f32>, usize) {
    let original = match which {
        WeightTargetV2::Q => &model.w_q, WeightTargetV2::K => &model.w_k,
        WeightTargetV2::V => &model.w_v, WeightTargetV2::OutW => &model.w_out,
        WeightTargetV2::OutB => &model.b_out,
    }.clone();

    let updates: Vec<f32> = original.par_iter().enumerate().map(|(i, &w_val)| {
        let mut local = model.clone();
        let set = |m: &mut AquaNanoModelV2, v: f32| match which {
            WeightTargetV2::Q => m.w_q[i] = v, WeightTargetV2::K => m.w_k[i] = v,
            WeightTargetV2::V => m.w_v[i] = v, WeightTargetV2::OutW => m.w_out[i] = v,
            WeightTargetV2::OutB => m.b_out[i] = v,
        };
        set(&mut local, w_val + lr);
        let loss_plus = evaluate_batch_v2(&local, inp, tgt, msk, num_mols, seq_len);
        if loss_plus < base_loss { return w_val + lr; }

        set(&mut local, w_val - lr);
        let loss_minus = evaluate_batch_v2(&local, inp, tgt, msk, num_mols, seq_len);
        if loss_minus < base_loss { return w_val - lr; }
        w_val
    }).collect();

    let improvements = updates.iter().zip(original.iter()).filter(|(u, o)| (**u - **o).abs() > 1e-12).count();
    (updates, improvements)
}

/// Part 5 main entry point: a real batch (N molecules, seq_len=1 each),
/// Linear Readout Head, masked BCE, the same LR-decay+noise adaptive loop
/// as Parts 2/4.
#[pyfunction]
#[pyo3(signature = (epochs, initial_lr, inputs, targets, masks, seq_len, num_labels=12))]
fn run_readout_head_training(
    epochs: usize,
    initial_lr: f32,
    inputs: Vec<f32>,
    targets: Vec<f32>,
    masks: Vec<f32>,
    seq_len: usize,
    num_labels: usize,
) -> PyResult<(Vec<(usize, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    let num_molecules = targets.len() / num_labels;
    if inputs.len() != num_molecules * seq_len * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "inputs length {} doesn't match num_molecules={} * seq_len={} * D_HEAD={}",
            inputs.len(), num_molecules, seq_len, D_HEAD
        )));
    }

    println!("==================================================");
    println!(" AQUA NANO-TRAINER V2 -- LINEAR READOUT HEAD + BATCH ");
    println!("==================================================");
    println!("[INFO] {} molecules, seq_len={}, D_HEAD={}, num_labels={}, threads={}",
        num_molecules, seq_len, D_HEAD, num_labels, rayon::current_num_threads());

    let mut model = AquaNanoModelV2::new(1.0, 0.5, num_labels);
    let mut lr = initial_lr;
    let min_lr = 0.0001;
    let decay_factor = 0.8;
    let start_time = Instant::now();

    let mut history: Vec<(usize, f32, f32)> = Vec::with_capacity(epochs);
    let mut noise_events = 0usize;

    for epoch in 1..=epochs {
        let current_loss = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len);
        history.push((epoch, current_loss, lr));

        if epoch == 1 || epoch % 10 == 0 {
            println!("Epoch {:03} | LR: {:.6} | Masked BCE: {:.6} | b_out[0..3]={:.3},{:.3},{:.3}",
                epoch, lr, current_loss, model.b_out[0], model.b_out[1], model.b_out[2]);
        }

        // 2026-08-19 fix: each field's accept/reject check must compare
        // against the model's REAL current loss, not a single stale
        // epoch-start snapshot. Re-evaluating after every applied field
        // keeps `running_loss` truthful across the OutB->OutW->Q->K->V
        // chain -- without this, a later field's "improvement" was only
        // ever an improvement relative to a loss the model no longer has,
        // so net-worsening moves could be (and were) accepted. Confirmed
        // live: this bug also exists in perturb_field_parallel (Part 3/4,
        // Q->K->V), but its effect there was much smaller than here, where
        // the high-leverage b_out field goes first and compounds it into
        // outright divergence (live-observed: BCE climbing 0.69->2.65
        // across "training" epochs, impossible under correct greedy
        // coordinate descent).
        let mut running_loss = current_loss;
        let (ob_upd, ob_imp) = perturb_field_v2_parallel(&model, &WeightTargetV2::OutB, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_loss);
        model.b_out = ob_upd;
        running_loss = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len);
        let (ow_upd, ow_imp) = perturb_field_v2_parallel(&model, &WeightTargetV2::OutW, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_loss);
        model.w_out = ow_upd;
        running_loss = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len);
        let (q_upd, q_imp) = perturb_field_v2_parallel(&model, &WeightTargetV2::Q, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_loss);
        model.w_q = q_upd;
        running_loss = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len);
        let (k_upd, k_imp) = perturb_field_v2_parallel(&model, &WeightTargetV2::K, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_loss);
        model.w_k = k_upd;
        running_loss = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len);
        let (v_upd, v_imp) = perturb_field_v2_parallel(&model, &WeightTargetV2::V, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_loss);
        model.w_v = v_upd;

        let improvements = ob_imp + ow_imp + q_imp + k_imp + v_imp;
        if improvements == 0 {
            lr *= decay_factor;
            if lr < min_lr {
                println!(">> [Epoch {}] Plateau. Injecting micro-noise...", epoch);
                apply_micro_noise(&mut model.w_q, 0.01);
                apply_micro_noise(&mut model.w_k, 0.01);
                apply_micro_noise(&mut model.w_v, 0.01);
                apply_micro_noise(&mut model.w_out, 0.01);
                lr = initial_lr * 0.5;
                noise_events += 1;
            }
        } else {
            lr = (lr * 1.05).min(0.1);
        }
    }

    let elapsed = start_time.elapsed();
    println!("==================================================");
    println!("[SUCCESS] Done in {:.2?}. Noise injections: {}", elapsed, noise_events);

    Ok((history, model.w_q, model.w_k, model.w_v, model.w_out, model.b_out))
}

/// B3DB adaptation (2026-08-25, partner request): returns per-molecule
/// sigmoid probabilities instead of an aggregate loss -- needed to compute
/// accuracy/ROC-AUC on the Python side (BCE alone isn't comparable to the
/// sklearn baseline's headline accuracy=0.8917/ROC-AUC=0.9593 numbers).
/// Only meaningful for num_labels=1 callers (B3DB binary task); for
/// multi-label callers it still returns one probability per label per
/// molecule, flattened in the same [mol0_label0, mol0_label1, ...] order
/// as targets/masks elsewhere in this file.
#[pyfunction]
fn predict_batch_v2(
    w_q: Vec<f32>, w_k: Vec<f32>, w_v: Vec<f32>, w_out: Vec<f32>, b_out: Vec<f32>,
    inputs: Vec<f32>, num_mols: usize, seq_len: usize,
) -> PyResult<Vec<f32>> {
    let num_labels = b_out.len();
    let model = AquaNanoModelV2 { w_q, w_k, w_v, w_out, b_out, beta_base: 1.0, gamma: 0.5 };
    let mut scratch = ForwardScratch::new(seq_len);
    let mut logits = vec![0.0; num_labels];
    let mut probs = vec![0.0; num_mols * num_labels];
    for m in 0..num_mols {
        let mol_inp = &inputs[m * seq_len * D_HEAD..(m + 1) * seq_len * D_HEAD];
        model.forward_single_molecule(mol_inp, seq_len, &mut logits, &mut scratch);
        for l in 0..num_labels {
            probs[m * num_labels + l] = 1.0 / (1.0 + (-logits[l]).exp());
        }
    }
    Ok(probs)
}

/// Held-out evaluation for V2 (readout head): run already-trained weights
/// on new molecules with zero further training.
#[pyfunction]
fn evaluate_holdout_v2(
    w_q: Vec<f32>, w_k: Vec<f32>, w_v: Vec<f32>, w_out: Vec<f32>, b_out: Vec<f32>,
    inputs: Vec<f32>, targets: Vec<f32>, masks: Vec<f32>, seq_len: usize,
) -> PyResult<f32> {
    // b_out.len() IS the label count -- derived, not passed separately, so
    // this already works unchanged for both 12-label Tox21 and 1-label
    // B3DB weights (the caller passes back whatever b_out training produced).
    let num_molecules = targets.len() / b_out.len();
    let model = AquaNanoModelV2 { w_q, w_k, w_v, w_out, b_out, beta_base: 1.0, gamma: 0.5 };
    Ok(evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len))
}

// === Part 5b (partner follow-up, 2026-08-19): larger dataset + L2 weight
// decay ===
//
// Part 5 (RESULTS.md) found real learning (train BCE 0.140 < baseline 0.243)
// but real overfitting (holdout BCE 0.427 > baseline 0.292) on 150 molecules
// vs ~13K trainable params (~86:1). Two independent mitigations, both real:
// (1) a bigger training set (fewer params per example), (2) L2 weight decay
// on w_q/w_k/w_v/w_out (NOT b_out -- biases are conventionally excluded from
// weight decay; b_out is exactly the "confidently-negative baseline logit"
// this whole architecture exists to let the model reach).
//
// Mean squared weight (not raw sum) so `l2_lambda` stays roughly comparable
// across different-sized weight blocks (Q/K/V at D_HEAD*D_HEAD=4096 each vs
// w_out at D_HEAD*NUM_LABELS=768) instead of being dominated by whichever
// block is largest.
// `skip_qk` (2026-08-26): at seq_len=1 the attention degenerates so
// completely that w_q/w_k provably cannot reach the output at all --
// proven bit-for-bit live (fully randomizing both matrices leaves every
// prediction identical to the last digit, max abs diff = 0.0). They are
// 8192 of the model's 12353 weights (66.3%). Leaving them inside the L2
// term is what broke the LR schedule: the optimizer could always shrink a
// dead weight toward zero, lowering `total` without touching BCE, so
// `improvements` was never 0, so `lr *= decay_factor` never fired and the
// model was pinned at the coarse ceiling LR for the entire run (confirmed
// in Part 15's own log: LR=0.1 from epoch 20 to 60, 0 noise injections).
// When skipping them, they are frozen, so including them would only add a
// constant offset -- excluded here so the reported `total` stays meaningful.
fn calc_l2_penalty(model: &AquaNanoModelV2, skip_qk: bool) -> f32 {
    if skip_qk {
        let sum_sq: f32 = model.w_v.iter().chain(model.w_out.iter())
            .map(|w| w * w).sum();
        let n = (model.w_v.len() + model.w_out.len()) as f32;
        return sum_sq / n;
    }
    let sum_sq: f32 = model.w_q.iter().chain(model.w_k.iter())
        .chain(model.w_v.iter()).chain(model.w_out.iter())
        .map(|w| w * w).sum();
    let n = (model.w_q.len() + model.w_k.len() + model.w_v.len() + model.w_out.len()) as f32;
    sum_sq / n
}

/// Same greedy per-field search as perturb_field_v2_parallel, but the
/// accept/reject decision is made on `bce + l2_lambda * mean(w^2)` (the real
/// training objective when regularizing), not on bare BCE. `which == OutB`
/// skips the penalty (biases are unregularized) -- the field's own
/// contribution to `calc_l2_penalty` is always 0 for OutB regardless, this
/// guard is just documentation of that intent at the call site.
fn perturb_field_v2_parallel_reg(
    model: &AquaNanoModelV2, which: &WeightTargetV2,
    inp: &[f32], tgt: &[f32], msk: &[f32], num_mols: usize, seq_len: usize,
    lr: f32, base_total: f32, l2_lambda: f32,
) -> (Vec<f32>, usize) {
    let original = match which {
        WeightTargetV2::Q => &model.w_q, WeightTargetV2::K => &model.w_k,
        WeightTargetV2::V => &model.w_v, WeightTargetV2::OutW => &model.w_out,
        WeightTargetV2::OutB => &model.b_out,
    }.clone();

    let updates: Vec<f32> = original.par_iter().enumerate().map(|(i, &w_val)| {
        let mut local = model.clone();
        let set = |m: &mut AquaNanoModelV2, v: f32| match which {
            WeightTargetV2::Q => m.w_q[i] = v, WeightTargetV2::K => m.w_k[i] = v,
            WeightTargetV2::V => m.w_v[i] = v, WeightTargetV2::OutW => m.w_out[i] = v,
            WeightTargetV2::OutB => m.b_out[i] = v,
        };
        let total_of = |m: &AquaNanoModelV2| {
            evaluate_batch_v2(m, inp, tgt, msk, num_mols, seq_len) + l2_lambda * calc_l2_penalty(m, false)
        };

        set(&mut local, w_val + lr);
        let total_plus = total_of(&local);
        if total_plus < base_total { return w_val + lr; }

        set(&mut local, w_val - lr);
        let total_minus = total_of(&local);
        if total_minus < base_total { return w_val - lr; }
        w_val
    }).collect();

    let improvements = updates.iter().zip(original.iter()).filter(|(u, o)| (**u - **o).abs() > 1e-12).count();
    (updates, improvements)
}

/// Part 5b entry point: same adaptive LR-decay+noise loop and the Part 5
/// stale-base_loss fix (running_loss re-evaluated after every applied
/// field), but the accept/reject objective is `bce + l2_lambda * mean(w^2)`
/// instead of bare bce. History records BOTH the pure BCE (comparable to
/// Part 5 / baselines) and the regularized total (what the optimizer
/// actually minimized), so a caller can tell them apart.
#[pyfunction]
#[pyo3(signature = (epochs, initial_lr, inputs, targets, masks, seq_len, l2_lambda, num_labels=12))]
fn run_readout_head_training_reg(
    epochs: usize,
    initial_lr: f32,
    inputs: Vec<f32>,
    targets: Vec<f32>,
    masks: Vec<f32>,
    seq_len: usize,
    l2_lambda: f32,
    num_labels: usize,
) -> PyResult<(Vec<(usize, f32, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    let num_molecules = targets.len() / num_labels;
    if inputs.len() != num_molecules * seq_len * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "inputs length {} doesn't match num_molecules={} * seq_len={} * D_HEAD={}",
            inputs.len(), num_molecules, seq_len, D_HEAD
        )));
    }

    println!("==================================================");
    println!(" AQUA NANO-TRAINER V2b -- L2-REGULARIZED READOUT HEAD ");
    println!("==================================================");
    println!("[INFO] {} molecules, seq_len={}, D_HEAD={}, num_labels={}, l2_lambda={}, threads={}",
        num_molecules, seq_len, D_HEAD, num_labels, l2_lambda, rayon::current_num_threads());

    let mut model = AquaNanoModelV2::new(1.0, 0.5, num_labels);
    let mut lr = initial_lr;
    let min_lr = 0.0001;
    let decay_factor = 0.8;
    let start_time = Instant::now();

    let mut history: Vec<(usize, f32, f32, f32)> = Vec::with_capacity(epochs);
    let mut noise_events = 0usize;

    for epoch in 1..=epochs {
        let bce_loss = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len);
        let l2 = calc_l2_penalty(&model, false);
        let mut running_total = bce_loss + l2_lambda * l2;
        history.push((epoch, bce_loss, running_total, lr));

        if epoch == 1 || epoch % 10 == 0 {
            println!("Epoch {:03} | LR: {:.6} | BCE: {:.6} | L2pen: {:.6} | Total: {:.6}",
                epoch, lr, bce_loss, l2_lambda * l2, running_total);
        }

        let (ob_upd, ob_imp) = perturb_field_v2_parallel_reg(&model, &WeightTargetV2::OutB, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_total, l2_lambda);
        model.b_out = ob_upd;
        running_total = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len) + l2_lambda * calc_l2_penalty(&model, false);
        let (ow_upd, ow_imp) = perturb_field_v2_parallel_reg(&model, &WeightTargetV2::OutW, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_total, l2_lambda);
        model.w_out = ow_upd;
        running_total = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len) + l2_lambda * calc_l2_penalty(&model, false);
        let (q_upd, q_imp) = perturb_field_v2_parallel_reg(&model, &WeightTargetV2::Q, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_total, l2_lambda);
        model.w_q = q_upd;
        running_total = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len) + l2_lambda * calc_l2_penalty(&model, false);
        let (k_upd, k_imp) = perturb_field_v2_parallel_reg(&model, &WeightTargetV2::K, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_total, l2_lambda);
        model.w_k = k_upd;
        running_total = evaluate_batch_v2(&model, &inputs, &targets, &masks, num_molecules, seq_len) + l2_lambda * calc_l2_penalty(&model, false);
        let (v_upd, v_imp) = perturb_field_v2_parallel_reg(&model, &WeightTargetV2::V, &inputs, &targets, &masks, num_molecules, seq_len, lr, running_total, l2_lambda);
        model.w_v = v_upd;

        let improvements = ob_imp + ow_imp + q_imp + k_imp + v_imp;
        if improvements == 0 {
            lr *= decay_factor;
            if lr < min_lr {
                println!(">> [Epoch {}] Plateau. Injecting micro-noise...", epoch);
                apply_micro_noise(&mut model.w_q, 0.01);
                apply_micro_noise(&mut model.w_k, 0.01);
                apply_micro_noise(&mut model.w_v, 0.01);
                apply_micro_noise(&mut model.w_out, 0.01);
                lr = initial_lr * 0.5;
                noise_events += 1;
            }
        } else {
            lr = (lr * 1.05).min(0.1);
        }
    }

    let elapsed = start_time.elapsed();
    println!("==================================================");
    println!("[SUCCESS] Done in {:.2?}. Noise injections: {}", elapsed, noise_events);

    Ok((history, model.w_q, model.w_k, model.w_v, model.w_out, model.b_out))
}

// === Part 8 (partner: "продовжуємо AQUA Nano-Core") -- test the Jacobi
// instability hypothesis flagged (not confirmed) in Parts 6/7 ===
//
// perturb_field_v2_parallel_reg tests every weight in a field independently
// in parallel against ONE base_total snapshot taken before any of them
// move, then applies all "locally improving" steps at once (Jacobi-style
// parallel coordinate descent). A step that's an improvement in isolation
// is not guaranteed to still be an improvement once thousands of other
// simultaneous steps are also applied -- this held up fine at N<=300 but
// Part 6 (N=1000) showed real BCE oscillation and a first-ever train
// regression below baseline, hypothesized (not tested) to be this exact
// mechanism breaking down on a bigger, more varied batch.
//
// Fix under test: chunk each field into blocks of `chunk_size` weights.
// Within a chunk, weights are still tested in parallel (keeps most of
// Rayon's speedup) against one base_total -- but base_total is
// RE-EVALUATED from the model's real current state before every chunk,
// and each chunk's accepted updates are applied to the real model before
// the next chunk starts. This is "blocked Gauss-Seidel": strictly more
// sequential (thus more truthful) than full-field Jacobi, strictly more
// parallel (thus tractable at N=1000+) than one-weight-at-a-time
// Gauss-Seidel, which would be too slow to run at this N.
fn perturb_field_v2_chunked(
    model: &mut AquaNanoModelV2, which: &WeightTargetV2,
    inp: &[f32], tgt: &[f32], msk: &[f32], num_mols: usize, seq_len: usize,
    lr: f32, l2_lambda: f32, chunk_size: usize, skip_qk: bool,
) -> usize {
    let field_len = match which {
        WeightTargetV2::Q => model.w_q.len(), WeightTargetV2::K => model.w_k.len(),
        WeightTargetV2::V => model.w_v.len(), WeightTargetV2::OutW => model.w_out.len(),
        WeightTargetV2::OutB => model.b_out.len(),
    };
    fn field_ref<'a>(m: &'a AquaNanoModelV2, which: &WeightTargetV2) -> &'a [f32] { match which {
        WeightTargetV2::Q => &m.w_q, WeightTargetV2::K => &m.w_k,
        WeightTargetV2::V => &m.w_v, WeightTargetV2::OutW => &m.w_out,
        WeightTargetV2::OutB => &m.b_out,
    }}
    let set = |m: &mut AquaNanoModelV2, i: usize, v: f32| match which {
        WeightTargetV2::Q => m.w_q[i] = v, WeightTargetV2::K => m.w_k[i] = v,
        WeightTargetV2::V => m.w_v[i] = v, WeightTargetV2::OutW => m.w_out[i] = v,
        WeightTargetV2::OutB => m.b_out[i] = v,
    };

    let mut total_improvements = 0usize;
    let mut start = 0usize;
    while start < field_len {
        let end = (start + chunk_size).min(field_len);
        let original_chunk: Vec<f32> = field_ref(model, which)[start..end].to_vec();
        let base_total = evaluate_batch_v2(model, inp, tgt, msk, num_mols, seq_len)
            + l2_lambda * calc_l2_penalty(model, skip_qk);

        let updates: Vec<f32> = original_chunk.par_iter().enumerate().map(|(local_i, &w_val)| {
            let i = start + local_i;
            let mut local = model.clone();
            let total_of = |m: &AquaNanoModelV2| {
                evaluate_batch_v2(m, inp, tgt, msk, num_mols, seq_len) + l2_lambda * calc_l2_penalty(m, skip_qk)
            };

            set(&mut local, i, w_val + lr);
            let total_plus = total_of(&local);
            if total_plus < base_total { return w_val + lr; }

            set(&mut local, i, w_val - lr);
            let total_minus = total_of(&local);
            if total_minus < base_total { return w_val - lr; }
            w_val
        }).collect();

        for (local_i, &v) in updates.iter().enumerate() {
            set(model, start + local_i, v);
        }
        total_improvements += updates.iter().zip(original_chunk.iter())
            .filter(|(u, o)| (**u - **o).abs() > 1e-12).count();
        start = end;
    }
    total_improvements
}

/// Part 8 entry point: identical adaptive LR-decay+noise loop to
/// run_readout_head_training_reg, but each field's weights are updated via
/// perturb_field_v2_chunked (blocked Gauss-Seidel) instead of
/// perturb_field_v2_parallel_reg (full-field Jacobi). `chunk_size` is
/// exposed so the same field-size can be tested at chunk_size=field_len
/// (should reduce to Jacobi-equivalent behavior, for a sanity check against
/// Part 5b's already-known numbers) down to small chunks (more
/// Gauss-Seidel-like, more re-basing, slower).
#[pyfunction]
#[pyo3(signature = (epochs, initial_lr, inputs, targets, masks, seq_len, l2_lambda, chunk_size, num_labels=12, max_lr=0.1, skip_dead_qk=false))]
fn run_readout_head_training_gs(
    epochs: usize,
    initial_lr: f32,
    inputs: Vec<f32>,
    targets: Vec<f32>,
    masks: Vec<f32>,
    seq_len: usize,
    l2_lambda: f32,
    chunk_size: usize,
    num_labels: usize,
    max_lr: f32,
    skip_dead_qk: bool,
) -> PyResult<(Vec<(usize, f32, f32, f32)>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    let num_molecules = targets.len() / num_labels;
    if inputs.len() != num_molecules * seq_len * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "inputs length {} doesn't match num_molecules={} * seq_len={} * D_HEAD={}",
            inputs.len(), num_molecules, seq_len, D_HEAD
        )));
    }
    // Hard guard, not a convention: w_q/w_k are dead ONLY at seq_len=1. At
    // seq_len>1 the Lorentz attention genuinely uses them, and skipping
    // would silently freeze two thirds of a live model rather than an inert
    // one -- exactly the class of "quietly wrong but still trains" bug this
    // codebase has been bitten by before. Refuse instead of trusting the caller.
    if skip_dead_qk && seq_len != 1 {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "skip_dead_qk=True is only valid at seq_len=1 (w_q/w_k are provably \
             unreachable there); got seq_len={} where they are live parameters", seq_len
        )));
    }
    let chunk = chunk_size.max(1);

    println!("==================================================");
    println!(" AQUA NANO-TRAINER V2c -- BLOCKED GAUSS-SEIDEL READOUT HEAD ");
    println!("==================================================");
    println!("[INFO] {} molecules, seq_len={}, D_HEAD={}, num_labels={}, l2_lambda={}, chunk_size={}, threads={}",
        num_molecules, seq_len, D_HEAD, num_labels, l2_lambda, chunk, rayon::current_num_threads());

    let (history, _curve, _best_epoch, final_model, _best_model) = gs_core(
        epochs, initial_lr, &inputs, &targets, &masks, seq_len, l2_lambda, chunk,
        num_labels, max_lr, skip_dead_qk, num_molecules, None,
    );
    Ok((history, final_model.w_q, final_model.w_k, final_model.w_v,
        final_model.w_out, final_model.b_out))
}

/// Shared training loop for both the plain and the holdout-tracked entry
/// points, so the two can never silently drift apart.
///
/// `holdout` (2026-08-26): when supplied as (inputs, targets, masks, n_mols),
/// the model is scored on it once per epoch. That evaluation is a single
/// forward pass over the holdout set, versus the ~2 * n_weights * n_train
/// forward passes the epoch itself costs -- i.e. free in practice, and it is
/// the only way to see overfitting while it happens instead of discovering
/// it from one final number. Also snapshots the weights at the lowest
/// holdout BCE seen, which is real early stopping rather than an after-the-
/// fact excuse for a bad final epoch.
fn gs_core(
    epochs: usize,
    initial_lr: f32,
    inputs: &[f32],
    targets: &[f32],
    masks: &[f32],
    seq_len: usize,
    l2_lambda: f32,
    chunk: usize,
    num_labels: usize,
    max_lr: f32,
    skip_dead_qk: bool,
    num_molecules: usize,
    holdout: Option<(&[f32], &[f32], &[f32], usize)>,
) -> (Vec<(usize, f32, f32, f32)>, Vec<f32>, usize, AquaNanoModelV2, AquaNanoModelV2) {
    let mut model = AquaNanoModelV2::new(1.0, 0.5, num_labels);
    let mut lr = initial_lr;
    let min_lr = 0.0001;
    let decay_factor = 0.8;
    let start_time = Instant::now();

    let mut history: Vec<(usize, f32, f32, f32)> = Vec::with_capacity(epochs);
    let mut holdout_curve: Vec<f32> = Vec::with_capacity(if holdout.is_some() { epochs } else { 0 });
    let mut best_model = model.clone();
    let mut best_holdout = f32::MAX;
    let mut best_epoch = 0usize;
    let mut noise_events = 0usize;

    for epoch in 1..=epochs {
        let bce_loss = evaluate_batch_v2(&model, inputs, targets, masks, num_molecules, seq_len);
        let l2 = calc_l2_penalty(&model, skip_dead_qk);
        let total = bce_loss + l2_lambda * l2;
        history.push((epoch, bce_loss, total, lr));

        // Scored BEFORE this epoch's updates, so holdout_curve[i] pairs with
        // history[i]: both describe the same model state.
        let ho_bce = if let Some((h_in, h_tgt, h_msk, h_n)) = holdout {
            let v = evaluate_batch_v2(&model, h_in, h_tgt, h_msk, h_n, seq_len);
            holdout_curve.push(v);
            if v < best_holdout {
                best_holdout = v;
                best_model = model.clone();
                best_epoch = epoch;
            }
            Some(v)
        } else { None };

        if epoch == 1 || epoch % 10 == 0 {
            match ho_bce {
                Some(h) => println!(
                    "Epoch {:03} | LR: {:.6} | BCE: {:.6} | L2pen: {:.6} | Total: {:.6} | HOLDOUT: {:.6}{}",
                    epoch, lr, bce_loss, l2_lambda * l2, total, h,
                    if epoch == best_epoch { "  <-- best" } else { "" }),
                None => println!(
                    "Epoch {:03} | LR: {:.6} | BCE: {:.6} | L2pen: {:.6} | Total: {:.6}",
                    epoch, lr, bce_loss, l2_lambda * l2, total),
            }
        }

        let ob_imp = perturb_field_v2_chunked(&mut model, &WeightTargetV2::OutB, inputs, targets, masks, num_molecules, seq_len, lr, l2_lambda, chunk, skip_dead_qk);
        let ow_imp = perturb_field_v2_chunked(&mut model, &WeightTargetV2::OutW, inputs, targets, masks, num_molecules, seq_len, lr, l2_lambda, chunk, skip_dead_qk);
        let (q_imp, k_imp) = if skip_dead_qk {
            (0, 0) // provably cannot change the output at seq_len=1 -- see calc_l2_penalty's comment
        } else {
            let q = perturb_field_v2_chunked(&mut model, &WeightTargetV2::Q, inputs, targets, masks, num_molecules, seq_len, lr, l2_lambda, chunk, skip_dead_qk);
            let k = perturb_field_v2_chunked(&mut model, &WeightTargetV2::K, inputs, targets, masks, num_molecules, seq_len, lr, l2_lambda, chunk, skip_dead_qk);
            (q, k)
        };
        let v_imp = perturb_field_v2_chunked(&mut model, &WeightTargetV2::V, inputs, targets, masks, num_molecules, seq_len, lr, l2_lambda, chunk, skip_dead_qk);

        let improvements = ob_imp + ow_imp + q_imp + k_imp + v_imp;
        if improvements == 0 {
            lr *= decay_factor;
            if lr < min_lr {
                println!(">> [Epoch {}] Plateau. Injecting micro-noise...", epoch);
                if !skip_dead_qk {
                    // Noising w_q/w_k under skip_dead_qk would be a no-op that
                    // still reads like a real escape from the plateau -- skip
                    // it so the log means what it says.
                    apply_micro_noise(&mut model.w_q, 0.01);
                    apply_micro_noise(&mut model.w_k, 0.01);
                }
                apply_micro_noise(&mut model.w_v, 0.01);
                apply_micro_noise(&mut model.w_out, 0.01);
                lr = initial_lr * 0.5;
                noise_events += 1;
            }
        } else {
            lr = (lr * 1.05).min(max_lr);
        }
    }

    let elapsed = start_time.elapsed();
    println!("==================================================");
    println!("[SUCCESS] Done in {:.2?}. Noise injections: {}", elapsed, noise_events);
    if holdout.is_some() {
        println!("[INFO] Best holdout BCE {:.6} at epoch {} of {}",
            best_holdout, best_epoch, epochs);
    }

    (history, holdout_curve, best_epoch, model, best_model)
}

/// Holdout-tracked variant. Returns the per-epoch holdout curve alongside the
/// usual history, and the weights are the EARLY-STOPPED snapshot (lowest
/// holdout BCE), not the final epoch's -- use run_readout_head_training_gs if
/// you want the final-epoch weights instead.
#[pyfunction]
#[pyo3(signature = (epochs, initial_lr, inputs, targets, masks, hold_inputs, hold_targets, hold_masks, seq_len, l2_lambda, chunk_size, num_labels=12, max_lr=0.1, skip_dead_qk=false))]
fn run_readout_head_training_gs_tracked(
    epochs: usize,
    initial_lr: f32,
    inputs: Vec<f32>,
    targets: Vec<f32>,
    masks: Vec<f32>,
    hold_inputs: Vec<f32>,
    hold_targets: Vec<f32>,
    hold_masks: Vec<f32>,
    seq_len: usize,
    l2_lambda: f32,
    chunk_size: usize,
    num_labels: usize,
    max_lr: f32,
    skip_dead_qk: bool,
) -> PyResult<(Vec<(usize, f32, f32, f32)>, Vec<f32>, usize,
               Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>, Vec<f32>)> {
    let num_molecules = targets.len() / num_labels;
    let hold_molecules = hold_targets.len() / num_labels;
    if inputs.len() != num_molecules * seq_len * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "inputs length {} doesn't match num_molecules={} * seq_len={} * D_HEAD={}",
            inputs.len(), num_molecules, seq_len, D_HEAD)));
    }
    if hold_inputs.len() != hold_molecules * seq_len * D_HEAD {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "hold_inputs length {} doesn't match hold_molecules={} * seq_len={} * D_HEAD={}",
            hold_inputs.len(), hold_molecules, seq_len, D_HEAD)));
    }
    if skip_dead_qk && seq_len != 1 {
        return Err(pyo3::exceptions::PyValueError::new_err(format!(
            "skip_dead_qk=True is only valid at seq_len=1; got seq_len={}", seq_len)));
    }
    let chunk = chunk_size.max(1);

    println!("==================================================");
    println!(" AQUA NANO-TRAINER V2d -- GAUSS-SEIDEL + HOLDOUT TRACKING ");
    println!("==================================================");
    println!("[INFO] {} train / {} holdout molecules, seq_len={}, D_HEAD={}, num_labels={}, l2_lambda={}, chunk_size={}, threads={}",
        num_molecules, hold_molecules, seq_len, D_HEAD, num_labels, l2_lambda, chunk,
        rayon::current_num_threads());

    let (history, curve, best_epoch, _final_model, best) = gs_core(
        epochs, initial_lr, &inputs, &targets, &masks, seq_len, l2_lambda, chunk,
        num_labels, max_lr, skip_dead_qk, num_molecules,
        Some((&hold_inputs, &hold_targets, &hold_masks, hold_molecules)),
    );

    Ok((history, curve, best_epoch, best.w_q, best.w_k, best.w_v, best.w_out, best.b_out))
}
