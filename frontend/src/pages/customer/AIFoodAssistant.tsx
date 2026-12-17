
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import axios from "axios";
import { useNavigate } from "react-router-dom";
import { API_URL } from "../../services/api";
import {
  enqueueCartMutation,
  setCachedCartSummary,
} from "../../services/menuPreloadQueue";
import {
  Maximize2,
  Minimize2,
  Trash2,
  ShoppingBasket,
} from "lucide-react";
import "./AIFoodAssistant.css";


interface FoodRecommendation {
  id: string;
  name: string;
  description: string;
  category: string;
  price: number | null;
  image?: string | null;
  ingredients?: string[] | string;
  food_type?: string;
  spice_level?: string;
  serving_size?: string;
  discount?: {
    enabled: boolean;
    percentage: number;
  };
  restaurant_id?: string;
  restaurant_name?: string;
  restaurant_address?: string;
}

interface Message {
  id: number;
  sender: "customer" | "assistant";
  text: string;
  orders?: CustomerOrder[];
  recommendations?: FoodRecommendation[];
}

interface ChatResponse {
  reply: string;
  recommendations: FoodRecommendation[];
  budget?: number | null;
  people_count?: number;
}

interface SpeechRecognitionAlternativeLike {
  transcript: string;
  confidence?: number;
}

interface SpeechRecognitionResultItemLike {
  isFinal?: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternativeLike;
}

interface SpeechResult {
  resultIndex?: number;
  results: ArrayLike<SpeechRecognitionResultItemLike>;
}

interface SpeechErrorEventLike {
  error?: string;
  message?: string;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives?: number;
  onstart?: (() => void) | null;
  onresult: ((event: SpeechResult) => void) | null;
  onerror: ((event?: SpeechErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort?: () => void;
}

interface SpeechWindow extends Window {
  SpeechRecognition?: new () => SpeechRecognitionLike;
  webkitSpeechRecognition?: new () => SpeechRecognitionLike;
}

interface VoiceStatus {
  type: "info" | "listening" | "error";
  text: string;
}

interface CartItem {
  cart_item_id: string;
  food_id: string;
  name: string;
  category?: string;
  image?: string | null;
  price: number;
  quantity: number;
  subtotal: number;
  customizations?: any[];
  special_instructions?: string;
}

interface CartResponse {
  items: CartItem[];
  total_items: number;
  total_price: number;
}

type DeliveryType = "dine_in" | "take_away" | "delivery";
type DummyPaymentMethod = "upi" | "card" | "net_banking";
type CheckoutPaymentType = "cod" | "dummy";

interface DummyPaymentSession {
  txnid: string;
  amount: number;
  payment_method: DummyPaymentMethod;
}

interface OrderConfirmation {
  success?: boolean;
  order_id?: string;
  order_number?: string;
  total?: number;
  message?: string;
  [key: string]: any;
}
interface CustomerOrder {
  order_id: string;
  order_number?: string;
  items?: {
    name: string;
    quantity: number;
    price?: number;
    subtotal?: number;
  }[];
  total_price?: number;
  total_items?: number;
  order_status?: string;
  payment_status?: string;
  payment_method?: string;
  delivery_type?: string;
  restaurant_name?: string;
  restaurant_orders?: {
    restaurant_name?: string;
    order_status?: string;
  }[];
  restaurant_statuses?: Record<string, string>;
  created_at?: string;
}

const AI_CHAT_URL = `${API_URL}/api/ai-assistant/chat`;
const CART_ITEMS_URL = `${API_URL}/api/cart/items`;
const AVATAR_SPEAK_URL = `${API_URL}/api/ai-assistant/avatar/speak`;
const AVATAR_STATUS_URL = `${API_URL}/api/ai-assistant/avatar/tts-status`;

const STORAGE_KEY = "smartfoodcourt_ai_chat";

const QUICK_PROMPTS = [
  "We are 3 people. Suggest dinner",
  "We are 2 adults and one 7-year-old child",
  "Suggest something for my baby",
  "Suggest mild food for my child",
  "Suggest a meal for 4 people under 600",
  "We want to share food between 3 people",
  "Suggest a birthday celebration meal",
  "Healthy food",
  "Popular desserts",
  "Cold drinks",
];

const INITIAL_MESSAGE: Message = {
  id: 1,
  sender: "assistant",
  text: "Hello! Welcome to Smart FoodCourt. I'm your AI food assistant. Tell me what you would like to eat!",
};

function AIFoodAssistant() {
  const [isOpen, setIsOpen] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [message, setMessage] = useState("");

  const [cartItems, setCartItems] = useState<CartItem[]>([]);
  const [cartTotal, setCartTotal] = useState(0);
  const [cartVisible, setCartVisible] = useState(false);
  const [checkoutVisible, setCheckoutVisible] = useState(false);
  const [checkoutLoading, setCheckoutLoading] = useState(false);
  const [paymentLoading, setPaymentLoading] = useState(false);

  const [deliveryType, setDeliveryType] =
    useState<DeliveryType>("take_away");

  const [guestCount, setGuestCount] = useState(1);

  const [checkoutPaymentType, setCheckoutPaymentType] =
    useState<CheckoutPaymentType>("cod");

  const [paymentMethod, setPaymentMethod] =
    useState<DummyPaymentMethod>("upi");

  const [paymentSession, setPaymentSession] =
    useState<DummyPaymentSession | null>(null);

  const [deliveryAddress, setDeliveryAddress] = useState({
    house_number: "",
    street: "",
    area: "",
    landmark: "",
    city: "",
    state: "",
    pincode: "",
  });

  const [orderConfirmation, setOrderConfirmation] =
    useState<OrderConfirmation | null>(null);

  const [isListening, setIsListening] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [queuedCount, setQueuedCount] = useState(0);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus | null>(null);
  const [cartLoading, setCartLoading] = useState(false);
  const [cartUpdating, setCartUpdating] = useState(false);
  const [addingFoodId, setAddingFoodId] = useState<string | null>(null);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [messages, setMessages] = useState<Message[]>([INITIAL_MESSAGE]);
  const messagesRef = useRef<Message[]>([INITIAL_MESSAGE]);

useEffect(() => {
  messagesRef.current = messages;
}, [messages]);

  const navigate = useNavigate();

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const listeningBaseTextRef = useRef("");
  const hadSpeechResultRef = useRef(false);
  const langFallbackQueueRef = useRef<string[]>([]);
  const retriedNoSpeechRef = useRef(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const requestControllerRef = useRef<AbortController | null>(null);
  const generationRef = useRef(0);
  const chatQueueRef = useRef<string[]>([]);
  const processingChatQueueRef = useRef(false);
  const speechQueueRef = useRef<string[]>([]);
  const processingSpeechQueueRef = useRef(false);
  const ttsServerAvailableRef = useRef<boolean | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const getAuthHeaders = () => {
    const token = localStorage.getItem("customer_token");

    return {
      Authorization: `Bearer ${token}`,
    };
  };

  const requireLogin = () => {
    const token = localStorage.getItem("customer_token");

    if (!token) {
      alert("Please login first.");
      navigate("/login");
      return false;
    }

    return true;
  };

  // --------------------------------------------------
  // LOAD CHAT HISTORY
  // --------------------------------------------------

  useEffect(() => {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY);

      if (saved) {
        const parsed = JSON.parse(saved);

        if (Array.isArray(parsed) && parsed.length > 0) {
          setMessages(parsed);
        }
      }
    } catch (error) {
      console.error("Unable to load AI chat history:", error);
    } finally {
      setHistoryLoaded(true);
    }
  }, []);

  useEffect(() => {
    if (!historyLoaded) return;

    try {
      const safeMessages = messages.map((item) => ({
        ...item,
        recommendations: item.recommendations?.map((food) => ({
          ...food,
          image: food.image?.startsWith("data:") ? null : food.image,
        })),
      }));

      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(safeMessages));
    } catch (error) {
      console.error("Unable to save AI chat history:", error);
    }
  }, [messages, historyLoaded]);

  // --------------------------------------------------
  // STOP AUDIO
  // --------------------------------------------------

