
import { useEffect, useState } from "react";
import axios from "axios";
import { useNavigate } from "react-router-dom";
import "./Checkout.css";
import { API_URL } from "../../services/api";
import {
  getCachedCartSummary,
  setCachedCartSummary,
} from "../../services/menuPreloadQueue";

const API = API_URL;

type DeliveryType = "dine_in" | "take_away" | "delivery";
type PaymentMethod = "Cash on Delivery" | "Pay Online";

interface Address {
  house_number: string;
  street: string;
  area: string;
  landmark: string;
  city: string;
  state: string;
  pincode: string;
}

interface Customer {
  name?: string;
  email?: string;
  phone?: string;
}

interface Customization {
  group?: string;
  name?: string;
  option: string;
  additional_price: number;
}

interface CartItem {
  cart_item_id?: string;
  food_id: string;
  name: string;
  category: string;
  price: number;
  base_price?: number;
  customization_total?: number;
  customizations?: Customization[];
  special_instructions?: string;
  quantity: number;
  subtotal: number;
}

interface Cart {
  items: CartItem[];
  total_items: number;
  total_price: number;
}

type DummyPaymentMethod = "upi" | "card" | "net_banking";

interface DummyPaymentSession {
  txnid: string;
  amount: number;
  payment_method: DummyPaymentMethod;
}

const emptyAddress: Address = {
  house_number: "",
  street: "",
  area: "",
  landmark: "",
  city: "",
  state: "",
  pincode: "",
};

