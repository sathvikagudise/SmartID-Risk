import { motion } from "framer-motion";
import {
  ShieldAlert,
  Activity,
  Info,
  ListChecks,
  ShieldQuestion,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  Scale,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/shared/ui/card";
import { Badge } from "@/shared/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/shared/ui/alert";
import type { RiskBlock, RiskEvidenceRecord, RiskBand } from "@/features/verification/types";

// ---------------------------------------------------------------------------
// Presentation-only explainability layer.
//
// The frontend NEVER computes or re-derives risk. It displays the backend
// decision verbatim and explains it using the backend's reasons, evidence, and
// limitations. Explainability hierarchy:
//
//   Risk Assessment -> Decision -> Why? -> Supporting Evidence ->
//   Missing / Limited Evidence -> Limitations
//
// Language safety:
//   * LOW        -> "Low policy risk assessment" (never "verified"/"safe").
//   * HIGH       -> "Elevated risk assessment" (never "fraud detected" unless
//                   the backend reason literally carries it).
//   * INSUFFICIENT_EVIDENCE -> "not enough usable evidence"; explicitly
//                   "This does not mean the subject is low risk."
//   * null risk  -> "Assessment unavailable"; not low risk.
// ---------------------------------------------------------------------------

interface BandStyle {
  label: string;
  badge: "default" | "secondary" | "destructive" | "outline" | "success" | "warning";
  textClass: string;
  barClass: string;
  description: string;
  highLevelReason: string;
}

const BAND_STYLES: Record<RiskBand | "UNAVAILABLE", BandStyle> = {
  LOW: {
    label: "Low",
    badge: "success",
    textClass: "text-emerald-600 dark:text-emerald-400",
    barClass: "bg-emerald-500",
    description: "Low policy risk assessment.",
    highLevelReason:
      "Available evidence is consistent with a low policy risk assessment. This does not verify identity or certify the document as authentic.",
  },
  MEDIUM: {
    label: "Medium",
    badge: "warning",
    textClass: "text-amber-600 dark:text-amber-400",
    barClass: "bg-amber-500",
    description: "Moderate policy risk assessment.",
    highLevelReason: "The available evidence contains moderate risk indicators.",
  },
  HIGH: {
    label: "High",
    badge: "destructive",
    textClass: "text-red-600 dark:text-red-400",
    barClass: "bg-red-500",
    description: "Elevated risk assessment.",
    highLevelReason:
      "The available evidence indicates an elevated risk assessment. This is a risk signal; it is not a definitive finding of fraud.",
  },
  INSUFFICIENT_EVIDENCE: {
    label: "Insufficient Evidence",
    badge: "secondary",
    textClass: "text-slate-600 dark:text-slate-300",
    barClass: "bg-slate-400",
    description: "Not enough usable evidence for a confident risk assessment.",
    highLevelReason:
      "The system did not have enough usable evidence to make a confident risk assessment.",
  },
  UNAVAILABLE: {
    label: "Assessment Unavailable",
    badge: "secondary",
    textClass: "text-slate-600 dark:text-slate-300",
    barClass: "bg-slate-400",
    description: "The risk assessment could not be completed.",
    highLevelReason: "The risk assessment could not be completed. This is not evidence of low risk.",
  },
};

// Explicit, reviewer-readable explanation for each evidence state.
const STATE_META: Record<
  RiskEvidenceRecord["status"],
  { label: string; icon: typeof CheckCircle2; className: string; explanation: string }
> = {
  AVAILABLE: {
    label: "Evidence Available",
    icon: CheckCircle2,
    className: "text-emerald-600 dark:text-emerald-400",
    explanation: "Evidence was successfully obtained.",
  },
  UNAVAILABLE: {
    label: "Evidence Unavailable",
    icon: HelpCircle,
    className: "text-slate-500",
    explanation: "This evidence source was not available. This does not indicate a clean document.",
  },
  UNKNOWN: {
    label: "Evidence Unknown",
    icon: ShieldQuestion,
    className: "text-amber-600 dark:text-amber-400",
    explanation: "The system could not determine this evidence state.",
  },
  FAILED: {
    label: "Evidence Failed",
    icon: XCircle,
    className: "text-red-600 dark:text-red-400",
    explanation: "Evidence processing failed. This does not indicate a clean document.",
  },
};

const EVIDENCE_LABELS: Record<string, string> = {
  face: "Face Match",
  liveness: "Liveness",
  image_forgery: "Document Forgery",
  forgery_ml: "Forgery (ML)",
  ocr_quality: "OCR Quality",
};

function formatScore(value: number | null): string | null {
  if (value === null) return null;
  return (Math.round(value * 1000) / 10).toFixed(1);
}

// Pick a friendly source/method label without leaking raw metadata.
function sourceLabel(record: RiskEvidenceRecord): string | null {
  const src = record.source;
  if (!src) return null;
  if (src.includes("face_match")) return "Face verification";
  if (src.includes("forgery_detection")) return "Forgery heuristic";
  if (src.includes("ocr_extract")) return "OCR extraction";
  if (src.includes("liveness")) return "Liveness stub";
  if (src.includes("forgery_ml")) return "Forgery ML (not wired)";
  return record.metric || null;
}

function EvidenceRow({ record }: { record: RiskEvidenceRecord }) {
  const meta = STATE_META[record.status];
  const Icon = meta.icon;
  const source = sourceLabel(record);
  const isPositive = record.status === "AVAILABLE";

  return (
    <div className="flex items-start gap-3 rounded-lg border p-3">
      <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${meta.className}`} aria-hidden />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-medium">
            {EVIDENCE_LABELS[record.id] ?? record.id}
            {source ? <span className="ml-1.5 text-xs font-normal text-muted-foreground">· {source}</span> : null}
          </p>
          <Badge
            variant={
              record.status === "AVAILABLE"
                ? "default"
                : record.status === "FAILED"
                  ? "destructive"
                  : "secondary"
            }
            aria-label={`${EVIDENCE_LABELS[record.id] ?? record.id}: ${meta.label}`}
          >
            {meta.label}
          </Badge>
        </div>
        <p className="mt-0.5 text-xs text-muted-foreground">{meta.explanation}</p>
        {isPositive && record.value !== null && (
          <p className="mt-1 text-xs text-muted-foreground">
            Relevant value: {formatScore(record.value)}
          </p>
        )}
        {record.limitations.length > 0 && (
          <p className="mt-1 text-xs text-muted-foreground italic">Limitation: {record.limitations[0]}</p>
        )}
      </div>
    </div>
  );
}

function BandBar({ band, value }: { band: RiskBand | "UNAVAILABLE"; value: number | null }) {
  if (band === "INSUFFICIENT_EVIDENCE" || band === "UNAVAILABLE") {
    return (
      <div
        className="h-2 w-full rounded-full bg-muted"
        aria-hidden
        style={{ width: "100%" }}
      >
        <div className={BAND_STYLES[band].barClass} style={{ height: "100%", width: "12%" }} aria-hidden />
      </div>
    );
  }
  const pct = value === null ? 0 : Math.max(0, Math.min(100, value * 100));
  return (
    <div
      className="h-2 w-full rounded-full bg-muted"
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct)}
      aria-label={`Policy risk score ${Math.round(pct)} out of 100`}
    >
      <div
        className={`h-full rounded-full ${BAND_STYLES[band].barClass}`}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

function WhyCard({ risk, band }: { risk: RiskBlock; band: RiskBand }) {
  const style = BAND_STYLES[band];
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base" id="why-assessment">
          <Activity className="h-4 w-4 text-muted-foreground" />
          Why this assessment?
        </CardTitle>
        <p className="text-sm text-muted-foreground">{style.highLevelReason}</p>
      </CardHeader>
      <CardContent>
        {risk.reasons.length > 0 ? (
          <ol className="space-y-3">
            {risk.reasons.map((reason, i) => {
              const supporting = reason.evidence_id
                ? risk.evidence.find((e) => e.id === reason.evidence_id)
                : undefined;
              return (
                <li key={i} className="flex items-start gap-3 rounded-lg border p-3">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-medium">
                    {i + 1}
                  </span>
                  <div className="min-w-0">
                    <p className="text-sm">{reason.message}</p>
                    {supporting ? (
                      <p className="mt-1 text-xs text-muted-foreground">
                        Supporting evidence: {EVIDENCE_LABELS[supporting.id] ?? supporting.id} (
                        {supporting.status})
                      </p>
                    ) : reason.code === "insufficient_evidence" ? (
                      <p className="mt-1 text-xs text-muted-foreground">
                        This is not evidence of low risk.
                      </p>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ol>
        ) : (
          <p className="text-sm text-muted-foreground">No reasons were provided by the backend.</p>
        )}
      </CardContent>
    </Card>
  );
}

function EvidenceCard({ risk }: { risk: RiskBlock }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <ListChecks className="h-4 w-4 text-muted-foreground" />
          Supporting Evidence
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2 md:grid-cols-2">
        {risk.evidence.length > 0 ? (
          risk.evidence.map((record) => <EvidenceRow key={record.id} record={record} />)
        ) : (
          <p className="text-sm text-muted-foreground">No evidence records were returned.</p>
        )}
      </CardContent>
    </Card>
  );
}

function LimitationsCard({ risk }: { risk: RiskBlock }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Scale className="h-4 w-4 text-muted-foreground" />
          Limitations
        </CardTitle>
      </CardHeader>
      <CardContent>
        {risk.limitations.length > 0 ? (
          <>
            <p className="mb-3 text-xs text-muted-foreground">
              These limitations describe what this assessment could not confirm.
            </p>
            <details className="group">
              <summary className="inline-flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-sm text-muted-foreground hover:text-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
                <span>Show limitations</span>
                <span aria-hidden className="transition-transform group-open:rotate-180">▾</span>
              </summary>
              <ul className="mt-3 space-y-2">
                {risk.limitations.map((item, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs text-muted-foreground">
                    <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-muted-foreground/50" aria-hidden />
                    {item}
                  </li>
                ))}
              </ul>
            </details>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">No limitations were returned.</p>
        )}
      </CardContent>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Public component
// ---------------------------------------------------------------------------

export function RiskDashboard({ risk }: { risk: RiskBlock | null | undefined }) {
  if (risk === null || risk === undefined) {
    return (
      <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
        <Card className="overflow-hidden">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldAlert className="h-4 w-4 text-amber-500" />
              AI-Assisted Risk Assessment
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Alert>
              <AlertTriangle className="h-4 w-4" />
              <AlertTitle>Risk assessment unavailable</AlertTitle>
              <AlertDescription>
                The risk assessment could not be completed. This is not evidence of
                low risk. The verification result below, where available, is unchanged.
              </AlertDescription>
            </Alert>
          </CardContent>
        </Card>
      </motion.div>
    );
  }

  const band: RiskBand = risk.status ?? risk.risk_band;
  const style = BAND_STYLES[band];
  const score = risk.risk_score;

  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
      {/* Decision summary */}
      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldAlert className="h-4 w-4 text-primary" />
            AI-Assisted Risk Assessment
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-sm text-muted-foreground">Risk Band</p>
              <div className="flex items-center gap-2">
                <p className={`text-2xl font-bold ${style.textClass}`}>{style.label}</p>
                <Badge variant={style.badge}>{band}</Badge>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{style.description}</p>
            </div>
            {score !== null && (
              <div className="text-right">
                <p className="text-sm text-muted-foreground">Policy Risk Score</p>
                <p className={`text-3xl font-extrabold ${style.textClass}`}>{formatScore(score)}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  A policy risk score, not a fraud probability.
                </p>
              </div>
            )}
          </div>

          {score !== null && <BandBar band={band} value={score} />}

          <div className="flex items-center gap-2 rounded-lg bg-muted/50 p-3">
            <Info className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />
            <p className="text-xs text-muted-foreground">
              Assessment Status: {band}
              {band === "INSUFFICIENT_EVIDENCE"
                ? " — This does not mean the subject is low risk."
                : ""}
            </p>
          </div>

          {band === "INSUFFICIENT_EVIDENCE" && (
            <div className="rounded-lg border border-amber-300/50 bg-amber-50 p-3 dark:border-amber-700/50 dark:bg-amber-900/20">
              <p className="text-sm font-medium text-amber-800 dark:text-amber-200">
                Not enough usable evidence
              </p>
              <p className="mt-1 text-xs text-amber-800/80 dark:text-amber-200/80">
                {style.highLevelReason} This does not mean the subject is low risk; it means
                the assessment could not be completed confidently.
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Why this assessment? */}
      <WhyCard risk={risk} band={band} />

      {/* Supporting evidence */}
      <EvidenceCard risk={risk} />

      {/* Limitations */}
      <LimitationsCard risk={risk} />
    </motion.div>
  );
}

export default RiskDashboard;
