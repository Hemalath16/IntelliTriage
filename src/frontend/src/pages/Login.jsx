
import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../services/api";
import BrandLogo from "../components/BrandLogo";
import "./Login.css";

function Login() {
  const navigate = useNavigate();

  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [capturedPhoto, setCapturedPhoto] = useState(null);
  const [cameraError, setCameraError] = useState("");
  const [loginError, setLoginError] = useState("");

  const [form, setForm] = useState({
    staff_code: "",
    password: "",
  });

  // Start Camera
  const startCamera = async () => {
    try {
      setCameraError("");

      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError(
          "Camera access is not supported by this browser."
        );
        return;
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });

      streamRef.current = stream;
      setCameraActive(true);
    } catch (error) {
      console.error("Camera error:", error);

      setCameraError(
        "Unable to access camera. Please allow camera permission."
      );
    }
  };

  // Capture Photo
  const capturePhoto = () => {
    if (!videoRef.current || !canvasRef.current) {
      return;
    }

    const video = videoRef.current;
    const canvas = canvasRef.current;

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    const context = canvas.getContext("2d");

    if (!context || !canvas.width || !canvas.height) {
      setCameraError(
        "Unable to capture photo. Please try again."
      );
      return;
    }

    context.drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );

    setCapturedPhoto(canvas.toDataURL("image/png"));

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    setCameraActive(false);
  };

  // Retake Photo
  const retakePhoto = () => {
    setCapturedPhoto(null);
    setCameraError("");
    startCamera();
  };

  // Handle Input Changes
  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previousForm) => ({
      ...previousForm,
      [name]: value,
    }));

    setLoginError("");
  };

  // Backend Login Integration
  const handleLogin = async (event) => {
    event.preventDefault();

    if (isLoading) {
      return;
    }

    setLoginError("");

    const staffCode = form.staff_code.trim().toUpperCase();
    const password = form.password;

    if (!staffCode) {
      setLoginError("Please enter your Staff Code / Unique ID.");
      return;
    }

    if (!password) {
      setLoginError("Please enter your password.");
      return;
    }

    try {
      setIsLoading(true);

      const response = await apiRequest("/api/auth/login", {
        method: "POST",
        body: {
          staff_code: staffCode,
          password: password,
        },
      });

      if (
        !response?.staff ||
        !response?.access_token ||
        !response?.refresh_token
      ) {
        throw new Error(
          "Invalid login response received from server."
        );
      }

      // Store authenticated session
      sessionStorage.setItem(
        "intellitriage_access_token",
        response.access_token
      );

      sessionStorage.setItem(
        "intellitriage_refresh_token",
        response.refresh_token
      );

      sessionStorage.setItem(
        "intellitriage_staff",
        JSON.stringify(response.staff)
      );

      // Navigate after successful login
      navigate("/dashboard", { replace: true });

    } catch (error) {
      console.error("Login error:", error);

      setLoginError(
        error.message === "Failed to fetch"
          ? "Unable to connect to the server. Please check whether the backend is running."
          : error.message || "Login failed. Please try again."
      );

    } finally {
      setIsLoading(false);
    }
  };

  // Camera Preview
  useEffect(() => {
    if (
      cameraActive &&
      videoRef.current &&
      streamRef.current
    ) {
      videoRef.current.srcObject = streamRef.current;

      videoRef.current.play().catch((error) => {
        console.error("Video playback error:", error);

        setCameraError(
          "Unable to start camera preview."
        );
      });
    }
  }, [cameraActive]);

  // Stop Camera When Leaving Page
  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(
          (track) => track.stop()
        );

        streamRef.current = null;
      }
    };
  }, []);

  return (
    <div className="login-container">

      {/* Left Welcome Section */}
      <div className="login-welcome">

        <div className="brand">
          <BrandLogo className="login-full-logo" compactOnMobile />
        </div>

        <div className="welcome-content">
          <h2>
            Welcome to the Future of Clinical Triage
          </h2>

          <p>
            An intelligent clinical support system designed
            to assist healthcare professionals in patient
            assessment and triage.
          </p>
        </div>

        <div className="welcome-footer">
          Supporting healthcare professionals with
          intelligent technology.
        </div>

      </div>

      {/* Right Login Section */}
      <div className="login-section">

        <div className="login-box">

          <h2>Staff Login</h2>

          <p className="login-subtitle">
            Sign in to access your workspace
          </p>

          <form onSubmit={handleLogin}>

            {/* Staff Code / Unique ID */}
            <label htmlFor="staff_code">
              Staff Code / Unique ID
            </label>

            <input
              type="text"
              id="staff_code"
              name="staff_code"
              placeholder="Enter your Staff Code / Unique ID"
              value={form.staff_code}
              onChange={handleChange}
              autoComplete="username"
              required
            />

            {/* Password */}
            <label htmlFor="password">
              Password
            </label>

            <input
              type={showPassword ? "text" : "password"}
              id="password"
              name="password"
              placeholder="Enter your password"
              value={form.password}
              onChange={handleChange}
              autoComplete="current-password"
              required
            />

            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? "Hide Password" : "Show Password"}
            </button>

            <div className="forgot-password">
              <a href="#">
                Forgot Password?
              </a>
            </div>

            {/* Optional Live Photo */}
            <div className="login-camera">

              <label>Live Photo (Optional)</label>

              <p>
                Camera capture is optional and is not
                required by the current backend login request.
              </p>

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
                    alt="Captured staff"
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
                <p className="camera-error">
                  {cameraError}
                </p>
              )}

            </div>

            {/* Login Error Message */}
            {loginError && (
              <p className="login-error" role="alert">
                {loginError}
              </p>
            )}

            {/* Sign In */}
            <button type="submit" disabled={isLoading}>
              {isLoading ? "Signing In..." : "Sign In"}
            </button>

          </form>

          <p className="login-note">
            Secure access for authorized healthcare staff
          </p>

        </div>

      </div>

    </div>
  );
}

export default Login;
