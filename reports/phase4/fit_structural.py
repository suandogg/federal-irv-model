"""Record empirical and judgement-based national structural spread inputs."""
import json
import numpy as np
import pandas as pd
from history import OUT, ROOT

rows = pd.read_csv(ROOT/"data/raw/CANDIDATE_CLASSIFICATION.csv")
pairs = [float(x.PrimaryVotes.min()/x.PrimaryVotes.sum()) for _,x in
         rows[rows.ModelCategory.eq("LNP")].groupby("Electorate") if set(x.OfficialPartyCode)=={"LP","NP"}]
pairs.append(9901/(12572+9901))
result = {"on_geography":{"centre":.9,"sd":(.9-.76)/1.96,"bounds":[.76,1.04]},
          "greens_on":{"centre":.1250091195786346,"sd":(.2010647261954033-.1250091195786346)/1.96,
                       "bounds":[0,.2010647261954033]},
          "junior_share":{"centre":float(np.median(pairs)),"sd":float(np.std(pairs,ddof=1)),
                          "bounds":[0,.5],"observations":pairs}}
(OUT/"structural_fits.json").write_text(json.dumps(result,indent=2)+"\n")
print(result)
