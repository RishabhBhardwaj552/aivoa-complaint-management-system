import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { api } from "../api/api";

const EMPTY_FORM = {
  complaint_source: "",
  customer_name: "",
  product_name: "",
  product_strength_grade: "",
  batch_lot_number: "",
  manufacturing_date: "",
  expiry_date: "",
  quantity_affected: "",
  quantity_unit: "kg",
  complaint_type: "",
  complaint_date: "",
  complaint_description: "",
  initial_severity: "",
  priority: "",
};

const initialState = {
  form: { ...EMPTY_FORM },
  fieldConfidence: {},
  rawInputText: "",

  extractionStatus: "idle", // idle | extracting | done | error
  extractionProgress: 0,
  extractionError: null,

  insights: {
    completenessScore: null,
    missingFields: [],
    completenessNote: "",
    riskScore: null,
    riskLabel: null,
    riskReasoning: "",
    summary: "",
    capaRecommendation: "",
    rootCauseSuggestion: "",
    possibleDuplicateId: null,
    possibleDuplicateReason: null,
  },

  saveStatus: "idle", // idle | saving | saved | error
  saveError: null,
};

function applyExtractionResponse(state, data, rawText) {
  state.form = { ...EMPTY_FORM, ...data.extracted };
  state.fieldConfidence = data.field_confidence || {};
  state.rawInputText = rawText;

  state.insights = {
    completenessScore: data.completeness_score,
    missingFields: data.missing_fields || [],
    completenessNote: data.completeness_note || "",
    riskScore: data.ai_risk_score,
    riskLabel: data.ai_risk_label,
    riskReasoning: data.risk_reasoning || "",
    summary: data.ai_summary || "",
    capaRecommendation: data.ai_capa_recommendation || "",
    rootCauseSuggestion: data.ai_root_cause_suggestion || "",
    possibleDuplicateId: data.possible_duplicate_id || null,
    possibleDuplicateReason: data.possible_duplicate_reason || null,
  };
}

export const extractFromText = createAsyncThunk(
  "complaint/extractFromText",
  async (text) => {
    const data = await api.extractFromText(text);
    return { data, rawText: text };
  }
);

export const extractFromFile = createAsyncThunk(
  "complaint/extractFromFile",
  async (file) => {
    const data = await api.extractFromFile(file);
    return { data, rawText: `[Uploaded file: ${file.name}]` };
  }
);

export const saveComplaint = createAsyncThunk(
  "complaint/saveComplaint",
  async (_, { getState }) => {
    const { form, rawInputText, insights } = getState().complaint;
    const payload = {
      ...form,
      quantity_affected: form.quantity_affected === "" ? null : Number(form.quantity_affected),
      raw_input_text: rawInputText,
      ai_risk_score: insights.riskScore,
      ai_risk_label: insights.riskLabel,
      ai_completeness_score: insights.completenessScore,
      ai_missing_fields: insights.missingFields,
      ai_summary: insights.summary,
      ai_capa_recommendation: insights.capaRecommendation,
      ai_root_cause_suggestion: insights.rootCauseSuggestion,
    };
    return api.saveComplaint(payload);
  }
);

const complaintSlice = createSlice({
  name: "complaint",
  initialState,
  reducers: {
    setField(state, action) {
      const { field, value } = action.payload;
      state.form[field] = value;
    },
    setExtractionProgress(state, action) {
      state.extractionProgress = action.payload;
    },
    bumpExtractionProgress(state, action) {
      // Used to fake incremental progress while the single blocking backend
      // call is in flight. Capped below 90 so it never claims "done" before
      // the real response arrives.
      state.extractionProgress = Math.min(90, state.extractionProgress + action.payload);
    },
    resetForm() {
      return { ...initialState };
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(extractFromText.pending, (state) => {
        state.extractionStatus = "extracting";
        state.extractionProgress = 8;
        state.extractionError = null;
      })
      .addCase(extractFromText.fulfilled, (state, action) => {
        state.extractionStatus = "done";
        state.extractionProgress = 100;
        applyExtractionResponse(state, action.payload.data, action.payload.rawText);
      })
      .addCase(extractFromText.rejected, (state, action) => {
        state.extractionStatus = "error";
        state.extractionError = action.error.message;
      })
      .addCase(extractFromFile.pending, (state) => {
        state.extractionStatus = "extracting";
        state.extractionProgress = 8;
        state.extractionError = null;
      })
      .addCase(extractFromFile.fulfilled, (state, action) => {
        state.extractionStatus = "done";
        state.extractionProgress = 100;
        applyExtractionResponse(state, action.payload.data, action.payload.rawText);
      })
      .addCase(extractFromFile.rejected, (state, action) => {
        state.extractionStatus = "error";
        state.extractionError = action.error.message;
      })
      .addCase(saveComplaint.pending, (state) => {
        state.saveStatus = "saving";
        state.saveError = null;
      })
      .addCase(saveComplaint.fulfilled, (state) => {
        state.saveStatus = "saved";
      })
      .addCase(saveComplaint.rejected, (state, action) => {
        state.saveStatus = "error";
        state.saveError = action.error.message;
      });
  },
});

export const { setField, setExtractionProgress, bumpExtractionProgress, resetForm } = complaintSlice.actions;
export default complaintSlice.reducer;
