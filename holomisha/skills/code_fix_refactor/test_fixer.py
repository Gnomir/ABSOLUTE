#!/usr/bin/env python3
"""
Simple test to verify the code fixer functionality
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from skills.code_fix_refactor.code_fixer_refactorer import LinearMathematicsCodeProcessor

def test_fixer():
    processor = LinearMathematicsCodeProcessor()
    
    print("Testing the code fixer with specific examples:")
    
    # Test 1: Missing colon
    print("\n1. Testing missing colon fix:")
    code1 = "if x > 5\n    print('hello')"
    print(f"Before: {repr(code1)}")
    result1 = processor.process_code(code1)
    print(f"After:  {repr(result1['fixed_code'])}")
    print(f"Issues: {result1['issues_detected']}")
    
    # Test 2: Security issue with eval
    print("\n2. Testing security fix for eval:")
    code2 = 'def test():\n    result = eval(user_input)\n    return result'
    print(f"Before: {repr(code2)}")
    result2 = processor.process_code(code2)
    print(f"After:  {repr(result2['fixed_code'])}")
    print(f"Issues: {result2['issues_detected']}")
    
    # Test 3: Redundant boolean
    print("\n3. Testing redundant boolean fix:")
    code3 = 'if x > 0 and x > 0:\n    return True'
    print(f"Before: {repr(code3)}")
    result3 = processor.process_code(code3)
    print(f"After:  {repr(result3['fixed_code'])}")
    print(f"Issues: {result3['issues_detected']}")
    
    # Test 4: Trailing whitespace
    print("\n4. Testing trailing whitespace fix:")
    code4 = 'def test():  \n    x = 5  \n    return x'
    print(f"Before: {repr(code4)}")
    result4 = processor.process_code(code4)
    print(f"After:  {repr(result4['fixed_code'])}")
    print(f"Issues: {result4['issues_detected']}")
    
    # Test 5: Mixed indentation
    print("\n5. Testing mixed indentation fix:")
    code5 = 'def test():\n\t    x = 5\n    \ty = 6\n    return x + y'
    print(f"Before: {repr(code5)}")
    result5 = processor.process_code(code5)
    print(f"After:  {repr(result5['fixed_code'])}")
    print(f"Issues: {result5['issues_detected']}")

if __name__ == "__main__":
    test_fixer()