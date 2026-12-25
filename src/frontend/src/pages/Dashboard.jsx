import {useEffect,useState} from "react";
import {useLocation,useNavigate} from "react-router-dom";
import {apiRequest} from "../services/api";
import AdminDashboard from "./dashboards/AdminDashboard";
import DoctorDashboard from "./dashboards/DoctorDashboard";
import NurseDashboard from "./dashboards/NurseDashboard";
import ReceptionistDashboard from "./dashboards/ReceptionistDashboard";

export default function Dashboard(){
 const navigate=useNavigate();const location=useLocation();const [staff,setStaff]=useState(null);const [error,setError]=useState("");
 useEffect(()=>{
  let active=true;const token=sessionStorage.getItem("intellitriage_access_token");
  if(!token){navigate("/login",{replace:true});return ()=>{active=false;};}
  apiRequest("/api/auth/me",{accessToken:token}).then(result=>{
   if(!active)return;
   if(!result?.staff||result.staff.approval_status!=="approved")throw new Error("Your account is not approved.");
   setStaff(result.staff);sessionStorage.setItem("intellitriage_staff",JSON.stringify(result.staff));
  }).catch(err=>{
   if(!active)return;setError(err.message||"Unable to verify account.");
   sessionStorage.clear();navigate("/login",{replace:true});
  });
  return ()=>{active=false;};
 },[navigate]);
 if(error)return <p role="alert">{error}</p>;
 if(!staff)return <p>Loading your secure workspace...</p>;
 const name=staff.full_name||"Staff Member";
 switch(String(staff.role).toLowerCase()){
  case "admin":return <AdminDashboard staffName={name}/>;
  case "doctor":return <DoctorDashboard staffName={name}/>;
  case "nurse":return <NurseDashboard staffName={name}/>;
  case "receptionist":return <ReceptionistDashboard staffName={name} accessMessage={location.state?.accessDeniedMessage}/>;
  default:return <p role="alert">Your staff role is not recognised. Contact the administrator.</p>;
 }
}
