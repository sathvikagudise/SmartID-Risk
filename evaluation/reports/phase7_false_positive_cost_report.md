# Phase 7.4 — False-Positive Cost Analysis

## 1. Objective

Quantify the operational consequences of false positives in the current SmartID Risk
design. The analysis distinguishes ML-level false positives, risk-engine band decisions,
operational review/escalation, and actual financial loss. These are NOT automatically
equivalent.

## 2. FP Definitions

### A. ML-level FP (EXP003)
A BONAFIDE document classified as FORGED by the frozen EXP003 model at threshold 0.435.
Observed: 226 out of 300 unseen-card BONAFIDE samples (FPR 75.3%).

### B. Policy-level FP
A legitimate/expected-low-risk scenario incorrectly assigned a higher risk band, ONLY
where explicit ground truth exists. This requires (a) the ML score to be fused, AND
(b) the fused score to cross a band boundary. In the current architecture, the ML
score is **NOT fused** (see Section 10). Policy-level FP from ML is therefore **zero**
in the current system.

### C. Operational FP
A legitimate onboarding attempt incorrectly sent to manual review, rejection, or
escalation. This depends on (a) the risk band assigned, AND (b) the operational
response to that band. The current system has no operational response rules; risk
bands are informational.

### D. Financial FP
An operational false positive that causes an explicitly modeled business cost (e.g.,
manual review labor, customer abandonment, merchant churn). These costs are
**hypothetical** and labeled as such throughout.

**Critical distinction:** An ML-level FP does NOT automatically become a policy FP
or operational FP. The current architecture prevents this by design.

## 3. Phase 7.3 Evidence (Frozen EXP003)

| Metric | Value |
|--------|------:|
| Unseen-card BONAFIDE count | 300 |
| Unseen-card FORGED count | 452 |
| Total unseen-card samples | 752 |
| Frozen threshold | 0.435 |
| ML false positives (BONAFIDE -> FORGED) | **226** |
| ML false negatives (FORGED -> BONAFIDE) | **175** |
| ML true positives | 277 |
| ML true negatives | 74 |
| FPR | **0.7533** (75.3%) |
| FNR | 0.3872 (38.7%) |
| Precision | 0.5507 |
| Recall | 0.6128 |
| F1 | 0.5801 |
| ROC-AUC | 0.4386 (below chance) |

Source: `evaluation/reports/phase7_heldout_ml_evaluation_report.md` §7,
independently reproduced across 4 runs (§17), 0 mismatches.

**What these numbers represent:** 75.3% of BONAFIDE samples in the frozen
unseen-card test set were classified as FORGED by EXP003 at the frozen threshold.
This is a dataset-specific held-out result, not a production traffic estimate.

## 4. Current Architecture Relationship

### 4.1 ML score is NOT wired into the risk engine

The frozen EXP003 checkpoint (threshold 0.435) is deliberately kept OUT of the
risk engine policy. Evidence from the codebase:

- `policies/bands.py`: `ml_operating_threshold: null`
- `evidence/forgery.py`: `forgery_ml` evidence record is always `UNAVAILABLE`
  (`not_wired`), never fused
- `fusion/fusion.py`: only `AVAILABLE` evidence participates in scoring
- `phase5_risk_engine_design.md` §10: "The ML operating threshold (0.435,
  frozen) is a model property; risk-band boundaries are policy thresholds"
- `phase7_heldout_ml_evaluation_report.md` §16: "The frozen ML threshold
  (0.435) is deliberately kept OUT of the risk engine policy"

**Consequence:** In the current system, every EXP003 ML false positive has
**zero direct impact** on the risk-engine band decision. The ML model's 75.3%
FPR on unseen BONAFIDE does NOT translate to any operational escalation, manual
review, or rejection in the current architecture.

### 4.2 What the risk engine actually uses

| Evidence source | Weight | Status | Risk contribution |
|----------------|-------:|--------|-------------------|
| face | 0.40 | AVAILABLE (when face detected) | cosine similarity mapped |
| image_forgery | 0.35 | AVAILABLE (heuristic only) | weighted heuristic score |
| ocr_quality | 0.25 | AVAILABLE (when OCR runs) | avg confidence |
| forgery_ml | — | **UNAVAILABLE** (not wired) | **none** |
| liveness | — | UNAVAILABLE (stub) | none |

