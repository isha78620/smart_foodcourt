
import { useEffect, useRef, useState } from "react";
import {
  Truck,
  MapPin,
  RefreshCw,
  PackageCheck,
  CheckCircle,
  Navigation,
  LogOut,
  Clock
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import api from "../../services/api";
import "./DeliveryDashboard.css";

interface Delivery {
  _id: string;
  orderId?: string;
  orderNumber?: string;
  customerName?: string;
  deliveryAddress?: string | Record<string, any>;
  totalAmount?: number;
  status: string;
  locationSharing?: boolean;
  latitude?: number;
  longitude?: number;
  locationUpdatedAt?: string;
  paymentMethod?: string;
paymentStatus?: string;
paymentCollected?: boolean;
  // One-minute demo fields
  demoMode?: boolean;
  demoStartedAt?: string;
  demoDurationSeconds?: number;
}

function DeliveryDashboard() {
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [sharingId, setSharingId] = useState("");
  const [collectingPaymentId, setCollectingPaymentId] = useState("");
  const watchId = useRef<number | null>(null);
  const sharingDeliveryId = useRef<string | null>(null);

  const navigate = useNavigate();

  // STOP GPS WATCHER
  const stopLocationSharing = async (
    showMessage = true,
    notifyServer = true
  ) => {
    const activeDeliveryId = sharingDeliveryId.current;

    if (
      watchId.current !== null &&
      navigator.geolocation
    ) {
      navigator.geolocation.clearWatch(watchId.current);
      watchId.current = null;
    }

    sharingDeliveryId.current = null;
    setSharingId("");

    if (notifyServer && activeDeliveryId) {
      try {
        await api.patch(
          `/api/deliveries/${activeDeliveryId}/location-sharing`
        );

        setDeliveries((previous) =>
          previous.map((item) =>
            item._id === activeDeliveryId
              ? { ...item, locationSharing: false }
              : item
          )
        );

        if (showMessage) {
          setMessage("Live location sharing stopped successfully.");
        }
      } catch (err: any) {
        setError(
          err?.response?.data?.detail ||
          "GPS stopped on this device, but the server could not be updated."
        );
      }
    } else if (showMessage) {
      setMessage("Location sharing stopped.");
    }
  };

  // FETCH DELIVERY PARTNER ORDERS
  const fetchDeliveries = async () => {
    try {
      setError("");

      const response = await api.get("/api/deliveries/my");

      const data: Delivery[] = Array.isArray(response.data)
        ? response.data
        : [];

      setDeliveries(data);

      if (
        sharingDeliveryId.current &&
        data.some(
          (item) =>
            item._id === sharingDeliveryId.current &&
            item.status === "delivered"
        )
      ) {
        await stopLocationSharing(false, false);
        setMessage("Order delivered. GPS sharing stopped.");
      }
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ||
        "Unable to load your deliveries."
      );
    } finally {
      setLoading(false);
    }
  };

  // INITIAL LOAD AND CLEANUP
  useEffect(() => {
    fetchDeliveries();

    return () => {
      if (
        watchId.current !== null &&
        navigator.geolocation
      ) {
        navigator.geolocation.clearWatch(watchId.current);
      }

      watchId.current = null;
      sharingDeliveryId.current = null;
    };
  }, []);

  // START LIVE GPS SHARING
  const startLocationSharing = async (delivery: Delivery) => {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported by this browser.");
      return;
    }

    if (delivery.status !== "out_for_delivery") {
      setError("Start the delivery before sharing your live location.");
      return;
    }

    if (sharingDeliveryId.current === delivery._id) {
      setMessage("Your live location is already being shared.");
      return;
    }

    await stopLocationSharing(false, true);

    setError("");
    setMessage("Starting live location sharing...");

    try {
      await api.patch(
        `/api/deliveries/${delivery._id}/location-sharing/start`
      );

      sharingDeliveryId.current = delivery._id;
      setSharingId(delivery._id);

      setDeliveries((previous) =>
        previous.map((item) =>
          item._id === delivery._id
            ? { ...item, locationSharing: true }
            : item
        )
      );

      watchId.current = navigator.geolocation.watchPosition(
        async (position) => {
          if (sharingDeliveryId.current !== delivery._id) return;

          try {
            await api.put(
              `/api/deliveries/${delivery._id}/location`,
              {
                latitude: position.coords.latitude,
                longitude: position.coords.longitude,
                accuracy: position.coords.accuracy
              }
            );

            if (sharingDeliveryId.current !== delivery._id) return;

            setMessage("Your live location is being shared.");

            setDeliveries((previous) =>
              previous.map((item) =>
                item._id === delivery._id
                  ? {
                      ...item,
                      latitude: position.coords.latitude,
                      longitude: position.coords.longitude,
                      locationSharing: true,
                      locationUpdatedAt: new Date().toISOString()
                    }
                  : item
              )
            );
          } catch (err: any) {
            if (sharingDeliveryId.current !== delivery._id) return;

            setError(
              err?.response?.data?.detail ||
              "Unable to send your location to the server."
            );

            await stopLocationSharing(false, true);
          }
        },
        async (geoError) => {
          if (sharingDeliveryId.current !== delivery._id) return;

          setError(
            geoError.message ||
            "Unable to access your current location."
          );

          await stopLocationSharing(false, true);
        },
        {
          enableHighAccuracy: true,
          maximumAge: 5000,
          timeout: 15000
        }
      );
    } catch (err: any) {
      setSharingId("");
      sharingDeliveryId.current = null;

      setError(
        err?.response?.data?.detail ||
        "Unable to start live location sharing."
      );
    }
  };

  // START ONE-MINUTE DEMO
  const startDemoMode = async (delivery: Delivery) => {
    if (delivery.status !== "out_for_delivery") {
      setError("Start the delivery before starting demo mode.");
      return;
    }

    if (delivery.demoMode && delivery.demoStartedAt) {
      setMessage("The one-minute demo has already been started.");
      return;
    }

    try {
      setError("");
      setMessage("Starting one-minute delivery demo...");

      // Stop real GPS before switching to demo mode
      await stopLocationSharing(false, true);

      const response = await api.patch(
        `/api/deliveries/${delivery._id}/demo/start`
      );

      setDeliveries((previous) =>
        previous.map((item) =>
          item._id === delivery._id
            ? {
                ...item,
                demoMode: true,
                demoStartedAt: response.data.demoStartedAt,
                demoDurationSeconds: 60,
                locationSharing: false
              }
            : item
        )
      );

      setMessage(
        "Demo started! The customer map will move for 60 seconds."
      );
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ||
        "Unable to start delivery demo."
      );
    }
  };

  // UPDATE DELIVERY STATUS
  const updateStatus = async (
    delivery: Delivery,
    nextStatus: string
  ) => {
    try {
      setError("");
      setMessage("");

      const response = await api.patch(
        `/api/deliveries/${delivery._id}/status`,
        null,
        {
          params: {
            status: nextStatus
          }
        }
      );

      setMessage(
        response.data?.message ||
        "Delivery status updated successfully."
      );

      if (nextStatus === "delivered") {
        if (sharingDeliveryId.current === delivery._id) {
          await stopLocationSharing(false, false);
        }

        setMessage("Order delivered successfully!");
      }

      await fetchDeliveries();

      if (nextStatus === "out_for_delivery") {
        await startLocationSharing({
          ...delivery,
          status: "out_for_delivery"
        });
      }
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ||
        "Unable to update delivery status."
      );
    }
  };
  
  // COLLECT CASH ON DELIVERY PAYMENT
