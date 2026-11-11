# Безкоштовна публікація (воронка) — текст для розсилання

Призначення: привести читача до скрипта `float64_horizons_check.py` (безкоштовний),
а від нього — до посібника `WHERE_FLOAT64_GOES_BLIND.md` ($19).

Правило: у тексті **нічого не продається до останніх двох рядків**. Усе до них —
корисне саме по собі. Якщо прибрати останній абзац, публікація лишається
повноцінною. Це єдина причина, чому її взагалі прочитають.

Усі числа в тексті взяті з прогону 11.11.2026 (`.venv`, Windows 11, binary64).

---

## A. Англійська версія (основна — там ринок)

**Title:** Your softmax goes blind at 37.43, and it's not a bug in your code

---

Paste this into a REPL:

```python
import math
x = 37.5
print(1.0 - 1.0/(1.0 + math.exp(x)))     # 1.0
print(1.0/(1.0 + math.exp(-x)))          # 1.0
```

Both print `1.0`. Not `0.9999999999999999`. Exactly `1.0`, every bit.

Now consider what that means for a two-way softmax whose logits differ by 37.5.
The top weight is exactly `1.0`, the other is exactly `0.0`, and the gradient
with respect to either logit is exactly zero. Not small — zero. The model cannot
be told which way to move, because the number that would have told it has been
rounded away. No learning-rate schedule recovers information that is not in the
bits.

The threshold is not a vague "floats are imprecise" region. It is a specific
number, and it has a closed form.

### Where 37.43 comes from

Round-to-nearest partitions the reals into one exact interval per float. The
interval that collapses onto `1.0` reaches down to `1 − 2⁻⁵⁴` (the midpoint
against the neighbour below, and the tie goes to the even significand, which is
`1.0`). So for any kernel `φ` that decreases from `φ(0) = 1`:

```
fl(φ(x)) == 1.0   ⟺   φ(x) ≥ 1 − 2⁻⁵⁴   ⟺   x ≤ φ⁻¹(1 − 2⁻⁵⁴)
```

One inversion, one threshold. For the logistic gate, run it on the complement
`1 − σ(x) = 1/(1 + eˣ)` and you get

```
x_sat = ln(2⁵⁴ − 1) = 37.42994775023705        bits 4042b708872320e2
```

Bisecting a real implementation gives the same double, bit for bit.

### The part that is actually interesting

Compute the gate the way everyone writes it —

```python
sigma = 1.0 / (1.0 + math.exp(-x))
```

— and it saturates at **36.73680056967711**, which is `0.6931471805599401`
*earlier*. That is `ln 2` to within one ulp, and it is not a coincidence.

The intermediate `1.0 + e^(−x)` is itself a rounded addition, and the rounding
basin **above** `1.0` is twice as wide as the one below (the exponent steps up,
so the next float is `1 + 2⁻⁵²` and the tie sits at `1 + 2⁻⁵³`). The denominator
therefore collapses to exactly `1.0` one whole binary place early — and a factor
of two inside a logarithm is an additive `ln 2` outside it.

So the usable logit range you actually have is `36.74`, not `37.43`. You lost
`0.69` to the *shape of an expression*, not to the format. And the loss has an
exact algebraic size, which means it is a correction term rather than a mystery.

The same law shows up in the power family. For `1/(1 + x^q)` the naive pipeline
breaks a factor `2^(1/q)` above theory — measured `2.000000`, `1.414214`,
`1.259921`, `1.122462` for `q = 1, 2, 3, 6`. The `ln 2` of the logit channel and
the `√2` of the Cauchy channel are one law seen twice.

### The fix is one line

```python
sigma = 1.0 - 1.0/(1.0 + math.exp(x))     # saturates at 37.43, bit-exact
```

Measured onset: `37.42994775023705` — identical to the closed form.

And the `0.69` is the smaller half of the win. Near `1.0` the float grid has
spacing `2⁻⁵²`, so `σ` has almost no room left to express a difference. But
`1 − σ` is a small normal number around `10⁻¹⁷`, and small normal numbers carry
their **full** 53-bit significand with their own exponent. The complement is not
a trick to claw back range; it moves your quantity out of the region of the grid
that has no resolution into the region that has all of it.

General rule: where a value saturates toward `1.0`, carry its complement. Store
it, compare it, propagate it, and convert to the direct form only for display.
Carry `P_fail` not `P_success`; carry log-weights when the Boltzmann factor
saturates; carry the gap between the top two logits, not the top softmax weight.

### One warning

