
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Clock3, ShieldCheck } from "lucide-react";

function PendingFeature({ title, description }) {
  const navigate = useNavigate();

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#f2f7f9",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "25px",
        fontFamily: "Arial, sans-serif",
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: "550px",
          background: "#ffffff",
          padding: "40px",
          borderRadius: "18px",
          textAlign: "center",
          boxShadow: "0 8px 30px rgba(13,52,71,0.07)",
        }}
      >
        <div style={{ color: "#047d78", marginBottom: "18px" }}>
          <Clock3 size={48} />
        </div>

        <h1 style={{ color: "#022d48", fontSize: "25px" }}>
          {title}
        </h1>

        <p style={{ color: "#718994", lineHeight: 1.7 }}>
          {description ||
            "This module is pending development and backend integration."}
        </p>

        <div
          style={{
            margin: "22px 0",
            padding: "13px",
            background: "#fff8e8",
            borderRadius: "9px",
            color: "#936b20",
            fontSize: "13px",
          }}
        >
          Development Pending
        </div>

        <p
          style={{
            color: "#82979f",
            fontSize: "12px",
            lineHeight: 1.6,
          }}
        >
          <ShieldCheck
            size={15}
            style={{ verticalAlign: "middle", marginRight: "5px" }}
          />
          This feature will be enabled after the required integration
          and validation are completed.
        </p>

        <button
          type="button"
          onClick={() => navigate(-1)}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            marginTop: "15px",
            padding: "12px 20px",
            border: "none",
            borderRadius: "9px",
            background: "#047d78",
            color: "#ffffff",
            cursor: "pointer",
            fontWeight: "bold",
          }}
        >
          <ArrowLeft size={17} />
          Go Back
        </button>
      </div>
    </div>
  );
}

export default PendingFeature;
