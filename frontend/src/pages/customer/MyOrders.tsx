import { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { Star, Send, MapPin } from "lucide-react";
import "./MyOrders.css";
import LiveDeliveryMap from "./LiveDeliveryMap";
import { API_URL } from "../../services/api";

interface Customization {
  group?: string;
  name?: string;
  option: string;
  additional_price: number;
}

interface OrderItem {
  cart_item_id?: string;
  food_id: string;
  name: string;
  category: string;
  price: number;
  base_price?: number;
  customization_total?: number;
  quantity: number;
  subtotal: number;
  customizations?: Customization[];
  special_instructions?: string;
}

interface Order {
  order_id: string;
  order_number: string;
  items: OrderItem[];
  total_items: number;
  total_price: number;
  payment_method: string;
  payment_status: string;
  paymentStatus?: string;
  order_status: string;

  order_type?: string;
  delivery_method?: string;
  deliveryMode?: string;

  delivery_type?: string;
  deliveryType?: string;
  orderType?: string;

  table_id?: string | null;
  table_number?: string | null;
  guest_count?: number | null;
  number_of_people?: number | null;
  table_allocation_status?: string | null;

  delivery_address?: {
    house_number?: string;
    street?: string;
    area?: string;
    landmark?: string;
    city?: string;
    state?: string;
    pincode?: string;
  };

  created_at: string;
}

interface FeedbackItem {
  feedback_id: string;
  order_id: string;
  order_number: string;
  rating: number;
  comment: string;
  created_at: string;
}

const trackingSteps = [
  "Placed",
  "Confirmed",
  "Preparing",
  "Ready",
  "Delivered",
];

function MyOrders() {
  const navigate = useNavigate();

  const [orders, setOrders] = useState<Order[]>([]);
  const [feedbackList, setFeedbackList] = useState<FeedbackItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedOrder, setExpandedOrder] = useState<string | null>(null);

  const [feedbackOrder, setFeedbackOrder] = useState<string | null>(null);
  const [ratings, setRatings] = useState<Record<string, number>>({});
  const [comments, setComments] = useState<Record<string, string>>({});
  const [submittingOrder, setSubmittingOrder] = useState<string | null>(null);

  // DEMO PAYMENT POPUP
  const [confirmationOrder, setConfirmationOrder] =
    useState<Order | null>(null);

  const [feedbackMessages, setFeedbackMessages] = useState<
    Record<string, string>
  >({});

  const [feedbackErrors, setFeedbackErrors] = useState<
    Record<string, string>
  >({});

  const [trackingLoading, setTrackingLoading] = useState<string | null>(null);
  const [payingOrder, setPayingOrder] = useState<string | null>(null);

  const [deliveryStatuses, setDeliveryStatuses] = useState<
    Record<string, string>
  >({});

  const feedbackRef = useRef<HTMLDivElement>(null);

  const [pendingFeedbackScroll, setPendingFeedbackScroll] = useState<
    string | null
  >(null);

  const getToken = () => localStorage.getItem("customer_token");

  // GET NORMALIZED ORDER TYPE
  const getOrderType = (order: Order) => {
    return String(
      order.delivery_type ||
        order.deliveryType ||
        order.orderType ||
        order.order_type ||
        order.delivery_method ||
        order.deliveryMode ||
        ""
    )
      .trim()
      .toLowerCase()
      .replace(/[\s-]+/g, "_");
  };

  // CHECK TAKE AWAY ORDER
  const isTakeAwayOrder = (order: Order) => {
    return getOrderType(order) === "take_away";
  };

  // CHECK DELIVERY ORDER
  const isDeliveryOrder = (order: Order) => {
    const type = getOrderType(order);

    if (["take_away", "dine_in"].includes(type)) {
      return false;
    }

    if (["delivery", "home_delivery"].includes(type)) {
      return true;
    }

    return Boolean(order.delivery_address);
  };

  // CHECK WHETHER ORDER IS COMPLETE
  const isOrderComplete = (status: string) => {
    const completedStatuses = ["delivered", "completed", "complete"];

    return completedStatuses.includes(
      (status || "").trim().toLowerCase()
    );
  };

  // CHECK WHETHER PAYMENT IS PAID
  const isPaymentPaid = (order: Order) => {
    const status = String(
      order.payment_status || order.paymentStatus || ""
    )
      .trim()
      .toLowerCase();

    return status === "paid";
  };

  // OPEN FEEDBACK AND SCROLL DIRECTLY TO FORM
  const openFeedback = (orderId: string) => {
    setExpandedOrder(orderId);
    setFeedbackOrder(orderId);
    setPendingFeedbackScroll(orderId);
  };

  // FETCH DELIVERY STATUSES
  const fetchDeliveryStatuses = async (
    orderList: Order[],
    token: string
  ) => {
    const deliveryOrders = orderList.filter(isDeliveryOrder);

    const results = await Promise.all(
      deliveryOrders.map(async (order) => {
        try {
          const response = await axios.get(
            `${API_URL}/api/deliveries/by-order/${order.order_id}`,
            {
              headers: {
                Authorization: `Bearer ${token}`,
              },
            }
          );

          const delivery = response.data.delivery || response.data;

          return {
            orderId: order.order_id,
            status: String(delivery.status || "").toLowerCase(),
          };
        } catch {
          return {
            orderId: order.order_id,
            status: "",
          };
        }
      })
    );

    setDeliveryStatuses((previous) => {
      const updated = { ...previous };

      results.forEach((item) => {
        updated[item.orderId] = item.status;
      });

      return updated;
    });
  };

  // OPEN DEMO PAYMENT CONFIRMATION
  const handlePayNow = (order: Order) => {
    const token = getToken();

    if (!token) {
      navigate("/login");
      return;
    }

    if (!isTakeAwayOrder(order)) {
      alert("Demo payment is available only for Take Away orders.");
      return;
    }

    if (!isOrderComplete(order.order_status)) {
      alert("Please wait until your restaurant completes the order.");
      return;
    }

    if (isPaymentPaid(order)) {
      alert("This order has already been paid.");
      return;
    }

    setConfirmationOrder(order);
  };

  // CONFIRM DEMO PAYMENT
  const confirmDemoPayment = async () => {
    if (!confirmationOrder) return;

    const token = getToken();

    if (!token) {
      navigate("/login");
      return;
    }

    const orderId = confirmationOrder.order_id;

    try {
      setPayingOrder(orderId);

      const response = await axios.post(
        `${API_URL}/api/orders/${orderId}/demo-pay`,
        {},
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      if (response.data.success) {
        // UPDATE THE SAME EXISTING ORDER IN THE UI
        setOrders((previous) =>
          previous.map((order) =>
            order.order_id === orderId
              ? {
                  ...order,
                  payment_status: "Paid",
                  payment_method: "Demo Payment",
                }
              : order
          )
        );

        setConfirmationOrder(null);

        alert(
          response.data.message || "Demo payment successful!"
        );

        // REFRESH FEEDBACK DATA
        await fetchFeedback(token);
      }
    } catch (err: any) {
      console.error("Demo payment error:", err);

      alert(
        err.response?.data?.detail ||
          "Unable to complete demo payment. Please try again."
      );
    } finally {
      setPayingOrder(null);
    }
  };

  // SCROLL AFTER FEEDBACK FORM RENDERS
  useEffect(() => {
    if (
      pendingFeedbackScroll &&
      expandedOrder === pendingFeedbackScroll &&
      feedbackOrder === pendingFeedbackScroll &&
      feedbackRef.current
    ) {
      feedbackRef.current.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });

      setPendingFeedbackScroll(null);
    }
  }, [pendingFeedbackScroll, expandedOrder, feedbackOrder]);

  // FETCH CUSTOMER FEEDBACK
  const fetchFeedback = async (token: string) => {
    try {
      const response = await axios.get(
        `${API_URL}/api/feedback/my-feedback`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      setFeedbackList(response.data.feedback || []);
    } catch (err) {
      console.error("Unable to load feedback:", err);
    }
  };

  // FETCH CUSTOMER ORDERS
  useEffect(() => {
    const fetchOrders = async () => {
      const token = getToken();

      if (!token) {
        navigate("/login");
        return;
      }

      try {
        const response = await axios.get(
          `${API_URL}/api/orders/my-orders`,
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }
        );

        const orderList = response.data.orders || [];

        setOrders(orderList);

        await fetchDeliveryStatuses(orderList, token);

        setError("");

        await fetchFeedback(token);
      } catch (err: any) {
        if (err.response?.status === 401) {
          localStorage.removeItem("customer_token");
          localStorage.removeItem("customer_user");
          sessionStorage.removeItem("active_role");
          navigate("/login");
        } else {
          setError(
            err.response?.data?.detail || "Unable to load your orders."
          );
        }
      } finally {
        setLoading(false);
      }
    };

    fetchOrders();

    const intervalId = window.setInterval(fetchOrders, 10000);

    return () => window.clearInterval(intervalId);
  }, [navigate]);

  // OPEN CUSTOMER DELIVERY TRACKING
  const handleTrackDelivery = async (order: Order) => {
    const token = getToken();

    if (!token) {
      navigate("/login");
      return;
    }

    if (
      deliveryStatuses[order.order_id]?.toLowerCase() === "delivered"
    ) {
      return;
    }

    try {
      setTrackingLoading(order.order_id);

      const response = await axios.get(
        `${API_URL}/api/deliveries/by-order/${order.order_id}`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const delivery = response.data.delivery || response.data;

      const deliveryId =
        delivery.deliveryId ||
        delivery._id ||
        delivery.id;

      if (!deliveryId) {
        alert("Delivery information not found for this order.");
        return;
      }

      if (
        String(delivery.status || "").trim().toLowerCase() === "delivered"
      ) {
        return;
      }

      navigate(`/track-delivery/${deliveryId}`);
    } catch (err: any) {
      console.error("Delivery tracking error:", err);

      alert(
        err.response?.data?.detail ||
          "Unable to find delivery tracking information."
      );
    } finally {
      setTrackingLoading(null);
    }
  };

  // FORMAT DATE
  const formatDate = (date: string) => {
    return new Date(date).toLocaleString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  // DELIVERY TYPE LABEL
  const deliveryLabel = (type?: string) => {
    const normalizedType = (type || "")
      .trim()
      .toLowerCase()
      .replace(/[\s-]+/g, "_");

    if (normalizedType === "dine_in") return "Dine In";
    if (normalizedType === "take_away") return "Take Away";

    return "Delivery";
  };

  // GET CURRENT TRACKING STEP
  const getCurrentStep = (status: string) => {
    return trackingSteps.findIndex(
      (step) => step.toLowerCase() === status?.toLowerCase()
    );
  };

  // GUEST COUNT
  const getGuestCount = (order: Order) => {
    return order.guest_count ?? order.number_of_people ?? null;
  };

  // TABLE ALLOCATION LABEL
  const getTableAllocationLabel = (order: Order) => {
    const status = (order.table_allocation_status || "").toLowerCase();

    if (order.table_number || status === "allocated") {
      return "Table Allocated";
    }

    if (status === "needsmanualallocation") {
      return "Manual Allocation Required";
    }

    if (status === "allocating") {
      return "Finding Your Table...";
    }

    return "Waiting for Payment Confirmation";
  };

  // CHECK WHETHER FEEDBACK ALREADY EXISTS
  const getOrderFeedback = (orderId: string) => {
    return feedbackList.find(
      (feedback) => feedback.order_id === orderId
    );
  };

  // SUBMIT FEEDBACK
  const handleFeedbackSubmit = async (
    order: Order,
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    const orderId = order.order_id;
    const rating = ratings[orderId] || 0;
    const comment = comments[orderId] || "";
    const token = getToken();

    setFeedbackErrors((previous) => ({
      ...previous,
      [orderId]: "",
    }));

    setFeedbackMessages((previous) => ({
      ...previous,
      [orderId]: "",
    }));

    if (!token) {
      navigate("/login");
      return;
    }

    const deliveryCompleted = isDeliveryOrder(order)
      ? deliveryStatuses[orderId]?.toLowerCase() === "delivered"
      : isOrderComplete(order.order_status);

    if (!deliveryCompleted) {
      setFeedbackErrors((previous) => ({
        ...previous,
        [orderId]: "Feedback is available after your order is delivered.",
      }));
      return;
    }

    if (!isPaymentPaid(order)) {
      setFeedbackErrors((previous) => ({
        ...previous,
        [orderId]: "Please wait until your payment is completed.",
      }));
      return;
    }

    if (getOrderFeedback(orderId)) {
      setFeedbackErrors((previous) => ({
        ...previous,
        [orderId]: "You have already submitted feedback for this order.",
      }));
      return;
    }

    if (rating < 1 || rating > 5) {
      setFeedbackErrors((previous) => ({
        ...previous,
        [orderId]: "Please select a star rating.",
      }));
      return;
    }

    try {
      setSubmittingOrder(orderId);

      const response = await axios.post(
        `${API_URL}/api/feedback/submit`,
        {
          order_id: orderId,
          rating,
          comment,
        },
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      setFeedbackMessages((previous) => ({
        ...previous,
        [orderId]:
          response.data.message || "Feedback submitted successfully.",
      }));

      setRatings((previous) => ({
        ...previous,
        [orderId]: 0,
      }));

      setComments((previous) => ({
        ...previous,
        [orderId]: "",
      }));

      setFeedbackOrder(null);

      await fetchFeedback(token);
    } catch (err: any) {
      setFeedbackErrors((previous) => ({
        ...previous,
        [orderId]:
          err.response?.data?.detail ||
          "Unable to submit feedback. Please try again.",
      }));
    } finally {
      setSubmittingOrder(null);
    }
  };

  if (loading) {
    return (
      <div className="orders-message">
        Loading your orders...
      </div>
    );
  }

  if (error) {
    return (
      <div className="orders-message orders-error">
        {error}
        <button onClick={() => window.location.reload()}>
          Try Again
        </button>
      </div>
    );
  }

  return (
    <div className="my-orders-page">
      <div className="orders-container">
        {/* PAGE HERO */}
        <section className="orders-hero">
          <span className="orders-hero-eyebrow">
            <Star size={15} />
            SMART FOODCOURT • ORDER HISTORY
          </span>

          <h1>
            Your Orders, <span>Made Delicious</span>
          </h1>

          <p>
            Track your food orders, follow delivery progress
            and revisit your delicious experiences.
          </p>
        </section>

        {/* ORDER COUNT */}
        <div className="orders-count">
          <strong>{orders.length}</strong>
          <span>
            {orders.length === 1 ? "Order" : "Orders"} placed
          </span>
        </div>

        {/* EMPTY ORDERS */}
        {orders.length === 0 ? (
          <div className="orders-empty">
            <div className="empty-icon">🛍️</div>
            <h2>No orders yet</h2>
            <p>Your delicious journey starts with your first order.</p>

            <button onClick={() => navigate("/menu")}>
              Browse Food
            </button>
          </div>
        ) : (
          /* ORDERS LIST */
          <div className="orders-list">
            {orders.map((order) => {
              const currentIndex = getCurrentStep(order.order_status);
              const deliveryOrder = isDeliveryOrder(order);

              const deliveryStatus =
                deliveryStatuses[order.order_id] || "";

              const completed = deliveryOrder
                ? deliveryStatus === "delivered"
                : isOrderComplete(order.order_status);

              const paymentPaid = isPaymentPaid(order);

              const feedbackAvailable = completed && paymentPaid;

              const submittedFeedback = getOrderFeedback(order.order_id);
              const guestCount = getGuestCount(order);
              const allocationLabel = getTableAllocationLabel(order);

              return (
                <div className="order-card" key={order.order_id}>
                  {/* ORDER HEADER */}
                  <div className="order-card-top">
                    <div>
                      <span className="order-label">
                        ORDER NUMBER
                      </span>

                      <h3>{order.order_number}</h3>

                      <p className="order-date">
                        {formatDate(order.created_at)}
                      </p>
                    </div>

                    <span className="order-status">
                      {order.order_status}
                    </span>
                  </div>

                  {/* COMPLETED ORDER NOTIFICATION */}
                  {completed && (
                    <div className="delivery-notification">
                      <div className="delivery-notification-icon">
                        ✓
                      </div>

                      <div className="delivery-notification-content">
                        <strong>
                          {deliveryOrder
                            ? "Your order has been delivered!"
                            : "Your order is completed!"}
                        </strong>

                        <p>
                          {deliveryOrder && !paymentPaid
                            ? "Your delivery is complete. Please wait for the delivery partner to collect your cash payment."
                            : "We hope you enjoyed your meal. Thank you for choosing Smart FoodCourt!"}
                        </p>

                        {feedbackAvailable &&
                          (submittedFeedback ? (
                            <span className="delivery-feedback-done">
                              ✓ Feedback already submitted
                            </span>
                          ) : (
                            <button
                              type="button"
                              onClick={() => openFeedback(order.order_id)}
                            >
                              Give Feedback
                            </button>
                          ))}
                      </div>
                    </div>
                  )}

                  {/* PAY NOW - TAKE AWAY ONLY */}
                  {isTakeAwayOrder(order) &&
                    isOrderComplete(order.order_status) &&
                    !paymentPaid && (
                      <div
                        className="takeaway-payment-section"
                        style={{ margin: "16px 0" }}
                      >
                        <p>
                          Your Take Away order is completed.
                          Please complete your payment to unlock feedback.
                        </p>

                        <button
                          type="button"
                          onClick={() => handlePayNow(order)}
                          disabled={payingOrder === order.order_id}
                          style={{
                            padding: "12px 24px",
                            border: "none",
                            borderRadius: "8px",
                            background: "#c65d3a",
                            color: "#fff",
                            fontWeight: 600,
                            cursor:
                              payingOrder === order.order_id
                                ? "not-allowed"
                                : "pointer",
                            opacity:
                              payingOrder === order.order_id ? 0.7 : 1,
                          }}
                        >
                          {payingOrder === order.order_id
                            ? "Processing..."
                            : "Pay Now"}
                        </button>
                      </div>
                    )}

                  {/* ORDER TRACKING */}
                  <div className="order-tracking">
                    <h4>Order Progress</h4>

                    <div className="tracking-timeline">
                      {trackingSteps.map((step, index) => {
                        const isStepCompleted =
                          currentIndex >= index && currentIndex !== -1;

                        const active = currentIndex === index;

                        return (
                          <div
                            className={`tracking-step ${
                              isStepCompleted ? "completed" : ""
                            } ${active ? "active" : ""}`}
                            key={step}
                          >
                            <span className="tracking-circle">
                              {isStepCompleted ? "✓" : index + 1}
                            </span>

                            <span className="tracking-label">
                              {step}
                            </span>
                          </div>
                        );
                      })}
                    </div>

                    {currentIndex === -1 && (
                      <p className="tracking-note">
                        Current status: {order.order_status}
                      </p>
                    )}
                  </div>

                  {/* LIVE DELIVERY MAP - HIDDEN AFTER COMPLETION */}
                  {deliveryOrder &&
                    deliveryStatus !== "" &&
                    deliveryStatus !== "delivered" && (
                      <LiveDeliveryMap
                        orderNumber={order.order_number}
                        orderId={order.order_id}
                      />
                    )}

                  {/* TRACK DELIVERY - HIDDEN AFTER COMPLETION */}
                  {deliveryOrder &&
                    deliveryStatus !== "" &&
                    deliveryStatus !== "delivered" && (
                      <div style={{ display: "flex", margin: "16px 0" }}>
                        <button
                          type="button"
                          onClick={() => handleTrackDelivery(order)}
                          disabled={trackingLoading === order.order_id}
                          style={{
                            display: "inline-flex",
                            alignItems: "center",
                            gap: "8px",
                            padding: "12px 22px",
                            border: "none",
                            borderRadius: "8px",
                            background: "#c65d3a",
                            color: "#fff",
                            cursor: "pointer",
                            fontWeight: 600,
                          }}
                        >
                          <MapPin size={16} />
                          {trackingLoading === order.order_id
                            ? "Opening Tracking..."
                            : "Track Delivery"}
                        </button>
                      </div>
                    )}

                  {/* ORDER SUMMARY */}
                  <div className="order-summary">
                    <div>
                      <span>Order Type</span>
                      <strong>
                        {deliveryLabel(getOrderType(order))}
                      </strong>
                    </div>

                    <div>
                      <span>Items</span>
                      <strong>{order.total_items}</strong>
                    </div>

                    <div>
                      <span>Payment</span>
                      <strong>{order.payment_method}</strong>
                    </div>

                    <div>
                      <span>Total Amount</span>
                      <strong className="order-price">
                        ₹{Number(order.total_price).toFixed(2)}
                      </strong>
                    </div>
                  </div>

                  {/* DINE-IN TABLE INFORMATION */}
                  {getOrderType(order) === "dine_in" && (
                    <div className="order-table-allocation">
                      <h4>Dine-In Table Information</h4>

                      <p>
                        Number of Guests:{" "}
                        <strong>
                          {guestCount ?? "Not specified"}
                        </strong>
                      </p>

                      <p>
                        Table Allocation:{" "}
                        <strong>{allocationLabel}</strong>
                      </p>

                      {order.table_number ? (
                        <p>
                          Your Assigned Table:{" "}
                          <strong>
                            Table {order.table_number}
                          </strong>
                        </p>
                      ) : (
                        <p>
                          Your table will be assigned after an admin
                          confirms your cash payment at the food court.
                        </p>
                      )}

                      {order.payment_status?.toLowerCase() !== "paid" && (
                        <p>
                          Payment Status:{" "}
                          <strong>{order.payment_status}</strong>
                        </p>
                      )}

                      {allocationLabel === "Manual Allocation Required" && (
                        <p>
                          Please contact the food court staff for table
                          assistance. Your paid order has not been cancelled.
                        </p>
                      )}
                    </div>
                  )}

                  {/* ORDER FOOTER */}
                  <div className="order-card-bottom">
                    <span className="payment-status">
                      Payment: {order.payment_status}
                    </span>

                    <button
                      className="view-order-button"
                      onClick={() =>
                        setExpandedOrder(
                          expandedOrder === order.order_id
                            ? null
                            : order.order_id
                        )
                      }
                    >
                      {expandedOrder === order.order_id
                        ? "Hide Details"
                        : "View Details"}

                      <span>
                        {expandedOrder === order.order_id ? "−" : "+"}
                      </span>
                    </button>
                  </div>

                  {/* EXPANDED ORDER DETAILS */}
                  {expandedOrder === order.order_id && (
                    <div className="order-details">
                      <h4>Ordered Items</h4>

                      {order.items.map((item, index) => (
                        <div
                          className="order-food-item"
                          key={item.cart_item_id || `${item.food_id}-${index}`}
                        >
                          <div>
                            <strong>{item.name}</strong>

                            <span>
                              ₹{Number(item.price).toFixed(2)} × {item.quantity}
                            </span>

                            {item.customizations &&
                              item.customizations.length > 0 && (
                                <div className="order-customizations">
                                  <strong>Customizations</strong>

                                  {item.customizations.map(
                                    (option, optionIndex) => (
                                      <p key={optionIndex}>
                                        {option.group || option.name || "Option"}:{" "}
                                        {option.option}

                                        {Number(option.additional_price) > 0 &&
                                          ` (+₹${Number(
                                            option.additional_price
                                          ).toFixed(2)})`}
                                      </p>
                                    )
                                  )}
                                </div>
                              )}

                            {item.special_instructions && (
                              <div className="order-special-instructions">
                                <strong>Special Instructions</strong>
                                <p>{item.special_instructions}</p>
                              </div>
                            )}
                          </div>

                          <strong>
                            ₹{Number(item.subtotal).toFixed(2)}
                          </strong>
                        </div>
                      ))}

                      <div className="order-detail-total">
                        <span>Total</span>

                        <strong>
                          ₹{Number(order.total_price).toFixed(2)}
                        </strong>
                      </div>

                      {getOrderType(order) === "dine_in" && (
                        <>
                          <p className="order-extra">
                            Number of Guests:{" "}
                            <strong>
                              {guestCount ?? "Not specified"}
                            </strong>
                          </p>

                          <p className="order-extra">
                            Table Number:{" "}
                            <strong>
                              {order.table_number
                                ? `Table ${order.table_number}`
                                : "Not assigned yet"}
                            </strong>
                          </p>

                          <p className="order-extra">
                            Table Allocation Status:{" "}
                            <strong>{allocationLabel}</strong>
                          </p>
                        </>
                      )}

                      {deliveryOrder && order.delivery_address && (
                        <div className="order-address">
                          <h4>Delivery Address</h4>

                          <p>
                            {order.delivery_address.house_number},{" "}
                            {order.delivery_address.street},{" "}
                            {order.delivery_address.area}

                            {order.delivery_address.landmark
                              ? `, ${order.delivery_address.landmark}`
                              : ""}

                            , {order.delivery_address.city},{" "}
                            {order.delivery_address.state} -{" "}
                            {order.delivery_address.pincode}
                          </p>
                        </div>
                      )}

                      {isTakeAwayOrder(order) && (
                        <p className="order-extra">
                          Order Type: <strong>Take Away</strong>
                        </p>
                      )}

                      {/* ORDER-SPECIFIC FEEDBACK */}
                      <div
                        className="order-feedback-section"
                        ref={feedbackRef}
                      >
                        <div className="order-feedback-heading">
                          <h4>Rate This Order</h4>
                          <p>
                            Share your experience with this order.
                          </p>
                        </div>

                        {!completed ? (
                          <div className="order-feedback-pending">
                            Feedback will be available after your order
                            is delivered or completed.
                          </div>
                        ) : !paymentPaid ? (
                          <div className="order-feedback-pending">
                            Your order has been completed. Feedback will
                            be available after your payment is marked as Paid.
                          </div>
                        ) : submittedFeedback ? (
                          <div className="order-feedback-submitted">
                            <strong>✓ Feedback Submitted</strong>

                            <div className="order-feedback-stars-display">
                              {"★".repeat(submittedFeedback.rating)}
                              {"☆".repeat(5 - submittedFeedback.rating)}
                            </div>

                            <p>
                              {submittedFeedback.comment ||
                                "Thank you for sharing your experience!"}
                            </p>

                            <small>
                              Thank you for choosing Smart FoodCourt.
                            </small>
                          </div>
                        ) : (
                          <>
                            {feedbackMessages[order.order_id] && (
                              <div className="feedback-inline-success">
                                {feedbackMessages[order.order_id]}
                              </div>
                            )}

                            {feedbackErrors[order.order_id] && (
                              <div className="feedback-inline-error">
                                {feedbackErrors[order.order_id]}
                              </div>
                            )}

                            {feedbackOrder !== order.order_id ? (
                              <button
                                type="button"
                                className="order-feedback-button"
                                onClick={() => openFeedback(order.order_id)}
                              >
                                <Star size={17} />
                                Give Feedback
                              </button>
                            ) : (
                              <form
                                className="order-feedback-form"
                                onSubmit={(event) =>
                                  handleFeedbackSubmit(order, event)
                                }
                              >
                                <label>How was your experience?</label>

                                <div className="order-feedback-rating">
                                  {[1, 2, 3, 4, 5].map((star) => (
                                    <button
                                      type="button"
                                      key={star}
                                      className={
                                        star <= (ratings[order.order_id] || 0)
                                          ? "selected"
                                          : ""
                                      }
                                      onClick={() =>
                                        setRatings((previous) => ({
                                          ...previous,
                                          [order.order_id]: star,
                                        }))
                                      }
                                      aria-label={`Rate ${star} stars`}
                                    >
                                      <Star
                                        size={30}
                                        fill={
                                          star <= (ratings[order.order_id] || 0)
                                            ? "currentColor"
                                            : "none"
                                        }
                                      />
                                    </button>
                                  ))}
                                </div>

                                <label htmlFor={`comment-${order.order_id}`}>
                                  Your Comments
                                </label>

                                <textarea
                                  id={`comment-${order.order_id}`}
                                  rows={4}
                                  maxLength={1000}
                                  placeholder="Tell us about your food and ordering experience..."
                                  value={comments[order.order_id] || ""}
                                  onChange={(event) =>
                                    setComments((previous) => ({
                                      ...previous,
                                      [order.order_id]: event.target.value,
                                    }))
                                  }
                                />

                                <div className="order-feedback-actions">
                                  <button
                                    type="button"
                                    className="order-feedback-cancel"
                                    onClick={() =>
                                      setFeedbackOrder(null)
                                    }
                                  >
                                    Cancel
                                  </button>

                                  <button
                                    type="submit"
                                    className="order-feedback-submit"
                                    disabled={
                                      submittingOrder === order.order_id
                                    }
                                  >
                                    <Send size={15} />

                                    {submittingOrder === order.order_id
                                      ? "Submitting..."
                                      : "Submit Feedback"}
                                  </button>
                                </div>
                              </form>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* DEMO PAYMENT CONFIRMATION POPUP */}
      {confirmationOrder && (
        <div
          onClick={(event) => {
            if (
              event.target === event.currentTarget &&
              payingOrder !== confirmationOrder.order_id
            ) {
              setConfirmationOrder(null);
            }
          }}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0, 0, 0, 0.65)",
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            zIndex: 9999,
            padding: "20px",
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="demo-payment-title"
            style={{
              width: "100%",
              maxWidth: "420px",
              background: "#fff",
              borderRadius: "16px",
              padding: "28px",
              textAlign: "center",
              boxShadow: "0 10px 40px rgba(0,0,0,0.2)",
            }}
          >
            <div style={{ fontSize: "42px", marginBottom: "12px" }}>
              💳
            </div>

            <h2
              id="demo-payment-title"
              style={{ color: "#333", marginBottom: "10px" }}
            >
              Demo Payment
            </h2>

            <p style={{ color: "#666" }}>
              Confirm your demo payment for order:
            </p>

            <strong style={{ color: "#c65d3a" }}>
              {confirmationOrder.order_number}
            </strong>

            <h1 style={{ margin: "20px 0", color: "#222" }}>
              ₹{Number(confirmationOrder.total_price).toFixed(2)}
            </h1>

            <p style={{ fontSize: "13px", color: "#777" }}>
              This is a simulated payment for project demonstration.
              No real money will be deducted.
            </p>

            <div
              style={{
                display: "flex",
                gap: "12px",
                marginTop: "24px",
              }}
            >
              <button
                type="button"
                disabled={payingOrder === confirmationOrder.order_id}
                onClick={() => setConfirmationOrder(null)}
                style={{
                  flex: 1,
                  padding: "12px",
                  border: "1px solid #ddd",
                  borderRadius: "8px",
                  background: "#fff",
                  cursor: "pointer",
                  opacity:
                    payingOrder === confirmationOrder.order_id ? 0.6 : 1,
                }}
              >
                Cancel
              </button>

              <button
                type="button"
                disabled={payingOrder === confirmationOrder.order_id}
                onClick={confirmDemoPayment}
                style={{
                  flex: 1,
                  padding: "12px",
                  border: "none",
                  borderRadius: "8px",
                  background: "#c65d3a",
                  color: "#fff",
                  fontWeight: 600,
                  cursor: "pointer",
                  opacity:
                    payingOrder === confirmationOrder.order_id ? 0.7 : 1,
                }}
              >
                {payingOrder === confirmationOrder.order_id
                  ? "Processing..."
                  : "Confirm Payment"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default MyOrders;