The complement works only if your library's two branches really are complements
near `1.0`, and that is a property of the runtime, not of the mathematics. On
this machine the true saturation root of `erf` is `5.921587195794507`, but
`math.erf` already returns exactly `1.0` at `5.84`, where
`erfc(5.84) = 1.47e-16 = 2.65 · 2⁻⁵⁴` is still well above the basin edge. The
two functions do not agree about where `1.0` begins. Derive the horizon, then
measure your platform, then compare.

### The script

Here is the thing to keep: a stdlib-only, no-arguments script that prints the
closed form for each channel, bisects the real implementation on your machine,
and puts the two side by side. Nine sections — the basin, logits, annealing,
partition functions, attention, tanh and erf, heavy tails, the zero mirror, and
one section on what does *not* go blind (multiplication is immune; blindness
lives only in additive accumulators).

It runs in about two seconds and it is free. Take it, point it at your own
kernels, change the numbers:

→ `float64_horizons_check.py` [link]

If you want the derivations, the remaining twelve channels, and the nine checks
to run against a pipeline — including the attention dead length
`N_dead = ⌈2⁵⁶/τ²⌉`, why a partition function freezes while the excited term is
still positive, and the `6.32×` gap between a Gaussian gate and a logistic one —
that is a 60-page guide, *Where float64 Goes Blind*, for $19: [link].

Either way, run the script first. If its numbers do not match your machine, I
want to know, and that is worth more to me than the $19.

---

## B. Українська версія (для DOU, укр. ML-каналів)

**Заголовок:** Ваш softmax сліпне на 37.43, і це не баг у вашому коді

---

Вставте в REPL:

```python
import math
x = 37.5
print(1.0 - 1.0/(1.0 + math.exp(x)))     # 1.0
print(1.0/(1.0 + math.exp(-x)))          # 1.0
```

Обидва рядки друкують `1.0`. Не `0.9999999999999999`, а точно `1.0`, до
останнього біта.

Тепер подумайте, що це означає для софтмаксу на два класи, логіти якого
розходяться на 37.5. Верхня вага — точно `1.0`, друга — точно `0.0`, а градієнт
по кожному з логітів — точно нуль. Не малий, а нуль. Моделі нічим сказати, куди
рухатись, бо число, яке б їй це сказало, округлилось. Жодний learning rate не
відновить інформацію, якої немає в бітах.

І це не розмита зона «флоати неточні». Це конкретне число, і воно має замкнену
форму.

### Звідки 37.43

Округлення до найближчого ділить дійсну пряму на точні інтервали, один на
кожен флоат. Інтервал, що згортається в `1.0`, тягнеться вниз до `1 − 2⁻⁵⁴`:
це середина до сусіда знизу, а нічия віддається кандидату з чіткою (even)
мантисою, тобто самому `1.0`. Тому для будь-якого ядра `φ`, що спадає від
`φ(0) = 1`:

```
fl(φ(x)) == 1.0   ⟺   φ(x) ≥ 1 − 2⁻⁵⁴   ⟺   x ≤ φ⁻¹(1 − 2⁻⁵⁴)
```

Одна інверсія — один горизонт. Для логістичного гейта це дає

```
x_sat = ln(2⁵⁴ − 1) = 37.42994775023705        біти 4042b708872320e2
```

Бісекція реальної реалізації дає той самий double, побітово.

### Найцікавіше

Порахуйте гейт так, як його всі пишуть:

```python
sigma = 1.0 / (1.0 + math.exp(-x))
```

— і він сатурує на **36.73680056967711**, тобто на `0.6931471805599401`
**раніше**. Це `ln 2` з точністю до одного ulp, і це не збіг.

Проміжне `1.0 + e^(−x)` саме по собі є округленим додаванням, а басейн
округлення **над** `1.0` удвічі ширший за басейн під ним: експонента
піднімається, наступний флоат — `1 + 2⁻⁵²`, нічия сидить на `1 + 2⁻⁵³`. Тому
знаменник згортається точно в `1.0` на цілий двійковий розряд раніше — а
множник 2 всередині логарифма стає доданком `ln 2` зовні.

Отже реальний бюджет логітів у вас `36.74`, а не `37.43`. Ці `0.69` ви втратили
на **формі виразу**, не на форматі. І втрата має точний алгебраїчний розмір —
тобто це поправка, а не загадка.

Той самий закон є і в степеневій сім'ї. Для `1/(1 + x^q)` наївний конвеєр
ламається у `2^(1/q)` разів вище за теорію — виміряно `2.000000`, `1.414214`,
`1.259921`, `1.122462` для `q = 1, 2, 3, 6`. `ln 2` логітного каналу і `√2`
каналу Коші — це один закон, побачений двічі.

### Виправлення — один рядок

