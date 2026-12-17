
// import { useState, type FormEvent } from "react";
// import { useNavigate, Link } from "react-router-dom";
// import axios from "axios";
// import { API_URL } from "../../services/api";

// import "../../styles/restaurant/auth.css";

// function RestaurantLogin() {
//   const navigate = useNavigate();

//   const [email, setEmail] = useState("");
//   const [password, setPassword] = useState("");
//   const [loading, setLoading] = useState(false);

//   const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
//     e.preventDefault();

//     if (!email.trim() || !password) {
//       alert("Please enter email and password");
//       return;
//     }

//     try {
//       setLoading(true);

//       const normalizedEmail = email.trim().toLowerCase();

//       const response = await axios.post(
//         `${API_URL}/api/restaurants/login`,
//         {
//           email: normalizedEmail,
//           password,
//         }
//       );

//       const data = response.data;

//       console.log("Restaurant login response:", data);

//       // Validate backend response
//       if (!data.access_token || !data.restaurant_id) {
//         console.error("Missing login fields:", data);

//         alert(
//           "Login response is missing restaurant ID or access token. Please check the backend login API."
//         );
//         return;
//       }

//       // Store authentication details
//       localStorage.setItem("token", data.access_token);
//       localStorage.setItem("restaurantId", String(data.restaurant_id));
//       localStorage.setItem(
//         "restaurantName",
//         data.restaurantName || "Restaurant"
//       );
//       localStorage.setItem("restaurantEmail", normalizedEmail);

//       alert("Login successful!");

//       navigate("/restaurant/dashboard", { replace: true });

//     } catch (error: unknown) {
//       console.error("Restaurant login error:", error);

//       if (axios.isAxiosError(error)) {
//         alert(
//           error.response?.data?.detail ||
//           error.response?.data?.message ||
//           "Invalid email or password"
//         );
//       } else {
//         alert("Something went wrong during login.");
//       }

//     } finally {
//       setLoading(false);
//     }
//   };

//   return (
//     <div className="auth-page">
//       <div className="auth-card login-card">

//         <div className="auth-header">
//           <h1>Restaurant Login</h1>
//           <p>Login to manage your restaurant</p>
//         </div>

//         <form onSubmit={handleSubmit}>
//           <div className="form-group">
//             <label>Email</label>
//             <input
//               type="email"
//               placeholder="Enter your email"
//               value={email}
//               onChange={(e) => setEmail(e.target.value)}
//               required
//             />
//           </div>

//           <div className="form-group">
//             <label>Password</label>
//             <input
//               type="password"
//               placeholder="Enter your password"
//               value={password}
//               onChange={(e) => setPassword(e.target.value)}
//               required
//             />
//           </div>

//           <button
//             type="submit"
//             className="auth-button"
//             disabled={loading}
//           >
//             {loading ? "Logging in..." : "Login"}
//           </button>
//         </form>

//         <div className="auth-footer">
//           <p>
//             Don't have an account?{" "}
//             <Link to="/restaurant/register">
//               Register Restaurant
//             </Link>
//           </p>
//         </div>

//       </div>
//     </div>
//   );
// }

// export default RestaurantLogin;


import { useState, useEffect, type FormEvent } from "react";
import { useNavigate, Link } from "react-router-dom";
import axios from "axios";
import { API_URL } from "../../services/api";

import "../../styles/restaurant/auth.css";

interface CaptchaResponse {
  captcha_id: string;
  question: string;
}

