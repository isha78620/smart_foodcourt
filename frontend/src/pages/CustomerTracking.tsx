
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  Polyline,
  useMap
} from "react-leaflet";

import L from "leaflet";
import "leaflet/dist/leaflet.css";

import api from "../services/api";

interface LocationData {
  deliveryId: string;
  orderId: string;
  latitude: number | null;
  longitude: number | null;
  status: string;
  locationSharing: boolean;
  locationUpdatedAt?: string;
  deliveryAddress?: string | Record<string, any>;

  // One-minute demo fields
  demoMode?: boolean;
  demoStartedAt?: string;
  demoDurationSeconds?: number;
}

type Coordinates = [number, number];

const AMAAZIA_ORIGIN: Coordinates = [
  21.1945138,
  72.8650363
];

const deliveryIcon = new L.Icon({
  iconUrl:
    "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png",
  iconRetinaUrl:
    "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png",
  shadowUrl:
    "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png",
  iconSize: [25, 41],
  iconAnchor: [12, 41]
});

const originIcon = new L.DivIcon({
  className: "",
  html: `<div style="
    background:#238636;
    color:white;
    width:34px;
    height:34px;
    border-radius:50%;
    display:flex;
    align-items:center;
    justify-content:center;
    border:3px solid white;
    box-shadow:0 2px 8px #777;
    font-size:17px;
  ">S</div>`,
  iconSize: [34, 34],
  iconAnchor: [17, 17]
});

const destinationIcon = new L.DivIcon({
  className: "",
  html: `<div style="
    background:#c65d3a;
    color:white;
    width:34px;
    height:34px;
    border-radius:50%;
    display:flex;
    align-items:center;
    justify-content:center;
    border:3px solid white;
    box-shadow:0 2px 8px #777;
    font-size:17px;
  ">D</div>`,
  iconSize: [34, 34],
  iconAnchor: [17, 17]
});

function formatAddress(
  address?: string | Record<string, any>
): string {
  if (!address) return "";

  if (typeof address === "string") {
    return address;
  }

  return [
    address.address,
    address.street,
    address.area,
    address.landmark,
    address.city,
    address.state,
    address.pincode || address.zip
  ]
    .filter(Boolean)
    .join(", ");
}

function FitRoute({
  route
}: {
  route: Coordinates[];
}) {
  const map = useMap();

  useEffect(() => {
    if (route.length > 1) {
      map.fitBounds(route, {
        padding: [40, 40]
      });
    }
  }, [route, map]);

  return null;
}

