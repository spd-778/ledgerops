"""Retrain a candidate model. Never auto-promotes: promotion needs a named
human approver via ai.registry.promote_model after validation review.
Run: python -m ai.retrain
"""
from .train import run

if __name__ == "__main__":
    summary = run()
    print(f"Candidate registered: {summary['champion']} "
          f"{summary['registry_entry']['version']} (status=candidate, not promoted)")
