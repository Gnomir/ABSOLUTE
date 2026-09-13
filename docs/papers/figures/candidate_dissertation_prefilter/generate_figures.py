# -*- coding: utf-8 -*-
"""
Генератор реальних візуалізацій для кандидатської дисертації
(`docs/papers/CANDIDATE_DISSERTATION_PREFILTER_2026.md`).

КОЖНЕ число в цьому скрипті взято з реального файлу результатів або
з реального прогону цієї ж сесії (14.09.2026) -- жодних змодельованих
чи припущених значень. Джерела кожного числа вказані в коментарях
поруч із масивом.
"""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

OUT = "D:/A.B.S.O.L.U.T.E/docs/papers/figures/candidate_dissertation_prefilter"
plt.rcParams["font.size"] = 11
plt.rcParams["figure.dpi"] = 150

# ─────────────────────────────────────────────────────────────────────────
# Джерело: experiments/prefilter_cascade_e2e/RESULTS_before_K272.json
#          (одиничний прогін, до K-272, коміт 6ec7568)
#          experiments/prefilter_cascade_e2e/RESULTS.json
#          (одиничний прогін, після K-272..K-277, HEAD 90107cb)
# ─────────────────────────────────────────────────────────────────────────
batch_sizes = [100, 1000, 7831]
before_throughput = [441.78, 1500.25, 2263.76]
after_throughput = [267.98, 2415.91, 5347.04]

fig, ax = plt.subplots(figsize=(7, 5))
ax.loglog(batch_sizes, before_throughput, "o-", label="До K-272 (коміт 6ec7568)", color="#c0392b", linewidth=2, markersize=8)
ax.loglog(batch_sizes, after_throughput, "s-", label="Після K-272\u2013K-277 (HEAD)", color="#27ae60", linewidth=2, markersize=8)
ax.set_xlabel("Розмір батчу (реальних сполук)")
ax.set_ylabel("Пропускна здатність (сполук/сек)")
ax.set_title("Пропускна здатність від розміру батчу\n(один прогін на точку, реальний Tox21-набір)")
ax.legend()
ax.grid(True, which="both", alpha=0.3)
fig.tight_layout()
fig.savefig(f"{OUT}/fig1_throughput_vs_batch_size.png")
plt.close(fig)

# ─────────────────────────────────────────────────────────────────────────
# Джерело: 10 реальних повторів "до" (тимчасово розгорнутий коміт
# 6ec7568, ізольований від поточного HEAD через git worktree +
# окремий Docker-контейнер на тій самій мережі) і 10 реальних повторів
# "після" (поточний HEAD 90107cb), n=7831, той самий вхід, зібрано
# 14.09.2026. Файли: before_k272_trials.json / after_k277_trials.json
# (у сесійному scratchpad, не в репозиторії -- сирі числа продубльовано
# нижче для відтворюваності графіка).
# ─────────────────────────────────────────────────────────────────────────
before_trials = np.array([4.419, 3.947, 3.993, 3.933, 4.128, 4.024, 3.988, 4.088, 4.050, 3.904])
after_trials = np.array([1.445, 1.284, 1.453, 1.421, 1.376, 1.455, 1.927, 1.499, 1.600, 1.477])

mb, sb, nb = before_trials.mean(), before_trials.std(ddof=1), len(before_trials)
ma, sa, na = after_trials.mean(), after_trials.std(ddof=1), len(after_trials)
ci_b = stats.t.interval(0.95, df=nb-1, loc=mb, scale=sb/np.sqrt(nb))
ci_a = stats.t.interval(0.95, df=na-1, loc=ma, scale=sa/np.sqrt(na))

fig, ax = plt.subplots(figsize=(6, 5))
labels = ["До\n(n=10 повторів)", "Після\n(n=10 повторів)"]
means = [mb, ma]
errs = [[mb - ci_b[0], ma - ci_a[0]], [ci_b[1] - mb, ci_a[1] - ma]]
bars = ax.bar(labels, means, yerr=errs, capsize=8, color=["#c0392b", "#27ae60"], alpha=0.85)
ax.set_ylabel("Повний час виконання, с (n=7831)")
ax.set_title("Повний час виконання: до/після\n(95% довірчий інтервал, 10 реальних повторів кожен)")
for bar, m in zip(bars, means):
    ax.text(bar.get_x() + bar.get_width()/2, m + 0.15, f"{m:.3f}с", ha="center", fontweight="bold")