The risk engine fuses face + heuristic forgery + OCR. The ML model is absent.

### 4.3 Hypothetical: IF the ML were wired in

If a future Phase 6+ integration wired the EXP003 checkpoint into `forgery_ml`
(as proposed in `phase5_risk_engine_design.md` §5.3), THEN:

- The `forgery_ml` evidence record would become AVAILABLE
- Its `forgery_ml_flagged` binary (threshold 0.435) would contribute to the
  `image_forgery` bundle (or as a separate record, per double-count policy)
- At the current unseen-card distribution (300 BONAFIDE, 452 FORGED):
  - 226 BONAFIDE would be flagged as FORGED by the ML
  - 175 FORGED would be missed (FNR 38.7%)
  - The risk-engine band would depend on how this signal interacts with face
    and OCR evidence, NOT on the ML flag alone

This wiring does NOT currently exist. The cost analysis below models it as a
hypothetical scenario.

## 5. Cost-Model Methodology

### 5.1 Notation

| Symbol | Meaning |
|--------|---------|
| N | Total onboarding attempts in a period |
| p_legit | Proportion of legitimate (BONAFIDE) documents |
| p_forged | Proportion of forged documents (= 1 - p_legit) |
| FPR_ML | ML false-positive rate on BONAFIDE (observed: 0.7533) |
| FNR_ML | ML false-negative rate on FORGED (observed: 0.3872) |
| r_review | Probability a ML FP triggers manual review |
| C_review | Hypothetical cost per manual review |
| r_escalate | Probability a review leads to escalation |
| C_escalate | Hypothetical cost per escalation |
| r_reject | Probability a FP leads to customer rejection |
| C_reject | Hypothetical cost per legitimate customer rejected |

### 5.2 Expected FP operational cost (hypothetical)

```
Expected FP count = N × p_legit × FPR_ML
Expected reviews = FP_count × r_review
Expected review cost = reviews × C_review
Expected escalations = reviews × r_escalate
Expected escalation cost = escalations × C_escalate
Expected rejections = FP_count × r_reject
Expected rejection cost = rejections × C_reject

Total expected FP cost = review_cost + escalation_cost + rejection_cost
```

### 5.3 Expected FN operational cost (hypothetical)

```
Expected FN count = N × p_forged × FNR_ML
Expected fraud losses = FN_count × p_fraud_success × C_fraud
```

Where `p_fraud_success` is the probability a missed forgery results in actual
loss (hypothetical, not measured).

## 6. Base Illustrative Scenario

### Assumptions (ALL HYPOTHETICAL)

| Parameter | Value | Label |
|-----------|-------|-------|
| N (monthly onboarding attempts) | 10,000 | Hypothetical sensitivity assumption |
| p_legit (legitimate documents) | 0.80 | Hypothetical sensitivity assumption |
| p_forged (forged documents) | 0.20 | Hypothetical sensitivity assumption |
| FPR_ML (unseen-card) | 0.7533 | Observed (Phase 7.3) |
| FNR_ML (unseen-card) | 0.3872 | Observed (Phase 7.3) |

### Expected counts

| Quantity | Calculation | Value |
|----------|-------------|------:|
| Legitimate attempts | 10,000 x 0.80 | 8,000 |
| Forged attempts | 10,000 x 0.20 | 2,000 |
| ML false positives | 8,000 x 0.7533 | **6,026** |
| ML true negatives | 8,000 x (1 - 0.7533) | 1,974 |
| ML true positives | 2,000 x (1 - 0.3872) | 1,226 |
| ML false negatives | 2,000 x 0.3872 | 774 |

### Sensitivity to legitimate proportion

| p_legit | FP count (N=10,000) | FN count |
|---------|--------------------:|---------:|
| 0.90 | 6,780 | 387 |
| 0.80 | 6,026 | 774 |
| 0.70 | 5,273 | 1,162 |
| 0.60 | 4,520 | 1,549 |
| 0.50 | 3,767 | 1,936 |

At any plausible legitimate proportion, the ML FP count is substantial
(3,767 to 6,780 per 10,000 attempts).

## 7. Sensitivity Analysis