function Checkout() {
  const navigate = useNavigate();
  const token = localStorage.getItem("customer_token");

  const initialCachedCart = getCachedCartSummary();

  const [customer, setCustomer] = useState<Customer | null>(null);

  const [cart, setCart] = useState<Cart>(() =>
    initialCachedCart
      ? {
          items: initialCachedCart.items as CartItem[],
          total_items: initialCachedCart.total_items,
          total_price: initialCachedCart.total_price,
        }
      : {
          items: [],
          total_items: 0,
          total_price: 0,
        }
  );

  const [deliveryType, setDeliveryType] =
    useState<DeliveryType>("delivery");

  const [paymentMethod, setPaymentMethod] =
    useState<PaymentMethod>("Cash on Delivery");

  const [address, setAddress] = useState<Address>(emptyAddress);
  const [addressSaved, setAddressSaved] = useState(false);
  const [numberOfPeople, setNumberOfPeople] = useState("2");
 const [confirmedDummyMethod, setConfirmedDummyMethod] =
  useState<DummyPaymentMethod>("upi");
  const [loading, setLoading] = useState(!initialCachedCart);
  const [placingOrder, setPlacingOrder] = useState(false);
  const [error, setError] = useState("");
  const [paymentSession, setPaymentSession] =
    useState<DummyPaymentSession | null>(null);
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [dummyPaymentMethod, setDummyPaymentMethod] =
    useState<DummyPaymentMethod>("upi");

  const [orderNumber, setOrderNumber] = useState("");
  const [orderTotal, setOrderTotal] = useState(0);
  const [createdOrderId, setCreatedOrderId] = useState("");

  const [confirmedPayment, setConfirmedPayment] =
    useState<PaymentMethod>("Cash on Delivery");

  const [confirmedDelivery, setConfirmedDelivery] =
    useState<DeliveryType>("delivery");

  const [confirmedGuestCount, setConfirmedGuestCount] = useState(0);
  const [tableAllocationStatus, setTableAllocationStatus] =
    useState("");

  // LOAD CUSTOMER AND CART
  useEffect(() => {
    if (!token) {
      navigate("/login");
      return;
    }

    try {
      const savedUser = localStorage.getItem("customer_user");
      setCustomer(savedUser ? JSON.parse(savedUser) : null);
    } catch {
      setCustomer(null);
    }

    const fetchCart = async () => {
      try {
        const response = await axios.get(
          `${API}/api/cart/?lite=true&include_images=false`,
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }
        );

        setCart(response.data);
        setCachedCartSummary(response.data);

        if (!response.data.items?.length) {
          navigate("/cart");
        }
      } catch (err: any) {
        setError(
          err.response?.data?.detail ||
            "Unable to load your cart."
        );
      } finally {
        setLoading(false);
      }
    };

    fetchCart();
  }, [navigate, token]);

  // UPDATE ADDRESS
  const updateAddress = (field: keyof Address, value: string) => {
    setAddress((prev) => ({
      ...prev,
      [field]: value,
    }));

    setAddressSaved(false);
    setError("");
  };

  // SAVE ADDRESS
  const saveAddress = () => {
    const requiredFields: (keyof Address)[] = [
      "house_number",
      "street",
      "area",
      "city",
      "state",
      "pincode",
    ];

    for (const field of requiredFields) {
      if (!address[field].trim()) {
        setError(
          `Please enter your ${field.replace("_", " ")}.`
        );
        return;
      }
    }

    if (!/^\d{6}$/.test(address.pincode.trim())) {
      setError("Please enter a valid 6-digit pincode.");
      return;
    }

    setAddressSaved(true);
    setError("");
  };

  // PLACE ORDER OR INITIATE ONLINE PAYMENT
  const placeOrder = async () => {
    if (!token || placingOrder) return;

    setError("");

    if (!cart.items.length) {
      setError("Your cart is empty.");
      return;
    }

    if (deliveryType === "dine_in") {
      const people = Number(numberOfPeople);

      if (
        !Number.isInteger(people) ||
        people < 1 ||
        people > 50
      ) {
        setError(
          "Please enter a valid number of people (1–50)."
        );
        return;
      }
    }

    if (deliveryType === "delivery" && !addressSaved) {
      setError(
        "Please save your delivery address before placing the order."
      );
      return;
    }

    setPlacingOrder(true);

    try {
      const headers = {
        Authorization: `Bearer ${token}`,
      };

      const orderPayload = {
        delivery_type: deliveryType,
        guest_count:
          deliveryType === "dine_in"
            ? Number(numberOfPeople)
            : null,
        delivery_address:
          deliveryType === "delivery" ? address : null,
      };

      // ==========================================
      // DUMMY ONLINE PAYMENT (same flow as AI assistant)
      // ==========================================

      if (paymentMethod === "Pay Online") {
        const response = await axios.post(
          `${API}/api/payu/initiate`,
          {
            ...orderPayload,
            payment_method: dummyPaymentMethod,
          },
          { headers }
        );

        if (!response.data?.success || !response.data?.txnid) {
          throw new Error(
            response.data?.detail || "Unable to start payment."
          );
        }

        setPaymentSession({
          txnid: String(response.data.txnid),
          amount: Number(response.data.amount ?? cart.total_price),
          payment_method: dummyPaymentMethod,
        });
        return;
      }

      // ==========================================
      // CASH ON DELIVERY
      // ==========================================

      const response = await axios.post(
        `${API}/api/orders/place`,
        {
          ...orderPayload,
          payment_method: "Cash on Delivery",
        },
        { headers }
      );

      const order = response.data.order || response.data;

      const orderId =
        order.order_id ||
        order._id ||
        response.data.order_id ||
        response.data._id ||
        "";

      const generatedOrderNumber =
        order.order_number ||
        response.data.order_number ||
        String(orderId);

      setCreatedOrderId(String(orderId));
      setOrderNumber(generatedOrderNumber);

      setOrderTotal(
        Number(
          order.total_price ??
            response.data.total_price ??
            cart.total_price
        )
      );

      setConfirmedPayment("Cash on Delivery");
      setConfirmedDelivery(deliveryType);

      setConfirmedGuestCount(
        deliveryType === "dine_in"
          ? Number(numberOfPeople)
          : 0
      );

      setTableAllocationStatus(
        order.table_allocation_status ||
          response.data.table_allocation_status ||
          ""
      );

      setCachedCartSummary({
        items: [],
        total_items: 0,
        total_price: 0,
      } as any);

    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to process your request. Please try again."
      );
    } finally {
      setPlacingOrder(false);
    }
  };

  // COMPLETE DUMMY ONLINE PAYMENT


