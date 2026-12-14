import { useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, ClipboardList, RotateCcw, Send, ShieldAlert, UserRound } from "lucide-react";
import "./ResearchDemonstrationMode.css";

const SCENARIOS = {
  consolidation: {
    label: "Repeated speciality consolidation",
    patientId: "SYNTH-PATIENT-001",
    emergency: false,
    candidates: [
      { condition: "Hepatitis A", department: "Medicine", speciality: "General Medicine", note: "Reference-based provisional service suggestion; local clinical validation is pending." },
      { condition: "Hepatitis B", department: "Medicine", speciality: "General Medicine", note: "Reference-based provisional service suggestion; local clinical validation is pending." },
      { condition: "Hepatitis C", department: "Medicine", speciality: "General Medicine", note: "Reference-based provisional service suggestion; local clinical validation is pending." },
    ],
  },
  multiple: {
    label: "Multiple speciality suggestions",
    patientId: "SYNTH-PATIENT-002",
    emergency: false,
    candidates: [
      { condition: "Bronchial Asthma", department: "Medicine", speciality: "Pulmonology", note: "Provisional respiratory-service suggestion; local clinical validation is pending." },
      { condition: "Migraine", department: "Medicine", speciality: "Neurology", note: "Provisional neurology-service suggestion; local clinical validation is pending." },
    ],
  },
  emergency: {
    label: "Emergency pathway safeguard",
    patientId: "SYNTH-PATIENT-003",
    emergency: true,
    candidates: [
      { condition: "Heart Attack", department: "Emergency", speciality: "Emergency Medicine", note: "Emergency-first illustration. This is not a routine doctor appointment workflow." },
      { condition: "Paralysis (brain hemorrhage)", department: "Emergency", speciality: "Emergency Medicine / Stroke Service", note: "Emergency-first illustration. Follow local emergency/stroke protocol; do not wait for routine routing." },
    ],
  },
};

const DEMO_DOCTORS = {
  "General Medicine": "Demo Doctor A — General Medicine",
  Pulmonology: "Demo Doctor B — Pulmonology",
  Neurology: "Demo Doctor C — Neurology",
  "Emergency Medicine": "Demo Emergency Team — simulation only",
  "Emergency Medicine / Stroke Service": "Demo Emergency Team — simulation only",
};

function makeDemoId() {
  return `DEMO-${Date.now()}-${Math.floor(Math.random() * 10000)}`;
}

function statusLabel(status) {
  if (status === "REQUESTED") return "Request sent";
  if (status === "ACCEPTED") return "Accepted";
  if (status === "DECLINED") return "Declined";
  if (status === "COMPLETED") return "Completed";
  return status;
}

