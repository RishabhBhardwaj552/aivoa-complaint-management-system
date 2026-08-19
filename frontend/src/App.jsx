import ComplaintForm from "./components/ComplaintForm";
import AIIntakeAssistant from "./components/AIIntakeAssistant";

export default function App() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <div className="app-header__title">AIVOA</div>
          <div className="app-header__subtitle">Customer Complaint Management System</div>
        </div>
      </header>

      <main className="app-grid">
        <ComplaintForm />
        <AIIntakeAssistant />
      </main>
    </div>
  );
}
