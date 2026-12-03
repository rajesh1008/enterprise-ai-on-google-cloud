python -m gcplab.evalharness.lab
python -m gcplab.evalharness.validate --judge J0 --validation candidate_sample_2.4.0
python -m gcplab.evalharness.gate --candidate drafting-2.4.0 --judge J0 --validation dev_2.3.0
python -m gcplab.evalharness.gate --candidate drafting-2.4.0 --judge J2 --validation candidate_sample_2.4.0