  const stopAudio = () => {
    speechQueueRef.current = [];
    processingSpeechQueueRef.current = false;

    window.speechSynthesis?.cancel();

    if (audioRef.current) {
      audioRef.current.pause();
      URL.revokeObjectURL(audioRef.current.src);
      audioRef.current = null;
    }

    setIsSpeaking(false);
  };

  // --------------------------------------------------
  // STOP AI RESPONSE
  // --------------------------------------------------

  const stopAIResponse = () => {
    generationRef.current += 1;

    chatQueueRef.current = [];
    setQueuedCount(0);
    processingChatQueueRef.current = false;

    requestControllerRef.current?.abort();
    requestControllerRef.current = null;

    stopAudio();
    setIsLoading(false);
  };

  // --------------------------------------------------
  // CLEAR CHAT
  // --------------------------------------------------

  const clearChat = () => {
  stopAIResponse();

  recognitionRef.current?.stop();
  recognitionRef.current = null;

  setIsListening(false);

  const initialMessage = {
    ...INITIAL_MESSAGE,
    id: Date.now(),
  };

  messagesRef.current = [initialMessage];
  setMessages([initialMessage]);

  setMessage("");
  setVoiceStatus(null);

  sessionStorage.removeItem(STORAGE_KEY);
};

  // --------------------------------------------------
  // BROWSER TEXT TO SPEECH
  // --------------------------------------------------

  const speakWithBrowserSynthesis = (text: string): Promise<void> =>
    new Promise((resolve) => {
      if (!("speechSynthesis" in window)) {
        resolve();
        return;
      }

      try {
        window.speechSynthesis.cancel();

        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = navigator.language || "en-IN";
        utterance.rate = 1;

        utterance.onstart = () => setIsSpeaking(true);
        utterance.onend = () => resolve();
        utterance.onerror = () => resolve();

        window.speechSynthesis.speak(utterance);
      } catch {
        resolve();
      }
    });

  // --------------------------------------------------
  // SERVER TEXT TO SPEECH
  // --------------------------------------------------

  const playServerTtsAudio = async (text: string): Promise<boolean> => {
    if (ttsServerAvailableRef.current === false) {
      return false;
    }

    try {
      if (ttsServerAvailableRef.current === null) {
        const statusResp = await axios.get<{ available: boolean }>(
          AVATAR_STATUS_URL,
          { timeout: 5000 }
        );

        ttsServerAvailableRef.current = Boolean(
          statusResp.data?.available
        );

        if (!ttsServerAvailableRef.current) return false;
      }

      const response = await axios.post(
        AVATAR_SPEAK_URL,
        { text },
        {
          responseType: "blob",
          timeout: 15000,
        }
      );

      const audioUrl = URL.createObjectURL(response.data);
      const audio = new Audio(audioUrl);

      audioRef.current = audio;

      await new Promise<void>((resolve) => {
        const cleanup = () => {
          if (audioRef.current === audio) {
            audioRef.current = null;
          }

          URL.revokeObjectURL(audioUrl);
          resolve();
        };

        audio.onended = cleanup;
        audio.onerror = cleanup;

        void audio.play().catch(cleanup);
      });

      return true;
    } catch {
      ttsServerAvailableRef.current = false;
      return false;
    }
  };

  // --------------------------------------------------
  // SPEECH QUEUE
  // --------------------------------------------------

  const processSpeechQueue = async () => {
    if (processingSpeechQueueRef.current) return;

    processingSpeechQueueRef.current = true;

    try {
      while (
        speechQueueRef.current.length > 0 &&
        voiceEnabled
      ) {
        const nextText = speechQueueRef.current.shift();

        if (!nextText) continue;

        setIsSpeaking(true);

        const playedServer = await playServerTtsAudio(nextText);

        if (!playedServer && voiceEnabled) {
          await speakWithBrowserSynthesis(nextText);
        }
      }
    } finally {
      processingSpeechQueueRef.current = false;
      setIsSpeaking(false);
    }
  };

  const speakResponse = (text: string) => {
    if (!voiceEnabled || !text.trim()) return;

    speechQueueRef.current.push(text);
    void processSpeechQueue();
  };

  // --------------------------------------------------
  // LOAD CART
  // --------------------------------------------------

  const loadCart = async (): Promise<CartResponse | null> => {
  if (!requireLogin()) return null;

  try {
    const response = await axios.get<CartResponse>(
      `${API_URL}/api/cart/?lite=true&include_images=true`,
      {
        headers: getAuthHeaders(),
      }
    );

    const data = response.data || {};
    const items = Array.isArray(data.items) ? data.items : [];

    const totalItems = Number(data.total_items || 0);
    const totalPrice = Number(data.total_price || 0);

    setCartItems(items);
    setCartTotal(totalPrice);

    setCachedCartSummary({
      items: items.map((item) => ({
        ...item,
        category: item.category ?? "",
        image: item.image ?? undefined,
      })),
      total_items: totalItems,
      total_price: totalPrice,
    });

    return {
      items,
      total_items: totalItems,
      total_price: totalPrice,
    };
  } catch (error) {
    console.error("Load cart error:", error);

    alert(
      axios.isAxiosError(error)
        ? error.response?.data?.detail || "Unable to load cart."
        : "Unable to load cart."
    );

    return null;
  }
};

  // --------------------------------------------------
  // ADD FOOD TO CART
  // --------------------------------------------------

  const addToCart = async (food: FoodRecommendation) => {
    if (!requireLogin()) return;
    if (addingFoodId) return;

    setAddingFoodId(food.id);

    try {
      const response = await enqueueCartMutation(() =>
        axios.post(
          `${CART_ITEMS_URL}?lite=true`,
          {
            food_id: food.id,
            quantity: 1,
          },
          {
            headers: getAuthHeaders(),
          }
        )
      );

      if (response.data?.items) {
        setCachedCartSummary(response.data);
      }

      await loadCart();

      alert(`${food.name} added to cart successfully!`);
    } catch (error: unknown) {
      alert(
        axios.isAxiosError(error)
          ? error.response?.data?.detail ||
              "Unable to add item to cart. Please try again."
          : "Unable to add item to cart. Please try again."
      );
    } finally {
      setAddingFoodId(null);
    }
  };

  // --------------------------------------------------
  // ADD ALL RECOMMENDATIONS TO CART
  // --------------------------------------------------

  const addAllToCart = async (foods: FoodRecommendation[]) => {
    if (!requireLogin()) return;
    if (!foods.length || cartLoading) return;

    setCartLoading(true);

    let successCount = 0;
    let failedCount = 0;

    try {
      for (const food of foods) {
        try {
          const response = await enqueueCartMutation(() =>
            axios.post(
              `${CART_ITEMS_URL}?lite=true`,
              {
                food_id: food.id,
                quantity: 1,
              },
              {
                headers: getAuthHeaders(),
              }
            )
          );

          if (response.data?.items) {
            setCachedCartSummary(response.data);
          }

          successCount++;
        } catch {
          failedCount++;
        }
      }

      await loadCart();

      alert(
        `${successCount} item(s) added successfully.` +
          (failedCount
            ? ` ${failedCount} item(s) could not be added.`
            : "")
      );
    } finally {
      setCartLoading(false);
    }
  };

  // --------------------------------------------------
  // CHANGE CART QUANTITY
  // --------------------------------------------------

  const changeCartQuantity = async (
    item: CartItem,
    quantity: number
  ) => {
    if (quantity < 1 || quantity > 99 || cartUpdating) return;
    if (!requireLogin()) return;

    setCartUpdating(true);

    try {
      await axios.patch(
        `${API_URL}/api/cart/items/${item.cart_item_id}?quantity=${quantity}`,
        {},
        {
          headers: getAuthHeaders(),
        }
      );

      await loadCart();
    } catch (error) {
      alert(
        axios.isAxiosError(error)
          ? error.response?.data?.detail || "Unable to update quantity."
          : "Unable to update quantity."
      );
    } finally {
      setCartUpdating(false);
    }
  };

  // --------------------------------------------------
  // REMOVE CART ITEM
  // --------------------------------------------------

