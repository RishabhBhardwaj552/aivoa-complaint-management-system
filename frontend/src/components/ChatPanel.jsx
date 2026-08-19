import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { addUserMessage, sendChatMessage } from "../store/chatSlice";

export default function ChatPanel() {
  const dispatch = useDispatch();
  const messages = useSelector((s) => s.chat.messages);
  const status = useSelector((s) => s.chat.status);
  const extractionStatus = useSelector((s) => s.complaint.extractionStatus);
  const [input, setInput] = useState("");

  const send = () => {
    const trimmed = input.trim();
    if (!trimmed || status === "sending") return;
    dispatch(addUserMessage(trimmed));
    dispatch(sendChatMessage(trimmed));
    setInput("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="chat-panel">
      <div className="ai-insight-card__label" style={{ marginBottom: 10 }}>AI Assistant</div>

      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-empty">
            {extractionStatus === "idle"
              ? "Upload a complaint document or paste text above. I will automatically extract the details and populate the form for you."
              : "Ask me anything about this complaint: risk level, missing fields, or what a QMS reviewer should check next."}
          </div>
        ) : (
          messages.map((m, i) => (
            <div key={i} className={`chat-bubble chat-bubble--${m.role}`}>
              {m.content}
            </div>
          ))
        )}
        {status === "sending" && (
          <div className="chat-bubble chat-bubble--assistant">Thinking...</div>
        )}
      </div>

      <div className="chat-input-row">
        <input
          type="text"
          placeholder="Ask me anything about this complaint..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
        />
        <button type="button" className="chat-send" onClick={send} disabled={status === "sending"}>
          ➤
        </button>
      </div>
      <div className="chat-disclaimer">AI responses may contain errors. Please verify information.</div>
    </div>
  );
}
