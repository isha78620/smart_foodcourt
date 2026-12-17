
import { useEffect, useState } from "react";
import axios from "axios";
import { useNavigate, useParams } from "react-router-dom";
import { CheckCircle, ShieldCheck } from "lucide-react";
import { API_URL } from "../../services/api";

const API = API_URL;

interface Order {
  order_id?: string;
  order_number?: string;
  total_price?: number;
  payment_method?: string;
  payment_status?: string;
  order_status?: string;
}

function DemoPayment() {
  const { orderId } = useParams<{ orderId: string }>();
  const navigate = useNavigate();

  const token = localStorage.getItem("customer_token");

  const [order, setOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [error, setError] = useState("");
  const [paid, setPaid] = useState(false);

  // LOAD ORDER
  useEffect(() => {
    if (!token) {
      navigate("/login");
      return;
    }

    if (!orderId) {
      setError("Invalid order ID.");
      setLoading(false);
      return;
    }

    const loadOrder = async () => {
      try {
        const response = await axios.get(
          `${API}/api/orders/${orderId}`,
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }
        );

        const data = response.data.order || response.data;

        if (data.payment_method !== "Pay Online") {
          setError("This order is not registered for online payment.");
          return;
        }

        setOrder(data);

        if (data.payment_status?.toLowerCase() === "paid") {
          setPaid(true);
        }
      } catch (err: any) {
        setError(
          err.response?.data?.detail ||
            "Unable to load order details."
        );
      } finally {
        setLoading(false);
      }
    };

    loadOrder();
  }, [orderId, token, navigate]);

  // CONFIRM DEMO PAYMENT
  const confirmPayment = async () => {
    if (!token || !orderId || paying || paid) return;

    const confirmed = window.confirm(
      "Confirm this simulated payment? No real money will be transferred."
    );

    if (!confirmed) return;

    setPaying(true);
    setError("");

    try {
      const response = await axios.post(
        `${API}/api/orders/${orderId}/demo-pay`,
        {},
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const updatedOrder =
        response.data.order || response.data;

      if (
        updatedOrder.payment_status &&
        updatedOrder.payment_status.toLowerCase() !== "paid"
      ) {
        throw new Error("Payment confirmation was not successful.");
      }

      setOrder((prev) =>
        prev
          ? {
              ...prev,
              payment_status: "Paid",
            }
          : prev
      );

      setPaid(true);
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
          err.message ||
          "Payment confirmation failed. Please try again."
      );
    } finally {
      setPaying(false);
    }
  };

  if (loading) {
    return (
      <main className="demo-payment-page">
        <div className="demo-payment-card">
          Loading payment details...
        </div>
      </main>
    );
  }

  if (error && !order) {
    return (
      <main className="demo-payment-page">
        <div className="demo-payment-card">
          <h1>Payment Unavailable</h1>
          <p>{error}</p>

          <button onClick={() => navigate("/my-orders")}>
            View My Orders
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="demo-payment-page">
      <section className="demo-payment-card">
        {paid ? (
          <>
            <CheckCircle
              size={65}
              color="#218838"
            />

            <h1>Payment Successful!</h1>

            <p className="demo-payment-success">
              Your demo payment has been confirmed.
            </p>

            <div className="demo-payment-details">
              <p>
                <span>Order Number</span>
                <strong>{order?.order_number || orderId}</strong>
              </p>

              <p>
                <span>Amount Paid</span>
                <strong>
                  ₹{Number(order?.total_price || 0).toFixed(2)}
                </strong>
              </p>

              <p>
                <span>Payment Status</span>
                <strong>Paid</strong>
              </p>
            </div>

            <button onClick={() => navigate("/my-orders")}>
              View My Orders
            </button>
          </>
        ) : (
          <>
            <ShieldCheck
              size={55}
              color="#c65d3a"
            />

            <h1>Smart FoodCourt Payment</h1>

            <p>
              Review your order before confirming the demo payment.
            </p>

            <div className="demo-payment-details">
              <p>
                <span>Order Number</span>
                <strong>{order?.order_number || orderId}</strong>
              </p>

              <p>
                <span>Amount</span>
                <strong>
                  ₹{Number(order?.total_price || 0).toFixed(2)}
                </strong>
              </p>

              <p>
                <span>Payment Method</span>
                <strong>Pay Online</strong>
              </p>

              <p>
                <span>Payment Status</span>
                <strong>{order?.payment_status || "Pending"}</strong>
              </p>
            </div>

            <p className="demo-payment-warning">
              This is a simulated college project payment.
              No real money will be transferred.
            </p>

            {error && (
              <p className="checkout-error">{error}</p>
            )}

            <button
              type="button"
              onClick={confirmPayment}
              disabled={paying}
            >
              {paying
                ? "Confirming Payment..."
                : "Confirm Demo Payment"}
            </button>

            <button
              type="button"
              className="demo-payment-back"
              onClick={() => navigate("/my-orders")}
            >
              Back to My Orders
            </button>
          </>
        )}
      </section>
    </main>
  );
}

export default DemoPayment;
