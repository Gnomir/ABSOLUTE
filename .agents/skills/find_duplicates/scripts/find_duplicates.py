import os
import hashlib
import ast
from collections import defaultdict
import argparse

def get_file_hash(filepath):
    with open(filepath, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

def find_exact_file_duplicates(search_paths):
    hashes = defaultdict(list)
    for path in search_paths:
        for root, dirs, files in os.walk(path):
            if '.venv' in root or '__pycache__' in root or '.git' in root or 'node_modules' in root:
                continue
            for file in files:
                filepath = os.path.join(root, file)
                try:
                    h = get_file_hash(filepath)
                    hashes[h].append(filepath)
                except Exception:
                    pass
    
    duplicates = {h: paths for h, paths in hashes.items() if len(paths) > 1}
    return duplicates

def find_code_duplicates(search_paths):
    # Finds functions/classes with the same exact AST dump (structural similarity)
    # ignoring line numbers
    code_blocks = defaultdict(list)
    for path in search_paths:
        for root, dirs, files in os.walk(path):
            if '.venv' in root or '__pycache__' in root or '.git' in root or 'node_modules' in root:
                continue
            for file in files:
                if not file.endswith('.py'):
                    continue
                filepath = os.path.join(root, file)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        tree = ast.parse(f.read(), filename=filepath)
                    
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                            dump = ast.dump(node, annotate_fields=False)
                            # add length filter to avoid tiny functions
                            if len(dump) > 150:
                                code_blocks[dump].append(f"{filepath}::{node.name} (line {node.lineno})")
                except Exception:
                    pass
    
    duplicates = {dump: locs for dump, locs in code_blocks.items() if len(locs) > 1}
    return duplicates

def main():
    parser = argparse.ArgumentParser(description="Find duplicates in project")
    parser.add_argument('paths', nargs='+', help="Directories to search")
    parser.add_argument('--type', choices=['files', 'code', 'both'], default='both', help="Type of duplicates to search")
    args = parser.parse_args()

    if args.type in ['files', 'both']:
        print("=== Exact File Duplicates ===")
        file_dups = find_exact_file_duplicates(args.paths)
        for h, paths in file_dups.items():
            print(f"Hash {h[:8]}... found in {len(paths)} files:")
            for p in paths:
                print(f"  - {p}")
        if not file_dups:
            print("No exact file duplicates found.")
        print()

    if args.type in ['code', 'both']:
        print("=== Code Duplicates (Functions/Classes with identical structure) ===")
        code_dups = find_code_duplicates(args.paths)
        for dump, locs in code_dups.items():
            print(f"\nDuplicate structural block found in {len(locs)} locations:")
            for loc in locs:
                print(f"  - {loc}")
        if not code_dups:
            print("No code duplicates found.")

if __name__ == '__main__':
    main()
