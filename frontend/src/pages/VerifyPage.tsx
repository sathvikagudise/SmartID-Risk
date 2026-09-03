import { useState, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Upload, Image as ImageIcon, Camera, CheckCircle2, XCircle, Loader2, Download, AlertTriangle } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/shared/ui/card";
import { Button } from "@/shared/ui/button";
import { Badge } from "@/shared/ui/badge";
import { Alert, AlertDescription } from "@/shared/ui/alert";
import { useVerification } from "@/features/verification/hooks";
import { RiskDashboard } from "@/features/verification/RiskDashboard";
import type { VerificationReport } from "@/features/verification/types";

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.1 },
  },
};

const fadeItem = {
  hidden: { opacity: 0, y: 20 },
  show: { opacity: 1, y: 0 },
};

function DropZone({ label, file, onFile }: { label: string; file: File | null; onFile: (f: File) => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const f = e.dataTransfer.files[0];
      if (f && f.type.startsWith("image/")) onFile(f);
    },
    [onFile],
  );

  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      onClick={() => inputRef.current?.click()}
      className={`relative cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition-all ${
        dragging
          ? "border-primary bg-primary/5"
          : file
            ? "border-primary/50 bg-primary/5"
            : "border-muted-foreground/25 hover:border-muted-foreground/50 hover:bg-accent/50"
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); }}
      />
      {file ? (
        <div className="flex flex-col items-center gap-2">
          <img src={URL.createObjectURL(file)} alt="Preview" className="h-32 w-full rounded-lg object-cover" />
          <p className="text-xs text-muted-foreground">{file.name}</p>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-2">
          <div className="rounded-full bg-muted p-3">
            {label.includes("Selfie") ? <Camera className="h-6 w-6 text-muted-foreground" /> : <ImageIcon className="h-6 w-6 text-muted-foreground" />}
          </div>
          <p className="text-sm font-medium">{label}</p>
          <p className="text-xs text-muted-foreground">Drop or click to upload</p>
        </div>
      )}
    </div>
  );
}

// Presentational states extracted for testability (no hooks / no API access).
export function ProcessingState() {
  return (
    <Card>
      <CardContent className="p-6">
        <div className="space-y-4" role="status" aria-live="polite">
          <div className="flex items-center gap-3">
            <Loader2 className="h-5 w-5 animate-spin text-primary" />
            <div className="flex-1">
              <p className="text-sm font-medium">Processing your verification request...</p>
              <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                <motion.div
                  className="h-full rounded-full bg-primary"
                  initial={{ width: "0%" }}
                  animate={{ width: "100%" }}
                  transition={{ duration: 2, repeat: Infinity }}
                />
              </div>
            </div>
          </div>
          <p className="text-xs text-muted-foreground">
            No risk result is available yet. Results (if any) will appear when processing is complete.
          </p>
          <div className="flex items-center gap-3 text-sm text-muted-foreground">
            <div className="h-2 w-2 rounded-full bg-muted-foreground/30" />
            <span>Forgery detection</span>
          </div>
          <div className="flex items-center gap-3 text-sm text-muted-foreground">
            <div className="h-2 w-2 rounded-full bg-muted-foreground/30" />
            <span>Face matching</span>
          </div>
          <div className="flex items-center gap-3 text-sm text-muted-foreground">
            <div className="h-2 w-2 rounded-full bg-muted-foreground/30" />
            <span>Generating report</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function RequestError({ message }: { message?: string }) {
  return (
    <Alert variant="destructive" role="alert">
      <AlertDescription>
        <p className="font-medium">Verification could not be completed.</p>
        <p className="text-xs text-muted-foreground">
          {message
            ? `Details: ${message}`
            : "An unexpected error occurred. This is not a risk result or a low-risk signal."}
        </p>
      </AlertDescription>
    </Alert>
  );
}

export default function VerifyPage() {
  const [idFile, setIdFile] = useState<File | null>(null);
  const [selfieFile, setSelfieFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const verification = useVerification();
  const report = verification.data;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!idFile || !selfieFile) {
      setError("Please select both ID image and selfie.");
      return;
    }
    setError("");
    // Clear any previous report/error so a stale result is never shown while
    // the current request is processing.
    verification.reset();
    verification.mutate({ idImage: idFile, selfie: selfieFile });
  };

  const reset = () => {
    setIdFile(null);
    setSelfieFile(null);
    verification.reset();
    setError("");
  };

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="mx-auto max-w-3xl space-y-6">
      <motion.div variants={fadeItem}>
        <h1 className="text-2xl font-bold tracking-tight">ID Verification</h1>
        <p className="mt-1 text-muted-foreground">Upload an ID document and a selfie to verify identity.</p>
      </motion.div>

      {!report && (
        <motion.div variants={fadeItem}>
          <Card>
            <CardContent className="p-6">
              <form onSubmit={handleSubmit} className="space-y-6">
                <div className="grid gap-4 md:grid-cols-2">
                  <DropZone label="ID Document" file={idFile} onFile={setIdFile} />
                  <DropZone label="Selfie Photo" file={selfieFile} onFile={setSelfieFile} />
                </div>

                {error && (
                  <Alert variant="destructive">
                    <AlertDescription>{error}</AlertDescription>
                  </Alert>
                )}

                <Button type="submit" disabled={verification.isPending} className="w-full gap-2 shadow-lg shadow-primary/20">
                  {verification.isPending ? (
                    <><Loader2 className="h-4 w-4 animate-spin" /> Processing...</>
                  ) : (
                    <><Upload className="h-4 w-4" /> Upload & Verify</>
                  )}
                </Button>
              </form>
            </CardContent>
          </Card>
        </motion.div>
      )}

      {/* Processing animation */}
      <AnimatePresence>
        {verification.isPending && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
          >
            <ProcessingState />
          </motion.div>
        )}
      </AnimatePresence>

      {verification.error && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <RequestError message={(verification.error as { message?: string })?.message} />
        </motion.div>
      )}

      {report && <ReportView report={report} onReset={reset} />}
    </motion.div>
  );
}

function ReportView({ report, onReset }: { report: VerificationReport; onReset: () => void }) {
  const downloadHTML = () => {
    const statusColor = report.status === "verified" ? "#22c55e" : "#ef4444";

    const rationaleHtml = report.reasons?.rationale
      ? report.reasons.rationale.map((r) => {
          const bg = r.severity === "high" ? "#fee2e2" : r.severity === "medium" ? "#fef3c7" : "#dcfce7";
          const color = r.severity === "high" ? "#dc2626" : r.severity === "medium" ? "#d97706" : "#16a34a";
          return '<div style="padding:8px 0;border-bottom:1px solid #f1f5f9;font-size:14px;">'
            + '<strong style="text-transform:capitalize">' + r.component + '</strong>'
            + '<span style="float:right;font-size:12px;padding:2px 8px;border-radius:999px;background:' + bg + ';color:' + color + '">' + r.severity + '</span>'
            + '<p style="color:#64748b;margin-top:4px;">' + r.message + '</p></div>';
        }).join("")
      : "";

    const fieldsHtml = report.ocr?.fields && Object.keys(report.ocr.fields).length > 0
      ? Object.entries(report.ocr.fields).map(([k, v]) =>
          '<div class="field-row">'
          + '<span style="color:#64748b;text-transform:capitalize">' + k.replace(/_/g, " ") + '</span>'
          + '<div><span class="field-value">' + (v.value || "-") + '</span> <span class="field-conf">' + (v.confidence * 100).toFixed(0) + "%</span></div></div>"
        ).join("")
      : "";

    const heatmapHtml = report.heatmap?.heatmap_b64
      ? '<div class="section"><div class="section-title">Forgery Heatmap (' + report.heatmap.method + ')</div>'
        + '<div class="img-container"><img src="data:image/png;base64,' + report.heatmap.heatmap_b64 + '" alt="Heatmap"></div></div>'
      : "";

    const attentionHtml = report.attention_map?.attention_b64
      ? '<div class="section"><div class="section-title">Attention Map (' + report.attention_map.method + ')</div>'
        + '<div class="img-container"><img src="data:image/png;base64,' + report.attention_map.attention_b64 + '" alt="Attention Map"></div></div>'
      : "";

    const html = '<!DOCTYPE html>'
      + '<html lang="en"><head><meta charset="UTF-8">'
      + '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
      + '<title>Verification Report - ' + report.request_id + '</title>'
      + '<style>'
      + '*{margin:0;padding:0;box-sizing:border-box;}'
      + 'body{font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;background:#f8fafc;color:#1e293b;padding:40px;}'
      + '.container{max-width:800px;margin:0 auto;}'
      + '.header{text-align:center;padding:32px;background:white;border-radius:12px;box-shadow:0 1px 3px rgba(0,0,0,0.1);margin-bottom:24px;}'
      + '.status-badge{display:inline-block;padding:8px 24px;border-radius:999px;font-weight:700;font-size:18px;color:white;background:' + statusColor + ';margin-bottom:8px;text-transform:uppercase;}'
      + '.score{font-size:36px;font-weight:800;color:' + statusColor + ';}'
      + '.score-label{font-size:14px;color:#64748b;}'
      + '.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:24px;}'
      + '.card{background:white;border-radius:10px;padding:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.1);}'
      + '.card-value{font-size:28px;font-weight:700;margin-top:4px;}'
      + '.card-label{font-size:13px;color:#64748b;}'
      + '.section{background:white;border-radius:10px;padding:24px;box-shadow:0 1px 3px rgba(0,0,0,0.1);margin-bottom:16px;}'
      + '.section-title{font-size:16px;font-weight:700;margin-bottom:12px;padding-bottom:8px;border-bottom:2px solid #f1f5f9;}'
      + '.recommendation{padding:12px 16px;border-radius:8px;font-weight:600;margin-bottom:16px;background:' + statusColor + '15;color:' + statusColor + ';}'
      + '.field-row{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #f1f5f9;font-size:14px;}'
      + '.field-value{font-weight:600;}.field-conf{color:#64748b;font-size:12px;}'
      + '.img-container{margin-top:12px;}.img-container img{max-width:100%;border-radius:8px;border:1px solid #e2e8f0;}'
      + '.footer{text-align:center;font-size:12px;color:#94a3b8;margin-top:32px;}'
      + '</style></head><body><div class="container">'
      + '<div class="header"><div class="status-badge">' + report.status + '</div>'
      + '<div class="score">' + (report.score * 100).toFixed(1) + '%</div>'
      + '<div class="score-label">Overall Confidence Score</div></div>'
      + '<div class="grid">'
      + '<div class="card"><div class="card-label">Face Match</div><div class="card-value" style="color:' + ((report.face?.face_score ?? 0) >= 0.6 ? "#22c55e" : "#ef4444") + '">' + (report.face?.face_score * 100).toFixed(1) + '%</div></div>'
      + '<div class="card"><div class="card-label">Forgery Risk</div><div class="card-value" style="color:' + ((report.forgery?.forgery_score ?? 1) < 0.5 ? "#22c55e" : "#ef4444") + '">' + (report.forgery?.forgery_score * 100).toFixed(1) + '%</div></div>'
      + '<div class="card"><div class="card-label">OCR Accuracy</div><div class="card-value">' + (report.ocr?.avg_confidence * 100).toFixed(1) + '%</div></div>'
      + '</div>'
      + '<div class="section"><div class="section-title">Action Recommendation</div>'
      + '<div class="recommendation">' + (report.reasons?.action_recommendation || "N/A") + '</div>'
      + '<p style="font-size:14px;color:#64748b;">' + (report.reasons?.summary || "") + '</p></div>'
      + (rationaleHtml ? '<div class="section"><div class="section-title">Decision Rationale</div>' + rationaleHtml + '</div>' : "")
      + (fieldsHtml ? '<div class="section"><div class="section-title">Extracted Fields</div>' + fieldsHtml + '</div>' : "")
      + heatmapHtml
      + attentionHtml
      + '<div class="footer"><p>Report ID: ' + report.request_id + ' &bull; Generated on ' + new Date().toLocaleString() + '</p>'
      + '<p style="margin-top:4px;">VerifID &mdash; AI-Powered Identity Verification</p></div>'
      + '</div></body></html>';

    const blob = new Blob([html], { type: "text/html" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "verification_report_" + (report.request_id || Date.now()) + ".html";
    a.click();
    URL.revokeObjectURL(url);
  };

  const isVerified = report.status === "verified";

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Status banner */}
      <motion.div variants={fadeItem}>
        <Card className={`overflow-hidden border-2 ${isVerified ? "border-green-500/50" : "border-red-500/50"}`}>
          <div className={`p-6 ${isVerified ? "bg-green-500/5" : "bg-red-500/5"}`}>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                {isVerified ? (
                  <CheckCircle2 className="h-8 w-8 text-green-500" />
                ) : (
                  <XCircle className="h-8 w-8 text-red-500" />
                )}
                <div>
                  <h2 className="text-lg font-bold capitalize">{report.status}</h2>
                  <p className="text-sm text-muted-foreground">Confidence: {(report.score * 100).toFixed(1)}%</p>
                </div>
              </div>
              <Badge variant={isVerified ? "default" : "destructive"} className="text-sm">
                {(report.score * 100).toFixed(1)}%
              </Badge>
            </div>
          </div>
          {report.reasons?.action_recommendation && (
            <div className="border-t px-6 py-3">
              <div className="flex items-start gap-2">
                <AlertTriangle className={`mt-0.5 h-4 w-4 ${isVerified ? "text-green-500" : "text-red-500"}`} />
                <p className="text-sm">{report.reasons.action_recommendation}</p>
              </div>
            </div>
          )}
        </Card>
      </motion.div>

      {/* Score cards */}
      <motion.div variants={fadeItem} className="grid gap-4 md:grid-cols-3">
        <Card className="transition-all hover:shadow-md">
          <CardContent className="p-4 text-center">
            <p className="text-sm text-muted-foreground">Face Match</p>
            <p className={`mt-1 text-2xl font-bold ${(report.face?.face_score ?? 0) >= 0.6 ? "text-green-500" : "text-red-500"}`}>
              {(report.face?.face_score * 100).toFixed(1)}%
            </p>
          </CardContent>
        </Card>
        <Card className="transition-all hover:shadow-md">
          <CardContent className="p-4 text-center">
            <p className="text-sm text-muted-foreground">Forgery Risk</p>
            <p className={`mt-1 text-2xl font-bold ${(report.forgery?.forgery_score ?? 1) < 0.5 ? "text-green-500" : "text-red-500"}`}>
              {(report.forgery?.forgery_score * 100).toFixed(1)}%
            </p>
          </CardContent>
        </Card>
        <Card className="transition-all hover:shadow-md">
          <CardContent className="p-4 text-center">
            <p className="text-sm text-muted-foreground">OCR Accuracy</p>
            <p className="mt-1 text-2xl font-bold">{(report.ocr?.avg_confidence * 100).toFixed(1)}%</p>
          </CardContent>
        </Card>
      </motion.div>

      {/* AI-Assisted Risk Assessment (additive) */}
      <div aria-label="Risk assessment section">
        <RiskDashboard risk={report.risk} />
      </div>

      {/* Heatmap & Attention Map */}
      <div className="grid gap-4 md:grid-cols-2">
        {report.heatmap?.heatmap_b64 && (
          <motion.div variants={fadeItem}>
            <Card className="h-full">
              <CardHeader>
                <CardTitle className="text-base">Forgery Heatmap</CardTitle>
                <p className="text-xs text-muted-foreground mt-1">method: {report.heatmap.method}{report.heatmap.signals ? ` · signals: ${report.heatmap.signals.join(', ')}` : ''}</p>
              </CardHeader>
              <CardContent>
                <img
                  src={`data:image/png;base64,${report.heatmap.heatmap_b64}`}
                  alt="Forgery heatmap"
                  className="w-full rounded-lg border"
                />
              </CardContent>
            </Card>
          </motion.div>
        )}
        {report.attention_map?.attention_b64 && (
          <motion.div variants={fadeItem}>
            <Card className="h-full">
              <CardHeader>
                <CardTitle className="text-base">Attention Map</CardTitle>
                <p className="text-xs text-muted-foreground mt-1">method: {report.attention_map.method}{report.attention_map.signals ? ` · signals: ${report.attention_map.signals.join(', ')}` : ''}</p>
              </CardHeader>
              <CardContent>
                <img
                  src={`data:image/png;base64,${report.attention_map.attention_b64}`}
                  alt="Attention map"
                  className="w-full rounded-lg border"
                />
              </CardContent>
            </Card>
          </motion.div>
        )}
      </div>

      {/* Rationale */}
      {report.reasons?.rationale && report.reasons.rationale.length > 0 && (
        <motion.div variants={fadeItem}>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Decision Rationale</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {report.reasons.rationale.map((r, i) => {
                const severityColor =
                  r.severity === "high" ? "destructive" : r.severity === "medium" ? "warning" : "default";
                return (
                  <motion.div
                    key={i}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.1 }}
                    className="flex items-start gap-3 rounded-lg border p-3"
                  >
                    <Badge variant={severityColor as "default" | "destructive" | "secondary" | "warning"} className="mt-0.5 shrink-0">
                      {r.severity}
                    </Badge>
                    <div>
                      <p className="text-sm font-medium capitalize">{r.component}</p>
                      <p className="mt-0.5 text-sm text-muted-foreground">{r.message}</p>
                    </div>
                  </motion.div>
                );
              })}
            </CardContent>
          </Card>
        </motion.div>
      )}

      {/* Extracted fields */}
      {report.ocr?.fields && Object.keys(report.ocr.fields).length > 0 && (
        <motion.div variants={fadeItem}>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Extracted Fields</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="divide-y">
                {Object.entries(report.ocr.fields).map(([key, val]) => (
                  <div key={key} className="flex items-center justify-between py-2.5">
                    <span className="text-sm capitalize text-muted-foreground">{key.replace(/_/g, " ")}</span>
                    <div className="text-right">
                      <p className="text-sm font-medium">{val.value || "-"}</p>
                      <p className="text-xs text-muted-foreground">{(val.confidence * 100).toFixed(0)}% confidence</p>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </motion.div>
      )}

      {/* Actions */}
      <motion.div variants={fadeItem} className="flex gap-3">
        <Button variant="outline" onClick={downloadHTML} className="gap-2">
          <Download className="h-4 w-4" /> Download Report (HTML)
        </Button>
        <Button onClick={onReset} className="gap-2">
          <Upload className="h-4 w-4" /> New Verification
        </Button>
      </motion.div>
    </motion.div>
  );
}
