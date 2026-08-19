import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { api } from "../api/api";

const initialState = {
  messages: [], // { role: 'user' | 'assistant', content: string }
  status: "idle", // idle | sending | error
};

export const sendChatMessage = createAsyncThunk(
  "chat/sendMessage",
  async (message, { getState }) => {
    const { messages } = getState().chat;
    const { form } = getState().complaint;
    const response = await api.askCopilot({
      complaint_context: form,
      history: messages,
      message,
    });
    return response.reply;
  }
);

const chatSlice = createSlice({
  name: "chat",
  initialState,
  reducers: {
    addUserMessage(state, action) {
      state.messages.push({ role: "user", content: action.payload });
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendChatMessage.pending, (state) => {
        state.status = "sending";
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        state.status = "idle";
        state.messages.push({ role: "assistant", content: action.payload });
      })
      .addCase(sendChatMessage.rejected, (state) => {
        state.status = "error";
        state.messages.push({
          role: "assistant",
          content: "Sorry, I couldn't process that just now. Please try again.",
        });
      });
  },
});

export const { addUserMessage } = chatSlice.actions;
export default chatSlice.reducer;
