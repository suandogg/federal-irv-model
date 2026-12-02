# Federal model relaunch checklist

- [ ] Have the website bridge display post-leakage central primaries for merged Coalition pairs. Use the count's effective primaries and verify Bendigo in the default and ON 28 scenarios.
- [ ] Apply the owner-approved IND/OTH polling split patch. Compare the resulting targets with the source polls and verify that they total 100%.
- [ ] Prepare a fresh frozen model and poll snapshot from the exact federal release commit that Streamlit will deploy. Verify the manifest commit and bundle hashes against that release.
- [ ] Pass the parity gate against the actual frozen bundle in zero-SD and fixed-seed runs before either release goes live. Include central primaries, winners, margins and win probabilities.