```python
sigma = 1.0 - 1.0/(1.0 + math.exp(x))     # сатурує на 37.43, біт-у-біт
```

Виміряний початок: `37.42994775023705` — ідентично замкненій формі.

І `0.69` тут менша половина виграшу. Біля `1.0` крок сітки флоатів — `2⁻⁵²`,
тож `σ` майже не має де виразити різницю. А `1 − σ` — це нормальне маленьке
число близько `10⁻¹⁷`, і такі числа несуть **повну** 53-бітну мантису зі своєю
експонентою. Комплемент — не трюк заради решти діапазону: він переносить вашу
величину з області сітки, де роздільності немає, в область, де вона вся.

Загальне правило: там, де значення сатурує до `1.0`, носіть його комплемент.
Зберігайте, порівнюйте й передавайте саме його, а до прямої форми переходьте
лише для показу. Носіть `P_fail`, а не `P_success`; носіть логарифми ваг, коли
сатурує больцманівський множник; носіть зазор між двома верхніми логітами, а не
верхню вагу софтмаксу.

### Одне застереження

Комплемент працює лише тоді, коли дві гілки вашої бібліотеки справді є
комплементами біля `1.0`, а це властивість рантайму, не математики. На цій
машині справжній корінь сатурації для `erf` — `5.921587195794507`, але
`math.erf` уже повертає точно `1.0` на `5.84`, де
`erfc(5.84) = 1.47e-16 = 2.65 · 2⁻⁵⁴` ще далеко над межею басейну. Дві функції
не погоджуються, де починається `1.0`. Виведіть горизонт, потім виміряйте свою
платформу, потім порівняйте.

### Скрипт

Ось те, що варто забрати: скрипт на чистій стандартній бібліотеці, без
аргументів, який друкує замкнену форму для кожного каналу, бісекцією міряє
реальну реалізацію на вашій машині й ставить обидва числа поруч. Дев'ять
секцій: басейн, логіти, відпал, статсума, увага, tanh та erf, важкі хвости,
нульове дзеркало — і одна секція про те, що **не** сліпне (множення імунне;
сліпота живе лише в адитивних накопичувачах).

Працює близько двох секунд, безкоштовний. Беріть, наводьте на власні ядра,
міняйте числа:

→ `float64_horizons_check.py` [посилання]

Якщо потрібні виведення, решта дванадцяти каналів і дев'ять перевірок для
конвеєра — включно з мертвою довжиною контексту `N_dead = ⌈2⁵⁶/τ²⌉`, тим, чому
статсума замерзає, поки збуджений доданок ще додатний, і розривом `6.32×` між
гаусовим гейтом і логістичним — це посібник на ~60 сторінок, *Where float64
Goes Blind*, за $19: [посилання].

У будь-якому разі спершу запустіть скрипт. Якщо його числа не збігаються з
вашою машиною — я хочу про це знати, і це для мене дорожче за $19.

---

## C. Куди це викладати (реальне вузьке місце — не текст, а дистрибуція)

Контент готовий; продажі залежать лише від того, скільки людей його побачать.
Порядок — від найдешевшого до найдорожчого за часом:

| Канал | Формат | Нотатки |
|---|---|---|
| Hacker News | звичайна submission на пост, **не** «Show HN» | Show HN — для запуску продукту; тут технічна знахідка. Найкращий час — вівторок–четвер, 14:00–17:00 UTC |
| r/MachineLearning | текстовий пост, тег `[D]` | Прибрати обидва рядки з ціною — сабреддит видаляє промо. Лишити лише скрипт |
| r/cpp, r/rust | та сама суть, приклад мовою каналу | `double` замість Python; закон той самий, бо це IEEE 754, а не Python |
| lobste.rs | submission | Потрібне запрошення; якщо немає — пропустити |
| DOU.ua | українська версія | Єдиний канал, де український текст — перевага, а не обмеження |
| Telegram-канали укр. ML/Rust | скорочена версія (перші 2 блоки + скрипт) | Повний текст не читають; потрібен хук + код |

**Правило для кожного каналу:** спочатку публікується скрипт і текст без ціни.
Рядок про посібник додається лише там, де правила каналу це дозволяють
(HN, DOU, власний блог). У r/MachineLearning — ніколи.

**Що зробити до першої публікації** (без цього посилання мертві):

1. Викласти `float64_horizons_check.py` як публічний gist — це `[посилання]` №1.
2. Вирішити, де лежить сам посібник і як надсилається після оплати PayPal
   (поточне рішення зі специфікації: PayPal invoice → відповідь із файлом).
3. Закрити питання авторства в підписі — відкрите рішення Винахідника.
