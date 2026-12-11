"""Use the same rounding for transcendental functions on Darwin and wasm."""
from decimal import Decimal, localcontext
from functools import lru_cache


@lru_cache(8192)
def log(value):
    with localcontext(prec=36):
        return float(Decimal.from_float(float(value)).ln())


@lru_cache(8192)
def exp(value):
    with localcontext(prec=36):
        return float(Decimal.from_float(float(value)).exp())
