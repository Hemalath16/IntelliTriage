
import { useState, useRef, useEffect } from "react";
import { Link } from "react-router-dom";
import BrandLogo from "../components/BrandLogo";
import {
  ArrowRight,
  UserRound,
  ShieldCheck,
  Stethoscope
} from "lucide-react";
import { apiRequest } from "../services/api";
import "./Registration.css";


const DOCTOR_SPECIALIZATIONS = [
  "General Medicine",
  "Cardiology",
  "Neurology",
  "Orthopedics",
  "Pediatrics",
  "Dermatology",
  "Pulmonology",
  "Gynecology",
  "General Surgery",
  "Gastroenterology"
];


function Registration() {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const cameraWantedRef = useRef(false);

  const [cameraActive, setCameraActive] = useState(false);
  const [capturedPhoto, setCapturedPhoto] = useState(null);
  const [cameraError, setCameraError] = useState("");

  const [role, setRole] = useState("receptionist");

  const [formData, setFormData] = useState({
    full_name: "",
    date_of_birth: "",
    phone: "",
    email: "",
    password: "",
    qualification: "",
    professional_registration_number: "",
    specialization: ""
  });

  const [confirmPassword, setConfirmPassword] = useState("");
  const [formError, setFormError] = useState("");
  const [formSuccess, setFormSuccess] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Handle form inputs
  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value
    }));

    setFormError("");
    setFormSuccess("");
  };

  // Start camera
  const startCamera = async () => {
    try {
      setCameraError("");
      cameraWantedRef.current = true;

      const existingTrack =
        streamRef.current?.getVideoTracks()[0];

      if (
        existingTrack &&
        existingTrack.readyState === "live"
      ) {
        setCameraActive(true);
        return;
      }

      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError(
          "Camera access is not supported by this browser."
        );
        cameraWantedRef.current = false;
        return;
      }

      const stream =
        await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "user" },
          audio: false
        });

      if (streamRef.current) {
        streamRef.current.getTracks().forEach(
          (track) => track.stop()
        );
      }

      streamRef.current = stream;
      setCameraActive(true);

    } catch (error) {
      console.error("Camera error:", error);

      cameraWantedRef.current = false;
      setCameraActive(false);

      setCameraError(
        "Unable to access camera. Please allow camera permission and try again."
      );
    }
  };

  // Stop camera
  const stopCamera = () => {
    cameraWantedRef.current = false;

    if (streamRef.current) {
      streamRef.current.getTracks().forEach(
        (track) => track.stop()
      );

      streamRef.current = null;
    }

    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }

    setCameraActive(false);
  };

  // Capture photo
  const capturePhoto = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;

    if (!video || !canvas || video.readyState < 2) {
      setCameraError(
        "Camera is not ready. Please try again."
      );
      return;
    }

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    const context = canvas.getContext("2d");

    if (!context || !canvas.width || !canvas.height) {
      setCameraError(
        "Unable to capture photo. Please try again."
      );
      return;
    }

    context.save();
    context.translate(canvas.width, 0);
    context.scale(-1, 1);

    context.drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );

    context.restore();

    setCapturedPhoto(canvas.toDataURL("image/png"));

    setCameraError("");
    stopCamera();
  };

  // Retake photo
  const retakePhoto = () => {
    setCapturedPhoto(null);
    setCameraError("");
    startCamera();
  };

  // Camera preview
  useEffect(() => {
    if (
      !cameraActive ||
      !videoRef.current ||
      !streamRef.current
    ) {
      return;
    }

    const video = videoRef.current;
    video.srcObject = streamRef.current;

    video.play().catch((error) => {
      console.error("Camera preview error:", error);

      setCameraError(
        "Unable to start camera preview. Please try again."
      );
    });
  }, [cameraActive]);

  // Recover camera when returning to browser tab
  useEffect(() => {
    const handleVisibilityChange = async () => {
      if (document.visibilityState !== "visible") {
        return;
      }

      if (!cameraWantedRef.current || capturedPhoto) {
        return;
      }

      const track =
        streamRef.current?.getVideoTracks()[0];

      if (!track || track.readyState === "ended") {
        await startCamera();
        return;
      }

      if (videoRef.current) {
        videoRef.current.srcObject = streamRef.current;

        try {
          await videoRef.current.play();
        } catch (error) {
          console.error("Camera resume error:", error);

          setCameraError(
            "Unable to resume camera. Please try again."
          );
        }
      }
    };

    document.addEventListener(
      "visibilitychange",
      handleVisibilityChange
    );

    return () => {
      document.removeEventListener(
        "visibilitychange",
        handleVisibilityChange
      );
    };
  }, [capturedPhoto]);

  // Stop camera when leaving registration page
  useEffect(() => {
    return () => {
      cameraWantedRef.current = false;

      if (streamRef.current) {
        streamRef.current.getTracks().forEach(
          (track) => track.stop()
        );

        streamRef.current = null;
      }
    };
  }, []);

  // Handle role selection
  const handleRoleChange = (event) => {
    const selectedRole = event.target.value;

    setRole(selectedRole);

    setFormData((previous) => ({
      ...previous,
      qualification: "",
      professional_registration_number: "",
      specialization: ""
    }));

    setFormError("");
    setFormSuccess("");
  };

  // Submit registration
  const handleSubmit = async (event) => {
    event.preventDefault();

    setFormError("");
    setFormSuccess("");

    if (isSubmitting) {
      return;
    }

    if (formData.password !== confirmPassword) {
      setFormError(
        "Passwords do not match. Please try again."
      );
      return;
    }

    if (formData.password.length < 8) {
      setFormError(
        "Password must contain at least 8 characters."
      );
      return;
    }

    if (
      (role === "nurse" || role === "doctor") &&
      (
        !formData.qualification.trim() ||
        !formData.professional_registration_number.trim()
      )
    ) {
      setFormError(
        "Qualification and Professional Registration Number are required for this role."
      );
      return;
    }

    if (
      role === "doctor" &&
      !DOCTOR_SPECIALIZATIONS.includes(
        formData.specialization
      )
    ) {
      setFormError(
        "Please select a valid doctor specialization."
      );
      return;
    }

    try {
      setIsSubmitting(true);

      const registrationData = {
        full_name: formData.full_name.trim(),
        date_of_birth: formData.date_of_birth,
        phone: formData.phone.trim(),
        email: formData.email.trim().toLowerCase(),
        password: formData.password,
        role: role.toLowerCase()
      };

      if (role === "nurse" || role === "doctor") {
        registrationData.qualification =
          formData.qualification.trim();

        registrationData.professional_registration_number =
          formData.professional_registration_number.trim();
      }

      // Send specialization only for doctors.
      if (role === "doctor") {
        registrationData.specialization =
          formData.specialization;
      }

      const response = await apiRequest(
        "/api/staff/register",
        {
          method: "POST",
          body: registrationData
        }
      );

      if (
        !response?.user_id ||
        response?.approval_status !== "pending"
      ) {
        throw new Error(
          "Unexpected registration response from server."
        );
      }

      setFormSuccess(
        "Registration submitted successfully. Your account is awaiting administrator approval. Your Staff Code will be assigned after approval."
      );

      setFormData((previous) => ({
        ...previous,
        full_name: "",
        date_of_birth: "",
        phone: "",
        email: "",
        password: "",
        qualification: "",
        professional_registration_number: "",
        specialization: ""
      }));

      setConfirmPassword("");
      setRole("receptionist");
      setCapturedPhoto(null);
      stopCamera();

    } catch (error) {
      console.error("Registration error:", error);

      setFormError(
        error.message === "Failed to fetch"
          ? "Unable to connect to the server. Please check whether the backend is running."
          : error.message ||
            "Registration failed. Please try again."
      );

    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="registration-page">

      {/* LEFT WELCOME PANEL */}
      <div className="registration-welcome">

        <Link to="/" className="registration-brand">
          <BrandLogo className="registration-full-logo" compactOnMobile />
        </Link>

        <div className="registration-welcome-content">

          <span className="registration-tagline">
            SMARTER TRIAGE. BETTER CARE.
          </span>

          <h1>
            Join the Future of
            <span> Clinical Triage</span>
          </h1>

          <p>
            Create your professional account and become part
            of a smarter healthcare support system designed
            to assist clinical teams in patient assessment
            and triage.
          </p>

          <div className="registration-benefits">

            <div className="registration-benefit">
              <div className="benefit-icon">
                <ShieldCheck size={23} />
              </div>

              <div>
                <h3>Secure Staff Access</h3>
                <p>
                  Designed for authorised healthcare professionals.
                </p>
              </div>
            </div>

            <div className="registration-benefit">
              <div className="benefit-icon">
                <Stethoscope size={23} />
              </div>

              <div>
                <h3>Clinical Support</h3>
                <p>
                  Supporting healthcare teams with intelligent tools.
                </p>
              </div>
            </div>

          </div>
        </div>

        <div className="registration-welcome-footer">
          Supporting healthcare professionals with intelligent technology.
        </div>

      </div>

      {/* RIGHT REGISTRATION PANEL */}
      <div className="registration-section">

        <div className="registration-header">
          <p>
            Already have an account?
            <Link to="/login"> Login</Link>
          </p>
        </div>

        <div className="registration-container">

          <div className="registration-heading">

            <div className="registration-icon">
              <UserRound size={30} />
            </div>

            <h2>Create Your Account</h2>

            <p>
              Enter your professional details to register with IntelliTriage.
            </p>

          </div>

          <form
            className="registration-form"
            onSubmit={handleSubmit}
          >

            {/* PERSONAL INFORMATION */}
            <h3>Personal Information</h3>

            <label htmlFor="full_name">
              Full Name
            </label>

            <input
              type="text"
              id="full_name"
              name="full_name"
              placeholder="Enter your full name"
              value={formData.full_name}
              onChange={handleChange}
              required
              minLength={3}
            />

            <div className="registration-row">

              <div>
                <label htmlFor="date_of_birth">
                  Date of Birth
                </label>

                <input
                  type="date"
                  id="date_of_birth"
                  name="date_of_birth"
                  value={formData.date_of_birth}
                  onChange={handleChange}
                  required
                />
              </div>

              <div>
                <label htmlFor="phone">
                  Phone Number
                </label>

                <input
                  type="tel"
                  id="phone"
                  name="phone"
                  placeholder="Enter phone number"
                  value={formData.phone}
                  onChange={handleChange}
                  required
                  pattern="[0-9]{10}"
                  maxLength={10}
                  title="Please enter a valid 10-digit phone number"
                />
              </div>

            </div>

            <label htmlFor="email">
              Email Address
            </label>

            <input
              type="email"
              id="email"
              name="email"
              placeholder="Enter your email"
              value={formData.email}
              onChange={handleChange}
              required
            />

            {/* OPTIONAL PROFILE PHOTO */}
            <h3>Optional Profile Photo</h3>

            <div className="camera-section">

              <label>Live Photo (Optional)</label>

              <p className="registration-note">
                Live Photo is optional. It is not part of
                the current backend registration request.
              </p>

              {!cameraActive && !capturedPhoto && (
                <button
                  type="button"
                  className="camera-button"
                  onClick={startCamera}
                >
                  Start Camera
                </button>
              )}

              {cameraActive && (
                <>
                  <video
                    ref={videoRef}
                    autoPlay
                    playsInline
                    muted
                    className="login-camera-preview"
                  />

                  <button
                    type="button"
                    onClick={capturePhoto}
                    className="camera-button"
                  >
                    Capture Photo
                  </button>

                  <button
                    type="button"
                    onClick={stopCamera}
                    className="camera-button"
                  >
                    Stop Camera
                  </button>
                </>
              )}

              {capturedPhoto && (
                <>
                  <img
                    src={capturedPhoto}
                    alt="Captured registration photo"
                    className="login-captured-photo"
                  />

                  <button
                    type="button"
                    onClick={retakePhoto}
                    className="camera-button"
                  >
                    Retake Photo
                  </button>
                </>
              )}

              <canvas ref={canvasRef} hidden />

              {cameraError && (
                <p className="camera-error" role="alert">
                  {cameraError}
                </p>
              )}

            </div>

            {/* PROFESSIONAL INFORMATION */}
            <h3>Professional Information</h3>

            <label htmlFor="role">
              Select Your Role
            </label>

            <select
              id="role"
              name="role"
              value={role}
              onChange={handleRoleChange}
              required
            >
              <option value="receptionist">
                Receptionist
              </option>

              <option value="nurse">
                Nurse
              </option>

              <option value="doctor">
                Doctor
              </option>
            </select>

            {(role === "nurse" || role === "doctor") && (
              <>
                <label htmlFor="qualification">
                  Qualification
                </label>

                <input
                  type="text"
                  id="qualification"
                  name="qualification"
                  placeholder="Enter your qualification"
                  value={formData.qualification}
                  onChange={handleChange}
                  required
                  minLength={2}
                />

                <label htmlFor="professional_registration_number">
                  Professional Registration Number
                </label>

                <input
                  type="text"
                  id="professional_registration_number"
                  name="professional_registration_number"
                  placeholder="Enter registration number"
                  value={formData.professional_registration_number}
                  onChange={handleChange}
                  required
                  minLength={3}
                />
              </>
            )}

            {/* DOCTOR SPECIALIZATION */}
            {role === "doctor" && (
              <>
                <label htmlFor="specialization">
                  Doctor Specialization
                </label>

                <select
                  id="specialization"
                  name="specialization"
                  value={formData.specialization}
                  onChange={handleChange}
                  required
                >
                  <option value="">
                    Select your specialization
                  </option>

                  {DOCTOR_SPECIALIZATIONS.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>

                <p className="registration-note">
                  Select your primary professional specialization.
                  Your account will require administrator approval.
                </p>
              </>
            )}

            {/* ACCOUNT SECURITY */}
            <h3>Account Security</h3>

            <label htmlFor="password">
              Password
            </label>

            <input
              type="password"
              id="password"
              name="password"
              placeholder="Create a password"
              value={formData.password}
              onChange={handleChange}
              required
              minLength={8}
              autoComplete="new-password"
            />

            <label htmlFor="confirmPassword">
              Confirm Password
            </label>

            <input
              type="password"
              id="confirmPassword"
              name="confirmPassword"
              placeholder="Confirm your password"
              value={confirmPassword}
              onChange={(event) => {
                setConfirmPassword(event.target.value);
                setFormError("");
                setFormSuccess("");
              }}
              required
              minLength={8}
              autoComplete="new-password"
            />

            <p className="registration-note">
              Your Staff Code / Unique ID will be assigned
              after administrator approval.
            </p>

            {/* VALIDATION MESSAGES */}
            {formError && (
              <p className="camera-error" role="alert">
                {formError}
              </p>
            )}

            {formSuccess && (
              <p className="password-success" role="status">
                {formSuccess}
              </p>
            )}

            {/* SUBMIT */}
            <button
              type="submit"
              className="registration-submit"
              disabled={isSubmitting}
            >
              {isSubmitting
                ? "Submitting..."
                : "Submit Registration"}

              {!isSubmitting && <ArrowRight size={18} />}
            </button>

            <p className="registration-note">
              Account access is subject to the required
              verification and approval process.
            </p>

          </form>
        </div>

      </div>
    </div>
  );
}

export default Registration;
