import csv
import random
from datetime import datetime, timedelta

random.seed(31)

# ------ Experiment 1: WTP ------

def simulate_experiment1_wtp(n=30, out_path="wtp_log_simulated.csv"):
    choices = []
    now = datetime.utcnow()
    reasons = ["too_expensive", "not_sure_it_works", "dont_like_paying", "other"]

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["timestamp", "choice", "reason", "user_id"])
        writer.writeheader()

        for i in range(n):
            if random.random() < 0.4:
                choice = "yes"
                reason = ""
            else:
                choice = "no"
                reason = random.choice(reasons)

            ts = now + timedelta(seconds=i * 7)
            user_id = f"user_{i+1:03d}"

            writer.writerow({
                "timestamp": ts.isoformat(),
                "choice": choice,
                "reason": reason,
                "user_id": user_id
            })

            choices.append(choice)

    yes_count = choices.count("yes")
    no_count = choices.count("no")
    yes_rate = yes_count / n if n > 0 else 0

    return {
        "n": n,
        "yes": yes_count,
        "no": no_count,
        "yes_rate": yes_rate
    }

# ------ Experiment 2: Usability ------

def simulate_experiment2_usability(n=25, out_path="usability_log_simulated.csv"):
    results = []
    now = datetime.utcnow()

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "timestamp", "user_id",
                "understanding_pass", "next_steps_pass",
                "confidence_score"
            ]
        )
        writer.writeheader()

        for i in range(n):
            user_id = f"user_{i+1:03d}"
            ts = now + timedelta(seconds=i * 11)

            understanding_pass = 1 if random.random() < 0.85 else 0

            next_steps_pass = 1 if random.random() < 0.75 else 0

            base = random.gauss(3.8, 0.5)
            confidence_score = min(5, max(1, round(base, 1)))

            writer.writerow({
                "timestamp": ts.isoformat(),
                "user_id": user_id,
                "understanding_pass": understanding_pass,
                "next_steps_pass": next_steps_pass,
                "confidence_score": confidence_score
            })

            results.append((understanding_pass, next_steps_pass, confidence_score))

    if n == 0:
        return {"n": 0}

    understanding_rate = sum(r[0] for r in results) / n
    next_steps_rate = sum(r[1] for r in results) / n
    avg_confidence = sum(r[2] for r in results) / n

    return {
        "n": n,
        "understanding_rate": understanding_rate,
        "next_steps_rate": next_steps_rate,
        "avg_confidence": avg_confidence
    }


if __name__ == "__main__":
    e1_summary = simulate_experiment1_wtp()
    e2_summary = simulate_experiment2_usability()

    print("Experiment 1 (WTP) simulated summary:")
    print(e1_summary)
    print()
    print("Experiment 2 (Usability) simulated summary:")
    print(e2_summary)
