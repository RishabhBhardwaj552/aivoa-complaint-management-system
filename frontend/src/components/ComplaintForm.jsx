import { useSelector, useDispatch } from "react-redux";
import { setField, resetForm, saveComplaint } from "../store/complaintSlice";
import StatusBadge from "./StatusBadge";

const SEVERITY_OPTIONS = ["Critical", "Major", "Minor"];
const PRIORITY_OPTIONS = ["High", "Medium", "Low"];

function confidenceTier(score) {
  if (score === undefined || score === null) return null;
  if (score >= 0.7) return "high";
  if (score >= 0.4) return "medium";
  return "low";
}

function Field({ id, label, children, confidence }) {
  const tier = confidenceTier(confidence);
  return (
    <div className="form-field" data-confidence={tier || undefined}>
      <label htmlFor={id}>{label}</label>
      {children}
    </div>
  );
}

export default function ComplaintForm() {
  const dispatch = useDispatch();
  const form = useSelector((s) => s.complaint.form);
  const confidence = useSelector((s) => s.complaint.fieldConfidence);
  const extractionStatus = useSelector((s) => s.complaint.extractionStatus);
  const saveStatus = useSelector((s) => s.complaint.saveStatus);
  const saveError = useSelector((s) => s.complaint.saveError);

  const placeholder = extractionStatus === "idle" ? "" : undefined;
  const awaitingText = (value) =>
    extractionStatus === "idle" && !value ? "Awaiting AI extraction..." : "";

  const update = (field) => (e) => dispatch(setField({ field, value: e.target.value }));

  return (
    <section className="panel">
      <div className="panel__header">
        <div>
          <h2 className="panel__title">Log Customer Complaint</h2>
          <p className="panel__subtitle">API &amp; FDF Quality Assurance Module</p>
        </div>
        <StatusBadge label="Pending Triage" prefix="" />
      </div>

      <div className="panel__body">
        <div className="form-section">
          <div className="form-section__label">1. Origin &amp; Customer Details</div>
          <div className="form-row">
            <Field id="complaint_source" label="Complaint Source" confidence={confidence.complaint_source}>
              <input
                id="complaint_source"
                value={form.complaint_source}
                onChange={update("complaint_source")}
                placeholder={awaitingText(form.complaint_source) || "e.g. Email, Phone, Portal"}
              />
            </Field>
            <Field id="customer_name" label="Customer Name" confidence={confidence.customer_name}>
              <input
                id="customer_name"
                value={form.customer_name}
                onChange={update("customer_name")}
                placeholder={awaitingText(form.customer_name)}
              />
            </Field>
          </div>
        </div>

        <div className="form-section">
          <div className="form-section__label">2. Product &amp; Batch Identification</div>
          <div className="form-row">
            <Field id="product_name" label="Product Name" confidence={confidence.product_name}>
              <input
                id="product_name"
                value={form.product_name}
                onChange={update("product_name")}
                placeholder={awaitingText(form.product_name)}
              />
            </Field>
            <Field id="product_strength_grade" label="Product Strength/Grade" confidence={confidence.product_strength_grade}>
              <input
                id="product_strength_grade"
                value={form.product_strength_grade}
                onChange={update("product_strength_grade")}
                placeholder={awaitingText(form.product_strength_grade)}
              />
            </Field>
          </div>
          <div className="form-row">
            <Field id="batch_lot_number" label="Batch/Lot Number" confidence={confidence.batch_lot_number}>
              <input
                id="batch_lot_number"
                value={form.batch_lot_number}
                onChange={update("batch_lot_number")}
                placeholder={awaitingText(form.batch_lot_number)}
              />
            </Field>
            <Field id="manufacturing_date" label="Manufacturing Date" confidence={confidence.manufacturing_date}>
              <input
                id="manufacturing_date"
                type="date"
                value={form.manufacturing_date || ""}
                onChange={update("manufacturing_date")}
              />
            </Field>
          </div>
          <div className="form-row">
            <Field id="expiry_date" label="Expiry Date" confidence={confidence.expiry_date}>
              <input
                id="expiry_date"
                type="date"
                value={form.expiry_date || ""}
                onChange={update("expiry_date")}
              />
            </Field>
            <Field id="quantity_affected" label="Quantity Affected (kg)" confidence={confidence.quantity_affected}>
              <input
                id="quantity_affected"
                type="number"
                value={form.quantity_affected}
                onChange={update("quantity_affected")}
                placeholder={awaitingText(form.quantity_affected)}
              />
            </Field>
          </div>
        </div>

        <div className="form-section">
          <div className="form-section__label">3. Complaint Details</div>
          <div className="form-row">
            <Field id="complaint_type" label="Complaint Type" confidence={confidence.complaint_type}>
              <input
                id="complaint_type"
                value={form.complaint_type}
                onChange={update("complaint_type")}
                placeholder={awaitingText(form.complaint_type) || "e.g. Quality Defect, Packaging"}
              />
            </Field>
            <Field id="complaint_date" label="Complaint Date" confidence={confidence.complaint_date}>
              <input
                id="complaint_date"
                type="date"
                value={form.complaint_date || ""}
                onChange={update("complaint_date")}
              />
            </Field>
          </div>
          <Field id="complaint_description" label="Detailed Complaint Description" confidence={confidence.complaint_description}>
            <textarea
              id="complaint_description"
              value={form.complaint_description}
              onChange={update("complaint_description")}
              placeholder={awaitingText(form.complaint_description)}
            />
          </Field>
        </div>

        <div className="form-section">
          <div className="form-section__label">4. Initial Assessment &amp; Priority</div>
          <div className="form-row">
            <Field id="initial_severity" label="Initial Severity" confidence={confidence.initial_severity}>
              <select id="initial_severity" value={form.initial_severity || ""} onChange={update("initial_severity")}>
                <option value="">Select severity</option>
                {SEVERITY_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            </Field>
            <Field id="priority" label="Priority" confidence={confidence.priority}>
              <select id="priority" value={form.priority || ""} onChange={update("priority")}>
                <option value="">Select priority</option>
                {PRIORITY_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            </Field>
          </div>
        </div>

        <div className="form-actions">
          <button type="button" className="btn btn--ghost" onClick={() => dispatch(resetForm())}>
            Reset Form
          </button>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 6 }}>
            <button
              type="button"
              className="btn btn--primary"
              disabled={saveStatus === "saving"}
              onClick={() => dispatch(saveComplaint())}
            >
              {saveStatus === "saving" ? "Saving..." : saveStatus === "saved" ? "Saved ✓" : "Save Complaint"}
            </button>
            {saveStatus === "error" && (
              <span style={{ fontSize: 12, color: "var(--color-critical)" }}>
                Save failed: {saveError}
              </span>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
