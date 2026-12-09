import {Users,ClipboardList,Settings,Activity,UserCog,ShieldCheck,ArrowRight} from "lucide-react";
import {useNavigate} from "react-router-dom";
import DashboardLayout from "./DashboardLayout";

export default function AdminDashboard({staffName="Administrator"}){
 const navigate=useNavigate();
 const menu=[{name:"Overview",icon:Activity},{name:"Staff Management",icon:Users,path:"/staff-management"},{name:"Registered Patients",icon:ClipboardList,path:"/registered-patients"},{name:"Manage Roles",icon:Settings,path:"/manage-roles"}];
 const cards=[
  {title:"Staff Management",description:"Review pending registrations and manage staff accounts.",icon:Users,path:"/staff-management"},
  {title:"Registered Patients",description:"View registered patient records.",icon:ClipboardList,path:"/registered-patients"},
  {title:"Manage Roles",description:"Review staff roles and access permissions.",icon:UserCog,path:"/manage-roles"}
 ];
 return <DashboardLayout role="Admin" staffName={staffName} menuItems={menu}>
  <div className="dashboard-welcome"><div><h1>Welcome back, {staffName}!</h1><p>Manage staff access and oversee IntelliTriage administrative operations.</p></div></div>
  <div className="dashboard-stats">{cards.map(card=>{const Icon=card.icon;return <button type="button" className="stat-card clickable-card" key={card.title} onClick={()=>navigate(card.path)} style={{fontFamily:"inherit",textAlign:"left",width:"100%",cursor:"pointer"}}><div className="stat-icon"><Icon/></div><h3>{card.title}</h3><p>{card.description}</p><span className="card-link">Open Section <ArrowRight size={15}/></span></button>;})}</div>
  <div className="dashboard-information"><h2><ShieldCheck size={21} style={{verticalAlign:"middle",marginRight:8}}/>Administrator Access</h2><p>Only the authorised Admin can review pending staff registrations and approve staff access. Approval assigns a unique Staff Code.</p></div>
  <div className="dashboard-information"><h2><Activity size={21} style={{verticalAlign:"middle",marginRight:8}}/>System Activity</h2><p>Activity monitoring is not connected to an audit-log source yet.</p></div>
 </DashboardLayout>;
}