### 7.1 FP review cost sensitivity

| C_review (per review) | r_review | Reviews | Review cost |
|-----------------------|--------:|--------:|------------:|
| $5 | 100% | 6,026 | $30,130 |
| $10 | 100% | 6,026 | $60,260 |
| $20 | 50% | 3,013 | $60,260 |
| $50 | 20% | 1,205 | $60,260 |
| $10 | 50% | 3,013 | $30,130 |
| $5 | 50% | 3,013 | $15,065 |

### 7.2 Escalation sensitivity

| r_escalate | C_escalate | Escalations | Escalation cost |
|-----------:|-----------:|------------:|----------------:|
| 10% | $100 | 301 | $30,130 |
| 20% | $100 | 603 | $60,260 |
| 10% | $500 | 301 | $150,650 |
| 5% | $200 | 151 | $30,130 |

### 7.3 Rejection sensitivity

| r_reject | C_reject (per lost customer) | Rejections | Rejection cost |
|---------:|-----------------------------:|-----------:|---------------:|
| 5% | $500 | 301 | $150,650 |
| 10% | $500 | 603 | $301,300 |
| 5% | $1,000 | 301 | $301,300 |
| 2% | $2,000 | 121 | $241,040 |

### 7.4 Combined FP cost ranges (monthly, N=10,000)

| Scenario | Review | Escalation | Rejection | Total |
|----------|-------:|-----------:|----------:|------:|
| Conservative | $15,065 | $15,065 | $150,650 | **$180,780** |
| Moderate | $30,130 | $30,130 | $150,650 | **$210,910** |
| Aggressive | $60,260 | $150,650 | $301,300 | **$512,210** |

**ALL values are hypothetical.** They illustrate the magnitude of operational
burden IF the ML were wired into a production system with these assumed
parameters. The actual costs depend on Razorpay's real (unknown to this project)
review processes, escalation paths, and customer economics.

### 7.5 FN cost sensitivity (forged documents missed)

| C_fraud (per missed forgery) | p_fraud_success | FN cost |
|-----------------------------:|----------------:|--------:|
| $100 | 10% | $7,740 |
| $500 | 10% | $38,700 |
| $1,000 | 20% | $154,800 |
| $5,000 | 5% | $193,500 |

FN costs are also hypothetical and depend on what proportion of missed forgeries
actually result in financial loss (unknown).

## 8. FP vs FN Trade-Off

### 8.1 Current operating point (threshold 0.435)

| Error type | Count (unseen) | Rate | Operational meaning |
|------------|---------------:|-----:|---------------------|
| FP (BONAFIDE -> FORGED) | 226 | 75.3% | Legitimate documents flagged as suspicious |
| FN (FORGED -> BONAFIDE) | 175 | 38.7% | Forged documents not flagged |

### 8.2 Trade-off discussion

Raising the threshold would reduce FP (fewer legitimate documents flagged) but
increase FN (more forged documents missed). Lowering the threshold would do the
opposite. The current threshold (0.435) was selected to maximize F1 on validation,
which balances precision and recall.

**However:** the threshold is frozen and ML experimentation is CLOSED. This
analysis does NOT recommend changing the threshold. It quantifies the consequences
of the CURRENT operating point.

### 8.3 Comparison across EXP001/EXP002/EXP003

| Experiment | Threshold | Unseen FPR | Unseen FNR | Unseen F1 |
|------------|----------:|-----------:|-----------:|----------:|
| EXP001 (128) | 0.28 | 100.0% | 11.9% | 0.692 |
| EXP002 (224, safe) | 0.25 | 82.0% | 36.3% | 0.584 |
| EXP003 (224, none) | 0.435 | 75.3% | 38.7% | 0.580 |

EXP003 has the lowest FPR of the three but the highest threshold. The trade-off
is threshold-dependent and should not be over-read.

## 9. Subgroup Cost Concentration

### 9.1 FP concentration by document type (unseen-card)

| Document type | BONAFIDE count | FP count | FP rate | Share of all FP |
|---------------|---------------:|---------:|--------:|----------------:|
| singapore | 84 | 84 | 100.0% | 37.2% |
| netherland | 93 | 83 | 89.2% | 36.7% |
| chinese2 | 123 | 59 | 48.0% | 26.1% |

