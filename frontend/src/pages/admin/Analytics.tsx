
import { useEffect, useState } from "react";
import {
  BarChart3,
  IndianRupee,
  CheckCircle2,
  Truck,
  RefreshCw,
} from "lucide-react";
import api from "../../services/api";
import "./Analytics.css";

interface Summary {
  totalOrders: number;
  completedOrders: number;
  cancelledOrders: number;
  totalRevenue: number;
  todayOrders: number;
  todayRevenue: number;
}

interface DailySale {
  date: string;
  totalOrders: number;
  totalRevenue: number;
}

interface PopularFood {
  foodName: string;
  totalQuantity: number;
  totalRevenue: number;
}

interface DeliverySummary {
  totalDeliveries: number;
  assigned: number;
  pickedUp: number;
  outForDelivery: number;
  delivered: number;
}

interface PeakTime {
  hour: number;
  totalOrders: number;
}

interface MonthlySale {
  year: number;
  month: number;
  totalOrders: number;
  totalRevenue: number;
}

function normalizePeakTimes(data: unknown): PeakTime[] {
  if (!Array.isArray(data)) {
    return [];
  }

  return data
    .map((item) => {
      const row = item as {
        hour?: number | string;
        totalOrders?: number | string;
      };

      const hour =
        typeof row.hour === "number"
          ? row.hour
          : Number.parseInt(String(row.hour ?? ""), 10);

      const totalOrders = Number(row.totalOrders ?? 0);

      return {
        hour,
        totalOrders,
      };
    })
    .filter(
      (item) =>
        Number.isFinite(item.hour) &&
        item.hour >= 0 &&
        item.hour <= 23 &&
        Number.isFinite(item.totalOrders)
    )
    .sort((a, b) => a.hour - b.hour);
}

