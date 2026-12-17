
// import { useEffect, useMemo, useRef, useState } from "react";
// import {
//   MapContainer,
//   Marker,
//   Polyline,
//   TileLayer,
//   Popup,
// } from "react-leaflet";
// import L from "leaflet";
// import "leaflet/dist/leaflet.css";
// import "./LiveDeliveryMap.css";

// interface LiveDeliveryMapProps {
//   orderNumber: string;
//   orderId: string;
// }

// // Sample route coordinates for demonstration only.
// const route: [number, number][] = [
//   [21.1702, 72.8311],
//   [21.1740, 72.8350],
//   [21.1780, 72.8390],
//   [21.1820, 72.8430],
//   [21.1860, 72.8470],
// ];

// const restaurantIcon = L.divIcon({
//   className: "live-map-marker",
//   html: '<div class="restaurant-pin">R</div>',
//   iconSize: [34, 34],
//   iconAnchor: [17, 17],
// });

// const deliveryIcon = L.divIcon({
//   className: "live-map-marker",
//   html: '<div class="delivery-pin">🛵</div>',
//   iconSize: [42, 42],
//   iconAnchor: [21, 21],
// });

// const customerIcon = L.divIcon({
//   className: "live-map-marker",
//   html: '<div class="customer-pin">H</div>',
//   iconSize: [34, 34],
//   iconAnchor: [17, 17],
// });

// function LiveDeliveryMap({
//   orderNumber,
//   orderId,
// }: LiveDeliveryMapProps) {
//   const [progress, setProgress] = useState(0);
//   const [completionMessage, setCompletionMessage] = useState("");
//   const [completionError, setCompletionError] = useState("");

//   const completionStarted = useRef(false);

//   // Reset the simulation when the order changes.
//   useEffect(() => {
//     setProgress(0);
//     setCompletionMessage("");
//     setCompletionError("");
//     completionStarted.current = false;

//     const interval = window.setInterval(() => {
//       setProgress((current) => {
//         const next = Math.min(1, current + 0.025);
//         return next;
//       });
//     }, 1500);

//     return () => window.clearInterval(interval);
//   }, [orderNumber, orderId]);

//   // Save the completed demo delivery in MongoDB.
//   useEffect(() => {
//     if (progress < 1 || completionStarted.current) {
//       return;
//     }

//     completionStarted.current = true;

//     const completeDelivery = async () => {
//       try {
//         const token = localStorage.getItem("customer_token");

//         if (!token) {
//           throw new Error("Please log in again to update this order.");
//         }

//         const response = await fetch(
//           `https://foram-food-project.onrender.com/api/orders/${orderId}/demo-complete`,
//           {
//             method: "POST",
//             headers: {
//               Authorization: `Bearer ${token}`,
//               "Content-Type": "application/json",
//             },
//           }
//         );

//         const data = await response.json();

//         if (!response.ok) {
//           throw new Error(
//             data.detail || "Could not update delivery status."
//           );
//         }

//         setCompletionMessage(
//           "Delivery completed! Order status saved in MongoDB."
//         );
//       } catch (error) {
//         const message =
//           error instanceof Error
//             ? error.message
//             : "Something went wrong.";

//         setCompletionError(message);
//       }
//     };

//     completeDelivery();
//   }, [progress, orderId]);

//   const deliveryPosition = useMemo((): [number, number] => {
//     const segments = route.length - 1;
//     const scaledProgress = progress * segments;

//     const segmentIndex = Math.min(
//       Math.floor(scaledProgress),
//       segments - 1
//     );

//     const segmentProgress =
//       progress >= 1 ? 1 : scaledProgress - segmentIndex;

//     const start = route[segmentIndex];
//     const end = route[segmentIndex + 1];

//     return [
//       start[0] + (end[0] - start[0]) * segmentProgress,
//       start[1] + (end[1] - start[1]) * segmentProgress,
//     ];
//   }, [progress]);

//   const remainingMinutes = Math.max(
//     0,
//     Math.ceil((1 - progress) * 20)
//   );

//   return (
//     <section className="live-delivery-section">
//       <div className="live-delivery-heading">
//         <div>
//           <span className="live-delivery-eyebrow">
//             LIVE ORDER TRACKING · DEMO
//           </span>

//           <h3>Track Your Delivery</h3>
//           <p>Order #{orderNumber}</p>
//         </div>

//         <span className="live-delivery-status">
//           <span className="live-status-dot" />
//           {progress >= 1 ? "Arrived" : "Simulated Live"}
//         </span>
//       </div>

//       <div className="live-delivery-map">
//         <MapContainer
//           center={route[0]}
//           zoom={14}
//           scrollWheelZoom={false}
//           className="delivery-leaflet-map"
//         >
//           <TileLayer
//             attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
//             url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
//           />

