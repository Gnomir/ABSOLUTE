---
name: bug_detector
description: >
  Виявлення потенційних багів та проблем у коді A.B.S.O.L.U.T.E.
  Аналізує типові патерни помилок, edge cases, race conditions,
  memory leaks, та інші проблеми. Використовуй коли підозрюєш наявність
  багу або хочеш проаналізувати код на потенційні проблеми.
---

# Skill: bug_detector

## ЗАВДАННЯ

Виявлення потенційних багів та проблем:
1. **Типові патерни помилок** — NoneType, IndexError, KeyError
2. **Edge cases** — порожні списки, нульові значення, boundary conditions
3. **Race conditions** — паралельний доступ до ресурсів
4. **Memory leaks** — циклічні посилання, великі об'єкти в пам'яті
5. **Resource management** — відкриті з'єднання, файли, сокети
6. **Error handling** — неповні try/except, swallowed exceptions

## ТИПОВІ ПАТЕРНИ ПОМИЛОК

### 1. NoneType помилки
```python
# ПАТТЕРН: використання значення без перевірки на None
result = get_value()  # може повернути None
result.field  # AttributeError

# РЕКОМЕНДАЦІЯ:
result = get_value()
if result is not None:
    result.field
```

### 2. IndexError помилки
```python
# ПАТТЕРН: доступ до елементу без перевірки довжини
items = get_list()  # може бути порожнім
first = items[0]  # IndexError

# РЕКОМЕНДАЦІЯ:
items = get_list()
if items:
    first = items[0]
```

### 3. KeyError помилки
```python
# ПАТТЕРН: доступ до словника без перевірки ключа
data = get_dict()  # може не мати ключа
value = data["key"]  # KeyError

# РЕКОМЕНДАЦІЯ:
data = get_dict()
value = data.get("key", default_value)
```

### 4. Race conditions
```python
# ПАТТЕРН: спільний ресурс без блокування
counter = 0
def increment():
    global counter
    counter += 1  # race condition

# РЕКОМЕНДАЦІЯ:
import threading
lock = threading.Lock()
def increment():
    global counter
    with lock:
        counter += 1
```

### 5. Memory leaks
```python
# ПАТТЕРН: циклічні посилання
class Node:
    def __init__(self):
        self.parent = None
        self.children = []

parent = Node()
child = Node()
child.parent = parent
parent.children.append(child)  # циклічне посилання

# РЕКОМЕНДАЦІЯ:
import weakref
class Node:
    def __init__(self):
        self.parent = None  # weakref
        self.children = []
```

### 6. Resource management
```python
# ПАТТЕРН: відкритий файл без закриття
f = open("file.txt", "r")
data = f.read()
# f не закрито!

# РЕКОМЕНДАЦІЯ:
with open("file.txt", "r") as f:
    data = f.read()
```

## EDGE CASES ДЛЯ ПЕРЕВІРКИ

### Порожні колекції
```python
# Перевіряти:
- Порожні списки: []
- Порожні словники: {}
- Порожні рядки: ""
- None значення
```

### Boundary conditions
```python
# Перевіряти:
- Мінімальні значення (0, -1, min_int)
- Максимальні значення (max_int, overflow)
- Граничні значення (min-1, max+1)
```

### Нульові значення
```python
# Перевіряти:
- Ділення на нуль
- Піднесення в степінь 0
- Логарифм від 0
- Квадратний корінь від від'ємного
```

## ФОРМАТ ЗВІТУ

### Загальна оцінка
```
СТАН КОДУ: [КРИТИЧНИЙ/УВАГА/ДОБРЕ]
- Потенційні баги: [N]
- Критичні проблеми: [N]
- Edge cases: [N]
- Проблеми безпеки: [N]
```

### Детальні знахідки
```
ФАЙЛ: <шлях>
- Рядок [N]: [тип проблеми]
  → Опис: [що трапиться]
  → Рекомендація: [як виправити]
  → Пріоритет: [критичний/високий/середній/низький]
```

### Рекомендації
```
1. [Критичні проблеми — виправити негайно]
2. [Високі проблеми — виправити до релізу]
3. [Середні проблеми — виправити поточного тижня]
4. [Низькі проблеми — покращити при наступному рефакторингу]
```

## ІНТЕГРАЦІЯ З ІНШИМИ SKILLS

- **code_quality_analyzer** — для загального аналізу якості
- **run_tests** — для запуску тестів після виправлень
- **aqua_math_guard** — для перевірки математичних формул

## ПРИКЛАД ВИКОРИСТАННЯ

```powershell
# Аналіз конкретного файлу:
# 1. Запустити skill
# 2. Вказати файл для аналізу
# 3. Отримати звіт з проблемами
# 4. Виправити критичні проблеми
# 5. Запустити тести
# 6. Зробити commit
```

## ОБМЕЖЕННЯ

- Не аналізує business logic (тільки технічні проблеми)
- Не перевіряє безпеку (є окремий security audit)
- Не аналізує performance (є окремий benchmark)
- Працює тільки з Python кодом