These three document types account for **100%** of all FP (226/226). They are
the types absent from validation. No other document type contributed FPs.

### 9.2 FP concentration by device (unseen-card)

| Device | BONAFIDE count | FP count | FP rate | Share of all FP |
|--------|---------------:|---------:|--------:|----------------:|
| huawei | 100 | 80 | 80.0% | 35.4% |
| iphone15 | 100 | 73 | 73.0% | 32.3% |
| scan | 100 | 73 | 73.0% | 32.3% |

FPs are distributed across all three device types present in unseen BONAFIDE.

### 9.3 Operational burden implication

If the ML were wired into production, the FP burden would fall
**disproportionately** on singapore and netherland document types. This could
create uneven operational burden: merchants submitting documents from these
regions would face substantially higher review/escalation rates than merchants
from other regions.

**Caveat:** This is observed from the held-out dataset, not proven to reflect
production distribution. The data do not support claims about demographic
discrimination; they show dataset-specific error concentration.

## 10. Risk-Engine Interaction

### 10.1 Current architecture: ML FP has NO impact

| Layer | ML FP effect |
|-------|-------------|
| ML classification | EXP003 classifies 226/300 BONAFIDE as FORGED |
| Evidence layer | `forgery_ml` record is always `UNAVAILABLE` |
| Fusion | `UNAVAILABLE` evidence never participates in scoring |
| Band decision | Unaffected by ML FP |
| Operational response | No escalation triggered by ML FP |

**The ML false-positive count is a research finding, not an operational event.
In the current system, it causes zero reviews, zero escalations, and zero
rejections.**

### 10.2 Hypothetical: IF ML were wired in

If `forgery_ml` became AVAILABLE via a future Phase 6+ integration:

- The ML flag would contribute to the `image_forgery` bundle weight (0.35)
- A BONAFIDE document flagged by ML AND having high heuristic forgery AND poor
  face match could produce HIGH via the `forged_document_high` gate
- A BONAFIDE document flagged by ML but with strong face match and clean OCR
  could still land in LOW/MEDIUM depending on the fused score
- The actual band outcome depends on the FULL evidence vector, not the ML flag
  alone

### 10.3 Double-count guard

If both `image_forgery` (heuristic) and `forgery_ml` (ML) were AVAILABLE in the
same `id_image` double-count group, only one would be fused (priority:
`image_forgery`). The other would be surfaced as a `double_count_blocked` reason.
This limits the ML's influence to at most one evidence record.

## 11. Hypothetical Operational Implications

### 11.1 IF the ML were wired into production

Under the base scenario (N=10,000, p_legit=0.80):

- **6,026 documents** would be flagged as suspicious by the ML
- **6,026 manual reviews** (if r_review=100%) at $10/review = $60,260/month
- **603 escalations** (if r_escalate=10%) at $100/escalation = $60,260/month
- **301 rejections** (if r_reject=5%) at $500/rejected customer = $150,650/month
- **Total hypothetical: $271,170/month** (moderate scenario)

### 11.2 IF the ML is NOT wired (current state)

- **Zero** ML-triggered reviews, escalations, or rejections
- **Zero** ML-related operational cost
- The risk engine operates on heuristic forgery + face + OCR only
- The ML finding is a research artifact, not an operational input

### 11.3 Key insight

The FP cost is **entirely conditional** on whether the ML is wired into the
risk engine. In the current architecture, it is not. The cost model below
quantifies the hypothetical cost of wiring, not the current operational cost.

## 12. Limitations

- **All costs are hypothetical.** No real Razorpay review costs, escalation
  costs, customer acquisition costs, or fraud loss rates are known to this
  project.
- **Unknown real traffic volume.** N=10,000 is illustrative, not actual.
- **Unknown legitimate/risky mixture.** p_legit=0.80 is assumed, not measured.
- **Unknown operational review rate.** r_review varies by policy.
- **Unknown downstream customer-value impact.** C_reject is hypothetical.
- **Dataset is not production population.** FantasyID (CC-BY-4.0) is a
  research dataset, not merchant onboarding traffic.
- **Held-out dataset is not actual merchant onboarding traffic.** The unseen-card
  test set has a specific distribution (netherland/singapore/chinese2 documents)
  that may not match production.
