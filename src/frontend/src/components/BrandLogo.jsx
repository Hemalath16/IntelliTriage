import "./BrandLogo.css";

const fullLogoPath = `${import.meta.env.BASE_URL}assets/intellitriage-full-logo.png`;
const compactLogoPath = `${import.meta.env.BASE_URL}assets/intellitriage-icon.png`;

export default function BrandLogo({
  variant = "full",
  className = "",
  alt,
  compactOnMobile = false,
}) {
  const isCompact = variant === "icon";
  const classes = [
    "intellitriage-brand",
    isCompact ? "intellitriage-brand--icon" : "intellitriage-brand--full",
    compactOnMobile && !isCompact ? "intellitriage-brand--compact-mobile" : "",
    className,
  ].filter(Boolean).join(" ");

  return (
    <picture className={classes}>
      {compactOnMobile && !isCompact && (
        <source media="(max-width: 760px)" srcSet={compactLogoPath} />
      )}
      <img
        src={isCompact ? compactLogoPath : fullLogoPath}
        alt={alt || (isCompact ? "IntelliTriage icon" : "IntelliTriage | AI-Based Clinical Triage Assistant")}
      />
    </picture>
  );
}
