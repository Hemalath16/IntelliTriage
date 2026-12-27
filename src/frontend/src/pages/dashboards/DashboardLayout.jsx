import {useState,useEffect} from "react";
import {useLocation,useNavigate} from "react-router-dom";
import {LogOut,Bell,Menu,X,LayoutDashboard} from "lucide-react";
import {apiRequest} from "../../services/api";
import BrandLogo from "../../components/BrandLogo";
import "../Dashboard.css";

export default function DashboardLayout({role,staffName="Staff Member",menuItems=[],children,onSelectSection,activeSection,embedded=false}){
 const [sidebarOpen,setSidebarOpen]=useState(false);const navigate=useNavigate();const location=useLocation();
 const token=sessionStorage.getItem("intellitriage_access_token");
 const activeItem=menuItems.find(item=>item.path===location.pathname);const activePage=activeSection||activeItem?.name||"Overview";
 useEffect(() => {
   const timerId = window.setTimeout(() => setSidebarOpen(false), 0);
   return () => window.clearTimeout(timerId);
  }, [location.pathname]);
 if(embedded)return children;
 const logout=async()=>{
  try{if(token)await apiRequest("/api/auth/logout",{method:"POST",accessToken:token,body:{refresh_token:sessionStorage.getItem("intellitriage_refresh_token")}});}
  catch(err){console.error("Logout request failed:",err);}
  finally{sessionStorage.removeItem("intellitriage_access_token");sessionStorage.removeItem("intellitriage_refresh_token");sessionStorage.removeItem("intellitriage_staff");navigate("/login",{replace:true});}
 };
 const name=String(staffName||"Staff Member").trim();const displayRole=String(role||"Staff");
 return <div className="dashboard-container">
  <aside id="dashboard-navigation" className={`dashboard-sidebar ${sidebarOpen?"sidebar-open":""}`} aria-label={`${displayRole} navigation`}>
   <div className="dashboard-brand"><BrandLogo className="dashboard-brand-logo" /></div>
   <div className="dashboard-profile"><div className="profile-avatar">{name.charAt(0).toUpperCase()}</div><div><h4>{name}</h4><p>{displayRole}</p></div></div>
   <nav className="dashboard-menu">{menuItems.map(item=>{const Icon=item.icon||LayoutDashboard;const active=activePage===item.name;return <button type="button" key={item.name} className={`dashboard-menu-item ${active?"active":""}`} onClick={()=>{setSidebarOpen(false);if(onSelectSection){onSelectSection(item.name);return;}if(item.path)navigate(item.path);else navigate("/dashboard");}} aria-current={active?"page":undefined}><Icon size={19}/><span>{item.name}</span></button>;})}</nav>
   <button type="button" className="dashboard-logout" onClick={logout}><LogOut size={19}/><span>Logout</span></button>
  </aside>
  <main className="dashboard-main"><header className="dashboard-header">
   <button type="button" className="sidebar-toggle" onClick={()=>setSidebarOpen(old=>!old)} aria-label={sidebarOpen?"Close navigation menu":"Open navigation menu"} aria-expanded={sidebarOpen} aria-controls="dashboard-navigation">{sidebarOpen?<X/>:<Menu/>}</button>
   <BrandLogo className="dashboard-header-brand" compactOnMobile />
   <div className="dashboard-header-copy"><h2>{activePage}</h2><p>Welcome to your IntelliTriage workspace</p></div><button type="button" className="notification-button" aria-label="Notifications" title="Notifications"><Bell size={21}/></button>
  </header><section className="dashboard-content">{children}</section></main>
  {sidebarOpen&&<button type="button" className="sidebar-overlay" aria-label="Close navigation menu" onClick={()=>setSidebarOpen(false)}/>}
 </div>;
}
