import {useCallback,useEffect,useMemo,useState} from "react";
import {useNavigate} from "react-router-dom";
import {Search,Users,UserPlus,ShieldCheck,UserCheck,Clock,RefreshCw} from "lucide-react";
import {apiRequest} from "../services/api";
import "./StaffManagement.css";

export default function StaffManagement(){
 const navigate=useNavigate();
 const token=sessionStorage.getItem("intellitriage_access_token");
 const [staff,setStaff]=useState([]),[pending,setPending]=useState([]),[search,setSearch]=useState("");
 const [error,setError]=useState(""),[notice,setNotice]=useState(""),[loading,setLoading]=useState(true),[approving,setApproving]=useState("");
 const load=useCallback(async()=>{
  if(!token){navigate("/login",{replace:true});return;}
  setLoading(true);setError("");
  try{
   const [all,p] = await Promise.all([
    apiRequest("/api/staff/all",{accessToken:token}),
    apiRequest("/api/staff/pending",{accessToken:token})
   ]);
   setStaff(all.staff||[]);setPending(p.pending_staff||[]);
  }catch(e){
   setError(e.message||"Unable to load staff records.");
   if(e.status===401){sessionStorage.clear();navigate("/login",{replace:true});}
  }finally{setLoading(false);}
 },[token,navigate]);
 useEffect(()=>{load();},[load]);
 const filtered=useMemo(()=>staff.filter(s=>`${s.full_name||""} ${s.staff_code||""} ${s.role||""}`.toLowerCase().includes(search.toLowerCase())),[staff,search]);
 const approve=async id=>{
  setApproving(id);setError("");setNotice("");
  try{const result=await apiRequest(`/api/staff/${id}/approve`,{method:"POST",accessToken:token});
   setNotice(`Staff approved. Assigned Staff Code: ${result.staff_code}`);await load();
  }catch(e){setError(e.message||"Staff approval failed.");}finally{setApproving("");}
 };
 const approved=staff.filter(s=>s.approval_status==="approved").length;
 const admins=staff.filter(s=>s.role==="admin").length;
 return <div className="staff-management">
  <div className="staff-page-heading"><div><h1>Staff Management</h1><p>Review new registrations and manage staff accounts.</p></div>
   <div><button className="add-staff-button" onClick={()=>navigate("/register")} type="button"><UserPlus size={18}/> Add Staff</button>
   <button className="add-staff-button" onClick={load} type="button" disabled={loading}><RefreshCw size={18}/> Refresh</button></div>
  </div>
  {error&&<p className="camera-error" role="alert">{error}</p>}{notice&&<p className="password-success" role="status">{notice}</p>}
  <div className="staff-summary">
   <div className="staff-summary-card"><Users/><div><h3>{staff.length}</h3><p>Total Staff</p></div></div>
   <div className="staff-summary-card"><UserCheck/><div><h3>{approved}</h3><p>Approved Staff</p></div></div>
   <div className="staff-summary-card"><ShieldCheck/><div><h3>{admins}</h3><p>Administrators</p></div></div>
   <div className="staff-summary-card"><Clock/><div><h3>{pending.length}</h3><p>Pending Approval</p></div></div>
  </div>
  <section className="staff-table-container"><div className="staff-table-heading"><div><h2>Pending Staff Approvals</h2><p>Approval assigns a Staff Code and activates staff access.</p></div></div>
   <div className="staff-table-scroll"><table className="staff-table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Qualification</th><th>Action</th></tr></thead><tbody>
    {pending.map(s=><tr key={s.user_id}><td>{s.full_name}</td><td>{s.email}</td><td>{s.role}</td><td>{s.qualification||"—"}</td><td><button className="add-staff-button" type="button" disabled={approving===s.user_id} onClick={()=>approve(s.user_id)}>{approving===s.user_id?"Approving...":"Approve"}</button></td></tr>)}
    {!loading&&!pending.length&&<tr><td colSpan="5" className="staff-empty">There are no pending staff registrations.</td></tr>}
   </tbody></table></div>
  </section>
  <section className="staff-table-container"><div className="staff-table-heading"><div><h2>Staff Directory</h2><p>Approved and pending staff accounts.</p></div><div className="staff-search"><Search size={18}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search name, ID or role..."/></div></div>
   <div className="staff-table-scroll"><table className="staff-table"><thead><tr><th>Staff ID</th><th>Name</th><th>Role</th><th>Qualification</th><th>Status</th></tr></thead><tbody>
    {filtered.map(s=><tr key={s.user_id}><td>{s.staff_code||"Not assigned"}</td><td>{s.full_name}</td><td>{s.role}</td><td>{s.qualification||"—"}</td><td>{s.approval_status}</td></tr>)}
    {!loading&&!filtered.length&&<tr><td colSpan="5" className="staff-empty">{search?"No matching staff found.":"No staff records available."}</td></tr>}
   </tbody></table></div>
  </section>
 </div>;
}