export default function ResearchDemonstrationMode() {
  const [scenarioKey, setScenarioKey] = useState("consolidation");
  const [assignments, setAssignments] = useState([]);
  const scenario = SCENARIOS[scenarioKey];

  const groups = useMemo(() => {
    const grouped = new Map();
    scenario.candidates.forEach((candidate) => {
      const key = candidate.speciality.toLowerCase();
      if (!grouped.has(key)) {
        grouped.set(key, {
          department: candidate.department,
          speciality: candidate.speciality,
          candidates: [],
          doctor: DEMO_DOCTORS[candidate.speciality] || "Demo Doctor — provisional speciality",
        });
      }
      grouped.get(key).candidates.push(candidate);
    });
    return Array.from(grouped.values());
  }, [scenario]);

  const sendRequest = (group, patientId = scenario.patientId) => {
    setAssignments((current) => [
      ...current,
      {
        id: makeDemoId(),
        patientId,
        speciality: group.speciality,
        doctor: group.doctor,
        conditions: group.candidates.map((item) => item.condition),
        status: "REQUESTED",
      },
    ]);
  };

  const updateAssignment = (id, status) => {
    setAssignments((current) => current.map((item) => item.id === id ? { ...item, status } : item));
  };

  const resetDemo = () => setAssignments([]);

  const isRoutineScenario = !scenario.emergency;

  return (
    <section className="it-demo-shell" aria-labelledby="it-demo-title">
      <div className="it-demo-header">
        <div>
          <span className="it-demo-kicker">SEPARATE SANDBOX · SYNTHETIC DATA ONLY</span>
          <h2 id="it-demo-title">Research Demonstration Mode</h2>
          <p>Demonstrates the speciality grouping and nurse-to-doctor workflow without touching real patient records.</p>
        </div>
        <span className="it-demo-pill">NOT CLINICALLY VALIDATED</span>
      </div>

      <div className="it-demo-warning" role="note">
        <AlertTriangle size={18} />
        <span>All candidates and doctors below are illustrative. These provisional speciality suggestions are not approved clinical routing rules. This sandbox makes no API calls and writes nothing to Supabase.</span>
      </div>

      <div className="it-demo-controls">
        <label htmlFor="it-demo-scenario">Demonstration scenario</label>
        <select id="it-demo-scenario" value={scenarioKey} onChange={(event) => { setScenarioKey(event.target.value); resetDemo(); }}>
          {Object.entries(SCENARIOS).map(([key, item]) => <option key={key} value={key}>{item.label}</option>)}
        </select>
        <button type="button" className="it-demo-reset" onClick={resetDemo}><RotateCcw size={15} /> Reset simulation</button>
      </div>

      <div className="it-demo-summary">
        <div><span>Synthetic patient</span><strong>{scenario.patientId}</strong></div>
        <div><span>Candidate labels</span><strong>{scenario.candidates.length}</strong></div>
        <div><span>Consolidated groups</span><strong>{groups.length}</strong></div>
      </div>

      <div className="it-demo-priority">
        <ShieldAlert size={18} />
        <div>
          <strong>Primary / secondary priority: NOT DETERMINED</strong>
          <p>No clinician-approved priority records are loaded in this demonstration. Model scores and provisional mapping suggestions are not used to choose a primary speciality.</p>
        </div>
      </div>

      <div className="it-demo-grid">
        <div className="it-demo-pane">
          <h3><ClipboardList size={17} /> Nurse view — provisional groups</h3>
          {groups.map((group) => (
            <article className="it-demo-group" key={group.speciality}>
              <div className="it-demo-group-title">
                <strong>{group.speciality}</strong>
                <span>{group.department}</span>
              </div>
              <ul>
                {group.candidates.map((candidate) => <li key={candidate.condition}>{candidate.condition}</li>)}
              </ul>
              <p>{group.candidates[0].note}</p>
              <div className="it-demo-doctor"><UserRound size={16} /> {group.doctor}</div>
              <button
                type="button"
                className="it-demo-action"
                disabled={!isRoutineScenario}
                onClick={() => sendRequest(group)}
                title={!isRoutineScenario ? "Emergency examples cannot be assigned through routine demo appointments." : "Create a simulated request only."}
              >
                <Send size={15} /> Send simulated assignment
              </button>
              {!isRoutineScenario && <small className="it-demo-block-note">Emergency-first scenario: routine appointment assignment is disabled.</small>}
            </article>
          ))}
        </div>

        <div className="it-demo-pane">
          <h3><UserRound size={17} /> Simulated doctor inbox</h3>
          {assignments.length === 0 ? (
            <p className="it-demo-empty">No simulated requests yet. Send a request from the nurse view to demonstrate the workflow.</p>
          ) : (
            <div className="it-demo-assignments">
              {assignments.map((assignment) => (
                <article className="it-demo-assignment" key={assignment.id}>
                  <div className="it-demo-assignment-top">
                    <strong>{assignment.patientId}</strong>
                    <span className={`it-demo-status it-demo-status-${assignment.status.toLowerCase()}`}>{statusLabel(assignment.status)}</span>
                  </div>
                  <p>{assignment.speciality} · {assignment.doctor}</p>
                  <small>Candidate group: {assignment.conditions.join(", ")}</small>
                  {assignment.status === "REQUESTED" && (
                    <div className="it-demo-buttons">
                      <button type="button" onClick={() => updateAssignment(assignment.id, "ACCEPTED")}>Accept</button>
                      <button type="button" className="it-demo-secondary" onClick={() => updateAssignment(assignment.id, "DECLINED")}>Decline</button>
                    </div>
                  )}
                  {assignment.status === "ACCEPTED" && (
                    <button type="button" onClick={() => updateAssignment(assignment.id, "COMPLETED")}>Mark completed</button>
                  )}
                  {assignment.status === "COMPLETED" && <div className="it-demo-complete"><CheckCircle2 size={15} /> Demo workflow completed</div>}
                  {assignment.status === "DECLINED" && <small className="it-demo-block-note">The simulated request was declined.</small>}
                </article>
              ))}
            </div>
          )}
          {isRoutineScenario && assignments.length > 0 && (
            <button type="button" className="it-demo-multi" onClick={() => sendRequest(groups[0], "SYNTH-PATIENT-004")}>
              Add second synthetic patient to same demo doctor
            </button>
          )}
        </div>
      </div>

      <div className="it-demo-footer">
        <CheckCircle2 size={16} />
        <span>Safe demonstration: simulated requests remain in browser memory only. Refreshing the page clears them. No real nurse, doctor, patient, visit or assignment record is changed.</span>
      </div>
    </section>
  );
}