//           <Polyline
//             positions={route}
//             pathOptions={{
//               color: "#d9c9bd",
//               weight: 5,
//             }}
//           />

//           <Polyline
//             positions={route.slice(0, 1).concat([deliveryPosition])}
//             pathOptions={{
//               color: "#c65d3a",
//               weight: 5,
//             }}
//           />

//           <Marker position={route[0]} icon={restaurantIcon}>
//             <Popup>Restaurant – Demo Location</Popup>
//           </Marker>

//           <Marker position={deliveryPosition} icon={deliveryIcon}>
//             <Popup>
//               {progress >= 1
//                 ? "Delivery completed"
//                 : "Delivery partner – Simulated location"}
//             </Popup>
//           </Marker>

//           <Marker
//             position={route[route.length - 1]}
//             icon={customerIcon}
//           >
//             <Popup>Customer – Demo Destination</Popup>
//           </Marker>
//         </MapContainer>
//       </div>

//       <div className="live-delivery-info">
//         <div>
//           <span>Delivery partner</span>
//           <strong>Smart FoodCourt Rider</strong>
//         </div>

//         <div>
//           <span>Estimated arrival</span>
//           <strong>
//             {progress >= 1
//               ? "Arrived"
//               : `${remainingMinutes} minutes`}
//           </strong>
//         </div>
//       </div>

//       <div className="live-delivery-progress">
//         <div
//           className="live-delivery-progress-fill"
//           style={{ width: `${progress * 100}%` }}
//         />
//       </div>

//       {completionMessage && (
//         <p style={{ color: "#4d7c0f", fontSize: "12px" }}>
//           ✓ {completionMessage}
//         </p>
//       )}

//       {completionError && (
//         <p style={{ color: "#b91c1c", fontSize: "12px" }}>
//           {completionError}
//         </p>
//       )}

//       <p className="live-delivery-disclaimer">
//         This is a simulated delivery route using sample map coordinates.
//         It does not show an actual delivery partner's GPS location.
//       </p>
//     </section>
//   );
// }

// export default LiveDeliveryMap;