const collectPayment = async (delivery: Delivery) => {
  if (delivery.status !== "delivered") {
    setError("Only delivered orders can collect payment.");
    return;
  }

  if (delivery.paymentCollected || delivery.paymentStatus?.toLowerCase() === "paid") {
    setMessage("Payment has already been collected.");
    return;
  }

  const confirmed = window.confirm(
    `Have you received ₹${Number(delivery.totalAmount || 0).toFixed(2)} in cash from the customer?`
  );

  if (!confirmed) return;

  try {
    setError("");
    setMessage("");
    setCollectingPaymentId(delivery._id);

    const response = await api.patch(
      `/api/deliveries/${delivery._id}/collect-payment`
    );

    setDeliveries((previous) =>
      previous.map((item) =>
        item._id === delivery._id
          ? {
              ...item,
              paymentStatus: "Paid",
              paymentCollected: true
            }
          : item
      )
    );

    setMessage(
      response.data?.message || "Cash payment collected successfully."
    );

    await fetchDeliveries();
  } catch (err: any) {
    setError(
      err?.response?.data?.detail ||
      "Unable to collect payment."
    );
  } finally {
    setCollectingPaymentId("");
  }
};

  // FORMAT DELIVERY ADDRESS
  const formatAddress = (
    address?: string | Record<string, any>
  ) => {
    if (!address) return "Address not available";

    if (typeof address === "string") return address;

    return Object.values(address)
      .filter(
        (value) =>
          value !== null &&
          value !== undefined &&
          value !== ""
      )
      .join(", ");
  };

  // LOGOUT
  const logout = async () => {
    await stopLocationSharing(false, true);

    localStorage.removeItem("delivery_token");
    localStorage.removeItem("delivery_user");
    sessionStorage.removeItem("active_role");

    navigate("/login", {
      state: {
        accountType: "delivery"
      },
      replace: true
    });
  };

  if (loading) {
    return (
      <div className="partner-dashboard">
        <p>Loading your deliveries...</p>
      </div>
    );
  }

  return (
    <div className="partner-dashboard">

      <header className="partner-header">
        <div>
          <p>SMART FOODCOURT</p>
          <h1>Delivery Partner Dashboard</h1>
          <span>
            Manage your assigned customer deliveries.
          </span>
        </div>

        <div className="partner-header-actions">
          <button onClick={fetchDeliveries}>
            <RefreshCw size={17} />
            Refresh
          </button>

          <button onClick={logout}>
            <LogOut size={17} />
            Logout
          </button>
        </div>
      </header>

      {error && (
        <div className="partner-alert error">
          {error}
        </div>
      )}

      {message && (
        <div className="partner-alert success">
          {message}
        </div>
      )}

      {/* SUMMARY */}
      <div className="partner-summary">

        <div>
          <PackageCheck size={25} />
          <span>Assigned Deliveries</span>
          <strong>{deliveries.length}</strong>
        </div>

        <div>
          <Truck size={25} />
          <span>In Progress</span>
          <strong>
            {
              deliveries.filter((item) =>
                ["picked_up", "out_for_delivery"].includes(item.status)
              ).length
            }
          </strong>
        </div>

        <div>
          <CheckCircle size={25} />
          <span>Delivered</span>
          <strong>
            {
              deliveries.filter(
                (item) => item.status === "delivered"
              ).length
            }
          </strong>
        </div>

      </div>

      {/* DELIVERY ORDERS */}
      <section className="partner-orders">

        <h2>My Assigned Orders</h2>

        {deliveries.length === 0 ? (
          <div className="partner-empty">
            <Truck size={45} />
            <h3>No assigned deliveries</h3>
            <p>
              New orders assigned by the admin will appear here.
            </p>
          </div>
        ) : (

          <div className="partner-order-grid">

            {deliveries.map((delivery) => (

              <article
                className="partner-order-card"
                key={delivery._id}
              >

                <div className="partner-order-top">

                  <div>
                    <span>ORDER ID</span>
                    <strong>
                      {delivery.orderNumber ||
                        delivery.orderId ||
                        delivery._id}
                    </strong>
                  </div>

                  <span
                    className={`partner-status ${delivery.status}`}
                  >
                    {delivery.status.replaceAll("_", " ")}
                  </span>

                </div>

                <div className="partner-order-detail">
                  <span>Customer</span>
                  <strong>
                    {delivery.customerName || "Customer"}
                  </strong>
                </div>

                <div className="partner-order-detail">
                  <span>Delivery Address</span>
                  <strong>
                    <MapPin size={15} />
                    {formatAddress(delivery.deliveryAddress)}
                  </strong>
                </div>

                <div className="partner-order-detail">
                  <span>Order Amount</span>
                  <strong>
                    ₹
                    {Number(
                      delivery.totalAmount || 0
                    ).toLocaleString("en-IN")}
                  </strong>
                </div>

                {/* GOOGLE MAP */}
                {delivery.latitude !== undefined &&
                  delivery.longitude !== undefined && (
                    <a
                      className="partner-map-link"
                      href={`https://www.google.com/maps?q=${delivery.latitude},${delivery.longitude}`}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <MapPin size={16} />
                      View your shared location
                    </a>
                  )}

                {/* ASSIGNED */}
                {delivery.status === "assigned" && (
                  <button
                    className="partner-action"
                    onClick={() =>
                      updateStatus(delivery, "picked_up")
                    }
                  >
                    <PackageCheck size={17} />
                    Receive Order
                  </button>
                )}

                {/* PICKED UP */}
                {delivery.status === "picked_up" && (
                  <button
                    className="partner-action"
                    onClick={() =>
                      updateStatus(delivery, "out_for_delivery")
                    }
                  >
                    <Truck size={17} />
                    Start Delivery
                  </button>
                )}

                {/* OUT FOR DELIVERY */}
                {delivery.status === "out_for_delivery" && (
                  <>
                    {/* DEMO MODE */}
                    <div className="partner-location-actions">
                      <button
                        className="partner-location-button"
                        onClick={() => startDemoMode(delivery)}
                        disabled={
                          Boolean(
                            delivery.demoMode &&
                            delivery.demoStartedAt
                          )
                        }
                      >
                        <Clock size={17} />
                        {delivery.demoMode
                          ? "1-Minute Demo Started"
                          : "Start 1-Minute Demo"}
                      </button>
                    </div>

                    {delivery.demoMode && delivery.demoStartedAt && (
                      <div className="partner-complete">
                        <CheckCircle size={18} />
                        Demo journey started. Customer can track the simulated movement.
                      </div>
                    )}

                    {/* MANUAL DELIVERY CONFIRMATION */}
                    <button
                      className="partner-action"
                      onClick={() =>
                        updateStatus(delivery, "delivered")
                      }
                    >
                      <CheckCircle size={17} />
                      Mark as Delivered
                    </button>

                    {/* REAL GPS */}
                    {!delivery.demoMode && (
                      <div className="partner-location-actions">
                        {sharingId === delivery._id ? (
                          <button
                            className="partner-location-stop"
                            onClick={() =>
                              stopLocationSharing(true, true)
                            }
                          >
                            Stop Location Sharing
                          </button>
                        ) : (
                          <button
                            className="partner-location-button"
                            onClick={() =>
                              startLocationSharing(delivery)
                            }
                          >
                            <Navigation size={17} />
                            Share Live Location
                          </button>
                        )}
                      </div>
                    )}
                  </>
                )}

                {/* DELIVERED + COD PAYMENT */}
{delivery.status === "delivered" && (
  <>
    <div className="partner-complete">
      <CheckCircle size={18} />
      Order delivered successfully
    </div>

    <div className="partner-order-detail">
      <span>Payment Method</span>
      <strong>
        Cash on Delivery
      </strong>
    </div>

    <div className="partner-order-detail">
      <span>Payment Status</span>
      <strong>
        {delivery.paymentStatus || "Pending"}
      </strong>
    </div>

    {delivery.paymentStatus?.toLowerCase() === "paid" ||
    delivery.paymentCollected ? (
      <div className="partner-complete">
        <CheckCircle size={18} />
        Payment Collected Successfully
      </div>
    ) : (
      <button
        className="partner-action"
        onClick={() => collectPayment(delivery)}
        disabled={collectingPaymentId === delivery._id}
      >
        <CheckCircle size={17} />
        {collectingPaymentId === delivery._id
          ? "Collecting Payment..."
          : `Collect Payment ₹${Number(
              delivery.totalAmount || 0
            ).toFixed(2)}`}
      </button>
    )}
  </>
)}

              </article>

            ))}

          </div>

        )}

      </section>

    </div>
  );
}

export default DeliveryDashboard;
