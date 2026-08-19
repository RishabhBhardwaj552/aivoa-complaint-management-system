import { useEffect, useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import {
  extractFromText,
  extractFromFile,
  bumpExtractionProgress,
} from "../store/complaintSlice";
import StatusBadge from "./StatusBadge";
import ChatPanel from "./ChatPanel";

const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".txt", ".eml"];
const MAX_FILE_SIZE_MB = 10;

function RiskMeter({ score, label }) {
  if (score === null || score === undefined) return null;
  const pct = Math.max(0, Math.min(100, score));
  const color =
    pct >= 75 ? "var(--color-critical)" : pct >= 40 ? "var(--color-major)" : "var(--color-minor)";
  return (
    <div>
      <div className="risk-meter">
        <div className="risk-meter__track">
          <div className="risk-meter__fill" style={{ width: `${pct}%`, background: color }} />
        </div>
        <StatusBadge label={label} />
      </div>
    </div>
  );
}

export default function AIIntakeAssistant() {
  const dispatch = useDispatch();
  const fileInputRef = useRef(null);
  const progressIntervalRef = useRef(null);

  const [dragActive, setDragActive] = useState(false);
  const [pasteMode, setPasteMode] = useState(false);
  const [pasteText, setPasteText] = useState("");
  const [fileError, setFileError] = useState("");

  const status = useSelector((s) => s.complaint.extractionStatus);
  const progress = useSelector((s) => s.complaint.extractionProgress);
  const extractionError = useSelector((s) => s.complaint.extractionError);
  const insights = useSelector((s) => s.complaint.insights);

  // Simulate incremental progress while the (single, blocking) backend call
  // is in flight, so the bar doesn't sit frozen at 8% for several seconds -
  // it jumps to 100 the moment the real response lands.
  useEffect(() => {
    if (status === "extracting") {
      progressIntervalRef.current = setInterval(() => {
        dispatch(bumpExtractionProgress(4 + Math.random() * 10));
      }, 450);
    } else {
      clearInterval(progressIntervalRef.current);
    }
    return () => clearInterval(progressIntervalRef.current);
  }, [status, dispatch]);

  const validateAndSubmitFile = (file) => {
    setFileError("");
    const ext = "." + file.name.split(".").pop().toLowerCase();
    if (!ACCEPTED_EXTENSIONS.includes(ext)) {
      setFileError(`Unsupported format "${ext}". Use PDF, DOCX, TXT, or EML.`);
      return;
    }
    if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setFileError(`File exceeds ${MAX_FILE_SIZE_MB}MB limit.`);
      return;
    }
    dispatch(extractFromFile(file));
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) validateAndSubmitFile(file);
  };

  const handleFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (file) validateAndSubmitFile(file);
  };

  const submitPaste = () => {
    if (!pasteText.trim()) return;
    dispatch(extractFromText(pasteText.trim()));
  };

  return (
    <div className="ai-panel-column">
      <section className="panel">
        <div className="panel__header">
          <div>
            <h2 className="panel__title">AI Complaint Intake Assistant</h2>
          </div>
          <span className="badge badge--info">
            <span className="pulse-dot" /> BETA
          </span>
        </div>

        <div className="panel__body">
          <div
            className={`dropzone ${dragActive ? "dropzone--active" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            <div>Drag &amp; drop complaint document here</div>
            <div className="dropzone__hint">or click to browse</div>
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPTED_EXTENSIONS.join(",")}
              onChange={handleFileSelect}
            />
          </div>

          <div className="divider-or">OR</div>

          {!pasteMode ? (
            <button type="button" className="btn btn--ghost" style={{ width: "100%" }} onClick={() => setPasteMode(true)}>
              Paste Complaint Text / Email
            </button>
          ) : (
            <div>
              <textarea
                className="paste-textarea"
                placeholder="Paste the complaint email or letter text here..."
                value={pasteText}
                onChange={(e) => setPasteText(e.target.value)}
                autoFocus
              />
              <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                <button type="button" className="btn btn--primary" onClick={submitPaste}>
                  Extract Details
                </button>
                <button type="button" className="btn btn--ghost" onClick={() => setPasteMode(false)}>
                  Cancel
                </button>
              </div>
            </div>
          )}

          <div className="format-hint">
            Supported formats: PDF, DOCX, TXT, EML · Max file size: {MAX_FILE_SIZE_MB}MB
          </div>
          {fileError && (
            <div className="format-hint" style={{ background: "var(--color-critical-soft)", color: "var(--color-critical)" }}>
              {fileError}
            </div>
          )}

          {status !== "idle" && (
            <div style={{ marginTop: 16 }}>
              <div className="progress-track">
                <div className="progress-fill" style={{ width: `${Math.round(progress)}%` }} />
              </div>
              <div className="extraction-status">
                {status === "extracting" && `Analyzing document content and extracting key details... ${Math.round(progress)}%`}
                {status === "done" && "Extraction complete. Review the fields on the left before saving."}
                {status === "error" && `Extraction failed: ${extractionError}`}
              </div>
            </div>
          )}

          {status === "done" && (
            <div style={{ marginTop: 6 }}>
              {insights.summary && (
                <div className="ai-insight-card">
                  <div className="ai-insight-card__label">Summary</div>
                  {insights.summary}
                </div>
              )}

              {insights.riskLabel && (
                <div className="ai-insight-card">
                  <div className="ai-insight-card__label">AI Risk Classification</div>
                  <RiskMeter score={insights.riskScore} label={insights.riskLabel} />
                  {insights.riskReasoning && (
                    <div style={{ marginTop: 6, color: "var(--color-text-secondary)" }}>{insights.riskReasoning}</div>
                  )}
                </div>
              )}

              {insights.completenessScore !== null && (
                <div className="ai-insight-card">
                  <div className="ai-insight-card__label">Completeness Check</div>
                  {Math.round(insights.completenessScore * 100)}% of required fields captured.
                  {insights.missingFields.length > 0 && (
                    <div style={{ marginTop: 4, color: "var(--color-major)" }}>
                      Missing: {insights.missingFields.join(", ")}
                    </div>
                  )}
                  {insights.completenessNote && (
                    <div style={{ marginTop: 6, color: "var(--color-text-secondary)" }}>{insights.completenessNote}</div>
                  )}
                </div>
              )}

              {insights.rootCauseSuggestion && (
                <div className="ai-insight-card">
                  <div className="ai-insight-card__label">Root Cause Recommendation</div>
                  {insights.rootCauseSuggestion}
                </div>
              )}

              {insights.capaRecommendation && (
                <div className="ai-insight-card">
                  <div className="ai-insight-card__label">CAPA Recommendation</div>
                  {insights.capaRecommendation}
                </div>
              )}

              {insights.possibleDuplicateId && (
                <div className="ai-insight-card" style={{ borderColor: "var(--color-major)" }}>
                  <div className="ai-insight-card__label" style={{ color: "var(--color-major)" }}>
                    Possible Duplicate Detected
                  </div>
                  {insights.possibleDuplicateReason}
                </div>
              )}
            </div>
          )}

          <ChatPanel />
        </div>
      </section>
    </div>
  );
}
