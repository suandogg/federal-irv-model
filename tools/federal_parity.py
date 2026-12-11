"""All identity and order fields are exact. Numeric limits in percentage points."""
import math


def compare(actual, expected, limit=1e-9):
    worst = 0.0
    def visit(a, b, key=''):
        nonlocal worst
        if isinstance(b, dict):
            if a.keys() != b.keys():
                raise ValueError('Field mismatch')
            for k in b:
                visit(a[k], b[k], k)
        elif isinstance(b, list):
            for left, right in zip(a,b,strict=True):
                visit(left, right, key)
        elif isinstance(b, float):
            error = abs(a-b)*(1 if key=='share' else 100)
            if not math.isfinite(error) or error > limit:
                raise ValueError(f'{key} differs by {error} pp')
            worst = max(worst,error)
        elif a != b:
            raise ValueError(f'{key}: {a} != {b}')
    visit(actual, expected)
    return worst
