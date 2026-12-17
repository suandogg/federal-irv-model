"""Compact local recording of observed stages and independent forced counts."""
import numpy as np

from SRC.constants import PARTIES

CODES = ('', *PARTIES, 'LP', 'NP')
CODE = {name: index for index, name in enumerate(CODES)}
FORCED = {
    'forced_alp_on': ('ALP_ON_2CP', 'ON_ALP_2CP'),
    'forced_2pp': ('ALP_2PP', 'LNP_2PP'),
    'forced_3cp': tuple(f'ALP_LNP_ON_3CP_{p}' for p in ('ALP', 'LNP', 'ON')),
    'forced_4cp': tuple(f'ALP_LNP_ON_GRN_4CP_{p}' for p in ('ALP', 'LNP', 'ON', 'GRN')),
}


class Recorder:
    codes = CODES

    def __init__(self, draws, seats, weights, *, capture):
        self.weights = weights
        self.capture = capture
        self.index = 0
        self.arrays = {'runners_up': np.zeros((draws, seats), dtype=np.int8)}
        if capture:
            self.arrays['seat_primaries'] = np.zeros((draws, seats, len(PARTIES)), dtype=np.float16)
            for n in (2, 3, 4):
                self.arrays[f'stage{n}_codes'] = np.zeros((draws, seats, n), dtype=np.int8)
                self.arrays[f'stage{n}_shares'] = np.zeros((draws, seats, n), dtype=np.float16)
            for name, columns in FORCED.items():
                self.arrays[name] = np.zeros((draws, seats, len(columns)), dtype=np.float16)
                self.arrays[f'national_{name}'] = np.zeros((draws, len(columns)), dtype=np.float64)

    def observe(self, result):
        i = self.index
        self.arrays['runners_up'][i] = [CODE[p] for p in result.runner_up]
        if self.capture:
            self.arrays['seat_primaries'][i] = result[['input_' + p for p in PARTIES]].to_numpy()
            for n in (2, 3, 4):
                codes = self.arrays[f'stage{n}_codes'][i]
                shares = self.arrays[f'stage{n}_shares'][i]
                for j, field in enumerate(result[f'recorded_stage{n}']):
                    for slot, (party, share) in enumerate(field):
                        codes[j, slot] = CODE[party]
                        shares[j, slot] = share
            for name, columns in FORCED.items():
                shares = result[list(columns)].to_numpy()
                self.arrays[name][i] = shares
                self.arrays[f'national_{name}'][i] = self.weights @ shares
        self.index += 1

    def fields(self):
        if self.index != len(self.arrays['runners_up']):
            raise ValueError('Incomplete draw recording')
        return self.arrays
