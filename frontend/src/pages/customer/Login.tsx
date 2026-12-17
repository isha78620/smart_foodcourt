import {
  useState,
  useEffect,
  useRef,
  type FormEvent,
} from "react";

import { Eye, EyeOff, RefreshCw } from "lucide-react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import axios from "axios";
import { API_URL } from "../../services/api";
import "./Login.css";

interface CaptchaData {
  captcha_id: string;
  captcha_question?: string;
  question?: string;
  expires_in?: number;
}

type AccountType =
  | "customer"
  | "admin"
  | "restaurant"
  | "delivery";

interface LoginLocationState {
  accountType?: AccountType;
  email?: string;
  message?: string;
}

const resolveAccountType = (value: unknown): AccountType => {
  if (
    value === "customer" ||
    value === "admin" ||
    value === "restaurant" ||
    value === "delivery"
  ) {
    return value;
  }

  return "customer";
};

function Login() {
  const navigate = useNavigate();
  const location = useLocation();

  const locationState =
    (location.state as LoginLocationState | null) || null;

  const initialAccountType = resolveAccountType(
    locationState?.accountType
  );

  const [accountType, setAccountType] =
    useState<AccountType>(initialAccountType);

  const [email, setEmail] = useState(locationState?.email || "");
  const [password, setPassword] = useState("");

  const [captchaId, setCaptchaId] = useState("");
  const [captchaQuestion, setCaptchaQuestion] = useState("");
  const [captchaAnswer, setCaptchaAnswer] = useState("");

  const [rememberMe, setRememberMe] = useState(false);
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [submitted, setSubmitted] = useState(false);

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [captchaLoading, setCaptchaLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const captchaRequestRef = useRef(0);
  const loginQueueRef = useRef<Promise<void>>(Promise.resolve());

  const successMessage = locationState?.message;

  // --------------------------------------------------
  // REFRESH MATH CAPTCHA
  // --------------------------------------------------

  const refreshCaptcha = async (
    type: AccountType = accountType,
    clearError = true
  ) => {
    const requestId = ++captchaRequestRef.current;

    setCaptchaLoading(true);
    setCaptchaId("");
    setCaptchaQuestion("");
    setCaptchaAnswer("");

    if (clearError) {
      setError("");
    }

    const captchaEndpoint =
      type === "restaurant"
        ? `${API_URL}/api/restaurants/login-captcha`
        : `${API_URL}/customer/captcha`;

    try {
      const response = await axios.get<CaptchaData>(
        captchaEndpoint,
        {
          timeout: 60000,
          headers: {
            "Cache-Control": "no-cache",
            Pragma: "no-cache",
          },
        }
      );

      if (requestId !== captchaRequestRef.current) {
        return;
      }

      const data = response.data;

      // Support both backend response field names:
      // Restaurant: question
      // Other accounts: captcha_question
      const question =
        data?.captcha_question || data?.question;

      if (
        !data ||
        typeof data.captcha_id !== "string" ||
        !data.captcha_id.trim() ||
        typeof question !== "string" ||
        !question.trim()
      ) {
        console.error("Invalid CAPTCHA response:", data);
        throw new Error("Invalid CAPTCHA response.");
      }

      setCaptchaId(data.captcha_id);
      setCaptchaQuestion(question);
      setCaptchaAnswer("");

    } catch (err) {
      if (requestId !== captchaRequestRef.current) {
        return;
      }

      console.error("Math CAPTCHA loading failed:", err);

      setCaptchaId("");
      setCaptchaQuestion("");

      if (axios.isAxiosError(err) && !err.response) {
        setError(
          "Server is waking up or unavailable. Please refresh CAPTCHA again."
        );
      } else {
        setError("Unable to load CAPTCHA. Please try again.");
      }

    } finally {
      if (requestId === captchaRequestRef.current) {
        setCaptchaLoading(false);
      }
    }
  };

  // --------------------------------------------------
  // INITIAL CAPTCHA
  // --------------------------------------------------

  useEffect(() => {
    const requestedType = resolveAccountType(
      locationState?.accountType
    );

    if (locationState?.accountType) {
      setAccountType(requestedType);
    }

    if (locationState?.email) {
      setEmail(locationState.email);
    }

    void refreshCaptcha(requestedType);

    return () => {
      captchaRequestRef.current++;
    };
  }, [locationState?.accountType, locationState?.email]);

  // --------------------------------------------------
  // ACCOUNT TYPE CHANGE
  // --------------------------------------------------

  const handleAccountTypeChange = (value: AccountType) => {
    captchaRequestRef.current++;

    setAccountType(value);
    setError("");
    setSubmitted(false);
    setTouched({});
    setPassword("");
    setCaptchaAnswer("");
    setCaptchaId("");
    setCaptchaQuestion("");
    setShowPassword(false);

    void refreshCaptcha(value);
  };

  // --------------------------------------------------
  // VALIDATION
  // --------------------------------------------------

  const errors = {
    email: !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())
      ? "Enter a valid email address."
      : "",

    password: !password
      ? "Password is required."
      : "",

    captcha: !captchaAnswer.trim()
      ? "Please solve the maths CAPTCHA."
      : !/^\d+$/.test(captchaAnswer.trim())
        ? "Enter numbers only."
        : "",
  };

  const showError = (field: keyof typeof errors) =>
    (touched[field] || submitted) && errors[field];

  // --------------------------------------------------
  // LOGIN
  // --------------------------------------------------

  const executeQueuedLogin = async () => {
    try {
      setLoading(true);

      const loginData = {
        email: email.trim().toLowerCase(),
        password,
        captcha_id: captchaId,
        captcha_answer: captchaAnswer.trim(),
        remember_me: rememberMe,
      };

      // ----------------------------------------------
      // RESTAURANT LOGIN
      // ----------------------------------------------

      if (accountType === "restaurant") {
        const response = await axios.post(
          `${API_URL}/api/restaurants/login`,
          loginData,
          { timeout: 60000 }
        );

        const data = response.data;

        if (!data.access_token || !data.restaurant_id) {
          setError("Invalid restaurant login response.");
          return;
        }

        localStorage.setItem(
          "restaurant_token",
          data.access_token
        );

        localStorage.setItem(
          "restaurant_user",
          JSON.stringify({
            restaurant_id: data.restaurant_id,
            restaurantName: data.restaurantName || "",
            email: email.trim().toLowerCase(),
          })
        );

        localStorage.setItem(
          "restaurantId",
          data.restaurant_id
        );

        localStorage.setItem(
          "restaurantName",
          data.restaurantName || ""
        );

        localStorage.setItem(
          "restaurantEmail",
          email.trim().toLowerCase()
        );

        sessionStorage.setItem("active_role", "restaurant");

        navigate("/restaurant/dashboard", {
          replace: true,
        });

        return;
      }

      // ----------------------------------------------
      // CUSTOMER / ADMIN / DELIVERY LOGIN
      // ----------------------------------------------

      const response = await axios.post(
        `${API_URL}/customer/login`,
        {
          ...loginData,
          account_type: accountType,
        },
        { timeout: 60000 }
      );

      const data = response.data;

      if (!data.access_token || !data.user) {
        setError("Invalid login response.");
        return;
      }

      // ----------------------------------------------
      // VERIFY SELECTED ROLE
      // ----------------------------------------------

      const actualRole = String(
        data.user.role || ""
      ).toLowerCase().trim();

      const allowedRoles: Record<AccountType, string[]> = {
        customer: ["customer"],
        admin: ["admin"],
        restaurant: ["restaurant"],
        delivery: ["delivery"],
      };

      if (!allowedRoles[accountType].includes(actualRole)) {
        setError(
          "Selected account role does not match your account. Please log in again."
        );
        return;
      }

      // ----------------------------------------------
      // STORE ROLE-SPECIFIC LOGIN SESSION
      // ----------------------------------------------

      localStorage.setItem(
        `${accountType}_token`,
        data.access_token
      );

      localStorage.setItem(
        `${accountType}_user`,
        JSON.stringify(data.user)
      );

      sessionStorage.setItem("active_role", accountType);

      // ----------------------------------------------
      // REDIRECT TO CORRECT DASHBOARD
      // ----------------------------------------------

      navigate(data.next_page || "/", {
        replace: true,
      });

    } catch (err: unknown) {
      let message = "Login failed. Please try again.";

      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail;

        if (typeof detail === "string") {
          message = detail;
        } else if (err.response?.status === 500) {
          message = "Server error. Please try again later.";
        } else if (!err.response) {
          message =
            "Unable to connect to the server. Please try again.";
        }
      }

      setError(message);

      setTouched((prev) => ({
        ...prev,
        captcha: false,
      }));

      setSubmitted(false);

      await refreshCaptcha(accountType, false);

    } finally {
      setLoading(false);
    }
  };

  const handleLogin = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    setSubmitted(true);
    setError("");

    if (Object.values(errors).some(Boolean)) {
      return;
    }

    if (!captchaId || !captchaQuestion || captchaLoading) {
      setError("Please wait for CAPTCHA to load.");
      return;
    }

    loginQueueRef.current = loginQueueRef.current.then(() =>
      executeQueuedLogin()
    );
  };

  // --------------------------------------------------
  // BUTTON TEXT
  // --------------------------------------------------

  const loginButtonText = {
    customer: "Customer Login",
    admin: "Admin Login",
    restaurant: "Restaurant Login",
    delivery: "Delivery Partner Login",
  }[accountType];

  // --------------------------------------------------
  // UI
  // --------------------------------------------------

  return (
    <div className="auth-page">
      <div className="auth-layout">

        {/* LEFT VISUAL SECTION */}

        <section className="auth-visual">
          <div className="food-animation-area">
            <div className="food-item burger">🍔</div>
            <div className="food-item pizza">🍕</div>
            <div className="food-item fries">🍟</div>
            <div className="food-item drink">🥤</div>
            <div className="food-item donut">🍩</div>
            <div className="food-item sandwich">🥪</div>

            <div className="food-center">
              <span>🍔</span>
            </div>

            <div className="food-orbit orbit-one"></div>
            <div className="food-orbit orbit-two"></div>
          </div>

          <div className="food-visual-text">
            <h1>Smart FoodCourt</h1>
            <h2>Your Cravings, Our Passion.</h2>

            <p>
              Discover delicious meals, explore exciting flavours,
              and make every food moment special.
            </p>

            <div className="food-tagline">
              Eat Smart <span>•</span> Live Better.
            </div>
          </div>
        </section>

        {/* RIGHT LOGIN SECTION */}

        <section className="auth-form-panel">
          <div className="auth-card">

            <div className="auth-heading">
              <span className="auth-eyebrow">
                WELCOME BACK
              </span>

              <h2>Login to your account</h2>
              <p>Enter your details to continue.</p>
            </div>

            {successMessage && (
              <div className="success-message">
                {successMessage}
              </div>
            )}

            {error && (
              <div className="error-message">
                {error}
              </div>
            )}

            <form onSubmit={handleLogin} noValidate>

              {/* ACCOUNT TYPE */}

              <div className="account-type-group">
                <label htmlFor="accountType">
                  Login As
                </label>

                <select
                  id="accountType"
                  value={accountType}
                  onChange={(e) =>
                    handleAccountTypeChange(
                      e.target.value as AccountType
                    )
                  }
                  disabled={loading}
                >
                  <option value="customer">Customer</option>
                  <option value="admin">Admin</option>
                  <option value="restaurant">Restaurant</option>
                  <option value="delivery">Delivery Partner</option>
                </select>
              </div>

              {/* EMAIL */}

              <div className="form-group">
                <label htmlFor="email">
                  Email Address *
                </label>

                <input
                  id="email"
                  type="email"
                  placeholder="Enter your email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  onBlur={() =>
                    setTouched((prev) => ({
                      ...prev,
                      email: true,
                    }))
                  }
                  autoComplete="email"
                  disabled={loading}
                />

                {showError("email") && (
                  <small className="field-error">
                    {errors.email}
                  </small>
                )}
              </div>

              {/* PASSWORD */}

              <div className="login-password-field">
                <label htmlFor="password">
                  Password *
                </label>

                <div className="password-input-wrapper">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    onBlur={() =>
                      setTouched((prev) => ({
                        ...prev,
                        password: true,
                      }))
                    }
                    className={
                      showError("password") ? "input-error" : ""
                    }
                    autoComplete="current-password"
                    disabled={loading}
                  />

                  <button
                    type="button"
                    className="password-eye-btn"
                    onClick={() =>
                      setShowPassword((prev) => !prev)
                    }
                    aria-label={
                      showPassword ? "Hide password" : "Show password"
                    }
                  >
                    {showPassword ? (
                      <EyeOff size={20} />
                    ) : (
                      <Eye size={20} />
                    )}
                  </button>
                </div>

                {showError("password") && (
                  <small className="field-error">
                    {errors.password}
                  </small>
                )}
              </div>

              {/* MATH CAPTCHA */}

              <div className="form-group captcha-group">
                <label htmlFor="captchaAnswer">
                  Security Verification *
                </label>

                <div className="captcha-display math-captcha-display">
                  <div className="math-captcha-question">
                    {captchaLoading
                      ? "Loading question..."
                      : captchaQuestion || "CAPTCHA unavailable"}
                  </div>

                  <button
                    type="button"
                    className="captcha-refresh"
                    onClick={() => void refreshCaptcha()}
                    disabled={captchaLoading || loading}
                    title="Generate a new maths question"
                    aria-label="Refresh CAPTCHA"
                  >
                    <RefreshCw
                      size={18}
                      className={
                        captchaLoading ? "captcha-spinning" : ""
                      }
                    />
                  </button>
                </div>

                <input
                  id="captchaAnswer"
                  type="text"
                  inputMode="numeric"
                  value={captchaAnswer}
                  onChange={(e) =>
                    setCaptchaAnswer(
                      e.target.value.replace(/\D/g, "")
                    )
                  }
                  onBlur={() =>
                    setTouched((prev) => ({
                      ...prev,
                      captcha: true,
                    }))
                  }
                  placeholder="Enter your answer"
                  maxLength={3}
                  autoComplete="off"
                  disabled={loading || captchaLoading}
                  className={
                    showError("captcha") ? "input-error" : ""
                  }
                />

                {showError("captcha") && (
                  <small className="field-error">
                    {errors.captcha}
                  </small>
                )}
              </div>

              {/* REMEMBER ME */}

              <div className="login-options">
                <label className="remember-me">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) =>
                      setRememberMe(e.target.checked)
                    }
                    disabled={loading}
                  />

                  <span>Remember Me</span>
                </label>
              </div>

              {/* LOGIN BUTTON */}

              <button
                type="submit"
                disabled={
                  loading ||
                  captchaLoading ||
                  !captchaId ||
                  !captchaQuestion
                }
                className="auth-submit-btn"
              >
                {loading
                  ? "Logging in..."
                  : captchaLoading
                    ? "Loading CAPTCHA..."
                    : loginButtonText}
              </button>

            </form>

            {/* CUSTOMER REGISTRATION */}

            {accountType === "customer" && (
              <p className="auth-switch">
                Don't have an account?{" "}
                <Link to="/register">
                  Create Account
                </Link>
              </p>
            )}

            {/* RESTAURANT REGISTRATION */}

            {accountType === "restaurant" && (
              <p className="auth-switch">
                Don't have a restaurant account?{" "}
                <Link to="/restaurant/register">
                  Register Restaurant
                </Link>
              </p>
            )}

            {/* FORGOT PASSWORD */}

            <p className="forgot-password-bottom">
              <Link to="/forgot-password">
                Forgot Password?
              </Link>
            </p>

          </div>
        </section>
      </div>
    </div>
  );
}

export default Login;
