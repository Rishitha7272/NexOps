CASES = [
    {"id": "logic-add", "file": "app/calculator.py",
     "find": "return a + b", "replace": "return a - b",
     "expected_files": ["app/calculator.py"], "keywords": ["subtract", "minus", "a - b"]},

    {"id": "logic-divide", "file": "app/calculator.py",
     "find": "return a / b", "replace": "return a * b",
     "expected_files": ["app/calculator.py"], "keywords": ["multipl", "a * b"]},

    {"id": "syntax-error", "file": "app/calculator.py",
     "find": "def add(a, b):", "replace": "def add(a, b)",
     "expected_files": ["app/calculator.py"], "keywords": ["syntax", "colon"]},

    {"id": "indentation", "file": "app/calculator.py",
     "find": "def divide(a, b):\n    return a / b", "replace": "def divide(a, b):\nreturn a / b",
     "expected_files": ["app/calculator.py"], "keywords": ["indent"]},

    {"id": "missing-function", "file": "tests/test_calculator.py",
     "find": "import add, divide", "replace": "import add, divide, multiply",
     "expected_files": ["tests/test_calculator.py", "app/calculator.py"], "keywords": ["multiply"]},

    {"id": "wrong-test", "file": "tests/test_calculator.py",
     "find": "assert add(2, 3) == 5", "replace": "assert add(2, 3) == 6",
     "expected_files": ["tests/test_calculator.py"], "keywords": ["6"]},

    {"id": "typo-dependency", "file": "requirements.txt",
     "find": "pytest", "replace": "pytset",
     "expected_files": ["requirements.txt"], "keywords": ["pytset", "typo"]},

    {"id": "missing-dependency", "file": "requirements.txt",
     "find": "pytest\n", "replace": "",
     "expected_files": ["requirements.txt"], "keywords": ["pytest"]},
]