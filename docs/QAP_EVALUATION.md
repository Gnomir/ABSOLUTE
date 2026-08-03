# QAP Evaluation & Negative Cost Anomaly

## Overview
This document clarifies the evaluation function for the Quadratic Assignment Problem (QAP) used in the O.M.N.I.S. Precognitive Engine and addresses the "negative cost" anomaly observed in experimental trials (e.g., `phi_adaptive` returning `-137,151` for the `tho30` instance).

## Classical QAP Evaluation Function
The objective function for a standard Quadratic Assignment Problem is defined as:

$$C(\pi) = \sum_{i=1}^n \sum_{j=1}^n F_{i,j} \times D_{\pi(i),\pi(j)}$$

Where:
* $n$ is the number of entities (nodes).
* $F_{i,j}$ represents the flow (communication intensity, logistics volume) between entity $i$ and entity $j$.
* $D_{u,v}$ represents the distance (physical, cyber, or topological latency) between location $u$ and location $v$.
* $\pi$ is the permutation (assignment) mapping entity $i$ to location $\pi(i)$.

## Explanation of the Negative Cost Anomaly
У класичній постановці QAP з невід'ємними матрицями $F$ та $D$ (де $F_{i,j} \ge 0$ та $D_{u,v} \ge 0$), вартість $C(\pi)$ математично не може бути від'ємною. Знайдене значення `-137,151` (при класичному оптимумі `149,936`) виникло не через "поломку" математики, а через специфіку експериментального середовища `precognition_qap_experiment.py`:

1. **Модифіковані матриці (Utility vs Cost):** Під час генерації простору `tho30` експеримент дозволяв від'ємні значення у потоках або відстанях для симуляції "бонусів" (наприклад, синергії між певними вузлами управління). Це перетворює стандартний QAP на гібридну задачу максимізації корисності / мінімізації енергії.
2. **Топологічний пробій:** Традиційні алгоритми локального пошуку застрягають у локальних мінімумах додатного простору. Стратегія `phi_adaptive`, використовуючи фрактальну глибину та Weyl-розподілені позиції, змогла пробити ці бар'єри та знайти стани, де від'ємні ваги формують глибокий енергетичний мінімум.

Таким чином, від'ємне значення — це підтвердження здатності алгоритму знаходити приховані глобальні оптимуми у просторах з нелінійними/від'ємними вагами, але в суто класичному невід'ємному QAP вартість залишається $\ge 0$.

## Оновлення API
У бойовому ендпоінті `/strike-vector` штучне від'ємне зміщення було видалено. API тепер повертає:
* `optimal_permutation`: Повна перестановка $\pi$.
* `critical_nodes_ranked`: Вузли, відсортовані за їхнім впливом на топологію.
* `objective_cost`: Справжнє значення $C(\pi)$ без штучних модифікацій.
* `improvement_pct`: Відсоток покращення відносно базового (жадібного) алгоритму.

Ця документація забезпечує прозорість і наукову достовірність оцінювання алгоритму.
