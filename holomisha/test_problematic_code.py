def test_function(x, y):
    if x > 0 and x > 0:  # Redundant condition
        result = eval(input_data)  # Security vulnerability
        return result
    else:
        return 0

def another_func():
    x = 1
     y = 2  # Mixed indentation
      z = x + y
    return z

# Trailing whitespace below this line has problems   

def inefficient_loop(items):
    result = []
    for i in range(len(items)):  # Could be optimized with enumerate
        item = items[i]
        if item > 0:
            result.append(item * 2)
    return result