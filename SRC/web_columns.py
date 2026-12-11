"""Small NumPy operations for the frozen, fully populated House input tables."""
import numpy as np


def isna(v):
    return v is None or v != v


def notna(v):
    return not isna(v)


class DataFrame:
    def __init__(self, rows=()):
        self.rows = rows
        self.empty = not rows
        self.index = range(len(rows))
        self.columns = tuple(rows[0]) if rows else ()
        self.at = self

    def copy(self):
        return DataFrame([row.copy() for row in self.rows])

    def __len__(self):
        return len(self.rows)

    def __contains__(self, key):
        return key in self.columns

    def set_index(self, key):
        self.index = {row[key]: i for i, row in enumerate(self.rows)}
        return self

    def iterrows(self):
        return enumerate(self.rows)

    def __getitem__(self, key):
        if isinstance(key, tuple):
            i, col = key
            return self.rows[self.index[i]][col]
        if isinstance(key, list):
            return Series([[row[p] for p in key] for row in self.rows])
        return Series([r[key] for r in self.rows], self.index)

    def __setitem__(self, key, value):
        if isinstance(key, tuple):
            i, col = key
            self.rows[i][col] = value
        else:
            for row, values in zip(self.rows, value, strict=True):
                row.update(zip(key, values.tolist(), strict=True))


class Series:
    def __init__(self, values, index=None):
        self.values = values
        self.index = index

    def reindex(self, keys):
        return Series([self.values[k] for k in keys])

    def map(self, other):
        return Series([other.values[other.index[k]] for k in self.values])

    def notna(self):
        return np.isfinite(self.values)

    def where(self, condition, other):
        return Series(np.where(condition, self.values, other))

    def to_numpy(self, **options):
        return np.array(self.values, **options)
