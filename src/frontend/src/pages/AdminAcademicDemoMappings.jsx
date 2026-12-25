import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowLeft, CheckCircle2, Plus, RefreshCw, Search, Trash2, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../services/api";
import AdminPageLayout from "./dashboards/AdminPageLayout";
import "./AdminAcademicDemoMappings.css";
import "./StaffManagement.css";

const accessToken = () => sessionStorage.getItem("intellitriage_access_token") || "";

export default function AdminAcademicDemoMappings() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [department, setDepartment] = useState("");
  const [doctorId, setDoctorId] = useState("");
  const [doctorSearch, setDoctorSearch] = useState("");
  const [search, setSearch] = useState("");
  const [selectedDiseases, setSelectedDiseases] = useState([]);
  const [editingId, setEditingId] = useState("");
  const [customLabel, setCustomLabel] = useState("");
  const [customConfirmed, setCustomConfirmed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiRequest("/api/admin/academic-disease-management", { accessToken: accessToken() });
      setData(response);
    } catch (err) {
      const detail = err.data?.details
        ? `${err.message}: ${err.data.details}`
        : err.message || "Unable to load academic disease mappings.";
      setError(detail === "Failed to fetch" ? `Could not reach the Flask backend. Check that it is running, then retry. (${detail})` : detail);
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    const timerId = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const diseaseOptions = useMemo(() => [
    ...(data?.model_diseases || []),
    ...(data?.approved_submitted_diseases || []).map((item) => ({ ...item, disease_id: item.id })),
  ], [data]);

  const doctorsInDepartment = useMemo(() => {
    if (!department || !data) return [];
    const ids = new Set((data.doctors || [])
      .filter((doctor) => String(doctor.department_label || doctor.specialization || "").trim().toLocaleLowerCase() === department.trim().toLocaleLowerCase())
      .map((doctor) => String(doctor.user_id)));
    (data.mappings || [])
      .filter((mapping) => mapping.department === department && mapping.doctor?.user_id)
      .forEach((mapping) => ids.add(String(mapping.doctor.user_id)));
    return (data.doctors || []).filter((doctor) => ids.has(String(doctor.user_id)));
  }, [data, department]);
  const scheduleLabel = (doctor) => {
    if (doctor.schedule_active_now) return "Active now";
    return Number(doctor.active_schedule_count || 0) > 0
      ? "Outside scheduled hours"
      : "No active schedule configured";
  };
  const availabilityLabel = (doctor) => {
    const status = String(doctor.availability_status || "").trim();
    return !status || status === "STATUS_NOT_RECORDED"
      ? "Not recorded"
      : status.replaceAll("_", " ");
  };
  const visibleDoctors = doctorsInDepartment.filter((doctor) =>
    `${doctor.full_name || ""} ${doctor.specialization || ""} ${doctor.staff_code || ""}`
      .toLowerCase().includes(doctorSearch.trim().toLowerCase())
  );
  const selectedDoctor = doctorsInDepartment.find((doctor) => String(doctor.user_id) === String(doctorId));
  const selectedDiseaseItems = selectedDiseases.map((key) => diseaseOptions.find((item) => (
    item.source_type === "MODEL" ? `MODEL:${item.presentation_key}` : `DOCTOR_SUBMITTED:${item.id}`
  ) === key)).filter(Boolean);

  const visibleDiseases = diseaseOptions
    .filter((item) => item.disease_name.toLowerCase().includes(search.trim().toLowerCase()))
    .sort((a, b) => a.disease_name.localeCompare(b.disease_name));
  const groupedDiseases = useMemo(() => {
    const groups = new Map();
    for (const item of visibleDiseases) {
      const letter = item.disease_name.trim().charAt(0).toLocaleUpperCase() || "#";
      if (!groups.has(letter)) groups.set(letter, []);
      groups.get(letter).push(item);
    }
    return [...groups.entries()];
  }, [visibleDiseases]);
  const toggleDisease = (item) => {
    const id = item.source_type === "MODEL" ? `MODEL:${item.presentation_key}` : `DOCTOR_SUBMITTED:${item.id}`;
    if (editingId) {
      setSelectedDiseases((current) => current.includes(id) ? [] : [id]);
      return;
    }
    setSelectedDiseases((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  };

  const saveMapping = async (event) => {
    event.preventDefault();
    if (!department || !doctorId || !selectedDiseases.length) {
      setError("Choose a department, an approved doctor, and at least one disease.");
      return;
    }
    const diseases = selectedDiseases.map((key) => {
      const [source_type, value] = key.split(":");
      return source_type === "MODEL" ? { source_type, presentation_key: value } : { source_type, disease_id: value };
    });
    setSaving(true); setError(""); setMessage("");
    try {
      const response = editingId
        ? await apiRequest(`/api/admin/academic-doctor-mappings/${encodeURIComponent(editingId)}`, {
            method: "PATCH", accessToken: accessToken(), body: { department, doctor_user_id: doctorId, diseases },
          })
        : await apiRequest("/api/admin/academic-doctor-mappings", {
            method: "POST", accessToken: accessToken(), body: { department, doctor_user_id: doctorId, diseases },
          });
      setMessage(response?.message || "Academic demo mapping saved.");
      setSelectedDiseases([]); setEditingId("");
      await load();
    } catch (err) {
      setError(err.message || "Unable to save academic demo mapping.");
    } finally {
      setSaving(false);
    }
  };

  const editMapping = (item) => {
    setEditingId(item.id);
    setDepartment(item.department);
    setDoctorId(String(item.doctor?.user_id || ""));
    setSelectedDiseases(item.disease_source_type === "MODEL"
      ? [`MODEL:${item.presentation_key}`]
      : [`DOCTOR_SUBMITTED:${item.submitted_disease_id}`]);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const toggleMapping = async (item) => {
    setBusyId(item.id); setError(""); setMessage("");
    try {
      const response = await apiRequest(`/api/admin/academic-doctor-mappings/${encodeURIComponent(item.id)}`, {
        method: "PATCH", accessToken: accessToken(), body: { is_active: !item.is_active },
      });
      setMessage(response?.message || "Academic mapping updated.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to update academic mapping.");
    } finally {
      setBusyId("");
    }
  };

  const saveCustomLabel = async (event) => {
    event.preventDefault();
    setBusyId("custom-label"); setError(""); setMessage("");
    try {
      const response = await apiRequest("/api/admin/custom-demo-disease-labels", {
        method: "POST", accessToken: accessToken(),
        body: { label: customLabel.trim(), academic_demo_confirmation: customConfirmed },
      });
      setCustomLabel(""); setCustomConfirmed(false);
      setMessage(response?.message || "Manual demo label saved separately from model classes.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to save custom academic demo label.");
    } finally {
      setBusyId("");
    }
  };

  const removeCustomLabel = async (id) => {
    setBusyId(`custom:${id}`); setError("");
    try {
      await apiRequest(`/api/admin/custom-demo-disease-labels/${encodeURIComponent(id)}`, { method: "DELETE", accessToken: accessToken() });
      setMessage("Custom academic demo label removed.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to remove custom academic demo label.");
    } finally {
      setBusyId("");
    }
  };

  const groupedMappings = useMemo(() => {
    const groups = new Map();
    for (const item of data?.mappings || []) {
      const doctor = item.doctor;
      const key = `${item.department}::${doctor?.user_id || "legacy"}`;
      if (!groups.has(key)) groups.set(key, { department: item.department, doctor, mappings: [] });
      groups.get(key).mappings.push(item);
    }
    return [...groups.values()].sort((a, b) => `${a.department}${a.doctor?.full_name || ""}`.localeCompare(`${b.department}${b.doctor?.full_name || ""}`));
  }, [data]);

  return (
    <AdminPageLayout><div className="academic-demo-admin-page">
      <header className="staff-page-heading">
        <div><span className="staff-eyebrow">ADMINISTRATION / ACADEMIC DEMO ONLY</span><h1>Academic Demo Mapping</h1><p>Manage academic disease associations by department and doctor. Academic demo only; mappings are not clinically validated.</p></div>
        <div className="staff-heading-actions"><button type="button" onClick={() => navigate("/dashboard")}><ArrowLeft size={16} /> Dashboard</button><button type="button" onClick={load} disabled={loading}><RefreshCw size={16} /> Refresh</button></div>
      </header>
      {error && <div className="academic-demo-admin-alert error" role="alert"><p>{error}</p><button type="button" onClick={load} disabled={loading}>Retry</button></div>}
      {message && <p className="academic-demo-admin-alert success" role="status"><CheckCircle2 size={16} />{message}</p>}

      {data && <>
        <section className="academic-demo-mapping-builder">
          <div className="academic-demo-builder-heading"><h2>{editingId ? "Edit academic mapping" : "Create a mapping"}</h2><span>{diseaseOptions.length} available diseases</span></div>
          <form onSubmit={saveMapping}>
            <div className="academic-demo-picker-row">
              <div className="academic-demo-department-field">
                <label>Department / registered specialty<select value={department} onChange={(event) => { setDepartment(event.target.value); setDoctorId(""); setDoctorSearch(""); }} required>
                  <option value="">Select a department or specialty</option>{(data.department_options || (data.departments || []).map((value) => ({ value, source: "REGISTERED_SPECIALTY" }))).map((item) => <option key={item.value} value={item.value}>{item.source === "REGISTERED_SPECIALTY" ? `${item.value} · registered specialty` : `${item.value} · existing mapping`}</option>)}
                </select></label>
                <small className="academic-demo-department-note">Doctor profiles do not store a separate department field, so new choices use the registered specialty. Existing mapping labels remain available for editing.</small>
              </div>
              <div className="academic-demo-doctor-picker">
                <label htmlFor="academic-doctor-search">Approved doctor</label>
                <div className="academic-demo-search">
                  <Search size={15} />
                  <input id="academic-doctor-search" value={doctorSearch} onChange={(event) => setDoctorSearch(event.target.value)} placeholder={department ? "Search doctors" : "Select a department first"} disabled={!department} aria-label="Search approved doctors" />
                </div>
                {department && !selectedDoctor && <div className="academic-demo-doctor-options" role="listbox" aria-label="Approved doctors">
                  {visibleDoctors.map((doctor) => <button type="button" role="option" aria-selected="false" key={doctor.user_id} onClick={() => { setDoctorId(String(doctor.user_id)); setDoctorSearch(doctor.full_name || ""); }}>
                    <strong>{doctor.full_name || "Doctor"}</strong><span>{doctor.specialization || "Specialty not recorded"} · {doctor.staff_code || "No staff code"}</span>
                    <small>Approval: {doctor.approval_status || "unknown"} · Availability: {availabilityLabel(doctor)} · Schedule: {scheduleLabel(doctor)}</small>
                  </button>)}
                  {!visibleDoctors.length && <p>No approved doctors are associated with this department.</p>}
                </div>}
                {selectedDoctor && <div className="academic-demo-selected-doctor">
                  <strong>{selectedDoctor.full_name || "Doctor"}</strong><button type="button" onClick={() => { setDoctorId(""); setDoctorSearch(""); }} aria-label="Clear selected doctor">Change</button>
                  <span>Registered specialty: {selectedDoctor.specialization || "Not recorded"}</span>
                  <span>Approval status: {selectedDoctor.approval_status || "Unknown"}</span>
                  <span>Availability: {availabilityLabel(selectedDoctor)}</span>
                  <span>Schedule: {scheduleLabel(selectedDoctor)}</span>
                </div>}
              {department && doctorsInDepartment.length === 0 && <small className="academic-demo-inline-empty">No approved doctors are currently associated with this department.</small>}
              </div>
            </div>
            <div className="academic-demo-disease-picker-heading"><div><h3>Diseases</h3></div><label className="academic-demo-search"><Search size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search diseases" aria-label="Search diseases" /></label></div>
            {selectedDiseaseItems.length > 0 && <div className="academic-demo-selected-diseases" aria-label="Selected diseases">{selectedDiseaseItems.map((item) => {
              const key = item.source_type === "MODEL" ? `MODEL:${item.presentation_key}` : `DOCTOR_SUBMITTED:${item.id}`;
              return <span key={key}>{item.disease_name}<button type="button" onClick={() => setSelectedDiseases((current) => current.filter((value) => value !== key))} aria-label={`Remove ${item.disease_name}`}><X size={13} /></button></span>;
            })}</div>}
            <div className="academic-demo-disease-checklist">
              {groupedDiseases.map(([letter, items]) => <section className="academic-demo-disease-group" key={letter}>
                <h4>{letter}</h4><div>{items.map((item) => {
                  const key = item.source_type === "MODEL" ? `MODEL:${item.presentation_key}` : `DOCTOR_SUBMITTED:${item.id}`;
                  return <label className="academic-demo-disease-option" key={key}>
                    <input type="checkbox" checked={selectedDiseases.includes(key)} onChange={() => toggleDisease(item)} />
                    <span>{item.disease_name}</span><small>{item.source_type === "MODEL" ? "SymbiPredict" : "Doctor submitted · approved"}</small>
                  </label>;
                })}</div>
              </section>)}
              {!visibleDiseases.length && <p className="academic-demo-admin-empty">No diseases match this search.</p>}
            </div>
            <div className="academic-demo-builder-actions"><button type="submit" className="academic-demo-action" disabled={saving || !doctorId || selectedDiseases.length === 0}><Plus size={15} /> {saving ? "Saving…" : editingId ? "Save mapping changes" : "Save mapping"}</button>
              {editingId && <button type="button" className="academic-demo-cancel" onClick={() => { setEditingId(""); setSelectedDiseases([]); }}>Cancel edit</button>}
            </div>
          </form>
        </section>

        <section className="academic-demo-custom-section">
          <h2>Custom academic demo disease labels</h2>
          <p>Manual labels are demonstration entries only. They stay separate from SymbiPredict’s 41 disease classes and are not predictions.</p>
        {data.custom_demo_labels_available === false && <p className="academic-demo-admin-alert error" role="status">Custom labels are unavailable because the Supabase migration for custom_demo_disease_labels has not been applied. Existing mappings remain available.</p>}
          <form className="academic-demo-custom-label-form" onSubmit={saveCustomLabel}>
          <label>Custom academic demo disease name<input value={customLabel} onChange={(event) => setCustomLabel(event.target.value)} maxLength={120} required disabled={data.custom_demo_labels_available === false} placeholder="Enter a manual demo label" /></label>
            <label className="academic-demo-confirm"><input type="checkbox" checked={customConfirmed} onChange={(event) => setCustomConfirmed(event.target.checked)} /><span>Confirmed by the project supervisor/team for academic demonstration.</span></label>
            <button type="submit" className="academic-demo-action" disabled={data.custom_demo_labels_available === false || busyId === "custom-label" || !customConfirmed}><Plus size={15} /> Save custom label</button>
          </form>
          {(data.custom_demo_labels || []).length ? <ul className="academic-demo-custom-label-list">{data.custom_demo_labels.map((item) => <li key={item.id}><strong>{item.label}</strong><span>Manual demo label · not an ML prediction</span><button type="button" disabled={busyId === `custom:${item.id}`} onClick={() => removeCustomLabel(item.id)}><Trash2 size={14} /> Remove</button></li>)}</ul> : <p className="academic-demo-empty-inline">No custom demo labels configured.</p>}
        </section>

        <section className="academic-demo-existing-mappings"><div className="academic-demo-existing-heading"><h2>Existing mappings</h2><span>{groupedMappings.length} department/doctor groups</span></div>
          {!groupedMappings.length ? <p className="academic-demo-admin-empty">No academic demo mappings are configured.</p> : groupedMappings.map((group) => <article className="academic-demo-mapping-group" key={`${group.department}:${group.doctor?.user_id || "legacy"}`}>
            <header><div><small>DEPARTMENT</small><h3>{group.department}</h3></div><div><small>DOCTOR</small><h3>{group.doctor?.full_name || "Legacy specialty mapping"}</h3><span>{group.doctor ? `${group.doctor.specialization || "Specialty not recorded"} · ${group.doctor.staff_code || "No staff code"} · ${group.doctor.availability_status || "Status unknown"}` : "Matched by stored specialty for legacy route"}</span></div></header>
            <ul>{group.mappings.map((item) => <li key={item.id}><div><strong>{item.disease_name}</strong><small>{item.disease_source_type === "MODEL" ? "SymbiPredict model disease" : "Approved doctor-submitted academic disease"}</small><span className={`academic-demo-status ${item.is_active ? "active" : "inactive"}`}>{item.is_active ? "Active" : "Inactive"}</span></div>
              <div className="academic-demo-map-actions"><button type="button" onClick={() => editMapping(item)}>Edit</button><button type="button" disabled={busyId === item.id} onClick={() => toggleMapping(item)}>{item.is_active ? "Deactivate" : "Reactivate"}</button></div></li>)}</ul>
          </article>)}
        </section>
      </>}
      {loading && <p className="academic-demo-admin-empty">Loading academic mapping data…</p>}
    </div></AdminPageLayout>
  );
}