import { useCallback, useEffect, useState } from "react";
import {
  MapContainer,
  Marker,
  Popup,
  TileLayer,
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./LiveDeliveryMap.css";

interface LiveDeliveryMapProps {
  orderNumber: string;
  orderId: string;
}

interface DeliveryLocation {
  latitude: number;
  longitude: number;
  accuracy?: number;
  locationUpdatedAt?: string;
}

const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

const deliveryIcon = L.divIcon({
  className: "live-map-marker",
  html: '<div class="delivery-pin">🛵</div>',
  iconSize: [42, 42],
  iconAnchor: [21, 21],
});

function LiveDeliveryMap({
  orderNumber,
  orderId,
}: LiveDeliveryMapProps) {
  const [delivery, setDelivery] = useState<any>(null);
  const [location, setLocation] =
    useState<DeliveryLocation | null>(null);

  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const fetchDeliveryTracking = useCallback(async () => {
    try {
      const token = localStorage.getItem("customer_token");

      if (!token) {
        setError("Please log in again to track your order.");
        setLoading(false);
        return;
      }

      const headers = {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      };

      // Find the delivery assigned to this order.
      const deliveryResponse = await fetch(
        `${API_BASE_URL}/api/deliveries/by-order/${orderId}`,
        { headers }
      );

      if (deliveryResponse.status === 404) {
        setDelivery(null);
        setLocation(null);
        setMessage("Waiting for admin to assign a delivery partner.");
        setLoading(false);
        return;
      }

      const deliveryData = await deliveryResponse.json();

      if (!deliveryResponse.ok) {
        throw new Error(
          deliveryData.detail || "Could not load delivery details."
        );
      }

      const deliveryRecord =
        deliveryData.delivery ||
        deliveryData.data ||
        deliveryData;

      setDelivery(deliveryRecord);

      const deliveryId =
        deliveryRecord.delivery_id ||
        deliveryRecord._id ||
        deliveryRecord.id;

      if (!deliveryId) {
        setLocation(null);
        setMessage("Delivery details are available, but the delivery ID is missing.");
        setLoading(false);
        return;
      }

      // Fetch the actual delivery partner GPS location.
      const locationResponse = await fetch(
        `${API_BASE_URL}/api/deliveries/${deliveryId}/location`,
        { headers }
      );

      const locationData = await locationResponse.json();

      if (!locationResponse.ok) {
        throw new Error(
          locationData.detail || "Could not load delivery location."
        );
      }

      const gps =
        locationData.location ||
        locationData.data ||
        locationData;

      const latitude = Number(gps.latitude);
      const longitude = Number(gps.longitude);

      if (
        !Number.isFinite(latitude) ||
        !Number.isFinite(longitude) ||
        gps.locationSharing === false
      ) {
        setLocation(null);
        setMessage("Delivery partner has not started sharing GPS location yet.");
      } else {
        setLocation({
          latitude,
          longitude,
          accuracy: gps.accuracy,
          locationUpdatedAt:
            gps.locationUpdatedAt || gps.location_updated_at,
        });
        setMessage("");
      }

      setError("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load live delivery tracking."
      );
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    setDelivery(null);
    setLocation(null);
    setLoading(true);
    setMessage("");
    setError("");

    fetchDeliveryTracking();

    // Refresh real delivery information every 5 seconds.
    const interval = window.setInterval(
      fetchDeliveryTracking,
      5000
    );

    return () => window.clearInterval(interval);
  }, [fetchDeliveryTracking]);

  const deliveryStatus = String(
    delivery?.status || "waiting"
  ).toLowerCase();

  const statusLabels: Record<string, string> = {
    waiting: "Waiting for assignment",
    assigned: "Partner assigned",
    picked_up: "Order picked up",
    out_for_delivery: "Out for delivery",
    delivered: "Delivered",
  };

  const partnerName =
    delivery?.deliveryPartnerName ||
    delivery?.partner_name ||
    delivery?.partnerName ||
    "Assigned delivery partner";

  const isDelivered = deliveryStatus === "delivered";

  return (
    <section className="live-delivery-section">
      <div className="live-delivery-heading">
        <div>
          <span className="live-delivery-eyebrow">
            LIVE ORDER TRACKING
          </span>

          <h3>Track Your Delivery</h3>
          <p>Order #{orderNumber}</p>
        </div>

        <span className="live-delivery-status">
          <span className="live-status-dot" />
          {statusLabels[deliveryStatus] || deliveryStatus}
        </span>
      </div>

      {loading ? (
        <p>Loading delivery information...</p>
      ) : (
        <>
          {error && (
            <p style={{ color: "#b91c1c", fontSize: "13px" }}>
              {error}
            </p>
          )}

          {!delivery && !error && (
            <div className="live-delivery-info">
              <div>
                <span>Delivery status</span>
                <strong>Not assigned yet</strong>
              </div>
              <div>
                <span>Next step</span>
                <strong>Waiting for admin</strong>
              </div>
            </div>
          )}

          {delivery && (
            <>
              <div className="live-delivery-info">
                <div>
                  <span>Delivery partner</span>
                  <strong>{partnerName}</strong>
                </div>

                <div>
                  <span>Delivery status</span>
                  <strong>
                    {statusLabels[deliveryStatus] || deliveryStatus}
                  </strong>
                </div>
              </div>

              {location ? (
                <>
                  <div className="live-delivery-map">
                    <MapContainer
                      center={[
                        location.latitude,
                        location.longitude,
                      ]}
                      zoom={16}
                      scrollWheelZoom={false}
                      className="delivery-leaflet-map"
                    >
                      <TileLayer
                        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                      />

                      <Marker
                        position={[
                          location.latitude,
                          location.longitude,
                        ]}
                        icon={deliveryIcon}
                      >
                        <Popup>
                          {partnerName}
                          <br />
                          Actual GPS location
                        </Popup>
                      </Marker>
                    </MapContainer>
                  </div>

                  <div className="live-delivery-info">
                    <div>
                      <span>GPS coordinates</span>
                      <strong>
                        {location.latitude.toFixed(5)},{" "}
                        {location.longitude.toFixed(5)}
                      </strong>
                    </div>

                    <div>
                      <span>Last GPS update</span>
                      <strong>
                        {location.locationUpdatedAt
                          ? new Date(
                              location.locationUpdatedAt
                            ).toLocaleTimeString()
                          : "Recently"}
                      </strong>
                    </div>
                  </div>
                </>
              ) : (
                <div className="live-delivery-info">
                  <div>
                    <span>GPS tracking</span>
                    <strong>Waiting for partner location</strong>
                  </div>
                </div>
              )}

              {isDelivered && (
                <p style={{ color: "#4d7c0f", fontSize: "13px" }}>
                  ✓ Delivery partner marked this order as delivered.
                </p>
              )}
            </>
          )}

          {message && !error && (
            <p style={{ color: "#8a5a32", fontSize: "13px" }}>
              {message}
            </p>
          )}
        </>
      )}

      <p className="live-delivery-disclaimer">
        The map displays the delivery partner's actual GPS location
        when location sharing is active. Location updates are refreshed
        periodically.
      </p>
    </section>
  );
}

export default LiveDeliveryMap;