- **ML FP does not automatically become financial loss.** The cost chain
  (ML FP -> policy FP -> operational FP -> financial FP) has multiple
  conditional steps, only the first of which is observed.
- **No causal production cost measurement.** This is a forward-looking
  hypothetical analysis, not a retrospective audit.
- **Threshold is frozen.** No optimization is performed or recommended.
- **Subgroup samples are small.** Some document types have n<15 in the unseen
  set; FP rates for these types are unreliable.

## 13. What the Analysis Proves

1. The frozen EXP003 model has a 75.3% false-positive rate on unseen-card
   BONAFIDE documents at threshold 0.435 (observed, reproduced).
2. In the current architecture, the ML score is NOT wired into the risk engine;
   therefore the 75.3% FPR has ZERO operational impact today.
3. IF the ML were wired in, the FP count would be substantial (3,767-6,780 per
   10,000 attempts at plausible p_legit), creating meaningful hypothetical
   review/escalation/rejection costs.
4. FP burden would concentrate on singapore/netherland/chinese2 document types
   (100% of FP), potentially creating uneven operational burden.
5. The FP/FN trade-off is real but the threshold is frozen; no optimization is
   performed.

## 14. What the Analysis Does NOT Prove

1. It does NOT prove that Razorpay faces $X in FP costs. All costs are
   hypothetical sensitivity assumptions.
2. It does NOT prove that 75.3% of production documents would be rejected. The
   correct interpretation is: "75.3% of BONAFIDE samples in the frozen unseen-card
   test were classified as FORGED at the frozen threshold."
3. It does NOT prove that the model should or should not be wired into the risk
   engine. That is a human decision informed by this analysis.
4. It does NOT prove demographic discrimination. The document-type concentration
   is a dataset-specific finding, not a demographic claim.
5. It does NOT prove that the current heuristic-only risk engine is adequate.
   The heuristic engine has its own limitations (not measured here).
6. It does NOT prove that a different threshold would be better. The threshold
   is frozen and no optimization is performed.

## 15. Warnings

| ID | Description |
|----|-------------|
| W2 | Live-image E2E not validated (stored images only) |
| W3 | Frontend tests cannot run (vitest absent) |
| W4 | Cross-device/cross-document generalization gap documented; no remediation without human decision |
| W6 | All cost figures in this report are hypothetical sensitivity assumptions, not real business data |

## 16. Blockers

**NEW BLOCKERS: 0**

No new blockers discovered during Phase 7.4 analysis.

## 17. Conclusion

The frozen EXP003 ML model has a severe false-positive problem (75.3% FPR on
unseen BONAFIDE). However, in the current SmartID Risk architecture, this
finding has **zero operational impact** because the ML score is deliberately
kept OUT of the risk engine. The FP cost is entirely conditional on a future
wiring decision that has not been made.

If the ML were wired in, the operational burden would be substantial and
concentrated on specific document types (singapore, netherland, chinese2). The
hypothetical monthly cost ranges from $180K (conservative) to $512K (aggressive)
per 10,000 onboarding attempts, depending on review/escalation/rejection rates
and per-unit costs. These figures are sensitivity assumptions, not real business
data.

The analysis reinforces the Phase 7.3 recommendation: **do NOT wire the ML into
production until the generalization gap is addressed.** The current heuristic-only
risk engine avoids the ML's FP burden entirely.

## 18. Exact Next Recommended Phase

```
PHASE 7.4:
FALSE-POSITIVE COST ANALYSIS COMPLETE

ML FALSE-POSITIVE ANALYSIS:
COMPLETE

COST MODEL:
COMPLETE WITH HYPOTHETICAL ASSUMPTIONS

PRODUCTION COST CLAIMS:
NONE

NEW BLOCKERS:
0

REMAINING WARNINGS:
4 (W2, W3, W4, W6)

PHASE 5:
COMPLETE

PHASE 6:
COMPLETE

PHASE 7.1:
COMPLETE

PHASE 7.2:
COMPLETE

PHASE 7.3:
COMPLETE

ML EXPERIMENTATION:
CLOSED

NEXT PHASE:
PHASE 7.5 — REPRODUCIBILITY AUDIT

STOP.
```
