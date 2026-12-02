"""Ordered native count workers. All randomness stays in the serial producer."""
from itertools import islice


_static = None


def initialise(matrices, params, evidence, calibration):
    global _static
    _static = matrices, params, evidence, calibration


def count_one(task):
    from .forecast_engine import count

    matrices, params, evidence, calibration = _static
    adjusted, overrides = task
    return count(adjusted, matrices, {**params, **overrides}, evidence, calibration)


def ordered_counts(prepared, matrices, params, evidence, calibration, workers):
    """Bound queued batches and return counts in the original draw order."""
    if workers == 1:
        from .forecast_engine import count

        for national, adjusted, draw_params in prepared:
            yield national, count(adjusted, matrices, draw_params, evidence, calibration)
        return

    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=workers, initializer=initialise,
                             initargs=(matrices,params,evidence,calibration)) as pool:
        while batch := list(islice(prepared,workers*4)):
            tasks = ((adjusted,{key:value for key,value in draw_params.items()
                                if key not in params or params[key] is not value})
                     for _,adjusted,draw_params in batch)
            for (national,_,_),result in zip(batch,pool.map(count_one,tasks,chunksize=1),strict=True):
                yield national,result