fig.tight_layout()
fig.savefig(f"{OUT}/fig2_before_after_ci.png")
plt.close(fig)

# ─────────────────────────────────────────────────────────────────────────
# Джерело: RESULTS.json (поточний HEAD), scale_benchmark n=7831 запис.
# ─────────────────────────────────────────────────────────────────────────
funnel_labels = ["Вхідних\nсполук", "Stage 0\n(Zero-IO)", "Stage 1\n(Hilbert-Tree)", "Stage 2\n(retained)"]
funnel_values = [7831, 5775, 5775, 2842]

fig, ax = plt.subplots(figsize=(7, 5))
bars = ax.bar(funnel_labels, funnel_values, color=["#34495e", "#2980b9", "#2980b9", "#16a085"])
ax.set_ylabel("Кількість сполук")
ax.set_title("Воронка каскаду (реальний прогін, n=7831, HEAD)")
for bar, v in zip(bars, funnel_values):
    ax.text(bar.get_x() + bar.get_width()/2, v + 100, str(v), ha="center", fontweight="bold")
fig.tight_layout()
fig.savefig(f"{OUT}/fig3_cascade_funnel.png")
plt.close(fig)

# ─────────────────────────────────────────────────────────────────────────
# Джерело: docker stats absolute-api, реальні виміри 14.09.2026 (сесія).
# Дискретні реальні точки, не інтерпольована крива.
# ─────────────────────────────────────────────────────────────────────────
t_samples = [0, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8, 2.1]
cpu_samples = [0.14, 100.39, 33.07, 99.71, 103.75, 13.49, 0.15, 0.24]
mem_samples = [897.4, 901.0, 900.6, 901.2, 904.7, 911.5, 911.5, 911.5]

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
ax1.plot(t_samples, cpu_samples, "o-", color="#e67e22")
ax1.set_ylabel("CPU, %")
ax1.set_title("Реальне навантаження CPU/пам'яті під час прогону n=7831\n(docker stats, дискретні виміри)")
ax1.grid(True, alpha=0.3)
ax2.plot(t_samples, mem_samples, "o-", color="#8e44ad")
ax2.set_ylabel("Пам'ять, МіБ")
ax2.set_xlabel("Час від початку запиту, с (приблизно)")
ax2.grid(True, alpha=0.3)
fig.tight_layout()
fig.savefig(f"{OUT}/fig4_cpu_memory_timeline.png")
plt.close(fig)

# ─────────────────────────────────────────────────────────────────────────
# Джерело: audit/findings/K.md K-272, Таблиця 10.3.1 дисертації
# (2000 реальних сполук, RDKit vs Rust).
# ─────────────────────────────────────────────────────────────────────────
metrics = ["MW\n(\u00b10.02 Da)", "HBD", "HBA", "rot_bonds"]
old_engine = [None, None, 56.9, None]  # старий pure_python -- виміряно лише для HBA
new_engine = [94.4, 99.3, 93.8, 97.5]

fig, ax = plt.subplots(figsize=(7, 5))
x = np.arange(len(metrics))
ax.bar(x, new_engine, width=0.5, color="#27ae60", label="Новий Rust-рушій (K-272)")
ax.bar(x[2], old_engine[2], width=0.25, color="#c0392b", alpha=0.7, label="Старий pure_python (лише HBA виміряно)")
ax.set_xticks(x)
ax.set_xticklabels(metrics)
ax.set_ylabel("Точна відповідність реальному RDKit, %")
ax.set_title("Точність дескрипторного рушія проти реального RDKit\n(2000 реальних сполук)")
ax.legend()
ax.set_ylim(0, 105)
fig.tight_layout()
fig.savefig(f"{OUT}/fig5_accuracy_vs_rdkit.png")
plt.close(fig)

print("Усі 5 графіків збережено в", OUT)
print(f"Статистика для Розділу 4: mean_before={mb:.4f}s, mean_after={ma:.4f}s, "
      f"95% CI before=[{ci_b[0]:.4f},{ci_b[1]:.4f}], 95% CI after=[{ci_a[0]:.4f},{ci_a[1]:.4f}]")