const completeDummyPayment = async (
  outcome: "success" | "failure"
) => {
  if (!token || !paymentSession || paymentLoading) return;

  setPaymentLoading(true);
  setError("");

  try {
    const response = await axios.post(
      `${API}/api/payu/dummy/complete`,
      {
        txnid: paymentSession.txnid,
        outcome,
      },
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );

    if (outcome === "failure" || !response.data?.success) {
      setPaymentSession(null);
      setError(
        "Dummy payment failed. Your cart has not been cleared. Please try again."
      );
      return;
    }

    const data = response.data;
    const order = data.order ?? data;

    const orderId = String(
      order.order_id ??
      order._id ??
      data.order_id ??
      data._id ??
      ""
    );

    const generatedOrderNumber = String(
      order.order_number ??
      data.order_number ??
      orderId ??
      "Confirmed"
    );

    setCreatedOrderId(orderId);
    setOrderNumber(generatedOrderNumber);

    const total = Number(
      order.total_price ??
      order.total ??
      data.total_price ??
      data.total ??
      paymentSession.amount ??
      cart.total_price
    );

    setOrderTotal(total);

    // Save the payment method before clearing paymentSession.
    setConfirmedPayment("Pay Online");
    setConfirmedDummyMethod(paymentSession.payment_method);

    setConfirmedDelivery(deliveryType);

    setConfirmedGuestCount(
      deliveryType === "dine_in"
        ? Number(numberOfPeople)
        : 0
    );

    setTableAllocationStatus(
      order.table_allocation_status ??
      data.table_allocation_status ??
      ""
    );

    setPaymentSession(null);

    setCachedCartSummary({
      items: [],
      total_items: 0,
      total_price: 0,
    } as any);

  } catch (err: any) {
    setError(
      err.response?.data?.detail ||
      err.message ||
      "Unable to complete payment. Please try again."
    );
  } finally {
    setPaymentLoading(false);
  }
};

  // DELIVERY LABEL
  const deliveryLabel = (type: DeliveryType) => {
    switch (type) {
      case "dine_in":
        return "Dine In";
      case "take_away":
        return "Take Away";
      default:
        return "Delivery";
    }
  };

  if (loading) {
    return (
      <div className="checkout-status">
        Loading checkout...
      </div>
    );
  }

  // ==========================================
  // DUMMY PAYMENT CONFIRMATION SCREEN
  // ==========================================

  if (paymentSession) {
    return (
      <main className="checkout-page">
        <section className="order-success">
          <div className="success-icon">💳</div>
          <h1>Payment Gateway</h1>
          <p>Test mode — no real money will be charged.</p>
          <div className="success-details">
            <div><span>Payment Amount</span><strong>₹{paymentSession.amount.toFixed(2)}</strong></div>
            <div><span>Payment Method</span><strong>{paymentSession.payment_method === "upi" ? "UPI" : paymentSession.payment_method === "card" ? "Debit / Credit Card" : "Net Banking"}</strong></div>
            <div><span>Transaction ID</span><strong>{paymentSession.txnid}</strong></div>
          </div>
          <p className="checkout-note">Choose a simulated result. No bank or payment details are required.</p>
          {error && <div className="checkout-error">{error}</div>}
          <button type="button" disabled={paymentLoading} onClick={() => void completeDummyPayment("success")}>
            {paymentLoading ? "Processing..." : "✓ Simulate Successful Payment"}
          </button>
          <button type="button" className="continue-shopping" disabled={paymentLoading} onClick={() => void completeDummyPayment("failure")}>
            Simulate Failed Payment
          </button>
          <button type="button" className="continue-shopping" disabled={paymentLoading} onClick={() => setPaymentSession(null)}>
            Back to Checkout
          </button>
        </section>
      </main>
    );
  }

  // ==========================================
  // ORDER SUCCESS
  // ==========================================

  if (orderNumber) {
    return (
      <main className="checkout-page">
        <section className="order-success">
          <div className="success-icon">✓</div>

          <h1>Order Placed Successfully!</h1>

          <p>
            Thank you for ordering with Smart FoodCourt.
          </p>

          <div className="success-details">
            <div>
              <span>Order Number</span>
              <strong>{orderNumber}</strong>
            </div>

            <div>
              <span>Total Amount</span>
              <strong>₹{orderTotal.toFixed(2)}</strong>
            </div>

            <div>
  <span>Payment Method</span>
  <strong>
    {confirmedPayment === "Cash on Delivery"
      ? "Cash on Delivery"
      : `Pay Online (Dummy ${
          confirmedDummyMethod === "upi"
            ? "UPI"
            : confirmedDummyMethod === "card"
              ? "Card"
              : "Net Banking"
        })`}
  </strong>
</div>

            <div>
              <span>Order Type</span>
              <strong>{deliveryLabel(confirmedDelivery)}</strong>
            </div>

            {confirmedDelivery === "delivery" && (
              <div>
                <span>Delivery Address</span>
                <strong>
                  {address.house_number}, {address.street},{" "}
                  {address.area}, {address.city}, {address.state} -{" "}
                  {address.pincode}
                </strong>
              </div>
            )}

            {confirmedDelivery === "dine_in" && (
              <>
                <div>
                  <span>Table Assignment</span>
                  <strong>
                    {tableAllocationStatus || "Pending"}
                  </strong>
                </div>

                <div>
                  <span>Number of People</span>
                  <strong>{confirmedGuestCount}</strong>
                </div>
              </>
            )}
          </div>

          <p className="checkout-note">
            {confirmedPayment === "Cash on Delivery"
              ? confirmedDelivery === "dine_in"
                ? "Please pay cash to the authorized staff. Your table will be assigned after staff confirmation."
                : "Cash on Delivery selected. Please pay when you receive your order."
              : "Your online payment was completed successfully. No real money was charged."}
          </p>

          <button onClick={() => navigate("/my-orders")}>
            View My Orders
          </button>

          <button
            className="continue-shopping"
            onClick={() => navigate("/menu")}
          >
            Continue Shopping
          </button>
        </section>
      </main>
    );
  }

  return (
    <main className="checkout-page">
      <header className="checkout-heading">
        <span>SMART FOODCOURT</span>
        <h1>Checkout</h1>
        <p>
          Select your order type, address and payment method.
        </p>
      </header>

      {error && (
        <div className="checkout-error">
          {error}
        </div>
      )}

      <div className="checkout-layout">
        <section className="checkout-left">

          {/* CUSTOMER INFORMATION */}
          <div className="checkout-card">
            <h2>Customer Information</h2>

            <div className="checkout-detail">
              <span>Customer Name</span>
              <strong>{customer?.name || "Customer"}</strong>
            </div>

            <div className="checkout-detail">
              <span>Phone Number</span>
              <strong>{customer?.phone || "Not provided"}</strong>
            </div>

            <div className="checkout-detail">
              <span>Email</span>
              <strong>{customer?.email || "Not provided"}</strong>
            </div>
          </div>

          {/* ORDER TYPE */}
          <div className="checkout-card">
            <h2>Choose Order Type</h2>

            <p className="checkout-section-description">
              How would you like to receive your order?
            </p>

            <div className="selection-grid">
              {([
                {
                  type: "dine_in",
                  icon: "🍽️",
                  title: "Dine In",
                  description: "Enjoy your meal at the restaurant",
                },
                {
                  type: "take_away",
                  icon: "🥡",
                  title: "Take Away",
                  description: "Collect your order yourself",
                },
                {
                  type: "delivery",
                  icon: "🛵",
                  title: "Delivery",
                  description: "Get food at your doorstep",
                },
              ] as const).map((option) => (
                <button
                  key={option.type}
                  type="button"
                  className={`selection-option ${
                    deliveryType === option.type ? "selected" : ""
                  }`}
                  onClick={() => {
                    setDeliveryType(option.type);
                    setError("");
                  }}
                >
                  <span className="selection-icon">
                    {option.icon}
                  </span>

                  <strong>{option.title}</strong>
                  <small>{option.description}</small>

                  <span className="selection-check">
                    {deliveryType === option.type ? "✓" : ""}
                  </span>
                </button>
              ))}
            </div>

            {/* DINE-IN PARTY SIZE */}
            {deliveryType === "dine_in" && (
              <div className="table-number-field">
                <label htmlFor="numberOfPeople">
                  How many people are coming? *
                </label>

                <input
                  id="numberOfPeople"
                  type="number"
                  min="1"
                  max="50"
                  step="1"
                  value={numberOfPeople}
                  onChange={(e) => {
                    setNumberOfPeople(e.target.value);
                    setError("");
                  }}
                  placeholder="Enter number of people"
                />

                <p>
                  Your table will be assigned by restaurant staff.
                </p>
              </div>
            )}

            {/* DELIVERY ADDRESS */}
            {deliveryType === "delivery" && (
              <div className="checkout-address">
                <h3>Delivery Address</h3>

                <p className="checkout-section-description">
                  Enter the address where you want your food delivered.
                </p>

                <div className="address-form-grid">
                  <div className="address-field">
                    <label htmlFor="houseNumber">
                      House / Flat Number *
                    </label>
                    <input
                      id="houseNumber"
                      value={address.house_number}
                      onChange={(e) =>
                        updateAddress("house_number", e.target.value)
                      }
                      placeholder="e.g. A-102"
                      disabled={addressSaved}
                    />
                  </div>

                  <div className="address-field">
                    <label htmlFor="street">Street *</label>
                    <input
                      id="street"
                      value={address.street}
                      onChange={(e) =>
                        updateAddress("street", e.target.value)
                      }
                      placeholder="Enter street"
                      disabled={addressSaved}
                    />
                  </div>

                  <div className="address-field address-full">
                    <label htmlFor="area">Area / Locality *</label>
                    <input
                      id="area"
                      value={address.area}
                      onChange={(e) =>
                        updateAddress("area", e.target.value)
                      }
                      placeholder="Enter area or locality"
                      disabled={addressSaved}
                    />
                  </div>

                  <div className="address-field address-full">
                    <label htmlFor="landmark">
                      Landmark (Optional)
                    </label>
                    <input
                      id="landmark"
                      value={address.landmark}
                      onChange={(e) =>
                        updateAddress("landmark", e.target.value)
                      }
                      placeholder="Nearby landmark"
                      disabled={addressSaved}
                    />
                  </div>

                  <div className="address-field">
                    <label htmlFor="city">City *</label>
                    <input
                      id="city"
                      value={address.city}
                      onChange={(e) =>
                        updateAddress("city", e.target.value)
                      }
                      placeholder="Enter city"
                      disabled={addressSaved}
                    />
                  </div>

                  <div className="address-field">
                    <label htmlFor="state">State *</label>
                    <input
                      id="state"
                      value={address.state}
                      onChange={(e) =>
                        updateAddress("state", e.target.value)
                      }
                      placeholder="Enter state"
                      disabled={addressSaved}
                    />
                  </div>

                  <div className="address-field address-full">
                    <label htmlFor="pincode">
                      6-Digit Pincode *
                    </label>
                    <input
                      id="pincode"
                      value={address.pincode}
                      onChange={(e) =>
                        updateAddress(
                          "pincode",
                          e.target.value.replace(/\D/g, "").slice(0, 6)
                        )
                      }
                      placeholder="Enter pincode"
                      inputMode="numeric"
                      maxLength={6}
                      disabled={addressSaved}
                    />
                  </div>
                </div>

                {addressSaved && (
                  <p className="address-saved-message">
                    ✓ Delivery address saved.
                  </p>
                )}

                <button
                  type="button"
                  className="edit-address-button"
                  onClick={() => {
                    if (addressSaved) {
                      setAddressSaved(false);
                    } else {
                      saveAddress();
                    }
                  }}
                >
                  {addressSaved ? "Edit Address" : "Save Address"}
                </button>
              </div>
            )}
          </div>

          {/* PAYMENT METHODS */}
          <div className="checkout-card">
            <h2>Choose Payment Method</h2>

            <p className="checkout-section-description">
              Select how you want to pay for your order.
            </p>

            <div className="payment-list">
              <button
                type="button"
                className={`payment-selection ${
                  paymentMethod === "Cash on Delivery" ? "selected" : ""
                }`}
                onClick={() =>
                  setPaymentMethod("Cash on Delivery")
                }
              >
                <span className="payment-icon">💵</span>

                <span className="payment-text">
                  <strong>Cash on Delivery</strong>
                  <small>
                    {deliveryType === "dine_in"
                      ? "Pay cash when you arrive at the food court"
                      : "Pay when you receive your order"}
                  </small>
                </span>

                <span className="payment-radio">
                  {paymentMethod === "Cash on Delivery" ? "✓" : ""}
                </span>
              </button>

              <button
                type="button"
                className={`payment-selection ${
                  paymentMethod === "Pay Online" ? "selected" : ""
                }`}
                onClick={() =>
                  setPaymentMethod("Pay Online")
                }
              >
                <span className="payment-icon">💳</span>

                <span className="payment-text">
                  <strong>Pay Online</strong>
                  <small>
                    Simulated online payment (test mode)
                  </small>
                </span>

                <span className="payment-radio">
                  {paymentMethod === "Pay Online" ? "✓" : ""}
                </span>
              </button>
            </div>

            {paymentMethod === "Pay Online" && (
              <div className="dummy-payment-options">
                <h3>Choose Payment Method</h3>
                <div className="payment-list">
                  {([
                    ["upi", "📱", "UPI"],
                    ["card", "💳", "Debit / Credit Card"],
                    ["net_banking", "🏦", "Net Banking"],
                  ] as const).map(([value, icon, label]) => (
                    <button
                      key={value}
                      type="button"
                      className={`payment-selection ${dummyPaymentMethod === value ? "selected" : ""}`}
                      onClick={() => setDummyPaymentMethod(value)}
                    >
                      <span className="payment-icon">{icon}</span>
                      <span className="payment-text"><strong>{label}</strong></span>
                      <span className="payment-radio">{dummyPaymentMethod === value ? "✓" : ""}</span>
                    </button>
                  ))}
                </div>
                <p className="checkout-note">Test Mode: simulated payment only. No real payment gateway is connected.</p>
              </div>
            )}
          </div>
        </section>

        {/* ORDER SUMMARY */}
        <aside className="checkout-card checkout-summary">
          <h2>Your Order</h2>

          {cart.items.map((item, index) => (
            <div
              className="checkout-food"
              key={
                item.cart_item_id ||
                `${item.food_id}-${index}`
              }
            >
              <div>
                <strong>{item.name}</strong>
                <span>Quantity: {item.quantity}</span>

                {item.customizations &&
                  item.customizations.length > 0 && (
                    <div className="checkout-customizations">
                      <strong>Customizations</strong>

                      {item.customizations.map(
                        (option, optionIndex) => (
                          <p key={optionIndex}>
                            {option.group ||
                              option.name ||
                              "Option"}: {option.option}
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
                  <div className="checkout-instructions">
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

          <div className="checkout-total-row">
            <span>Total Items</span>
            <strong>{cart.total_items}</strong>
          </div>

          <div className="checkout-total-row">
            <span>Subtotal</span>
            <strong>
              ₹{Number(cart.total_price).toFixed(2)}
            </strong>
          </div>

          <div className="checkout-grand-total">
            <span>Total Amount</span>
            <strong>
              ₹{Number(cart.total_price).toFixed(2)}
            </strong>
          </div>

          <div className="checkout-selected-details">
            <p>
              <span>Order Type</span>
              <strong>{deliveryLabel(deliveryType)}</strong>
            </p>

            <p>
              <span>Payment</span>
              <strong>{paymentMethod}</strong>
            </p>

            {deliveryType === "dine_in" && (
              <p>
                <span>Number of People</span>
                <strong>{numberOfPeople || "Not entered"}</strong>
              </p>
            )}
          </div>

          <button
            className="place-order-button"
            onClick={placeOrder}
            disabled={
              placingOrder ||
              cart.items.length === 0 ||
              (deliveryType === "dine_in" &&
                (
                  !numberOfPeople ||
                  !Number.isInteger(Number(numberOfPeople)) ||
                  Number(numberOfPeople) < 1 ||
                  Number(numberOfPeople) > 50
                )) ||
              (deliveryType === "delivery" && !addressSaved)
            }
          >
            {placingOrder
              ? "Processing..."
              : paymentMethod === "Pay Online"
                ? "Proceed to Pay"
                : "Place Order"}
          </button>

          <p className="checkout-note">
            {paymentMethod === "Pay Online"
              ? "You will continue to a simulated payment screen. No real money will be charged."
              : "Please review your order details before placing the order."}
          </p>
        </aside>
      </div>
    </main>
  );
}

export default Checkout;