  const removeCartItem = async (item: CartItem) => {
    if (cartUpdating) return;
    if (!requireLogin()) return;

    setCartUpdating(true);

    try {
      await axios.delete(
        `${API_URL}/api/cart/items/${item.cart_item_id}`,
        {
          headers: getAuthHeaders(),
        }
      );

      await loadCart();
    } catch (error) {
      alert(
        axios.isAxiosError(error)
          ? error.response?.data?.detail || "Unable to remove item."
          : "Unable to remove item."
      );
    } finally {
      setCartUpdating(false);
    }
  };

  // --------------------------------------------------
  // OPEN CART
  // --------------------------------------------------

  const openCart = async () => {
    if (!requireLogin()) return;

    setCheckoutVisible(false);
    setPaymentSession(null);
    setCartVisible(true);

    await loadCart();
  };

  // --------------------------------------------------
  // START CHECKOUT
  // --------------------------------------------------

  const openCheckout = async () => {
    if (!requireLogin()) return;

    const cart = await loadCart();

    if (!cart) return;

    if (cart.items.length === 0) {
      alert("Your cart is empty. Add some food before checkout.");
      setCartVisible(true);
      setCheckoutVisible(false);
      return;
    }

    setCartVisible(false);
    setCheckoutVisible(true);
    setPaymentSession(null);
    setOrderConfirmation(null);
    setCheckoutPaymentType("cod");
  };

  // --------------------------------------------------
  // VALIDATE CHECKOUT
  // --------------------------------------------------

  const validateCheckout = (): boolean => {
    if (cartItems.length === 0) {
      alert("Your cart is empty.");
      return false;
    }

    if (deliveryType === "dine_in") {
      if (guestCount < 1 || guestCount > 50) {
        alert("Please enter a valid guest count.");
        return false;
      }
    }

    if (deliveryType === "delivery") {
      if (
        !deliveryAddress.house_number.trim() ||
        !deliveryAddress.street.trim() ||
        !deliveryAddress.area.trim() ||
        !deliveryAddress.city.trim() ||
        !deliveryAddress.state.trim() ||
        !/^\d{6}$/.test(deliveryAddress.pincode)
      ) {
        alert(
          "Please complete your delivery address and enter a valid 6-digit pincode."
        );
        return false;
      }
    }

    return true;
  };

  const getOrderPayload = () => ({
    delivery_type: deliveryType,
    ...(deliveryType === "dine_in"
      ? { guest_count: guestCount }
      : {}),
    ...(deliveryType === "delivery"
      ? { delivery_address: deliveryAddress }
      : {}),
  });

  // --------------------------------------------------
  // FINISH ORDER AFTER SUCCESS
  // --------------------------------------------------

  const finishSuccessfulOrder = (
    data: OrderConfirmation,
    paymentDescription: string
  ) => {
    setOrderConfirmation(data);
    setPaymentSession(null);
    setCheckoutVisible(false);
    setCartVisible(false);

    setCartItems([]);
    setCartTotal(0);

    setCachedCartSummary({
      items: [],
      total_items: 0,
      total_price: 0,
    });

    const orderNumber =
      data.order_number || data.order_id || "Confirmed";

    const total = Number(data.total ?? cartTotal);

    setMessages((previous) => [
      ...previous,
      {
        id: Date.now(),
        sender: "assistant",
        text:
          `🎉 Your order has been confirmed!\n\n` +
          `Order Number: ${orderNumber}\n` +
          `Total: ₹${total.toFixed(2)}\n` +
          `Payment: ${paymentDescription}\n\n` +
          `Thank you for ordering with Smart FoodCourt!`,
      },
    ]);
  };

  // --------------------------------------------------
  // CASH ON DELIVERY
  // --------------------------------------------------

  const placeCashOnDeliveryOrder = async () => {
    if (!requireLogin()) return;
    if (!validateCheckout()) return;

    setCheckoutLoading(true);

    try {
      const response = await axios.post(
        `${API_URL}/api/orders/place`,
        {
          payment_method: "Cash on Delivery",
          ...getOrderPayload(),
        },
        {
          headers: getAuthHeaders(),
        }
      );

      if (response.data?.success === false) {
        throw new Error(
          response.data?.detail || "Unable to place your order."
        );
      }

      finishSuccessfulOrder(
        response.data,
        "Cash on Delivery"
      );
    } catch (error: unknown) {
      const errorMessage = axios.isAxiosError(error)
        ? error.response?.data?.detail ||
          error.response?.data?.message ||
          "Unable to place your COD order."
        : error instanceof Error
          ? error.message
          : "Unable to place your COD order.";

      alert(errorMessage);
    } finally {
      setCheckoutLoading(false);
    }
  };

  // --------------------------------------------------
  // START DUMMY PAYMENT
  // --------------------------------------------------

  const startDummyPayment = async () => {
    if (!requireLogin()) return;
    if (!validateCheckout()) return;

    setCheckoutLoading(true);

    try {
      const response = await axios.post(
        `${API_URL}/api/payu/initiate`,
        {
          ...getOrderPayload(),
          payment_method: paymentMethod,
        },
        {
          headers: getAuthHeaders(),
        }
      );

      if (!response.data?.success || !response.data?.txnid) {
        throw new Error(
          response.data?.detail || "Unable to start dummy payment."
        );
      }

      setPaymentSession({
        txnid: response.data.txnid,
        amount: Number(response.data.amount || cartTotal),
        payment_method: paymentMethod,
      });
    } catch (error: unknown) {
      alert(
        axios.isAxiosError(error)
          ? error.response?.data?.detail ||
              "Unable to start checkout."
          : error instanceof Error
            ? error.message
            : "Unable to start checkout."
      );
    } finally {
      setCheckoutLoading(false);
    }
  };

  // --------------------------------------------------
  // COMPLETE DUMMY PAYMENT
  // --------------------------------------------------

  const completeDummyPayment = async (
    outcome: "success" | "failure"
  ) => {
    if (!requireLogin() || !paymentSession) return;

    setPaymentLoading(true);

    try {
      const response = await axios.post(
        `${API_URL}/api/payu/dummy/complete`,
        {
          txnid: paymentSession.txnid,
          outcome,
        },
        {
          headers: getAuthHeaders(),
        }
      );

      if (outcome === "failure" || !response.data?.success) {
        setPaymentSession(null);

        setMessages((previous) => [
          ...previous,
          {
            id: Date.now(),
            sender: "assistant",
            text:
              "❌ Dummy payment failed. Your cart has not been cleared. You can try checkout again.",
          },
        ]);

        await loadCart();
        return;
      }

      const methodName =
        paymentSession.payment_method === "upi"
          ? "Dummy UPI"
          : paymentSession.payment_method === "card"
            ? "Dummy Debit / Credit Card"
            : "Dummy Net Banking";

      finishSuccessfulOrder(response.data, methodName);
    } catch (error: unknown) {
      alert(
        axios.isAxiosError(error)
          ? error.response?.data?.detail ||
              "Unable to complete dummy payment."
          : "Unable to complete dummy payment."
      );
    } finally {
      setPaymentLoading(false);
    }
  };

  // --------------------------------------------------
  // SMART CART COMMANDS
  // --------------------------------------------------
  
