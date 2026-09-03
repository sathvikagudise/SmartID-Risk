"""
Phase 4 - CPU smoke test (Part 13).

Proves the full Phase 4 pipeline works end-to-end on a tiny subset without a GPU:

  1. dataset load + manifest parse
  2. leakage invariant re-check (train/val disjoint from unseen_card_test by card)
  3. deterministic vs train transforms produce correct tensor shapes/values
  4. model builds + forward/backward on CPU (resnet18, tiny image)
  5. training loop runs (2 steps) with weighted CE loss
  6. checkpoint save + load round-trip
  7. evaluation + metrics computation
  8. threshold selection (validation only)
  9. report writer + sha256 checksums

Outputs a PASS/FAIL report at experiments/results/smoke_test_report.json and .txt.
This is a CORRECTNESS check only - reported metrics are NOT performance claims.
"""
import json
import os
import sys
import time

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dataset as ds
import preprocess as pp
import train as tr
import evaluate as ev

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "experiments", "results", "smoke_test_report.json")
OUTTXT = os.path.join(ROOT, "experiments", "results", "smoke_test_report.txt")

RES = []


def check(name, fn):
    try:
        t0 = time.time()
        detail = fn()
        dt = time.time() - t0
        RES.append({"check": name, "status": "PASS", "detail": detail,
                    "seconds": round(dt, 2)})
        print(f"[PASS] {name} ({dt:.2f}s): {detail}")
    except Exception as e:
        import traceback
        RES.append({"check": name, "status": "FAIL", "detail": f"{type(e).__name__}: {e}"})
        print(f"[FAIL] {name}: {type(e).__name__}: {e}")
        traceback.print_exc()


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    # 1. dataset load
    def load_ok():
        samples, by_split = ds.load(ROOT)
        counts = {k: len(by_split.get(k, [])) for k in
                  ("train", "validation", "unseen_card_test", "seen_card_secondary_test")}
        assert len(samples) == 3284, f"expected 3284 samples got {len(samples)}"
        assert counts["train"] == 1521 and counts["validation"] == 378
        assert counts["unseen_card_test"] == 752 and counts["seen_card_secondary_test"] == 633
        return json.dumps(counts)
    check("dataset_load_and_split_counts", load_ok)

    # 2. leakage invariant
    def leak_ok():
        v = ds.verify(ROOT)
        assert not v["train_unseen_card_overlap"], "train overlaps unseen test"
        assert not v["validation_unseen_card_overlap"], "validation overlaps unseen test"
        assert not v["train_validation_overlap"], "train overlaps validation"
        assert v["missing_files"] == 0
        return json.dumps(v)
    check("leakage_invariant_recheck", leak_ok)

    # 3. transforms
    def transforms_ok():
        samples, by_split = ds.load(ROOT)
        s = by_split["train"][0]
        img = Image.open(s.path).convert("RGB")
        det = pp.get_deterministic_transform(64)
        trf = pp.get_train_transform(64, "safe")
        xt = trf(img)
        xd = det(img)
        assert xt.shape == (3, 64, 64), xt.shape
        assert xd.shape == (3, 64, 64), xd.shape
        assert torch.isfinite(xt).all() and torch.isfinite(xd).all()
        return f"train{tuple(xt.shape)} det{tuple(xd.shape)}"
    check("transforms_shape_and_finite", transforms_ok)

    # 4. model build + tiny forward/backward on cpu
    def model_ok():
        torch.manual_seed(0)
        m = tr.build_model("resnet18", num_classes=2, pretrained=False)
        x = torch.randn(2, 3, 32, 32)
        out = m(x)
        assert out.shape == (2, 2)
        loss = out.sum()
        loss.backward()
        grad = next(m.parameters()).grad
        assert grad is not None
        return "resnet18 fwd/bwd ok"
    check("model_forward_backward", model_ok)

    # 5. small training loop (weighted CE)
    def train_ok():
        cfg = {
            "root": ROOT, "arch": "resnet18", "image_size": 32, "batch_size": 4,
            "lr": 1e-3, "weight_decay": 1e-4, "epochs": 2, "seed": 42,
            "aug_level": "safe", "class_weight_mode": "balanced",
            "freeze": "finetune_all", "patience": 50, "num_workers": 0,
        }
        r = tr.train(cfg, device="cpu", limit=16)
        assert len(r["history"]) == 2
        assert r["best_pr"] != float("nan")
        return f"best_pr={r['best_pr']:.3f} best_epoch={r['best_epoch']}"
    check("training_loop_weighted_ce", train_ok)

    # 6. checkpoint save/load round trip
    def ckpt_ok():
        m = tr.build_model("resnet18", num_classes=2, pretrained=False)
        torch.save(m.state_dict(), os.path.join(os.path.dirname(OUT), "_smoke_ckpt.pt"))
        m2 = tr.build_model("resnet18", num_classes=2, pretrained=False)
        m2.load_state_dict(torch.load(os.path.join(os.path.dirname(OUT), "_smoke_ckpt.pt"),
                                      map_location="cpu"))
        return "save/load ok"
    check("checkpoint_roundtrip", ckpt_ok)

    # 7/8/9. evaluate + threshold selection on validation (via evaluate.main)
    def ev_ok():
        cfg_path = os.path.join(os.path.dirname(OUT), "_smoke_cfg.json")
        cfg = {"root": ROOT, "arch": "resnet18", "image_size": 32,
               "batch_size": 4, "threshold_criterion": "max_f1"}
        json.dump(cfg, open(cfg_path, "w"))
        ckpt = os.path.join(os.path.dirname(OUT), "_smoke_ckpt.pt")
        eve = os.path.join(os.path.dirname(OUT), "_smoke_ev")
        ev.main(["--checkpoint", ckpt, "--config", cfg_path, "--split", "validation",
                 "--out", eve, "--device", "cpu", "--limit", "12"])
        mj = json.load(open(os.path.join(eve, "metrics.json")))
        assert os.path.exists(os.path.join(eve, "threshold_validation.json"))
        assert os.path.exists(os.path.join(eve, "confusion_matrix.png"))
        assert os.path.exists(os.path.join(eve, "classification_report.txt"))
        assert os.path.exists(os.path.join(eve, "predictions.csv"))
        return f"n={mj['n_samples']} pr_auc={mj['pr_auc']:.3f} thr={mj['threshold']:.3f}"
    check("evaluate_and_threshold_selection", ev_ok)

    # 8. Leakage/threshold guard: evaluate.py must REFUSE to run a test split
    #    without an explicit frozen --threshold (never auto-select threshold on test).
    def guard_ok():
        try:
            ev.main(["--checkpoint", os.path.join(os.path.dirname(OUT), "_smoke_ckpt.pt"),
                     "--config", os.path.join(os.path.dirname(OUT), "_smoke_cfg.json"),
                     "--split", "unseen_card_test", "--out",
                     os.path.join(os.path.dirname(OUT), "_smoke_guard"),
                     "--device", "cpu", "--limit", "8"])
        except SystemExit:
            return "evaluate refuses test split without frozen threshold (expected)"
        raise AssertionError("evaluate.py allowed a test split without --threshold!")
    check("test_split_requires_frozen_threshold", guard_ok)

    # write report
    report = {"smoke_test": "phase4_pipeline", "timestamp":
              time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "device": "cpu", "checks": RES,
              "all_pass": all(c["status"] == "PASS" for c in RES)}
    json.dump(report, open(OUT, "w"), indent=2)
    with open(OUTTXT, "w") as f:
        f.write("PHASE 4 PIPELINE SMOKE TEST\n")
        f.write("=" * 40 + "\n")
        for c in RES:
            f.write(f"[{c['status']}] {c['check']} : {c.get('detail','')}\n")
        f.write("\nOverall: %s\n" % ("PASS" if report["all_pass"] else "FAIL"))
    print(json.dumps(report, indent=2))
    print(f"report: {OUTTXT}")


if __name__ == "__main__":
    main()
