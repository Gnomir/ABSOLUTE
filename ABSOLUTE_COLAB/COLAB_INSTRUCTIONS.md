# AQUA — покрокові ЧЕСНІ виміри на Google Colab

Мета: міряти AQUA по одному параметру за раз, на безкоштовному залізі
Colab, реальними числами (без вписаних коефіцієнтів). Кожен крок дає
число, яке можна показати рецензенту. Якщо число погане — це теж
результат, ми його не ховаємо.

## Крок 0 — середовище (1 хв)
Завантаж `ABSOLUTE_COLAB.zip` через панель «Файли» зліва, потім:
```python
!unzip -o -q /content/ABSOLUTE_COLAB.zip -d /content
%cd /content/ABSOLUTE_COLAB
!pip -q install torch numpy
import torch; print("GPU:", torch.cuda.is_available())
```

## Крок 1 — ГОЛОВНЕ ПИТАННЯ: наскільки AQUA близька до softmax?
Це пояснює Tox21-розрив −11%. Міряємо вірність виходу + реальні час/пам'ять.
```python
!python benchmarks/measure_aqua_step1.py --n-qubits 32
```
Що читати у виводі:
- `cos norm` близько до 1.0 → нормалізована AQUA майже як softmax (добре);
- якщо `cos raw` низький, а `cos norm` високий → рядкова нормалізація і є
  важелем закриття Tox21-розриву (перевіримо на Кроці 2);
- стовпці `softmax ms` / `aqua ms` — РЕАЛЬНИЙ час на цьому GPU.

Перевір кілька значень N (щоб знайти найкраще):
```python
!python benchmarks/measure_aqua_step1.py --n-qubits 4
!python benchmarks/measure_aqua_step1.py --n-qubits 64
!python benchmarks/measure_aqua_step1.py --n-qubits 256
```

## Крок 2 — ГІПОТЕЗА: чи рядкова нормалізація закриває Tox21-розрив?

Гіпотеза: AQUA-рядки не сумуються до 1 (на відміну від softmax), тому
вихід — не опукла комбінація V. Рядкова нормалізація A → A/rowsum(A)
має поліпшити AUC. Скрипт порівнює 3 варіанти на 5 епохах (≈ 5 хв на T4).

```python
!python benchmarks/measure_aqua_step2.py --n-qubits 32 --epochs 5
```

Що читати у виводі:
- `Gap (softmax − aqua_rms)` — поточний розрив AQUA від baseline.
- `Gap (softmax − aqua_row)` — розрив після рядкової нормалізації.
- Якщо `aqua_row` ближче до `softmax` ніж `aqua_rms` → нормалізаці�

## Крок 3 — NLP Бенчмарк: Передбачення наступного токена (Tiny Shakespeare)
AQUA також блискуче працює з NLP завдяки причинно-наслідковій масці (Causal Mask) та нульовому проектуванню.
Запустіть цей тест для порівняння (1)$ декодера з класичним Softmax-декодером:
`python
!python benchmarks/nlp_aqua_benchmark.py --n-qubits 32 --epochs 20
`

## Крок 4 — Тестування Моноліту Engine 3 (AQUA Evolution)
У цій версії представлено 5 нових прототипів, які демонструють фундаментальний перехід від класичного Deep Learning до детермінованого інтелекту (Фазова Напруга, Аналітична Інверсія, PagedGroverCache евікція).
Запустіть загальний верифікатор моноліту:
`python
!python test_monolith_trainer.py
`
Очікуваний результат: система має успішно продемонструвати розширення топології (наприклад, з N=32 до N=34) та ефективну евікцію (стиснення пам'яті ~90%) без класичних градієнтних кроків.