function Analytics() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [dailySales, setDailySales] = useState<DailySale[]>([]);
  const [popularFoods, setPopularFoods] = useState<PopularFood[]>([]);
  const [delivery, setDelivery] = useState<DeliverySummary | null>(null);
  const [peakTimes, setPeakTimes] = useState<PeakTime[]>([]);
  const [monthlySales, setMonthlySales] = useState<MonthlySale[]>([]);

  const [loading, setLoading] = useState(true);
  const [sectionErrors, setSectionErrors] = useState<string[]>([]);

  const loadAnalytics = async () => {
    try {
      setLoading(true);
      setSectionErrors([]);

      // Each API loads independently.
      // One failed endpoint will not stop the other sections.
      const requests: Promise<unknown>[] = [
        api
          .get<Summary>("/api/admin/analytics/summary")
          .then((response) => setSummary(response.data)),

        api
          .get<DailySale[]>("/api/admin/analytics/daily-sales")
          .then((response) => setDailySales(response.data)),

        api
          .get<PopularFood[]>("/api/admin/analytics/popular-foods")
          .then((response) => setPopularFoods(response.data)),

        api
          .get<DeliverySummary>("/api/admin/analytics/delivery-summary")
          .then((response) => setDelivery(response.data)),

        api
          .get<unknown>("/api/admin/analytics/peak-order-time")
          .then((response) => {
            setPeakTimes(normalizePeakTimes(response.data));
          }),

        api
          .get<MonthlySale[]>("/api/admin/analytics/monthly-sales")
          .then((response) => setMonthlySales(response.data)),
      ];

      const results = await Promise.allSettled(requests);

      const endpointNames = [
        "Summary",
        "Daily Sales",
        "Popular Foods",
        "Delivery Summary",
        "Peak Order Time",
        "Monthly Sales",
      ];

      const failedSections: string[] = [];

      results.forEach((result, index) => {
        if (result.status === "rejected") {
          console.error(
            `${endpointNames[index]} API failed:`,
            result.reason
          );

          failedSections.push(endpointNames[index]);
        }
      });

      setSectionErrors(failedSections);
    } catch (error) {
      console.error("Analytics loading error:", error);
      setSectionErrors(["Unexpected error while loading analytics"]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAnalytics();
  }, []);

  const formatMoney = (value: number) =>
    `₹${Number(value || 0).toLocaleString("en-IN")}`;

  const formatDate = (date: string) => {
    const d = new Date(date);

    if (Number.isNaN(d.getTime())) {
      return date;
    }

    return d.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  const formatHour = (hour: number) => {
    const suffix = hour >= 12 ? "PM" : "AM";
    const displayHour = hour % 12 || 12;
    return `${displayHour}:00 ${suffix}`;
  };

  const getPeakBarWidth = (orders: number) => {
    const maximum = Math.max(
      ...peakTimes.map((item) => item.totalOrders),
      1
    );

    return `${(orders / maximum) * 100}%`;
  };

  if (loading) {
    return (
      <div className="analytics-page">
        <div className="analytics-loading">
          <div className="analytics-spinner"></div>
          <h3>Loading Analytics...</h3>
          <p>Preparing your business insights</p>
        </div>
      </div>
    );
  }

  return (
    <div className="analytics-page">

      {/* HEADER */}
      <div className="analytics-header">
        <div>
          <span className="analytics-eyebrow">
            BUSINESS INSIGHTS
          </span>

          <h1>
            Analytics <span>✦</span>
          </h1>

          <p>
            Understand your restaurant performance, sales trends and delivery
            activity.
          </p>
        </div>

        <button
          className="analytics-refresh"
          onClick={() => void loadAnalytics()}
          disabled={loading}
        >
          <RefreshCw size={18} />
          Refresh
        </button>
      </div>

      {/* PARTIAL API ERROR */}
      {sectionErrors.length > 0 && (
        <div className="analytics-card empty-state" role="alert">
          <strong>Some analytics sections could not load.</strong>
          <p>
            Failed sections: {sectionErrors.join(", ")}.
          </p>
          <p>
            Other successfully loaded sections are still displayed.
            Click Refresh to try again.
          </p>
        </div>
      )}

      {/* SUMMARY CARDS */}
      {summary && (
        <div className="analytics-summary-grid">

          <div className="analytics-card summary-card">
            <div className="summary-icon orders-icon">
              <BarChart3 size={22} />
            </div>
            <div>
              <span>Total Orders</span>
              <strong>{summary.totalOrders}</strong>
            </div>
          </div>

          <div className="analytics-card summary-card">
            <div className="summary-icon revenue-icon">
              <IndianRupee size={22} />
            </div>
            <div>
              <span>Total Revenue</span>
              <strong>{formatMoney(summary.totalRevenue)}</strong>
            </div>
          </div>

          <div className="analytics-card summary-card">
            <div className="summary-icon completed-icon">
              <CheckCircle2 size={22} />
            </div>
            <div>
              <span>Completed</span>
              <strong>{summary.completedOrders}</strong>
            </div>
          </div>

          <div className="analytics-card summary-card">
            <div className="summary-icon delivery-icon">
              <Truck size={22} />
            </div>
            <div>
              <span>Total Deliveries</span>
              <strong>{delivery?.totalDeliveries ?? 0}</strong>
            </div>
          </div>

        </div>
      )}

      {/* TODAY */}
      {summary && (
        <section className="analytics-section">

          <div className="section-heading">
            <div>
              <span className="section-label">
                TODAY'S PERFORMANCE
              </span>
              <h2>Today's Business</h2>
            </div>
          </div>

          <div className="today-grid">

            <div className="analytics-card today-card">
              <span>Orders</span>
              <strong>{summary.todayOrders}</strong>
              <small>Orders placed today</small>
            </div>

            <div className="analytics-card today-card">
              <span>Revenue</span>
              <strong>{formatMoney(summary.todayRevenue)}</strong>
              <small>Revenue generated today</small>
            </div>

            <div className="analytics-card today-card">
              <span>Completed Orders</span>
              <strong>{summary.completedOrders}</strong>
              <small>Across all recorded orders</small>
            </div>

          </div>
        </section>
      )}

      {/* DAILY SALES */}
      <section className="analytics-section">

        <div className="section-heading">
          <div>
            <span className="section-label">SALES TREND</span>
            <h2>Daily Sales</h2>
          </div>
        </div>

        <div className="analytics-card table-card">

          {dailySales.length === 0 ? (
            <div className="empty-state">
              No daily sales data available.
            </div>
          ) : (
            <div className="analytics-table-wrapper">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Orders</th>
                    <th>Revenue</th>
                  </tr>
                </thead>

                <tbody>
                  {dailySales.map((item, index) => (
                    <tr key={`${item.date}-${index}`}>
                      <td>{formatDate(item.date)}</td>
                      <td>
                        <span className="number-badge">
                          {item.totalOrders}
                        </span>
                      </td>
                      <td className="money">
                        {formatMoney(item.totalRevenue)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

        </div>
      </section>

      {/* TWO COLUMN */}
      <div className="analytics-two-column">

        {/* POPULAR FOODS */}
        <section className="analytics-section">

          <div className="section-heading">
            <div>
              <span className="section-label">
                TOP PERFORMERS
              </span>
              <h2>Popular Foods</h2>
            </div>
          </div>

          <div className="analytics-card food-list">

            {popularFoods.length === 0 ? (
              <div className="empty-state">
                No popular food data available.
              </div>
            ) : (
              popularFoods.map((food, index) => (
                <div className="food-row" key={`${food.foodName}-${index}`}>

                  <div className="food-rank">
                    #{index + 1}
                  </div>

                  <div className="food-info">
                    <strong>{food.foodName}</strong>
                    <span>
                      {food.totalQuantity} items sold
                    </span>
                  </div>

                  <strong className="food-revenue">
                    {formatMoney(food.totalRevenue)}
                  </strong>

                </div>
              ))
            )}

          </div>
        </section>

        {/* DELIVERY */}
        <section className="analytics-section">

          <div className="section-heading">
            <div>
              <span className="section-label">
                DELIVERY ACTIVITY
              </span>
              <h2>Delivery Summary</h2>
            </div>
          </div>

          {delivery ? (
            <div className="analytics-card delivery-card">

              <div className="delivery-total">
                <span>Total Deliveries</span>
                <strong>{delivery.totalDeliveries}</strong>
              </div>

              <div className="delivery-status">
                <div>
                  <span>Assigned</span>
                  <strong>{delivery.assigned}</strong>
                </div>

                <div>
                  <span>Picked Up</span>
                  <strong>{delivery.pickedUp}</strong>
                </div>

                <div>
                  <span>Out for Delivery</span>
                  <strong>{delivery.outForDelivery}</strong>
                </div>

                <div>
                  <span>Delivered</span>
                  <strong>{delivery.delivered}</strong>
                </div>
              </div>

            </div>
          ) : (
            <div className="analytics-card empty-state">
              Delivery data is unavailable.
            </div>
          )}

        </section>

      </div>

      {/* PEAK TIME */}
      <section className="analytics-section">

        <div className="section-heading">
          <div>
            <span className="section-label">
              BUSINESS TIMING
            </span>
            <h2>Peak Order Time</h2>
          </div>
        </div>

        <div className="analytics-card peak-card">

          {peakTimes.length === 0 ? (
            <div className="empty-state">
              Peak order time data is currently unavailable.
            </div>
          ) : (
            peakTimes.map((item, index) => (
              <div className="peak-row" key={`${item.hour}-${index}`}>

                <div className="peak-time">
                  <strong>{formatHour(item.hour)}</strong>
                  <span>Order period</span>
                </div>

                <div className="peak-bar-container">
                  <div
                    className="peak-bar"
                    style={{
                      width: getPeakBarWidth(item.totalOrders),
                    }}
                  ></div>
                </div>

                <strong className="peak-orders">
                  {item.totalOrders} orders
                </strong>

              </div>
            ))
          )}

        </div>
      </section>

      {/* MONTHLY SALES */}
      <section className="analytics-section">

        <div className="section-heading">
          <div>
            <span className="section-label">
              MONTHLY PERFORMANCE
            </span>
            <h2>Monthly Sales</h2>
          </div>
        </div>

        <div className="analytics-card table-card">

          {monthlySales.length === 0 ? (
            <div className="empty-state">
              No monthly sales data available.
            </div>
          ) : (
            <div className="analytics-table-wrapper">
              <table className="analytics-table">

                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Orders</th>
                    <th>Revenue</th>
                  </tr>
                </thead>

                <tbody>
                  {monthlySales.map((item, index) => (
                    <tr key={`${item.year}-${item.month}-${index}`}>

                      <td>
                        {new Date(
                          item.year,
                          item.month - 1
                        ).toLocaleDateString("en-IN", {
                          month: "long",
                          year: "numeric",
                        })}
                      </td>

                      <td>
                        <span className="number-badge">
                          {item.totalOrders}
                        </span>
                      </td>

                      <td className="money">
                        {formatMoney(item.totalRevenue)}
                      </td>

                    </tr>
                  ))}
                </tbody>

              </table>
            </div>
          )}

        </div>
      </section>

      {/* FOOTER */}
      <div className="analytics-footer">
        <span className="status-dot"></span>
        Analytics data connected to your backend
      </div>

    </div>
  );
}

export default Analytics;
