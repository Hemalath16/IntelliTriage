import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, CheckCircle2, PauseCircle, PlayCircle, Plus, RefreshCw, Save, Trash2 } from "lucide-react";
import { apiRequest } from "../services/api";
import "./AdminAcademicDemoMappings.css";

const getToken = () => sessionStorage.getItem("intellitriage_access_token") || "";

function DemoMappingEditor({ condition, mapping, departments, specialties, saving, onSave, onToggle }) {
  const currentDepartment = mapping?.department || "";
  const [departmentChoice, setDepartmentChoice] = useState(
    currentDepartment && departments.includes(currentDepartment) ? currentDepartment : "__custom__"
  );
  const [customDepartment, setCustomDepartment] = useState(
    currentDepartment && !departments.includes(currentDepartment) ? currentDepartment : ""
  );
  const [speciality, setSpeciality] = useState(mapping?.speciality || "");
  const [confirmed, setConfirmed] = useState(false);
  const department = departmentChoice === "__custom__" ? customDepartment.trim() : departmentChoice;

  const submit = (event) => {
    event.preventDefault();
    onSave({
      presentation_key: condition.presentation_key,
      department,
      speciality,
      academic_demo_confirmation: confirmed,
    }, mapping);
  };

  return (
    <form className="academic-demo-editor" onSubmit={submit}>
      <label>Department
        <select value={departmentChoice} onChange={(event) => setDepartmentChoice(event.target.value)} required>
          <option value="">Select an existing demo department</option>
          {departments.map((value) => <option key={value} value={value}>{value}</option>)}
          <option value="__custom__">Enter a confirmed demo department…</option>
        </select>
      </label>
      {departmentChoice === "__custom__" && (
        <label>Confirmed demonstration department
          <input value={customDepartment} onChange={(event) => setCustomDepartment(event.target.value)} maxLength={120} required placeholder="Enter the department confirmed for this demonstration" />
        </label>
      )}
      <label>Specialty
        <select value={speciality} onChange={(event) => setSpeciality(event.target.value)} required>
          <option value="">Select an approved doctor's registered specialty</option>
          {specialties.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>
      <label className="academic-demo-confirm">
        <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
        <span>Confirmed for this academic demonstration by the project supervisor/team. This does not create clinical approval.</span>
      </label>
      <div className="academic-demo-editor-actions">
        <button type="submit" disabled={saving || !confirmed || !department || !speciality}>
          <Save size={15} /> {saving ? "Saving…" : mapping ? "Save changes" : "Add demo mapping"}
        </button>
        {mapping && (
          <button type="button" className="academic-demo-toggle" disabled={saving} onClick={() => onToggle(mapping)}>
            {mapping.is_active ? <><PauseCircle size={15} /> Deactivate</> : <><PlayCircle size={15} /> Reactivate</>}
          </button>
        )}
      </div>
    </form>
  );
}

function doctorAvailability(doctor) {
  if (doctor.demo_routing_status === "AVAILABLE_NOW") return "Available now; active schedule";
  const availability = doctor.availability_status || "Status not recorded";
  return `${availability}; ${doctor.schedule_active_now ? "on shift" : "no active shift now"}`;
}

export default function AdminAcademicDemoMappings() {
  const navigate = useNavigate();
  const token = getToken();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [savingKey, setSavingKey] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [customLabelDraft, setCustomLabelDraft] = useState("");
  const [customLabelConfirmed, setCustomLabelConfirmed] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    if (!token) {
      setData(null);
      setError("Sign in with an administrator account to load academic demo mappings.");
      setLoading(false);
      return;
    }
    try {
      const response = await apiRequest("/api/admin/demo-specialty-routes", { accessToken: token });
      setData(response);
    } catch (err) {
      const detail = err.message || "Unable to load model labels and academic demo mappings.";
      setError(detail === "Failed to fetch"
        ? `Could not reach the Flask backend. Check that it is running, then retry. (${detail})`
        : detail);
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    const timerId = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const saveMapping = async (payload, mapping) => {
    const rowKey = `${payload.presentation_key}:${mapping?.id || "new"}`;
    setSavingKey(rowKey);
    setError("");
    setMessage("");
    try {
      const response = await apiRequest(
        mapping ? `/api/admin/demo-specialty-routes/${encodeURIComponent(mapping.id)}` : "/api/admin/demo-specialty-routes",
        { method: mapping ? "PATCH" : "POST", accessToken: token, body: payload }
      );
      setMessage(response?.message || "Academic demo mapping saved.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to save academic demo mapping.");
    } finally {
      setSavingKey("");
    }
  };

  const toggleMapping = async (condition, mapping) => {
    const rowKey = `${condition.presentation_key}:${mapping.id}`;
    setSavingKey(rowKey);
    setError("");
    setMessage("");
    try {
      const response = await apiRequest(
        `/api/admin/demo-specialty-routes/${encodeURIComponent(mapping.id)}`,
        {
          method: "PATCH",
          accessToken: token,
          body: { is_active: !mapping.is_active, academic_demo_confirmation: true },
        }
      );
      setMessage(response?.message || "Academic demo mapping updated.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to update academic demo mapping.");
    } finally {
      setSavingKey("");
    }
  };

  const addCustomLabel = async (event) => {
    event.preventDefault();
    setSavingKey("custom-label");
    setError("");
    setMessage("");
    try {
      await apiRequest("/api/admin/custom-demo-disease-labels", {
        method: "POST", accessToken: token,
        body: { label: customLabelDraft.trim(), academic_demo_confirmation: customLabelConfirmed },
      });
      setCustomLabelDraft("");
      setCustomLabelConfirmed(false);
      setMessage("Custom academic demo label saved separately from SymbiPredict classes.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to save custom academic demo label.");
    } finally {
      setSavingKey("");
    }
  };

  const removeCustomLabel = async (labelId) => {
    setSavingKey(`custom-label:${labelId}`);
    setError("");
    try {
      await apiRequest(`/api/admin/custom-demo-disease-labels/${encodeURIComponent(labelId)}`, { method: "DELETE", accessToken: token });
      setMessage("Custom academic demo label removed.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to remove custom academic demo label.");
    } finally {
      setSavingKey("");
    }
  };

  const conditions = data?.conditions || [];
  const specialties = data?.specialties || [];
  const departments = data?.departments || [];

  return (
    <main className="academic-demo-admin-page">
      <nav className="academic-demo-navigation" aria-label="Page navigation">
        <button type="button" className="academic-demo-back" onClick={() => navigate("/dashboard")}><ArrowLeft size={15} /> Back to Dashboard</button>
      </nav>
      <header className="academic-demo-admin-header">
        <div className="academic-demo-heading">
          <span>ADMINISTRATION / ACADEMIC DEMO ONLY</span>
          <h1>Disease-to-specialty demo mappings</h1>
          <p>Configure only associations explicitly confirmed for the academic demonstration.</p>
        </div>
        <button type="button" className="academic-demo-refresh" onClick={load} disabled={loading}><RefreshCw size={16} /> Refresh</button>
      </header>

      <section className="academic-demo-admin-notice" role="note">
        <p>{data?.notice || "Academic demonstration only. These mappings are not clinically validated and do not approve or change clinical routing."}</p>
      </section>

      {error && <div className="academic-demo-admin-alert error" role="alert"><p>{error}</p><button type="button" onClick={load} disabled={loading}>Retry</button></div>}
      {message && <p className="academic-demo-admin-alert success" role="status"><CheckCircle2 size={16} />{message}</p>}

      {data && (
        <section className="academic-demo-admin-summary">
          <div><span>Model-supported diseases</span><strong>{data.total_model_conditions}</strong></div>
          <div><span>Conditions with active demo mappings</span><strong>{data.conditions_with_active_mappings}</strong></div>
        </section>
      )}

      {data && <>
        <section className="academic-demo-custom-section">
          <h2>Custom academic demo disease labels</h2>
          <p>Manual labels are kept separate from model-supported conditions. They are never added to SymbiPredict prediction classes.</p>
          <form className="academic-demo-custom-label-form" onSubmit={addCustomLabel}>
            <label>Custom academic demo disease label
              <input value={customLabelDraft} onChange={(event) => setCustomLabelDraft(event.target.value)} maxLength={120} required placeholder="Enter a manually configured demo label" />
            </label>
            <label className="academic-demo-confirm"><input type="checkbox" checked={customLabelConfirmed} onChange={(event) => setCustomLabelConfirmed(event.target.checked)} />
              <span>Confirmed by the project supervisor/team for academic demonstration.</span>
            </label>
            <button type="submit" className="academic-demo-action" disabled={savingKey === "custom-label" || !customLabelConfirmed}><Plus size={14} /> Save custom label</button>
          </form>
          <ul className="academic-demo-custom-label-list">
            {(data.custom_demo_labels || []).map((item) => <li key={item.id}>{item.label} <span>Manual demo label · not an ML prediction class</span>
              <button type="button" aria-label={`Remove ${item.label}`} disabled={savingKey === `custom-label:${item.id}`} onClick={() => removeCustomLabel(item.id)}><Trash2 size={14} /> Remove</button>
            </li>)}
          </ul>
          {!data.custom_demo_labels?.length && <p className="academic-demo-muted">No custom demo labels configured.</p>}
        </section>
      </>}

      {loading ? <p className="academic-demo-admin-empty">Loading the active model labels and mapping registry…</p>
        : data && conditions.length === 0 ? <p className="academic-demo-admin-empty">The active model catalogue is empty. Check the backend model configuration.</p>
          : !data ? null
          : <section className="academic-demo-condition-list">
            {conditions.map((condition) => (
              <article className="academic-demo-condition" key={condition.presentation_key}>
                <div className="academic-demo-condition-heading">
                  <div><h2>{condition.display_name}</h2><small>{condition.presentation_key}</small></div>
                  <span className={`academic-demo-status ${condition.mapping_status.toLowerCase()}`}>
                    {condition.mapping_status === "ACTIVE" ? "ACTIVE DEMO" : condition.mapping_status === "INACTIVE" ? "INACTIVE" : "NOT CONFIGURED"}
                  </span>
                </div>

                {condition.mappings.map((mapping) => (
                  <div className="academic-demo-mapping-row" key={mapping.id}>
                    <div className="academic-demo-mapping-details">
                      <strong>{mapping.department} · {mapping.speciality}</strong>
                      <small>{mapping.is_active ? "Active academic demo mapping" : "Inactive academic demo mapping"}</small>
                      <b>Matching approved test doctors</b>
                      {mapping.matching_doctors.length === 0 ? (
                        <span>No approved doctor profile has this specialty.</span>
                      ) : mapping.matching_doctors.map((doctor) => (
                        <span key={`${doctor.staff_code || doctor.full_name}-${mapping.id}`}>
                          {doctor.full_name || "Doctor"} · {doctor.specialization} · {doctorAvailability(doctor)}
                        </span>
                      ))}
                    </div>
                    <details>
                      <summary>Edit mapping</summary>
                      <DemoMappingEditor
                        condition={condition}
                        mapping={mapping}
                        departments={departments}
                        specialties={specialties}
                        saving={savingKey === `${condition.presentation_key}:${mapping.id}`}
                        onSave={saveMapping}
                        onToggle={(row) => toggleMapping(condition, row)}
                      />
                    </details>
                  </div>
                ))}

                <details className="academic-demo-add-mapping">
                  <summary>{condition.mappings.length ? "Add another specialty mapping" : "Configure academic demo mapping"}</summary>
                  <DemoMappingEditor
                    condition={condition}
                    mapping={null}
                    departments={departments}
                    specialties={specialties}
                    saving={savingKey === `${condition.presentation_key}:new`}
                    onSave={saveMapping}
                    onToggle={toggleMapping}
                  />
                </details>
              </article>
            ))}
          </section>}
    </main>
  );
}
