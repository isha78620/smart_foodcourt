
import { useEffect, useState } from "react";
import api from "../../services/api";
import {
  CheckCircle,
  XCircle,
  RefreshCw,
  Store,
  Mail,
  Phone,
  MapPin,
  Clock,
  User,
  Calendar,
  Palette,
  ShieldCheck,
} from "lucide-react";
import "./RestaurantApprovals.css";

interface RestaurantTheme {
  themeName?: string;
  primaryColor?: string;
  secondaryColor?: string;
  backgroundColor?: string;
}

interface Restaurant {
  _id: string;
  restaurantName?: string;
  ownerName?: string;
  email?: string;
  phone?: string;
  address?: string;
  logo?: string;
  status?: string;
  email_verified?: boolean;
  email_verified_at?: string;
  created_at?: string;
  theme?: RestaurantTheme;
}

function RestaurantApprovals() {
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(true);
  const [processingId, setProcessingId] = useState("");
  const [error, setError] = useState("");

  const loadPendingRestaurants = async () => {
    try {
      setLoading(true);
      setError("");

      const response = await api.get(
        "/api/admin/restaurants/pending"
      );

      const data = response.data;

      setRestaurants(
        Array.isArray(data)
          ? data
          : data.restaurants || data.pending_restaurants || []
      );
    } catch (err: any) {
      console.error("Unable to load pending restaurants:", err);

      setError(
        err.response?.data?.detail ||
          "Unable to load restaurant registrations."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPendingRestaurants();
  }, []);

  const approveRestaurant = async (restaurant: Restaurant) => {
    const id = restaurant._id;

    if (!id || !window.confirm(
      `Approve ${restaurant.restaurantName || "this restaurant"}?`
    )) {
      return;
    }

    try {
      setProcessingId(id);

      await api.patch(
        `/api/admin/restaurants/${id}/approve`,
        {}
      );

      alert("Restaurant approved successfully!");

      await loadPendingRestaurants();
    } catch (err: any) {
      alert(
        err.response?.data?.detail ||
          "Unable to approve restaurant."
      );
    } finally {
      setProcessingId("");
    }
  };

  const rejectRestaurant = async (restaurant: Restaurant) => {
    const id = restaurant._id;

    const reason = window.prompt(
      "Enter the reason for rejection:"
    );

    if (!id || reason === null) return;

    if (!reason.trim()) {
      alert("Please enter a rejection reason.");
      return;
    }

    try {
      setProcessingId(id);

      await api.patch(
        `/api/admin/restaurants/${id}/reject`,
        { reason: reason.trim() }
      );

      alert("Restaurant registration rejected.");

      await loadPendingRestaurants();
    } catch (err: any) {
      alert(
        err.response?.data?.detail ||
          "Unable to reject restaurant."
      );
    } finally {
      setProcessingId("");
    }
  };

  const formatDate = (date?: string) => {
    if (!date) return "Not available";

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) {
      return date;
    }

    return parsedDate.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  return (
    <div className="restaurant-approvals-page">

      {/* PAGE HEADER */}
      <div className="approvals-header">
        <div>
          <span className="approvals-eyebrow">
            ADMIN MANAGEMENT
          </span>

          <h1>Restaurant Approvals</h1>

          <p>
            Review restaurant information and manage registration requests.
          </p>
        </div>

        <button
          className="approvals-refresh"
          onClick={loadPendingRestaurants}
          disabled={loading}
        >
          <RefreshCw
            size={17}
            className={loading ? "refresh-spinning" : ""}
          />
          Refresh
        </button>
      </div>

      {/* SUMMARY */}
      <div className="approvals-summary">
        <div className="approval-summary-icon">
          <Clock size={25} />
        </div>

        <div>
          <span>Pending Registrations</span>
          <h2>{restaurants.length}</h2>
        </div>
      </div>

      {error && (
        <div className="approvals-error">
          {error}
        </div>
      )}

      {/* LOADING */}
      {loading ? (
        <div className="approvals-message">
          Loading restaurant registrations...
        </div>
      ) : restaurants.length === 0 ? (
        <div className="approvals-empty">
          <Store size={45} />
          <h3>No Pending Registrations</h3>
          <p>
            New verified restaurant registrations will appear here.
          </p>
        </div>
      ) : (

        /* RESTAURANT CARDS */
        <div className="approvals-grid">

          {restaurants.map((restaurant) => {
            const id = restaurant._id;
            const name =
              restaurant.restaurantName || "Unnamed Restaurant";

            const themeColor =
              restaurant.theme?.primaryColor || "#d9a441";

            return (
              <div className="approval-card" key={id}>

                {/* CARD TOP */}
                <div className="approval-card-header">

                  <div className="approval-logo">
                    {restaurant.logo ? (
                      <img
                        src={restaurant.logo}
                        alt={`${name} logo`}
                      />
                    ) : (
                      <Store size={34} />
                    )}
                  </div>

                  <span className="approval-pending-badge">
                    {restaurant.status || "Pending"}
                  </span>
                </div>

                {/* RESTAURANT NAME */}
                <div className="approval-restaurant-heading">
                  <div>
                    <h2>{name}</h2>
                    <p className="approval-subtitle">
                      Restaurant registration
                    </p>
                  </div>
                </div>

                {/* OWNER */}
                <div className="approval-owner">
                  <User size={17} />
                  <div>
                    <span>Restaurant Owner</span>
                    <strong>
                      {restaurant.ownerName || "Not provided"}
                    </strong>
                  </div>
                </div>

                {/* DETAILS */}
                <div className="approval-details">

                  <div className="approval-detail-row">
                    <Mail size={17} />
                    <div>
                      <span>Email Address</span>
                      <p>{restaurant.email || "Not provided"}</p>
                    </div>
                  </div>

                  <div className="approval-detail-row">
                    <Phone size={17} />
                    <div>
                      <span>Phone Number</span>
                      <p>{restaurant.phone || "Not provided"}</p>
                    </div>
                  </div>

                  <div className="approval-detail-row">
                    <MapPin size={17} />
                    <div>
                      <span>Restaurant Address</span>
                      <p>{restaurant.address || "Not provided"}</p>
                    </div>
                  </div>

                  <div className="approval-detail-row">
                    <Calendar size={17} />
                    <div>
                      <span>Registration Date</span>
                      <p>{formatDate(restaurant.created_at)}</p>
                    </div>
                  </div>

                  <div className="approval-detail-row">
                    <ShieldCheck size={17} />
                    <div>
                      <span>Email Verification</span>
                      <p className={
                        restaurant.email_verified
                          ? "verified-text"
                          : "unverified-text"
                      }>
                        {restaurant.email_verified
                          ? "Email Verified"
                          : "Not Verified"}
                      </p>
                    </div>
                  </div>

                  {restaurant.email_verified_at && (
                    <div className="approval-detail-row">
                      <Clock size={17} />
                      <div>
                        <span>Email Verified At</span>
                        <p>
                          {formatDate(restaurant.email_verified_at)}
                        </p>
                      </div>
                    </div>
                  )}

                </div>

                {/* THEME INFORMATION */}
                {restaurant.theme && (
                  <div className="approval-theme">

                    <div className="approval-theme-heading">
                      <Palette size={17} />
                      <strong>
                        Restaurant Theme
                      </strong>
                    </div>

                    <p>
                      {restaurant.theme.themeName || "Custom Theme"}
                    </p>

                    <div className="approval-theme-colors">
                      {[ 
                        restaurant.theme.primaryColor,
                        restaurant.theme.secondaryColor,
                        restaurant.theme.backgroundColor,
                      ].filter(Boolean).map((color, index) => (
                        <div
                          key={index}
                          className="approval-color-item"
                        >
                          <span
                            className="approval-color-circle"
                            style={{ backgroundColor: color }}
                          />
                          <small>{color}</small>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* ACTION BUTTONS */}
                <div className="approval-card-actions">

                  <button
                    className="approval-approve-btn"
                    onClick={() => approveRestaurant(restaurant)}
                    disabled={processingId === id}
                  >
                    <CheckCircle size={18} />
                    {processingId === id
                      ? "Processing..."
                      : "Approve"}
                  </button>

                  <button
                    className="approval-reject-btn"
                    onClick={() => rejectRestaurant(restaurant)}
                    disabled={processingId === id}
                  >
                    <XCircle size={18} />
                    Reject
                  </button>

                </div>

              </div>
            );
          })}

        </div>
      )}

    </div>
  );
}

export default RestaurantApprovals;