function RestaurantLogin() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [captchaAnswer, setCaptchaAnswer] = useState("");

  const [captchaId, setCaptchaId] = useState("");
  const [captchaQuestion, setCaptchaQuestion] = useState("");

  const [loading, setLoading] = useState(false);
  const [captchaLoading, setCaptchaLoading] = useState(false);

  // ==========================================
  // LOAD CAPTCHA
  // ==========================================

  const loadCaptcha = async () => {
    try {
      setCaptchaLoading(true);

      setCaptchaAnswer("");
      setCaptchaId("");
      setCaptchaQuestion("");

      const response = await axios.get<CaptchaResponse>(
        `${API_URL}/api/restaurants/login-captcha`
      );

      setCaptchaId(response.data.captcha_id);
      setCaptchaQuestion(response.data.question);

    } catch (error) {
      console.error("Unable to load CAPTCHA:", error);
      alert("Unable to load CAPTCHA. Please try again.");
    } finally {
      setCaptchaLoading(false);
    }
  };

  // Load CAPTCHA when login page opens
  useEffect(() => {
    loadCaptcha();
  }, []);

  // ==========================================
  // LOGIN
  // ==========================================

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    if (!email.trim() || !password) {
      alert("Please enter email and password");
      return;
    }

    if (!captchaId || !captchaAnswer.trim()) {
      alert("Please complete the CAPTCHA");
      return;
    }

    try {
      setLoading(true);

      const normalizedEmail = email.trim().toLowerCase();

      const response = await axios.post(
        `${API_URL}/api/restaurants/login`,
        {
          email: normalizedEmail,
          password,
          captcha_id: captchaId,
          captcha_answer: captchaAnswer.trim(),
        }
      );

      const data = response.data;

      console.log("Restaurant login response:", data);

      if (!data.access_token || !data.restaurant_id) {
        console.error("Missing login fields:", data);

        alert(
          "Login response is missing restaurant ID or access token. Please check the backend login API."
        );

        return;
      }

      // Store authentication details
      localStorage.setItem("token", data.access_token);

      localStorage.setItem(
        "restaurantId",
        String(data.restaurant_id)
      );

      localStorage.setItem(
        "restaurantName",
        data.restaurantName || "Restaurant"
      );

      localStorage.setItem(
        "restaurantEmail",
        normalizedEmail
      );

      alert("Login successful!");

      navigate("/restaurant/dashboard", {
        replace: true,
      });

    } catch (error: unknown) {
      console.error("Restaurant login error:", error);

      if (axios.isAxiosError(error)) {
        const message =
          error.response?.data?.detail ||
          error.response?.data?.message ||
          "Invalid email or password";

        alert(message);

      } else {
        alert("Something went wrong during login.");
      }

      // Refresh CAPTCHA after an unsuccessful login
      await loadCaptcha();

    } finally {
      setLoading(false);
    }
  };

  // ==========================================
  // UI
  // ==========================================

  return (
    <div className="auth-page">
      <div className="auth-card login-card">

        <div className="auth-header">
          <h1>Restaurant Login</h1>
          <p>Login to manage your restaurant</p>
        </div>

        <form onSubmit={handleSubmit}>

          {/* EMAIL */}
          <div className="form-group">
            <label>Email</label>

            <input
              type="email"
              placeholder="Enter your email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          {/* PASSWORD */}
          <div className="form-group">
            <label>Password</label>

            <input
              type="password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          {/* CAPTCHA */}
          <div className="form-group">

            <label>Security Verification (CAPTCHA)</label>

            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "12px",
                marginBottom: "12px",
              }}
            >
              <div
                style={{
                  flex: 1,
                  padding: "15px",
                  background: "#f5eee3",
                  border: "1px dashed #c65d3a",
                  borderRadius: "8px",
                  textAlign: "center",
                  fontSize: "22px",
                  fontWeight: "bold",
                  color: "#713b29",
                  letterSpacing: "2px",
                }}
              >
                {captchaLoading
                  ? "Loading..."
                  : captchaQuestion || "CAPTCHA unavailable"}
              </div>

              <button
                type="button"
                onClick={loadCaptcha}
                disabled={captchaLoading || loading}
                title="Refresh CAPTCHA"
                style={{
                  padding: "12px 15px",
                  border: "none",
                  borderRadius: "8px",
                  background: "#c65d3a",
                  color: "#ffffff",
                  cursor: "pointer",
                  fontSize: "18px",
                }}
              >
                ↻
              </button>
            </div>

            <input
              type="text"
              placeholder="Enter CAPTCHA answer"
              value={captchaAnswer}
              onChange={(e) => setCaptchaAnswer(e.target.value)}
              disabled={!captchaId || captchaLoading}
              required
            />

          </div>

          {/* LOGIN BUTTON */}
          <button
            type="submit"
            className="auth-button"
            disabled={
              loading ||
              captchaLoading ||
              !captchaId
            }
          >
            {loading ? "Logging in..." : "Login"}
          </button>

        </form>

        {/* FOOTER */}
        <div className="auth-footer">
          <p>
            Don't have an account?{" "}
            <Link to="/restaurant/register">
              Register Restaurant
            </Link>
          </p>
        </div>

      </div>
    </div>
  );
}

export default RestaurantLogin;