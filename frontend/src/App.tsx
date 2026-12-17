import { Routes, Route, Navigate, Outlet } from "react-router-dom";
import CustomerTracking from "./pages/CustomerTracking";

// Customer Layout
import CustomerLayout from "./pages/customer/CustomerLayout";
import About from "./pages/customer/About";
import Contact from "./pages/customer/Contact";
// Customer Pages
import Home from "./pages/customer/Home";
import Login from "./pages/customer/Login";
import Register from "./pages/customer/Register";
import Profile from "./pages/customer/Profile";
import Menu from "./pages/customer/Menu";
import Restaurants from "./pages/customer/Restaurants";
import Cart from "./pages/customer/Cart";
import Checkout from "./pages/customer/Checkout";
import MyOrders from "./pages/customer/MyOrders";
import CustomerFeedback from "./pages/customer/Feedback";
import TermsAndConditions from "./pages/customer/TermsAndConditions";
import PrivacyPolicy from "./pages/customer/PrivacyPolicy";
import BestSellers from "./pages/customer/BestSellers";
import DemoPayment from "./pages/customer/DemoPayment";
// Customer Authentication
import VerifyEmail from "./pages/customer/VerifyEmail";
import ForgotPassword from "./pages/customer/ForgotPassword";
import ResetPassword from "./pages/customer/ResetPassword";
import DeliveryDashboard from "./pages/delivery/DeliveryDashboard";

// Admin Pages
import Suppliers from "./pages/admin/Suppliers";
import PurchaseOrders from "./pages/admin/PurchaseOrders";
import Dashboard from "./pages/admin/Dashboard";
import Orders from "./pages/admin/Orders";
import AdminRestaurants from "./pages/admin/Restaurants";
import Foods from "./pages/admin/Foods";
import Deliveries from "./pages/admin/Deliveries";
import Inventory from "./pages/admin/Inventory";
import Ingredients from "./pages/admin/Ingredients";
import Kitchen from "./pages/admin/Kitchen";
import AdminFeedback from "./pages/admin/Feedback";
import Analytics from "./pages/admin/Analytics";
import AIAnalysis from "./pages/admin/AIAnalysis";
import Settings from "./pages/admin/Settings";
import AdminLayout from "./components/admin/Layout";
// import Tables from "./pages/admin/Tables";
import RestaurantApprovals from "./pages/admin/RestaurantApprovals";

// Common Components
import ScrollToTop from "./components/ScrollToTop";

// Restaurant Pages
import RestaurantRegister from "./pages/restaurant/RestaurantRegister";
import RestaurantDashboard from "./pages/restaurant/RestaurantDashboard";
import RestaurantMenu from "./pages/restaurant/RestaurantMenu";
import RestaurantOrders from "./pages/restaurant/RestaurantOrders";
import RestaurantTables from "./pages/restaurant/RestaurantTables";
import AIAnalytics from "./pages/restaurant/AIAnalytics";
import RestaurantFeedback from "./pages/restaurant/Feedback";
import RestaurantVerifyEmail from "./pages/restaurant/RestaurantVerifyEmail";
import RestaurantLayout from "./pages/restaurant/RestaurantLayout";
import FAQ from "./pages/customer/FAQ";
import HelpSupport from "./pages/customer/HelpSupport";

// Restaurant Theme
import { RestaurantThemeProvider } from "./theme/RestaurantThemeContext";

function App() {
  return (
    <>
      <ScrollToTop />

      <Routes>
                <Route
          path="/delivery/dashboard"
          element={<DeliveryDashboard />}
        />

        {/* CUSTOMER ROUTES */}
        <Route element={<CustomerLayout />}>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/menu" element={<Menu />} />
          <Route path="/restaurants" element={<Restaurants />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/my-orders" element={<MyOrders />} />
          <Route
  path="/demo-payment/:orderId"
  element={<DemoPayment />}
/>
          <Route
  path="/track-delivery/:deliveryId"
  element={<CustomerTracking />}
/>
          <Route path="/about" element={<About />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="/feedback" element={<CustomerFeedback />} />
          <Route path="/best-sellers" element={<BestSellers />} />
          <Route path="/faq" element={<FAQ />} /> 
           <Route path="/help-support" element={<HelpSupport />} /> 

          <Route
            path="/terms-and-conditions"
            element={<TermsAndConditions />}
          />

          <Route path="/privacy-policy" element={<PrivacyPolicy />} />

          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
        </Route>

        {/* ADMIN ROUTES */}
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="orders" element={<Orders />} />
          <Route path="restaurants" element={<AdminRestaurants />} />
          <Route path="foods" element={<Foods />} />
          <Route path="deliveries" element={<Deliveries />} />
          <Route path="inventory" element={<Inventory />} />
          <Route path="ingredients" element={<Ingredients />} />
          <Route path="kitchen" element={<Kitchen />} />
          <Route path="feedback" element={<AdminFeedback />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="ai-analysis" element={<AIAnalysis />} />
          <Route path="settings" element={<Settings />} />
          <Route path="suppliers" element={<Suppliers />} />
          <Route path="purchase-orders" element={<PurchaseOrders />} />
          {/* <Route path="tables" element={<Tables />} /> */}
          <Route
            path="restaurant-approvals"
            element={<RestaurantApprovals />}
          />
        </Route>

        {/* RESTAURANT ROUTES */}
        <Route
          path="/restaurant"
          element={
            <RestaurantThemeProvider>
              <Outlet />
            </RestaurantThemeProvider>
          }
        >
          {/* Authentication Pages - No Sidebar/Header */}
          <Route
            path="login"
            element={
              <Navigate
                to="/login"
                state={{ accountType: "restaurant" }}
                replace
              />
            }
          />

          <Route path="register" element={<RestaurantRegister />} />
          <Route path="verify-email" element={<RestaurantVerifyEmail />} />

          {/* Shared Restaurant Layout */}
          <Route element={<RestaurantLayout />}>
            <Route path="dashboard" element={<RestaurantDashboard />} />
            <Route path="menu" element={<RestaurantMenu />} />
            <Route path="orders" element={<RestaurantOrders />} />
            <Route path="tables" element={<RestaurantTables />} />
            <Route path="ai-analytics" element={<AIAnalytics />} />
            <Route path="feedback" element={<RestaurantFeedback />} />
          </Route>
        </Route>
      </Routes>
    </>
  );
}

export default App;