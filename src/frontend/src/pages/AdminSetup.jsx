import { useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";
import BrandLogo from "../components/BrandLogo";
import "./Registration.css";

export default function AdminSetup() {
  const [form,setForm]=useState({full_name:"",date_of_birth:"",phone:"",email:"",password:"",confirm_password:"",setup_code:""});
  const [error,setError]=useState("");
  const [success,setSuccess]=useState("");
  const [staffCode,setStaffCode]=useState("");
  const [loading,setLoading]=useState(false);
  const change=e=>{setForm(old=>({...old,[e.target.name]:e.target.value}));setError("");};
  const submit=async e=>{
    e.preventDefault();
    if(loading)return;
    if(form.password.length<8){setError("Password must contain at least 8 characters.");return;}
    if(form.password!==form.confirm_password){setError("Passwords do not match.");return;}
    setLoading(true);setError("");
    try{
      const result=await apiRequest("/api/staff/register-admin",{method:"POST",body:{
        full_name:form.full_name.trim(),date_of_birth:form.date_of_birth,phone:form.phone.trim(),
        email:form.email.trim().toLowerCase(),password:form.password,setup_code:form.setup_code
      }});
      if(!result?.staff_code)throw new Error("Server did not return an Admin Staff Code.");
      setStaffCode(result.staff_code);
      setSuccess("Admin account created and approved. Save your Staff Code.");
      setForm(old=>({...old,password:"",confirm_password:"",setup_code:""}));
    }catch(err){setError(err.message||"Admin registration failed.");}
    finally{setLoading(false);}
  };
  return <div className="registration-page"><section className="registration-section" style={{width:"100%"}}>
    <div className="registration-container"><div className="registration-heading">
      <BrandLogo className="admin-setup-full-logo" compactOnMobile />
      <h2>Initial Administrator Setup</h2><p>This process creates the first IntelliTriage Admin account and can succeed only once.</p>
    </div>
    <form className="registration-form" onSubmit={submit}>
      <h3>Administrator Details</h3>
      <label htmlFor="full_name">Full Name</label><input id="full_name" name="full_name" value={form.full_name} onChange={change} required minLength={3}/>
      <label htmlFor="date_of_birth">Date of Birth</label><input id="date_of_birth" type="date" name="date_of_birth" value={form.date_of_birth} onChange={change} required/>
      <label htmlFor="phone">Phone Number</label><input id="phone" name="phone" type="tel" value={form.phone} onChange={change} required/>
      <label htmlFor="email">Email Address</label><input id="email" name="email" type="email" value={form.email} onChange={change} required/>
      <label htmlFor="setup_code">One-Time Setup Code</label><input id="setup_code" name="setup_code" type="password" value={form.setup_code} onChange={change} required autoComplete="off"/>
      <label htmlFor="password">Password</label><input id="password" name="password" type="password" value={form.password} onChange={change} required minLength={8} autoComplete="new-password"/>
      <label htmlFor="confirm_password">Confirm Password</label><input id="confirm_password" name="confirm_password" type="password" value={form.confirm_password} onChange={change} required minLength={8} autoComplete="new-password"/>
      {error&&<p className="camera-error" role="alert">{error}</p>}
      {success&&<p className="password-success" role="status">{success}</p>}
      {staffCode&&<div className="registration-note"><strong>Your Admin Staff Code: {staffCode}</strong><p>Save this code. Use it with your password to log in.</p></div>}
      <button className="registration-submit" type="submit" disabled={loading||Boolean(staffCode)}>{loading?"Creating Admin...":staffCode?"Admin Created":"Create First Admin"}</button>
    </form><p className="registration-note"><Link to="/login">Return to Staff Login</Link></p></div>
  </section></div>;
}
