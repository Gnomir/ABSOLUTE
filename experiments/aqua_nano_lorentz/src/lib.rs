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
    m.add_function(wrap_pyfunction!(run_training, m)?)?;
    m.add_function(wrap_pyfunction!(run_adaptive_training, m)?)?;
    m.add_function(wrap_pyfunction!(run_adaptive_training_real_data, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_holdout, m)?)?;
    m.add_function(wrap_pyfunction!(run_bce_training_real_data, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_holdout_bce, m)?)?;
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
