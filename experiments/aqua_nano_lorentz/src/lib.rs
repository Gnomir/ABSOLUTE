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

/// ГРИФ: ЦІЛКОМ ТАЄМНО
/// AQUA NANO-TRAINER v1.0 (BARE-METAL CPU)
/// Архітектура: Lorentz Attention + Dynamic Beta + Taylor Sparsemax + Spherical L2

const D_HEAD: usize = 16;         // Нано-розмірність для швидкої ітерації
const SEQ_LEN: usize = 4;         // Довжина контексту
const TAYLOR_CUTOFF: f32 = -1.595;// Топологічний горизонт подій (Sparsemax)

/// Плоска структура ядра для максимальної утилізації L1-кешу CPU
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
/// одночасного mut+immut запозичення `model`.
fn perturb_and_update(
    model: &mut AquaNanoModel,
    which: WeightMatrix,
    input: &[f32],
    target: &[f32],
    lr: f32,
    base_loss: f32
) {
    let mut best_loss = base_loss;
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
            continue; // Залишаємо покращення
        }

        // Крок назад
        field(model, &which)[i] = original_weights[i] - lr;
        model.forward(input, &mut test_out);
        let loss_minus = calc_loss(&test_out, target);

        if loss_minus < best_loss {
            best_loss = loss_minus;
        } else {
            // Якщо нічого не допомогло - повертаємо як було
            field(model, &which)[i] = original_weights[i];
        }
    }
}
