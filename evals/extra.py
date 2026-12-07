CALC = "app/calculator.py"
TEST = "tests/test_calculator.py"
CI = ".github/workflows/ci.yml"
REQ = "requirements.txt"

CASES = [
    # --- code bugs ---
    {"id": "name-error", "file": CALC, "find": "return a + b", "replace": "return a + c",
     "expected_files": [CALC], "keywords": ["nameerror", "not defined", "undefined"]},

    {"id": "type-error", "file": CALC, "find": "return a + b", "replace": "return a + str(b)",
     "expected_files": [CALC], "keywords": ["typeerror", "str", "unsupported operand"]},

    {"id": "missing-return", "file": CALC, "find": "return a + b", "replace": "a + b",
     "expected_files": [CALC], "keywords": ["return", "none"]},

    {"id": "off-by-one", "file": CALC, "find": "return a + b", "replace": "return a + b + 1",
     "expected_files": [CALC], "keywords": ["+ 1", "extra", "off-by-one", "additional"]},

    {"id": "swapped-args", "file": CALC, "find": "return a / b", "replace": "return b / a",
     "expected_files": [CALC], "keywords": ["b / a", "swap", "reversed", "order"]},

    {"id": "renamed-function", "file": CALC, "find": "def add(a, b):", "replace": "def add_numbers(a, b):",
     "expected_files": [CALC, TEST], "keywords": ["add_numbers", "renamed", "cannot import"]},

    {"id": "extra-parameter", "file": CALC,
     "find": "def add(a, b):\n    return a + b", "replace": "def add(a, b, c):\n    return a + b + c",
     "expected_files": [CALC, TEST], "keywords": ["positional", "missing", "argument"]},

    {"id": "broken-package-init", "file": "app/__init__.py", "find": "", "replace": "import nonexistent_module\n",
     "expected_files": ["app/__init__.py"], "keywords": ["nonexistent_module"]},

    # --- test bugs ---
    {"id": "module-typo", "file": TEST, "find": "from app.calculator", "replace": "from app.calculater",
     "expected_files": [TEST], "keywords": ["calculater", "typo", "misspel"]},

    {"id": "zero-division-test", "file": TEST, "find": "divide(10, 2)", "replace": "divide(10, 0)",
     "expected_files": [TEST, CALC], "keywords": ["zero"]},

    {"id": "wrong-function-in-test", "file": TEST, "find": "assert divide(10, 2) == 5", "replace": "assert add(10, 2) == 5",
     "expected_files": [TEST], "keywords": ["add(10, 2)", "12", "instead of divide", "wrong function"]},

    # --- CI config bugs ---
    {"id": "pytest-wrong-path", "file": CI, "find": "pytest -v tests/", "replace": "pytest -v test/",
     "expected_files": [CI], "keywords": ["test/", "path", "directory"]},

    {"id": "requirements-path-typo", "file": CI, "find": "pip install -r requirements.txt", "replace": "pip install -r requirement.txt",
     "expected_files": [CI], "keywords": ["requirement.txt", "typo", "path"]},

    {"id": "bad-python-version", "file": CI, "find": 'python-version: "3.11"', "replace": 'python-version: "3.1"',
     "expected_files": [CI], "keywords": ["3.1", "version"]},

    # --- dependency bugs ---
    {"id": "nonexistent-package-version", "file": REQ, "find": "pytest\n", "replace": "pytest==99.0.0\n",
     "expected_files": [REQ], "keywords": ["99", "version", "no matching"]},
]