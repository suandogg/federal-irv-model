# How federal forecast uncertainty works

The model starts with national primary votes from a polling average or a set of scenario inputs. It draws correlated changes to those votes, so parties can move together or in opposite directions and the shares still total 100%. National errors can have heavy tails, which allow for unusually large polling misses. The model allows more time for votes to move when the election is further away.

Each draw also varies state and local swings, preference transfers and how ballots move through the count. A shared shock lets established Independent seats strengthen or weaken together. The model carries ballots by their first-preference candidate as candidates are excluded. Several inputs, including the geography of One Nation’s vote and the default Liberal–National split, can vary across draws.

We checked calibration on two federal elections, 2022 and 2025. Close seats here are those where the eventual winner finished less than two percentage points above 50%. In held-out tests of the adopted settings, the nominal 80% interval covered 77% of close-seat margins in 2022 and 43% in 2025. The nominal 95% interval covered 92% in 2022 and 79% in 2025. The samples were 13 and 14 seats respectively. Both intervals remained too narrow in 2025.

Some inputs rely on judgement. One Nation has little comparable federal polling history at its current support, so the model uses an extra allowance for national error at high support. The Coalition-to-One Nation preference spreads also rely on sparse evidence. The model scales independent seat residuals by 1.5 as an empirical calibration adjustment. Tests that increased shared state and seat-class shocks improved winner probability scores but reduced close-seat coverage. The release uses the 1.5 factor without an extra multiplier on shared shocks.

Published probabilities use at least 10,000 draws. A minority support route shows whether parties or crossbenchers have enough seats to reach a majority if they agree to work together. It does not predict those agreements.
