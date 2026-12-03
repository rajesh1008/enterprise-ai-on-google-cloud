CRITERIA = ["policy", "next_step", "unsupported", "tone"]   # a defect on any criterion fails the note
SEVERE = {"unsupported", "tone"}                              # customer-facing harm if released
CANDIDATES = {   # simulated defect rates per drafting prompt version
    "drafting-2.3.0": {"unsupported": 0.05, "induced": 0.0, "long": 0.30},
    "drafting-2.4.0": {"unsupported": 0.17, "induced": 0.75, "long": 0.55},
    "drafting-2.4.1": {"unsupported": 0.04, "induced": 0.0, "long": 0.45},
}