function CustomerTracking() {
  const { deliveryId } = useParams();

  const [location, setLocation] =
    useState<LocationData | null>(null);

  const [destination, setDestination] =
    useState<Coordinates | null>(null);

  const [route, setRoute] =
    useState<Coordinates[]>([]);

  const [demoPosition, setDemoPosition] =
    useState<Coordinates | null>(null);

  const [demoRemaining, setDemoRemaining] =
    useState(60);

  const [message, setMessage] = useState(
    "Loading delivery information..."
  );

  const [loading, setLoading] = useState(true);

  const origin = AMAAZIA_ORIGIN;

  // Fetch delivery information every 5 seconds
  useEffect(() => {
    if (!deliveryId) return;

    let active = true;
    let interval: number;

    const fetchLocation = async () => {
      try {
        const response = await api.get(
          `/api/deliveries/${deliveryId}/location`
        );

        if (!active) return;

        const data: LocationData = response.data;

        console.log("DELIVERY TRACKING DATA:", data);

        setLocation(data);

        const validCoordinates =
          typeof data.latitude === "number" &&
          typeof data.longitude === "number" &&
          Number.isFinite(data.latitude) &&
          Number.isFinite(data.longitude);

        if (data.status === "delivered") {
          setMessage(
            "Your order has been delivered successfully!"
          );

          window.clearInterval(interval);
        } else if (
          data.demoMode &&
          data.demoStartedAt
        ) {
          setMessage(
            "Your delivery partner is travelling to your location."
          );
        } else if (
          data.locationSharing &&
          validCoordinates
        ) {
          setMessage(
            "Live tracking is active. Your delivery partner's location is updating."
          );
        } else if (validCoordinates) {
          setMessage(
            "GPS sharing is paused. Showing the last available location."
          );
        } else {
          setMessage(
            "Waiting for the delivery partner to share GPS location."
          );
        }
      } catch (error: any) {
        if (!active) return;

        if (error.response?.status === 401) {
          setMessage(
            "Please log in again to track your delivery."
          );
        } else if (error.response?.status === 403) {
          setMessage(
            "You are not authorized to track this delivery."
          );
        } else {
          setMessage(
            error.response?.data?.detail ||
            "Unable to refresh delivery information. Retrying..."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    };

    fetchLocation();

    interval = window.setInterval(fetchLocation, 5000);

    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [deliveryId]);

  // Find customer's destination from saved delivery address
  useEffect(() => {
    if (!location?.deliveryAddress) return;

    let active = true;

    const findDestination = async () => {
      try {
        const address = formatAddress(
          location.deliveryAddress
        );

        const query =
          `${address}, Surat, Gujarat, India`;

        const response = await fetch(
          `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(query)}`
        );

        if (!response.ok) {
          throw new Error("Address lookup failed");
        }

        const results = await response.json();

        if (!active) return;

        if (results.length > 0) {
          setDestination([
            Number(results[0].lat),
            Number(results[0].lon)
          ]);
          return;
        }

        // Fallback for the Yogichowk test address
        if (address.toLowerCase().includes("yogi")) {
          setDestination([
            21.214761,
            72.888688
          ]);

          setMessage(
            "Showing approximate customer destination near Yogi Chowk."
          );
          return;
        }

        setMessage(
          "Customer address could not be located on the map."
        );
      } catch {
        if (!active) return;

        setMessage(
          "Unable to locate customer address."
        );
      }
    };

    findDestination();

    return () => {
      active = false;
    };
  }, [location?.deliveryAddress]);

  // Get road route from Amaazia to customer
  useEffect(() => {
    if (!destination) return;

    let active = true;

    const getRoadRoute = async () => {
      try {
        const url =
          `https://router.project-osrm.org/route/v1/driving/` +
          `${origin[1]},${origin[0]};` +
          `${destination[1]},${destination[0]}` +
          `?overview=full&geometries=geojson`;

        const response = await fetch(url);

        if (!response.ok) {
          throw new Error("Route request failed");
        }

        const data = await response.json();

        if (!active) return;

        if (
          data.routes &&
          data.routes.length > 0
        ) {
          const points: Coordinates[] =
            data.routes[0].geometry.coordinates.map(
              (point: number[]) => [
                point[1],
                point[0]
              ]
            );

          setRoute(points);
        }
      } catch {
        if (active) {
          setRoute([origin, destination]);

          setMessage(
            "Road route unavailable. Showing a direct route instead."
          );
        }
      }
    };

    getRoadRoute();

    return () => {
      active = false;
    };
  }, [destination]);

  // One-minute automatic demo movement
  useEffect(() => {
    if (
      !location?.demoMode ||
      !location.demoStartedAt ||
      route.length < 2 ||
      location.status === "delivered"
    ) {
      setDemoPosition(null);
      return;
    }

    let animationFrame = 0;

    const startedAt = new Date(
      location.demoStartedAt
    ).getTime();

    const duration =
      (location.demoDurationSeconds || 60) * 1000;

    if (!Number.isFinite(startedAt)) {
      return;
    }

    const animate = () => {
      const elapsed = Math.max(
        0,
        Date.now() - startedAt
      );

      const progress = Math.min(
        elapsed / duration,
        1
      );

      const totalSegments = route.length - 1;

      const scaledProgress =
        progress * totalSegments;

      const segmentIndex = Math.min(
        Math.floor(scaledProgress),
        totalSegments - 1
      );

      const segmentProgress =
        progress >= 1
          ? 1
          : scaledProgress - segmentIndex;

      const start = route[segmentIndex];
      const end = route[segmentIndex + 1];

      const currentPosition: Coordinates = [
        start[0] +
          (end[0] - start[0]) * segmentProgress,

        start[1] +
          (end[1] - start[1]) * segmentProgress
      ];

      setDemoPosition(currentPosition);

      setDemoRemaining(
        Math.max(
          0,
          Math.ceil((duration - elapsed) / 1000)
        )
      );

      if (progress < 1) {
        animationFrame =
          requestAnimationFrame(animate);
      }
    };

    animate();

    return () => {
      cancelAnimationFrame(animationFrame);
    };
  }, [
    location?.demoMode,
    location?.demoStartedAt,
    location?.demoDurationSeconds,
    location?.status,
    route
  ]);

  const getStatusLabel = (status?: string) => {
    const labels: Record<string, string> = {
      assigned: "Delivery Partner Assigned",
      picked_up: "Order Picked Up",
      out_for_delivery: "Out for Delivery",
      delivered: "Delivered Successfully"
    };

    return status
      ? labels[status] || status
      : "Waiting for Assignment";
  };

  const hasLiveLocation =
    location !== null &&
    typeof location.latitude === "number" &&
    typeof location.longitude === "number" &&
    Number.isFinite(location.latitude) &&
    Number.isFinite(location.longitude);

  const isDemoActive =
    Boolean(
      location?.demoMode &&
      location?.demoStartedAt &&
      location?.status !== "delivered"
    );

  return (
    <div
      style={{
        padding: "24px",
        maxWidth: "1200px",
        margin: "0 auto",
        background: "#faf7f2",
        minHeight: "100vh"
      }}
    >
      <h2 style={{ color: "#8b451f" }}>
        Live Delivery Tracking
      </h2>

      <div
        style={{
          background: "#fff",
          padding: "16px",
          borderRadius: "12px",
          marginBottom: "20px",
          boxShadow: "0 2px 10px rgba(0,0,0,0.06)"
        }}
      >
        <p>
          <strong>Delivery Status:</strong>{" "}
          {getStatusLabel(location?.status)}
        </p>

        <p style={{ color: "#666" }}>
          {message}
        </p>

        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 14px",
            borderRadius: "20px",
            background:
              location?.status === "delivered" ||
              location?.locationSharing ||
              isDemoActive
                ? "#e5f5e9"
                : "#fff1dc",
            color:
              location?.status === "delivered" ||
              location?.locationSharing ||
              isDemoActive
                ? "#237a3b"
                : "#a15c12",
            fontSize: "13px",
            fontWeight: 600
          }}
        >
          {location?.status === "delivered"
            ? "✓ Delivery Completed"
            : isDemoActive
            ? "● 1-Minute Demo Active"
            : location?.locationSharing
            ? "● Live GPS Active"
            : "● GPS Sharing Paused"}
        </div>

        {/* Demo countdown */}
        {isDemoActive && (
          <div
            style={{
              marginTop: "16px",
              padding: "14px",
              background: "#fff1dc",
              borderRadius: "10px",
              color: "#8b451f",
              fontWeight: 700
            }}
          >
            {demoRemaining > 0
              ? `Demo delivery in progress: ${demoRemaining} seconds remaining`
              : "Demo journey completed. Waiting for delivery partner confirmation."}
          </div>
        )}

        {loading && !location && (
          <p>Loading delivery information...</p>
        )}

        {location?.locationUpdatedAt && (
          <p>
            <small style={{ color: "#777" }}>
              Last GPS update:{" "}
              {new Date(
                location.locationUpdatedAt
              ).toLocaleString()}
            </small>
          </p>
        )}

        <p>
          <strong>Route Start:</strong>{" "}
          Amaazia Amusement Park, Surat
        </p>

        {location?.deliveryAddress && (
          <p>
            <strong>Destination:</strong>{" "}
            {formatAddress(location.deliveryAddress)}
          </p>
        )}

        {isDemoActive && demoRemaining === 0 && (
          <p style={{ color: "#237a3b", fontWeight: 600 }}>
            The simulated journey has finished. The delivery partner must still mark the order as delivered.
          </p>
        )}
      </div>

      <div
        style={{
          height: "500px",
          width: "100%",
          borderRadius: "14px",
          overflow: "hidden",
          border: "1px solid #eadfd3"
        }}
      >
        <MapContainer
          center={origin}
          zoom={14}
          style={{
            height: "100%",
            width: "100%"
          }}
        >
          <TileLayer
            attribution="&copy; OpenStreetMap contributors"
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {/* Fixed route starting point */}
          <Marker
            position={origin}
            icon={originIcon}
          >
            <Popup>
              Route Starting Point: Amaazia Amusement Park
            </Popup>
          </Marker>

          {/* Customer destination */}
          {destination && (
            <Marker
              position={destination}
              icon={destinationIcon}
            >
              <Popup>
                Customer Delivery Destination
              </Popup>
            </Marker>
          )}

          {/* Road route */}
          {route.length > 1 && (
            <Polyline
              positions={route}
              pathOptions={{
                color: "#c65d3a",
                weight: 5,
                opacity: 0.85
              }}
            />
          )}

          {/* Simulated moving marker */}
          {isDemoActive && demoPosition && (
            <Marker
              position={demoPosition}
              icon={deliveryIcon}
            >
              <Popup>
                Simulated Delivery Partner Location
              </Popup>
            </Marker>
          )}

          {/* Actual GPS marker when demo is not active */}
          {!isDemoActive && hasLiveLocation && (
            <Marker
              position={[
                location!.latitude!,
                location!.longitude!
              ]}
              icon={deliveryIcon}
            >
              <Popup>
                Delivery Partner's Current GPS Location
              </Popup>
            </Marker>
          )}

          {route.length > 1 && (
            <FitRoute route={route} />
          )}
        </MapContainer>
      </div>

      <div
        style={{
          marginTop: "14px",
          padding: "14px",
          background: "#fff",
          borderRadius: "10px",
          color: "#666",
          fontSize: "13px"
        }}
      >
        <p>🟢 S = Amaazia route starting point</p>
        <p>🟠 D = Customer destination</p>
        <p>📍 Marker = Delivery partner's location</p>
        <p>⏱️ Demo Mode = Simulated 60-second journey</p>
      </div>
    </div>
  );
}

export default CustomerTracking;
