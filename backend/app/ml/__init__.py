"""Account-level machine learning for mule-account triage.

Training (`app.ml.training`, `scripts/train_model.py`) is separate from inference (`app.ml.inference`).
Models rank accounts for human review. Their scores are not probabilities of wrongdoing.
"""
