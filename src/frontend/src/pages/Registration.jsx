
import { useState, useRef, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  UserRound,
  ShieldCheck,
  Stethoscope
} from "lucide-react";
import "./Registration.css";

function Registration() {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const cameraWantedRef = useRef(false);

  const [cameraActive, setCameraActive] = useState(false);
  const [capturedPhoto, setCapturedPhoto] = useState(null);
  const [photoError, setPhotoError] = useState("");
  const [cameraError, setCameraError] = useState("");

  const [role, setRole] = useState("Receptionist");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [passwordSuccess, setPasswordSuccess] = useState("");

  // Start or restart camera
  const startCamera = async () => {
    try {
      setCameraError("");
      cameraWantedRef.current = true;

      // Reuse an existing working camera stream
      const existingStream = streamRef.current;
      const existingTrack = existingStream?.getVideoTracks()[0];

      if (existingTrack && existingTrack.readyState === "live") {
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

      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });

      // Stop any previous stream
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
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

  // Stop camera safely
  const stopCamera = () => {
    cameraWantedRef.current = false;

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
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
      setCameraError("Camera is not ready. Please try again.");
      return;
    }

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    const context = canvas.getContext("2d");

    if (!context || !canvas.width || !canvas.height) {
      setCameraError("Unable to capture photo. Please try again.");
      return;
    }

    context.save();
    context.translate(canvas.width, 0);
    context.scale(-1, 1);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    context.restore();

    setCapturedPhoto(canvas.toDataURL("image/png"));
    setPhotoError("");
    stopCamera();
  };

  // Retake photo
  const retakePhoto = () => {
    setCapturedPhoto(null);
    setCameraError("");
    setPhotoError("");
    startCamera();
  };

  // Attach camera stream to video preview
  useEffect(() => {
    if (!cameraActive || !videoRef.current || !streamRef.current) {
      return;
    }

    const video = videoRef.current;
    video.srcObject = streamRef.current;

    video.play().catch((error) => {
      console.error("Video playback error:", error);
      setCameraError("Unable to start camera preview. Please try again.");
    });
  }, [cameraActive]);

  // Recover camera when returning to this browser tab
  useEffect(() => {
    const handleVisibilityChange = async () => {
      if (document.visibilityState !== "visible") {
        return;
      }

      if (!cameraWantedRef.current || capturedPhoto) {
        return;
      }

      const stream = streamRef.current;
      const track = stream?.getVideoTracks()[0];

      // Restart camera if the browser ended the previous stream
      if (!track || track.readyState === "ended") {
        await startCamera();
        return;
      }

      // Resume the existing preview
      if (videoRef.current) {
        videoRef.current.srcObject = stream;

        try {
          await videoRef.current.play();
        } catch (error) {
          console.error("Camera resume error:", error);
          setCameraError("Unable to resume camera. Please try again.");
        }
      }
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      document.removeEventListener(
        "visibilitychange",
        handleVisibilityChange
      );
    };
  }, [capturedPhoto]);

  // Release camera when leaving the Registration page
  useEffect(() => {
    return () => {
      cameraWantedRef.current = false;

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
    };
  }, []);

  // Registration validation
  const handleSubmit = (event) => {
    event.preventDefault();

    setPasswordError("");
    setPasswordSuccess("");
    setPhotoError("");

    if (!capturedPhoto) {
      setPhotoError(
        "Please capture your live photo before submitting."
      );
      return;
    }

    if (password !== confirmPassword) {
      setPasswordError(
        "Passwords do not match. Please try again."
      );
      return;
    }

    setPasswordSuccess("Passwords match successfully!");
  };

  return (
    <div className="registration-page">

      {/* LEFT WELCOME PANEL */}
      <div className="registration-welcome">

        <Link to="/" className="registration-brand">
          <Activity size={34} />
          <span>IntelliTriage</span>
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
                <p>Designed for authorised healthcare professionals.</p>
              </div>
            </div>

            <div className="registration-benefit">
              <div className="benefit-icon">
                <Stethoscope size={23} />
              </div>
              <div>
                <h3>Clinical Support</h3>
                <p>Supporting healthcare teams with intelligent tools.</p>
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

          {/* FORM HEADING */}
          <div className="registration-heading">

            <div className="registration-icon">
              <UserRound size={30} />
            </div>

            <h2>Create Your Account</h2>

            <p>
              Enter your details to register with IntelliTriage.
            </p>

          </div>

          <form
            className="registration-form"
            onSubmit={handleSubmit}
          >

            {/* PERSONAL INFORMATION */}
            <h3>Personal Information</h3>

            <label>Full Name</label>

            <input
              type="text"
              placeholder="Enter your full name"
              required
              minLength={3}
            />

            <div className="registration-row">

              <div>
                <label>Age</label>

                <input
                  type="number"
                  placeholder="Enter your age"
                  required
                  min="18"
                  max="100"
                />
              </div>

              <div>
                <label>Phone Number</label>

                <input
                  type="tel"
                  placeholder="Enter phone number"
                  required
                  pattern="[0-9]{10}"
                  maxLength={10}
                  title="Please enter a valid 10-digit phone number"
                />
              </div>

            </div>

            <label>Email Address</label>

            <input
              type="email"
              placeholder="Enter your email"
              required
            />

            {/* LIVE PHOTO */}
            <h3>Live Photo Verification</h3>

            <div className="camera-section">

              <label>Live Photo</label>

              {!capturedPhoto && !cameraActive && (
                <button
                  type="button"
                  onClick={startCamera}
                  className="camera-button"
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
                <p className="camera-error">{cameraError}</p>
              )}

              {photoError && (
                <p className="camera-error">{photoError}</p>
              )}

            </div>

            {/* PROFESSIONAL INFORMATION */}
            <h3>Professional Information</h3>

            <label>Select Your Role</label>

            <select
              value={role}
              onChange={(event) => setRole(event.target.value)}
            >
              <option value="Receptionist">Receptionist</option>
              <option value="Nurse">Nurse</option>
              <option value="Doctor">Doctor</option>
              <option value="Admin">Admin</option>
            </select>

            {role === "Admin" && (
              <p className="registration-note">
                Admin accounts require authorised provisioning
                or an approved invitation.
              </p>
            )}

            {(role === "Nurse" || role === "Doctor") && (
              <>
                <label>Qualification</label>

                <input
                  type="text"
                  placeholder="Enter your qualification"
                  required
                  minLength={2}
                />

                <label>Professional Registration Number</label>

                <input
                  type="text"
                  placeholder="Enter registration number"
                  required
                  minLength={3}
                />
              </>
            )}

            {/* ACCOUNT SECURITY */}
            <h3>Account Security</h3>

            <label>Password</label>

            <input
              type="password"
              placeholder="Create a password"
              required
              minLength={8}
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
                setPasswordError("");
                setPasswordSuccess("");
              }}
            />

            <label>Confirm Password</label>

            <input
              type="password"
              placeholder="Confirm your password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(event) => {
                setConfirmPassword(event.target.value);
                setPasswordError("");
                setPasswordSuccess("");
              }}
            />

            {passwordError && (
              <p className="camera-error">{passwordError}</p>
            )}

            {passwordSuccess && (
              <p className="password-success">
                {passwordSuccess}
              </p>
            )}

            {/* SUBMIT */}
            <button
              type="submit"
              className="registration-submit"
            >
              Submit Registration
              <ArrowRight size={18} />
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