  // --------------------------------------------------
// FOOD HISTORY AND ORDER TRACKING
// --------------------------------------------------

const handleOrderCommand = async (
  text: string
): Promise<boolean> => {
  const normalized = text.toLowerCase().trim();

  const isHistory =
    /\b(food history|order history|previous orders|past orders|what did i order|show my orders|show history|last order|recent order|my last order|history about my last order)\b/i.test(normalized);

  const isTracking =
    /\b(track|tracking|where is|status of|check status)\b/.test(normalized) &&
    /\b(order|delivery|food)\b/.test(normalized);

  const isMostCostly =
    /\b(most costly|most expensive|highest amount|highest cost)\b/i.test(normalized);

  const isLeastCostly =
    /\b(least costly|least expensive|cheapest|lowest amount|lowest cost)\b/i.test(normalized);

  if (!isHistory && !isTracking && !isMostCostly && !isLeastCostly) {
    return false;
  }

  if (!requireLogin()) return true;

  try {
    const response = await axios.get(
      `${API_URL}/api/orders/my-orders`,
      { headers: getAuthHeaders() }
    );

    const orders: CustomerOrder[] = Array.isArray(response.data?.orders)
      ? response.data.orders
      : [];

    if (orders.length === 0) {
      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text: "You don't have any previous orders yet. Place your first order and I'll show it here!",
        },
      ]);
      return true;
    }

    if (isMostCostly || isLeastCostly) {
      const selectedOrder = [...orders].sort((a, b) =>
        isMostCostly
          ? Number(b.total_price || 0) - Number(a.total_price || 0)
          : Number(a.total_price || 0) - Number(b.total_price || 0)
      )[0];

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text: isMostCostly
            ? "💰 Here is your most costly order:"
            : "💸 Here is your least costly order:",
          orders: [selectedOrder],
        },
      ]);
      return true;
    }

    const isLastOrder =
      /\b(last order|latest order|most recent order|recent order)\b/i.test(normalized);

    if (isLastOrder) {
      const lastOrder = [...orders].sort(
        (a, b) =>
          new Date(b.created_at || 0).getTime() -
          new Date(a.created_at || 0).getTime()
      )[0];

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text: "📜 Here are the details of your last order:",
          orders: [lastOrder],
        },
      ]);
      return true;
    }

    if (isTracking) {
      const requestedOrderNumber = normalized.match(/sfc-[a-z0-9]+/i)?.[0];

      const selectedOrder = requestedOrderNumber
        ? orders.find(
            (order) =>
              order.order_number?.toLowerCase() ===
              requestedOrderNumber.toLowerCase()
          )
        : orders.find(
            (order) =>
              !["delivered", "completed", "cancelled", "rejected"].includes(
                (order.order_status || "").toLowerCase()
              )
          ) || orders[0];

      if (!selectedOrder) {
        setMessages((previous) => [
          ...previous,
          {
            id: Date.now(),
            sender: "assistant",
            text: "I couldn't find that order. Please check your order number.",
          },
        ]);
        return true;
      }

      const detailResponse = await axios.get(
        `${API_URL}/api/orders/${selectedOrder.order_id}`,
        { headers: getAuthHeaders() }
      );

      const latestOrder: CustomerOrder =
        detailResponse.data?.order || selectedOrder;

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text:
            `📦 Here is your order tracking information:\n\n` +
            `Order: ${latestOrder.order_number || latestOrder.order_id}\n` +
            `Status: ${latestOrder.order_status || "Pending"}\n` +
            `Payment: ${latestOrder.payment_status || "Pending"}\n` +
            `Restaurant: ${latestOrder.restaurant_name || "Multiple Restaurants"}\n\n` +
            `I'll show the order details below.`,
          orders: [latestOrder],
        },
      ]);
    } else {
      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text: `📜 You have placed ${orders.length} order(s). Here is your food history:`,
          orders: orders.slice(0, 10),
        },
      ]);
    }
  } catch (error) {
    console.error("Order history/tracking error:", error);

    setMessages((previous) => [
      ...previous,
      {
        id: Date.now(),
        sender: "assistant",
        text: axios.isAxiosError(error)
          ? error.response?.data?.detail || "Unable to load your orders. Please try again."
          : "Unable to load your orders. Please try again.",
      },
    ]);
  }

  return true;
};


  const handleCartCommand = async (
    text: string
  ): Promise<boolean> => {
    const normalized = text.toLowerCase().trim();

    if (
      /\b(show|view|display|check|open)\b.*\bcart\b/.test(normalized) ||
      normalized === "cart" ||
      normalized === "show my cart"
    ) {
      await openCart();
      return true;
    }

    if (
      /\b(proceed|go|continue|move|start)\b.*\b(checkout|payment)\b/.test(
        normalized
      ) ||
      normalized.includes("checkout")
    ) {
      await openCheckout();
      return true;
    }

    return false;
  };

  // --------------------------------------------------
  // ADD FOOD BY NAME AND QUANTITY
  // --------------------------------------------------

  const handleAddFoodCommand = async (
    text: string,
    previousMessages: Message[]
  ): Promise<boolean> => {
    const normalizedText = text.trim().toLowerCase();

    if (
      /\badd\s+all\b/.test(normalizedText) &&
      /\b(recommended|recommendations|items|foods)\b/.test(normalizedText)
    ) {
      const recommendedFoods = previousMessages.flatMap(
        (item) => item.recommendations || []
      );

      const uniqueFoods = Array.from(
        new Map(
          recommendedFoods.map((food) => [food.id, food])
        ).values()
      );

      if (uniqueFoods.length > 0) {
        await addAllToCart(uniqueFoods);
      } else {
        setMessages((previous) => [
          ...previous,
          {
            id: Date.now(),
            sender: "assistant",
            text:
              "There are no recommended foods to add yet. Please ask me for food recommendations first.",
          },
        ]);
      }

      return true;
    }

    const match = text.match(
      /^\s*add\s+(?:(\d+|one|two|three|four|five)\s+)?(.+?)(?:\s+(?:to|in)\s+(?:my\s+)?cart)?[.!]?\s*$/i
    );

    if (!match) return false;

    const quantityWords: Record<string, number> = {
      one: 1,
      two: 2,
      three: 3,
      four: 4,
      five: 5,
    };

    const quantityInput = (match[1] || "").toLowerCase();

    const quantity = Math.min(
      20,
      Math.max(
        1,
        quantityWords[quantityInput] || Number(quantityInput) || 1
      )
    );

    const requestedName = match[2]
      .replace(/\b(my|please|the)\b/gi, "")
      .trim()
      .toLowerCase();

    const normalizeFoodName = (value: string) =>
  value
    .toLowerCase()
    .replace(/[^\w\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

const normalizedRequestedName =
  normalizeFoodName(requestedName);  

    if (
      !requestedName ||
      /^(all|all recommended|all recommendations|all items|everything)$/.test(
        requestedName
      )
    ) {
      return false;
    }

    if (!requireLogin()) return true;

    const recommendedFoods = previousMessages.flatMap(
      (item) => item.recommendations || []
    );

    const uniqueRecommendedFoods = Array.from(
      new Map(
        recommendedFoods.map((food) => [food.id, food])
      ).values()
    );

    let food = uniqueRecommendedFoods.find(
  (item) =>
    normalizeFoodName(item.name) === normalizedRequestedName
);

if (!food) {
  food = uniqueRecommendedFoods.find((item) => {
    const normalizedFoodName = normalizeFoodName(item.name);

    return (
      normalizedFoodName.includes(normalizedRequestedName) ||
      normalizedRequestedName.includes(normalizedFoodName)
    );
  });
}
    if (!food) {
      try {
        const menuResponse = await axios.get<unknown>(
          `${API_URL}/api/foods/?lite=true`,
          { timeout: 15000 }
        );

        const responseData = menuResponse.data as
          | Record<string, unknown>
          | unknown[];

        let menuItems: unknown[] = [];

        if (Array.isArray(responseData)) {
          menuItems = responseData;
        } else if (
          responseData &&
          typeof responseData === "object"
        ) {
          const data = responseData as Record<string, unknown>;

          if (Array.isArray(data.foods)) {
            menuItems = data.foods;
          } else if (Array.isArray(data.data)) {
            menuItems = data.data;
          } else if (Array.isArray(data.items)) {
            menuItems = data.items;
          }
        }

        const normalizedFoods: FoodRecommendation[] = menuItems
          .filter(
            (item): item is Record<string, unknown> =>
              Boolean(item) && typeof item === "object"
          )
          .map((item) => ({
            id: String(
              item.id ?? item._id ?? item.food_id ?? ""
            ),
            name: String(
              item.name ?? item.food_name ?? item.foodName ?? ""
            ),
            description: String(item.description ?? ""),
            category: String(item.category ?? "Food"),
            price:
              item.price === null || item.price === undefined
                ? null
                : Number(item.price),
            image:
              typeof item.image === "string"
                ? item.image
                : typeof item.image_url === "string"
                  ? item.image_url
                  : null,
            ingredients: item.ingredients as
              | string[]
              | string
              | undefined,
            food_type: String(item.food_type ?? ""),
            spice_level: String(item.spice_level ?? ""),
            serving_size: String(item.serving_size ?? ""),
            restaurant_id: String(item.restaurant_id ?? ""),
            restaurant_name: String(item.restaurant_name ?? ""),
          }))
          .filter((item) => item.id && item.name);

        food = normalizedFoods.find(
  (item) =>
    normalizeFoodName(item.name) === normalizedRequestedName
);

if (!food) {
  food = normalizedFoods.find((item) => {
    const normalizedFoodName = normalizeFoodName(item.name);

    return (
      normalizedFoodName.includes(normalizedRequestedName) ||
      normalizedRequestedName.includes(normalizedFoodName)
    );
  });
} 
        if (!food) {
          food = normalizedFoods.find(
            (item) =>
              item.name.trim().toLowerCase().includes(requestedName) ||
              requestedName.includes(item.name.trim().toLowerCase())
          );
        }
      } catch (error) {
        console.error("Food menu search error:", error);

        setMessages((previous) => [
          ...previous,
          {
            id: Date.now(),
            sender: "assistant",
            text:
              "I couldn't search the food menu right now. Please try again.",
          },
        ]);

        return true;
      }
    }

    if (!food) {
      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text:
            `Sorry, I couldn't find "${requestedName}" in the available menu. Please check the food name and try again.`,
        },
      ]);

      return true;
    }

    try {
      setAddingFoodId(food.id);

      const response = await enqueueCartMutation(() =>
        axios.post(
          `${CART_ITEMS_URL}?lite=true`,
          {
            food_id: food!.id,
            quantity,
          },
          {
            headers: getAuthHeaders(),
          }
        )
      );

      if (response.data?.items) {
        setCachedCartSummary(response.data);
      }

      await loadCart();

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text: `Successfully added ${quantity} × ${food!.name} to your cart!`,
        },
      ]);
    } catch (error: unknown) {
      const errorMessage = axios.isAxiosError(error)
        ? error.response?.data?.detail ||
          "Unable to add this food to your cart."
        : "Unable to add this food to your cart.";

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now(),
          sender: "assistant",
          text: errorMessage,
        },
      ]);
    } finally {
      setAddingFoodId(null);
    }

    return true;
  };

  // --------------------------------------------------
  // AUTO SCROLL
  // --------------------------------------------------

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, isLoading]);

  // --------------------------------------------------
  // CLEANUP
  // --------------------------------------------------

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
      window.speechSynthesis?.cancel();
      requestControllerRef.current?.abort();

      if (audioRef.current) {
        audioRef.current.pause();
        URL.revokeObjectURL(audioRef.current.src);
        audioRef.current = null;
      }
    };
  }, []);

  // --------------------------------------------------
  // PROCESS CHAT QUEUE
  // --------------------------------------------------

  const processChatQueue = async () => {
    if (processingChatQueueRef.current) return;

    processingChatQueueRef.current = true;
    const activeGeneration = generationRef.current;

    try {
      while (
        chatQueueRef.current.length > 0 &&
        activeGeneration === generationRef.current
      ) {
        const text = chatQueueRef.current.shift()!;

        setQueuedCount(chatQueueRef.current.length);

        const handledOrders = await handleOrderCommand(text);

if (handledOrders) continue;

const handled = await handleCartCommand(text);

if (handled) continue;

        const handledAdd = await handleAddFoodCommand(
  text,
  messagesRef.current
);

        if (handledAdd) continue;

        setIsLoading(true);

        const controller = new AbortController();
        requestControllerRef.current = controller;

        try {
          const response = await axios.post<ChatResponse>(
            AI_CHAT_URL,
            { message: text },
            {
              headers: {
                "Content-Type": "application/json",
              },
              timeout: 45000,
              signal: controller.signal,
            }
          );

          if (activeGeneration !== generationRef.current) break;

          const data = response.data;

          setMessages((previous) => [
            ...previous,
            {
              id: Date.now() + Math.floor(Math.random() * 1000),
              sender: "assistant",
              text: data.reply,
              recommendations: data.recommendations || [],
            },
          ]);

          speakResponse(data.reply);
        } catch (error: unknown) {
          if (
            axios.isCancel(error) ||
            activeGeneration !== generationRef.current
          ) {
            break;
          }

          console.error("AI Assistant Error:", error);

          let errorMessage =
            "Sorry, I couldn't connect to the AI assistant. Please try again.";

          if (axios.isAxiosError(error)) {
            if (error.response?.data?.detail) {
              errorMessage = error.response.data.detail;
            } else if (error.code === "ECONNABORTED") {
              errorMessage =
                "The AI is taking too long to respond. Please try again.";
            } else if (!error.response) {
              errorMessage =
                "Cannot connect to the backend. Please check whether FastAPI is running.";
            }
          }

          setMessages((previous) => [
            ...previous,
            {
              id: Date.now() + Math.floor(Math.random() * 1000),
              sender: "assistant",
              text: errorMessage,
            },
          ]);
        } finally {
          if (requestControllerRef.current === controller) {
            requestControllerRef.current = null;
          }
        }
      }
    } finally {
      processingChatQueueRef.current = false;
      setQueuedCount(chatQueueRef.current.length);

      if (chatQueueRef.current.length === 0) {
        setIsLoading(false);
      }

      if (
        chatQueueRef.current.length > 0 &&
        activeGeneration === generationRef.current
      ) {
        void processChatQueue();
      }
    }
  };

  // --------------------------------------------------
  // SEND MESSAGE
  // --------------------------------------------------

  const enqueueMessage = (overrideText?: string) => {
    const text = (overrideText ?? message).trim();

    if (!text) return;

    setVoiceStatus(null);

    setMessages((previous) => [
      ...previous,
      {
        id: Date.now() + Math.floor(Math.random() * 1000),
        sender: "customer",
        text,
      },
    ]);

    if (overrideText === undefined) {
      setMessage("");
    }

    chatQueueRef.current.push(text);
    setQueuedCount(chatQueueRef.current.length);

    void processChatQueue();
  };

  // --------------------------------------------------
  // VOICE ERROR MESSAGES
  // --------------------------------------------------

  const mapSpeechErrorMessage = (errorCode?: string): string => {
    switch (errorCode) {
      case "no-speech":
        return "No speech detected. Speak clearly near your mic and tap the mic to retry.";
      case "audio-capture":
        return "No microphone was found or it is busy in another app. Check your microphone.";
      case "not-allowed":
      case "service-not-allowed":
        return "Microphone permission was denied. Allow microphone access in browser settings.";
      case "network":
        return "Browser speech service is unavailable. Please type your request.";
      case "language-not-supported":
        return "Selected speech language is unavailable. Please type your request.";
      default:
        return errorCode
          ? `Voice input stopped (${errorCode}). Please try again.`
          : "Could not recognize your speech. Please try again.";
    }
  };

  // --------------------------------------------------
  // START VOICE RECOGNITION ATTEMPT
  // --------------------------------------------------

  const launchRecognitionAttempt = (
    SpeechRecognitionCtor: new () => SpeechRecognitionLike,
    lang: string
  ) => {
    const recognition = new SpeechRecognitionCtor();

    recognition.lang = lang;
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 3;

    hadSpeechResultRef.current = false;

    let retryingWithFallback = false;

    recognition.onstart = () => {
      setIsListening(true);
      setVoiceStatus({
        type: "listening",
        text: `Listening (${lang})... speak your food request`,
      });
    };

    recognition.onresult = (event) => {
      let combinedTranscript = "";
      let hasFinalResult = false;

      for (let i = 0; i < event.results.length; i++) {
        const resultItem = event.results[i];
        const part = resultItem?.[0]?.transcript?.trim();

        if (part) {
          combinedTranscript = combinedTranscript
            ? `${combinedTranscript} ${part}`
            : part;
        }

        if (resultItem?.isFinal) {
          hasFinalResult = true;
        }
      }

      if (!combinedTranscript) return;

      hadSpeechResultRef.current = true;

      const prefix = listeningBaseTextRef.current;

      setMessage(
        prefix
          ? `${prefix} ${combinedTranscript}`
          : combinedTranscript
      );

      if (hasFinalResult) {
        setVoiceStatus({
          type: "info",
          text: "Voice captured! Tap Send or edit your request.",
        });
      }
    };

    recognition.onerror = (event) => {
      const errorCode = event?.error;

      if (errorCode === "aborted") {
        setIsListening(false);
        recognitionRef.current = null;
        return;
      }

      if (
        errorCode === "language-not-supported" &&
        langFallbackQueueRef.current.length > 0
      ) {
        const nextLang = langFallbackQueueRef.current.shift()!;
        retryingWithFallback = true;
        launchRecognitionAttempt(SpeechRecognitionCtor, nextLang);
        return;
      }

      if (
        errorCode === "no-speech" &&
        !hadSpeechResultRef.current &&
        !retriedNoSpeechRef.current
      ) {
        retriedNoSpeechRef.current = true;
        retryingWithFallback = true;

        setVoiceStatus({
          type: "listening",
          text: "Didn't catch that — please speak clearly...",
        });

        launchRecognitionAttempt(SpeechRecognitionCtor, lang);
        return;
      }

      setIsListening(false);
      recognitionRef.current = null;

      setVoiceStatus({
        type: "error",
        text: mapSpeechErrorMessage(errorCode),
      });
    };

    recognition.onend = () => {
      if (retryingWithFallback) return;

      setIsListening(false);
      recognitionRef.current = null;

      setVoiceStatus((current) =>
        current?.type === "listening" ? null : current
      );
    };

    try {
      recognitionRef.current = recognition;
      setIsListening(true);
      recognition.start();
    } catch (error) {
      console.error("Microphone Error:", error);

      setIsListening(false);
      recognitionRef.current = null;

      setVoiceStatus({
        type: "error",
        text:
          "Unable to start microphone. Please try again or type below.",
      });
    }
  };

  // --------------------------------------------------
  // START VOICE INPUT
  // --------------------------------------------------

  const startVoiceInput = () => {
    const speechWindow = window as SpeechWindow;

    const SpeechRecognition =
      speechWindow.SpeechRecognition ||
      speechWindow.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setVoiceStatus({
        type: "error",
        text:
          "Voice recognition is not supported in this browser. Please use Google Chrome or type below.",
      });
      return;
    }

    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
      setVoiceStatus(null);
      return;
    }

    stopAudio();

    listeningBaseTextRef.current = message.trim();
    retriedNoSpeechRef.current = false;

    const browserLang = navigator.language || "en-US";

    const candidates = Array.from(
      new Set(["en-IN", browserLang, "en-US"])
    );

    const primaryLang = candidates.shift() || "en-US";
    langFallbackQueueRef.current = candidates;

    launchRecognitionAttempt(SpeechRecognition, primaryLang);
  };

  // --------------------------------------------------
  // CLOSE ASSISTANT
  // --------------------------------------------------

  const closeAssistant = () => {
    recognitionRef.current?.stop();
    recognitionRef.current = null;

    setIsListening(false);
    setVoiceStatus(null);
    stopAudio();
    setIsOpen(false);
  };

  // --------------------------------------------------
  // IMAGE URL
  // --------------------------------------------------

  const getCartImageUrl = (image?: string | null) => {
    if (!image) return "";

    if (image.startsWith("data:") || image.startsWith("http")) {
      return image;
    }

    return image.startsWith("/")
      ? `${API_URL}${image}`
      : `${API_URL}/${image}`;
  };

  // --------------------------------------------------
  // RENDER
  // --------------------------------------------------

  return (
    <>
      <button
        className="sf-ai-button"
        type="button"
        onClick={() => setIsOpen((previous) => !previous)}
        aria-expanded={isOpen}
        aria-label="Toggle AI Assistant"
      >
        <span>✨</span>
        AI Assistant
      </button>

      {isOpen &&
        createPortal(
          <div
            className={`ai-chat-window ${
              isFullscreen ? "ai-fullscreen" : ""
            }`}
            role="dialog"
            aria-label="Smart Food Assistant"
            aria-modal="true"
          >
            <div className="ai-chat-header">
              <div className="ai-header-info">
                <div
                  className={`ai-avatar ${
                    isSpeaking ? "speaking" : ""
                  }`}
                >
                  <img
                    src="/images/male-ai-assistant.png"
                    alt="AI Assistant"
                  />
                  <span className="avatar-mouth"></span>
                </div>

                <div>
                  <h3>Smart Food Assistant</h3>
                  <p>
                    <span className="ai-online-dot"></span>
                    Your personal food assistant
                  </p>
                </div>
              </div>

              <div className="ai-header-actions">
                <button
                  type="button"
                  className="ai-header-icon"
                  onClick={clearChat}
                  title="Clear conversation"
                  aria-label="Clear conversation"
                >
                  <Trash2 size={18} />
                </button>

                <button
                  type="button"
                  className="ai-header-icon"
                  onClick={() =>
                    setIsFullscreen((previous) => !previous)
                  }
                  title={
                    isFullscreen ? "Exit full screen" : "Full screen"
                  }
                  aria-label={
                    isFullscreen ? "Exit full screen" : "Full screen"
                  }
                >
                  {isFullscreen ? (
                    <Minimize2 size={19} />
                  ) : (
                    <Maximize2 size={19} />
                  )}
                </button>

                <button
                  type="button"
                  className={`ai-voice-toggle ${
                    voiceEnabled ? "active" : ""
                  }`}
                  onClick={() => {
                    setVoiceEnabled((previous) => {
                      const next = !previous;

                      if (!next) stopAudio();

                      return next;
                    });
                  }}
                  title={
                    voiceEnabled
                      ? "Turn off AI voice"
                      : "Turn on AI voice"
                  }
                  aria-label={
                    voiceEnabled
                      ? "Turn off AI voice"
                      : "Turn on AI voice"
                  }
                >
                  {voiceEnabled ? "🔊" : "🔇"}
                </button>

                <button
                  className="ai-close-button"
                  type="button"
                  onClick={closeAssistant}
                  aria-label="Close assistant"
                >
                  ×
                </button>
              </div>
            </div>

            {/* CHAT MESSAGES */}

            <div className="ai-chat-messages">
              
              {messages.map((item) => (
                <div
                  key={item.id}
                  className={`ai-message-wrapper ${item.sender}`}
                >
                  <div className={`ai-message ${item.sender}`}>
                    {item.text}
                  </div>

                  {item.orders && item.orders.length > 0 && (
  <div className="ai-order-history-list">
    {item.orders.map((order) => (
      <div className="ai-order-history-card" key={order.order_id}>
        <h4>📦 Order {order.order_number || order.order_id}</h4>

        <p>
          <strong>Order Status:</strong>{" "}
          {order.order_status || "Pending"}
        </p>

        <p>
          <strong>Payment:</strong>{" "}
          {order.payment_status || "Pending"}
        </p>

        <p>
          <strong>Restaurant:</strong>{" "}
          {order.restaurant_name || "Multiple Restaurants"}
        </p>

        {order.created_at && (
          <p>
            <strong>Date:</strong>{" "}
            {new Date(order.created_at).toLocaleString("en-IN")}
          </p>
        )}

        <div className="ai-order-food-list">
          <strong>Food Items</strong>

          {order.items?.map((food, index) => (
            <p key={`${order.order_id}-${index}`}>
              🍽️ {food.name} × {food.quantity}
              {" — "}
              ₹{Number(food.subtotal ?? food.price ?? 0).toFixed(2)}
            </p>
          ))}
        </div>

        {order.restaurant_orders?.map((restaurant, index) => (
          <p key={index}>
            <strong>{restaurant.restaurant_name || "Restaurant"}:</strong>{" "}
            {restaurant.order_status || "Pending"}
          </p>
        ))}

        <div className="ai-order-history-total">
          Total: ₹{Number(order.total_price || 0).toFixed(2)}
        </div>
      </div>
    ))}
  </div>
)}

                  {item.recommendations &&
                    item.recommendations.length > 0 && (
                      <div className="ai-recommendations">
                        <div className="ai-recommendations-heading">
                          <h4>Recommended for you</h4>

                          <button
                            type="button"
                            className="ai-add-all-button"
                            disabled={cartLoading}
                            onClick={() =>
                              void addAllToCart(
                                item.recommendations || []
                              )
                            }
                          >
                            <ShoppingBasket size={17} />
                            {cartLoading
                              ? "Adding..."
                              : "Add All to Cart"}
                          </button>
                        </div>

                        {item.recommendations.map((food) => (
                          <div
                            className="ai-food-card"
                            key={food.id}
                          >
                            {food.image && (
                              <div className="ai-food-image-wrapper">
                                <img
                                  src={getCartImageUrl(food.image)}
                                  alt={food.name}
                                  className="ai-food-image"
                                  loading="lazy"
                                  onError={(event) => {
                                    event.currentTarget.style.display =
                                      "none";
                                  }}
                                />
                              </div>
                            )}

                            <div className="ai-food-details">
                              <h5>{food.name}</h5>

                              <p className="ai-food-category">
                                {food.category || "Food"}
                              </p>

                              <p className="ai-food-description">
                                {food.description ||
                                  "Freshly prepared food."}
                              </p>

                              <div className="ai-food-tags">
                                {food.food_type && (
                                  <span>{food.food_type}</span>
                                )}

                                {food.spice_level && (
                                  <span>
                                    {food.spice_level} Spice
                                  </span>
                                )}

                                {food.serving_size && (
                                  <span>
                                    {food.serving_size} Serving
                                  </span>
                                )}
                              </div>

                              {food.ingredients &&
                                (Array.isArray(food.ingredients)
                                  ? food.ingredients.length > 0
                                  : food.ingredients.trim().length >
                                    0) && (
                                  <div className="ai-food-extra">
                                    <strong>Ingredients</strong>
                                    <p>
                                      {Array.isArray(food.ingredients)
                                        ? food.ingredients.join(", ")
                                        : food.ingredients}
                                    </p>
                                  </div>
                                )}

                              <div className="ai-food-restaurant">
                                <strong>Restaurant</strong>
                                <p>
                                  {food.restaurant_name ||
                                    "Restaurant unavailable"}
                                </p>

                                {food.restaurant_address && (
                                  <small>
                                    {food.restaurant_address}
                                  </small>
                                )}
                              </div>

                              <div className="ai-food-bottom">
                                <span className="ai-food-price">
                                  {food.price !== null &&
                                  food.price !== undefined
                                    ? `₹${food.price}`
                                    : "Price unavailable"}
                                </span>

                                {food.discount?.enabled &&
                                  food.discount.percentage > 0 && (
                                    <span className="ai-food-discount">
                                      {food.discount.percentage}% OFF
                                    </span>
                                  )}
                              </div>

                              <button
                                type="button"
                                className="ai-add-cart-button"
                                disabled={addingFoodId === food.id}
                                onClick={() =>
                                  void addToCart(food)
                                }
                              >
                                {addingFoodId === food.id
                                  ? "Adding..."
                                  : "Add to Cart"}
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                </div>
              ))}

              {isLoading && (
                <div className="ai-message-wrapper assistant">
                  <div className="ai-message assistant ai-loading">
                    <span></span>
                    <span></span>
                    <span></span>
                    <small>
                      {queuedCount > 0
                        ? `Finding delicious food... (${queuedCount} queued)`
                        : "Finding delicious food..."}
                    </small>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* CART PANEL */}

            {cartVisible && (
              <div className="ai-cart-panel">
                <div className="ai-panel-heading">
                  <h3>🛒 Your Shopping Cart</h3>

                  <button
                    type="button"
                    onClick={() => setCartVisible(false)}
                    aria-label="Close cart"
                  >
                    ✕
                  </button>
                </div>

                {cartItems.length === 0 ? (
                  <div className="ai-cart-empty">
                    <p>Your cart is empty.</p>
                    <p>Ask me to recommend some food!</p>
                  </div>
                ) : (
                  <>
                    {cartItems.map((item) => (
                      <div
                        className="ai-cart-item"
                        key={item.cart_item_id}
                      >
                        {item.image && (
                          <img
                            src={getCartImageUrl(item.image)}
                            alt={item.name}
                            onError={(event) => {
                              event.currentTarget.style.display =
                                "none";
                            }}
                          />
                        )}

                        <div className="ai-cart-item-info">
                          <strong>{item.name}</strong>

                          <p>
                            ₹{Number(item.price || 0).toFixed(2)} each
                          </p>

                          {item.customizations &&
                            item.customizations.length > 0 && (
                              <p>
                                Customizations:{" "}
                                {item.customizations
                                  .map((customization: any) =>
                                    typeof customization === "string"
                                      ? customization
                                      : customization.name ||
                                        customization.label ||
                                        customization.option ||
                                        ""
                                  )
                                  .filter(Boolean)
                                  .join(", ")}
                              </p>
                            )}

                          {item.special_instructions && (
                            <p>
                              Note: {item.special_instructions}
                            </p>
                          )}

                          <div className="ai-quantity-controls">
                            <button
                              type="button"
                              disabled={
                                item.quantity <= 1 || cartUpdating
                              }
                              onClick={() =>
                                void changeCartQuantity(
                                  item,
                                  item.quantity - 1
                                )
                              }
                            >
                              −
                            </button>

                            <span>{item.quantity}</span>

                            <button
                              type="button"
                              disabled={
                                item.quantity >= 99 || cartUpdating
                              }
                              onClick={() =>
                                void changeCartQuantity(
                                  item,
                                  item.quantity + 1
                                )
                              }
                            >
                              +
                            </button>

                            <button
                              type="button"
                              className="ai-remove-item"
                              disabled={cartUpdating}
                              onClick={() =>
                                void removeCartItem(item)
                              }
                            >
                              Remove
                            </button>
                          </div>
                        </div>

                        <strong>
                          ₹{Number(item.subtotal || 0).toFixed(2)}
                        </strong>
                      </div>
                    ))}

                    <div className="ai-cart-total">
                      <strong>Total</strong>
                      <strong>
                        ₹{cartTotal.toFixed(2)}
                      </strong>
                    </div>

                    <button
                      type="button"
                      className="ai-checkout-button"
                      disabled={cartUpdating}
                      onClick={() => void openCheckout()}
                    >
                      Proceed to Checkout
                    </button>
                  </>
                )}
              </div>
            )}

            {/* CHECKOUT PANEL */}

            {checkoutVisible && (
              <div className="ai-checkout-panel">
                <div className="ai-panel-heading">
                  <h3>Checkout</h3>

                  <button
                    type="button"
                    onClick={() => {
                      setCheckoutVisible(false);
                      setPaymentSession(null);
                    }}
                    aria-label="Close checkout"
                  >
                    ✕
                  </button>
                </div>

                {!paymentSession ? (
                  <>
                    <div className="ai-checkout-total">
                      <span>Order Total</span>
                      <strong>
                        ₹{cartTotal.toFixed(2)}
                      </strong>
                    </div>

                    <label htmlFor="ai-delivery-type">
                      Order Type
                    </label>

                    <select
                      id="ai-delivery-type"
                      value={deliveryType}
                      onChange={(event) =>
                        setDeliveryType(
                          event.target.value as DeliveryType
                        )
                      }
                    >
                      <option value="dine_in">Dine-in</option>
                      <option value="take_away">Takeaway</option>
                      <option value="delivery">
                        Home Delivery
                      </option>
                    </select>

                    {deliveryType === "dine_in" && (
                      <>
                        <label htmlFor="ai-guest-count">
                          Number of Guests
                        </label>

                        <input
                          id="ai-guest-count"
                          type="number"
                          min="1"
                          max="50"
                          value={guestCount}
                          onChange={(event) =>
                            setGuestCount(
                              Math.max(
                                1,
                                Math.min(
                                  50,
                                  Number(event.target.value) || 1
                                )
                              )
                            )
                          }
                        />
                      </>
                    )}

                    {deliveryType === "delivery" && (
                      <div className="ai-address-fields">
                        <h4>Delivery Address</h4>

                        {(
                          [
                            ["house_number", "House / Flat Number"],
                            ["street", "Street"],
                            ["area", "Area"],
                            ["landmark", "Landmark (Optional)"],
                            ["city", "City"],
                            ["state", "State"],
                            ["pincode", "6-digit Pincode"],
                          ] as const
                        ).map(([key, placeholder]) => (
                          <input
                            key={key}
                            type="text"
                            placeholder={placeholder}
                            value={deliveryAddress[key]}
                            maxLength={
                              key === "pincode" ? 6 : undefined
                            }
                            onChange={(event) =>
                              setDeliveryAddress((previous) => ({
                                ...previous,
                                [key]:
                                  key === "pincode"
                                    ? event.target.value.replace(
                                        /\D/g,
                                        ""
                                      )
                                    : event.target.value,
                              }))
                            }
                          />
                        ))}
                      </div>
                    )}

                    <h4>Payment Option</h4>

                    <div className="ai-payment-methods">
                      <button
                        type="button"
                        className={
                          checkoutPaymentType === "cod"
                            ? "ai-payment-method selected"
                            : "ai-payment-method"
                        }
                        onClick={() =>
                          setCheckoutPaymentType("cod")
                        }
                      >
                        <span>💵</span>
                        Cash on Delivery
                      </button>

                      <button
                        type="button"
                        className={
                          checkoutPaymentType === "dummy"
                            ? "ai-payment-method selected"
                            : "ai-payment-method"
                        }
                        onClick={() =>
                          setCheckoutPaymentType("dummy")
                        }
                      >
                        <span>💳</span>
                         Online Payment
                      </button>
                    </div>

                    {checkoutPaymentType === "cod" ? (
                      <>
                        <p className="ai-dummy-notice">
                          You will pay cash when your order is
                          delivered or collected.
                        </p>

                        <button
                          type="button"
                          className="ai-checkout-button"
                          disabled={
                            checkoutLoading ||
                            paymentLoading ||
                            cartItems.length === 0
                          }
                          onClick={() =>
                            void placeCashOnDeliveryOrder()
                          }
                        >
                          {checkoutLoading
                            ? "Placing Order..."
                            : `Place COD Order · ₹${cartTotal.toFixed(
                                2
                              )}`}
                        </button>
                      </>
                    ) : (
                      <>
                        <h4>Choose Payment Method</h4>

                        <div className="ai-payment-methods">
                          {(
                            [
                              ["upi", "📱", "UPI"],
                              [
                                "card",
                                "💳",
                                "Debit / Credit Card",
                              ],
                              [
                                "net_banking",
                                "🏦",
                                "Net Banking",
                              ],
                            ] as const
                          ).map(([value, icon, label]) => (
                            <button
                              key={value}
                              type="button"
                              className={
                                paymentMethod === value
                                  ? "ai-payment-method selected"
                                  : "ai-payment-method"
                              }
                              onClick={() =>
                                setPaymentMethod(value)
                              }
                            >
                              <span>{icon}</span>
                              {label}
                            </button>
                          ))}
                        </div>

                        <p className="ai-dummy-notice">
                          Test Mode: This is a simulated payment.
                          No real money will be charged. No real
                          payment gateway is connected.
                        </p>

                        <button
                          type="button"
                          className="ai-checkout-button"
                          disabled={
                            checkoutLoading ||
                            cartItems.length === 0
                          }
                          onClick={() =>
                            void startDummyPayment()
                          }
                        >
                          {checkoutLoading
                            ? "Preparing Payment..."
                            : `Continue to Dummy Payment · ₹${cartTotal.toFixed(
                                2
                              )}`}
                        </button>
                      </>
                    )}
                  </>
                ) : (
                  <div className="ai-dummy-payment-screen">
                    <div className="ai-dummy-payment-icon">
                      💳
                    </div>

                    <h3>Payment Gateway</h3>

                    <p>
                      Test Mode — No real money will be charged.
                    </p>

                    <div className="ai-checkout-total">
                      <span>Payment Amount</span>
                      <strong>
                        ₹{paymentSession.amount.toFixed(2)}
                      </strong>
                    </div>

                    <p>
                      Method:{" "}
                      <strong>
                        {paymentSession.payment_method === "upi"
                          ? "UPI"
                          : paymentSession.payment_method ===
                              "card"
                            ? "Debit / Credit Card"
                            : "Net Banking"}
                      </strong>
                    </p>

                    <p className="ai-dummy-notice">
                      Select a test result below. No bank or
                      payment details are required.
                    </p>

                    <button
                      type="button"
                      className="ai-checkout-button"
                      disabled={paymentLoading}
                      onClick={() =>
                        void completeDummyPayment("success")
                      }
                    >
                      {paymentLoading
                        ? "Processing..."
                        : "✓ Simulate Successful Payment"}
                    </button>

                    <button
                      type="button"
                      className="ai-payment-failure-button"
                      disabled={paymentLoading}
                      onClick={() =>
                        void completeDummyPayment("failure")
                      }
                    >
                      Simulate Failed Payment
                    </button>

                    <p className="ai-transaction-id">
                      Transaction ID: {paymentSession.txnid}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* ORDER CONFIRMATION */}

            {orderConfirmation && (
              <div className="ai-order-success">
                <h3>🎉 Order Confirmed!</h3>

                <p>
                  Order Number:{" "}
                  <strong>
                    {orderConfirmation.order_number ||
                      orderConfirmation.order_id ||
                      "Confirmed"}
                  </strong>
                </p>

                <p>
                  Total:{" "}
                  <strong>
                    ₹
                    {Number(
                      orderConfirmation.total ?? cartTotal
                    ).toFixed(2)}
                  </strong>
                </p>

                <button
                  type="button"
                  className="ai-checkout-button"
                  onClick={() =>
                    setOrderConfirmation(null)
                  }
                >
                  Continue Chatting
                </button>
              </div>
            )}

            {/* QUICK PROMPTS */}

            <div
              className="ai-quick-prompts"
              aria-label="Quick food prompts"
            >
              {QUICK_PROMPTS.map((promptText) => (
                <button
                  key={promptText}
                  type="button"
                  className="ai-quick-chip"
                  onClick={() => enqueueMessage(promptText)}
                >
                  {promptText}
                </button>
              ))}
            </div>

            {/* VOICE STATUS */}

            {voiceStatus && (
              <div
                className={`ai-voice-banner ${voiceStatus.type}`}
                role="status"
                aria-live="polite"
              >
                <span>{voiceStatus.text}</span>

                {voiceStatus.type === "error" && (
                  <button
                    type="button"
                    className="ai-voice-dismiss"
                    onClick={() => setVoiceStatus(null)}
                    aria-label="Dismiss voice notice"
                  >
                    ✕
                  </button>
                )}
              </div>
            )}

            {/* CHAT INPUT */}

            <div className="ai-chat-input">
              <button
                type="button"
                className={`ai-mic-button ${
                  isListening ? "listening" : ""
                }`}
                onClick={startVoiceInput}
                title={
                  isListening ? "Stop listening" : "Speak your message"
                }
                aria-label={
                  isListening
                    ? "Stop voice input"
                    : "Start voice input"
                }
              >
                {isListening ? "🔴" : "🎤"}
              </button>

              <input
                type="text"
                value={message}
                placeholder={
                  isListening
                    ? "Listening..."
                    : isLoading
                      ? "Type next message to add to queue..."
                      : "Type or speak your food request..."
                }
                onChange={(event) =>
                  setMessage(event.target.value)
                }
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    message.trim()
                  ) {
                    enqueueMessage();
                  }
                }}
                aria-label="Message for AI assistant"
              />

              <button
                type="button"
                className="ai-send-button"
                onClick={() => {
                  if (isLoading && !message.trim()) {
                    stopAIResponse();
                  } else {
                    enqueueMessage();
                  }
                }}
                disabled={!isLoading && !message.trim()}
                aria-label={
                  isLoading && !message.trim()
                    ? "Stop AI response"
                    : "Send message"
                }
              >
                {isLoading && !message.trim() ? "■" : "➤"}
              </button>
            </div>

            <p className="ai-voice-hint">
              {isListening
                ? "Listening to your voice... tap 🔴 to stop"
                : "🎤 Tap mic to speak, or type and queue your food requests"}
            </p>
          </div>,
          document.body
        )}
    </>
  );
}

export default AIFoodAssistant;
