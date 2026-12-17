// import { useEffect, useRef, useState } from "react";
// import {
//   Plus,
//   Search,
//   RefreshCw,
//   Pencil,
//   Trash2,
//   Eye,
//   X,
//   Utensils,
//   CheckCircle,
//   XCircle,
// } from "lucide-react";
// import "./Foods.css";
// import api from "../../services/api";

// interface Food {
//   _id: string;
//   name: string;
//   description: string;
//   price: number;
//   category: string;
//   restaurantId: string;
//   available: boolean;
// }

// interface FoodForm {
//   name: string;
//   description: string;
//   price: string;
//   category: string;
//   restaurantId: string;
//   available: boolean;
// }

// const emptyForm: FoodForm = {
//   name: "",
//   description: "",
//   price: "",
//   category: "",
//   restaurantId: "",
//   available: true,
// };

// function Foods() {
//   const [foods, setFoods] = useState<Food[]>([]);
//   const [loading, setLoading] = useState(true);
//   const [error, setError] = useState("");

//   const [search, setSearch] = useState("");
//   const [categoryFilter, setCategoryFilter] = useState("all");
//   const [availabilityFilter, setAvailabilityFilter] = useState("all");

//   const [showForm, setShowForm] = useState(false);
//   const [showViewModal, setShowViewModal] = useState(false);

//   const [editingFood, setEditingFood] = useState<Food | null>(null);
//   const [selectedFood, setSelectedFood] = useState<Food | null>(null);

//   const [form, setForm] = useState<FoodForm>(emptyForm);
//   const [saving, setSaving] = useState(false);
//   const [deletingId, setDeletingId] = useState<string | null>(null);
//   const foodsQueueRef = useRef<Promise<void>>(Promise.resolve());
//   const foodsRunIdRef = useRef(0);

//   // =========================
//   // FETCH FOODS (progressive FIFO lite queue)
//   // =========================

//   const fetchFoods = () => {
//     const runId = ++foodsRunIdRef.current;

//     const loadBatches = async () => {
//       try {
//         setLoading(true);
//         setError("");

//         const PAGE_SIZE = 20;
//         let skip = 0;
//         let hasMore = true;
//         let accumulated: Food[] = [];

//         while (hasMore && runId === foodsRunIdRef.current) {
//           const response = await api.get("/api/foods/", {
//             params: { lite: true, skip, limit: PAGE_SIZE },
//           });

//           if (runId !== foodsRunIdRef.current) return;

//           const payload = response.data;
//           const batch: Food[] = Array.isArray(payload)
//             ? payload
//             : payload?.foods || payload?.data || [];

//           accumulated = skip === 0 ? batch : [...accumulated, ...batch];
//           setFoods(accumulated);
//           setLoading(false);

//           if (Array.isArray(payload)) {
//             hasMore = false;
//           } else {
//             hasMore = Boolean(payload?.has_more) && batch.length > 0;
//             skip += batch.length;
//           }
//         }
//       } catch (err) {
//         if (runId === foodsRunIdRef.current) {
//           console.error(err);
//           setError("Failed to load foods.");
//         }
//       } finally {
//         if (runId === foodsRunIdRef.current) {
//           setLoading(false);
//         }
//       }
//     };

//     foodsQueueRef.current = foodsQueueRef.current.then(loadBatches);
//   };

//   useEffect(() => {
//     fetchFoods();
//     return () => {
//       foodsRunIdRef.current++;
//     };
//   }, []);

//   // =========================
//   // FORM HANDLERS
//   // =========================

//   const handleInputChange = (
//     e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
//   ) => {
//     const { name, value } = e.target;

//     setForm((prev) => ({
//       ...prev,
//       [name]: value,
//     }));
//   };

//   const handleAvailabilityChange = (
//     e: React.ChangeEvent<HTMLInputElement>
//   ) => {
//     setForm((prev) => ({
//       ...prev,
//       available: e.target.checked,
//     }));
//   };

//   // =========================
//   // OPEN CREATE FORM
//   // =========================

//   const openCreateForm = () => {
//     setEditingFood(null);
//     setForm(emptyForm);
//     setShowForm(true);
//   };

//   // =========================
//   // OPEN EDIT FORM
//   // =========================

//   const openEditForm = (food: Food) => {
//     setEditingFood(food);

//     setForm({
//       name: food.name,
//       description: food.description,
//       price: String(food.price),
//       category: food.category,
//       restaurantId: food.restaurantId,
//       available: food.available,
//     });

//     setShowForm(true);
//   };

//   // =========================
//   // CLOSE FORM
//   // =========================

//   const closeForm = () => {
//     if (saving) return;

//     setShowForm(false);
//     setEditingFood(null);
//     setForm(emptyForm);
//   };

//   // =========================
//   // CREATE / UPDATE
//   // =========================

//   const handleSubmit = async (e: React.FormEvent) => {
//     e.preventDefault();

//     if (
//       !form.name.trim() ||
//       !form.description.trim() ||
//       !form.price ||
//       !form.category.trim() ||
//       !form.restaurantId.trim()
//     ) {
//       setError("Please fill all required fields.");
//       return;
//     }

//     const price = Number(form.price);

//     if (Number.isNaN(price) || price < 0) {
//       setError("Please enter a valid price.");
//       return;
//     }

//     try {
//       setSaving(true);
//       setError("");

//       const foodData = {
//         name: form.name.trim(),
//         description: form.description.trim(),
//         price,
//         category: form.category.trim(),
//         restaurantId: form.restaurantId.trim(),
//         available: form.available,
//       };

//       if (editingFood) {
//         await api.put(
//           `/api/foods/${editingFood._id}`,
//           foodData
//         );
//       } else {
//         await api.post("/api/foods/", foodData);
//       }

//       await fetchFoods();

//       closeForm();
//     } catch (err) {
//       console.error(err);
//       setError(
//         editingFood
//           ? "Failed to update food."
//           : "Failed to create food."
//       );
//     } finally {
//       setSaving(false);
//     }
//   };

//   // =========================
//   // DELETE FOOD
//   // =========================

//   const handleDelete = async (food: Food) => {
//     const confirmed = window.confirm(
//       `Are you sure you want to delete "${food.name}"?`
//     );

//     if (!confirmed) return;

//     try {
//       setDeletingId(food._id);
//       setError("");

//       await api.delete(`/api/foods/${food._id}`);

//       setFoods((prev) =>
//         prev.filter((item) => item._id !== food._id)
//       );

//       if (selectedFood?._id === food._id) {
//         setSelectedFood(null);
//         setShowViewModal(false);
//       }
//     } catch (err) {
//       console.error(err);
//       setError("Failed to delete food.");
//     } finally {
//       setDeletingId(null);
//     }
//   };

//   // =========================
//   // VIEW FOOD
//   // =========================

//   const openViewModal = (food: Food) => {
//     setSelectedFood(food);
//     setShowViewModal(true);
//   };

//   const closeViewModal = () => {
//     setSelectedFood(null);
//     setShowViewModal(false);
//   };

//   // =========================
//   // FILTER
//   // =========================

//   const categories = Array.from(
//     new Set(foods.map((food) => food.category))
//   ).filter(Boolean);

//   const filteredFoods = foods.filter((food) => {
//   const searchText = search.toLowerCase();

//   const foodName = String(food.name ?? "");
//   const description = String(food.description ?? "");
//   const category = String(food.category ?? "");
//   const restaurantId = String(food.restaurantId ?? "");

//   const matchesSearch =
//     foodName.toLowerCase().includes(searchText) ||
//     description.toLowerCase().includes(searchText) ||
//     category.toLowerCase().includes(searchText) ||
//     restaurantId.toLowerCase().includes(searchText);

//   const matchesCategory =
//     categoryFilter === "all" ||
//     category === categoryFilter;

//   const matchesAvailability =
//     availabilityFilter === "all" ||
//     (availabilityFilter === "available" && food.available) ||
//     (availabilityFilter === "unavailable" && !food.available);

//   return (
//     matchesSearch &&
//     matchesCategory &&
//     matchesAvailability
//   );
// });
//   // =========================
//   // STATS
//   // =========================

//   const totalFoods = foods.length;

//   const availableFoods = foods.filter(
//     (food) => food.available
//   ).length;

//   const unavailableFoods = foods.filter(
//     (food) => !food.available
//   ).length;

//   const categoryCount = categories.length;

//   return (
//     <div className="foods-page">

//       {/* ================= HEADER ================= */}

//       <div className="page-header">
//         <div>
//           <div className="page-title-row">
//             <div className="page-title-icon">
//               <Utensils size={22} />
//             </div>

//             <div>
//               <h1>Foods</h1>
//               <p>
//                 Manage menu items, prices, categories and availability.
//               </p>
//             </div>
//           </div>
//         </div>

//         <div className="page-header-actions">
//           <button
//             className="secondary-action-button"
//             onClick={fetchFoods}
//             disabled={loading}
//           >
//             <RefreshCw
//               size={16}
//               className={loading ? "spin" : ""}
//             />
//             Refresh
//           </button>

//           <button
//             className="primary-action-button"
//             onClick={openCreateForm}
//           >
//             <Plus size={17} />
//             Add Food
//           </button>
//         </div>
//       </div>

//       {/* ================= ERROR ================= */}

//       {error && (
//         <div className="food-error-message">
//           {error}

//           <button onClick={() => setError("")}>
//             <X size={15} />
//           </button>
//         </div>
//       )}

//       {/* ================= STATS ================= */}

//       <div className="food-stats-grid">

//         <div className="food-stat-card">
//           <div className="food-stat-icon">
//             <Utensils size={20} />
//           </div>

//           <div>
//             <span>Total Foods</span>
//             <strong>{totalFoods}</strong>
//           </div>
//         </div>

//         <div className="food-stat-card">
//           <div className="food-stat-icon available">
//             <CheckCircle size={20} />
//           </div>

//           <div>
//             <span>Available</span>
//             <strong>{availableFoods}</strong>
//           </div>
//         </div>

//         <div className="food-stat-card">
//           <div className="food-stat-icon unavailable">
//             <XCircle size={20} />
//           </div>

//           <div>
//             <span>Unavailable</span>
//             <strong>{unavailableFoods}</strong>
//           </div>
//         </div>

//         <div className="food-stat-card">
//           <div className="food-stat-icon category">
//             <Utensils size={20} />
//           </div>

//           <div>
//             <span>Categories</span>
//             <strong>{categoryCount}</strong>
//           </div>
//         </div>

//       </div>

//       {/* ================= TOOLBAR ================= */}

//       <div className="food-toolbar">

//         <div className="food-search">
//           <Search size={17} />

//           <input
//             type="text"
//             placeholder="Search food, category or restaurant..."
//             value={search}
//             onChange={(e) => setSearch(e.target.value)}
//           />
//         </div>

//         <select
//           value={categoryFilter}
//           onChange={(e) => setCategoryFilter(e.target.value)}
//         >
//           <option value="all">All Categories</option>

//           {categories.map((category) => (
//             <option key={category} value={category}>
//               {category}
//             </option>
//           ))}
//         </select>

//         <select
//           value={availabilityFilter}
//           onChange={(e) =>
//             setAvailabilityFilter(e.target.value)
//           }
//         >
//           <option value="all">All Status</option>
//           <option value="available">Available</option>
//           <option value="unavailable">Unavailable</option>
//         </select>

//       </div>

//       {/* ================= FOOD LIST ================= */}

//       {loading ? (
//         <div className="food-loading">
//           <RefreshCw className="spin" size={24} />
//           <p>Loading foods...</p>
//         </div>
//       ) : filteredFoods.length === 0 ? (
//         <div className="food-empty">
//           <Utensils size={36} />
//           <h3>No foods found</h3>
//           <p>
//             Try changing your search or filters.
//           </p>
//         </div>
//       ) : (
//         <div className="food-grid">

//           {filteredFoods.map((food, index) => (
//             <div
//               className="food-card"
//               key={food._id}
//               style={{
//                 animationDelay: `${index * 0.05}s`,
//               }}
//             >

//               <div className="food-card-top">

//                 <div className="food-placeholder">
//                   <Utensils size={25} />
//                 </div>

//                 <span
//                   className={`food-availability ${
//                     food.available
//                       ? "available"
//                       : "unavailable"
//                   }`}
//                 >
//                   {food.available
//                     ? "Available"
//                     : "Unavailable"}
//                 </span>

//               </div>

//               <div className="food-card-content">

//                 <div className="food-card-heading">
//                   <div>
//                     <h3>{food.name}</h3>

//                     <span className="food-category">
//                       {food.category}
//                     </span>
//                   </div>

//                   <strong className="food-price">
//                     ₹{food.price.toFixed(2)}
//                   </strong>
//                 </div>

//                 <p className="food-description">
//                   {food.description}
//                 </p>

//                 <div className="food-restaurant">
//                   <span>Restaurant ID</span>
//                   <strong>{food.restaurantId}</strong>
//                 </div>

//               </div>

//               <div className="food-card-actions">

//                 <button
//                   className="food-view-button"
//                   onClick={() => openViewModal(food)}
//                 >
//                   <Eye size={15} />
//                   View
//                 </button>

//                 <button
//                   className="food-edit-button"
//                   onClick={() => openEditForm(food)}
//                 >
//                   <Pencil size={15} />
//                   Edit
//                 </button>

//                 <button
//                   className="food-delete-button"
//                   onClick={() => handleDelete(food)}
//                   disabled={deletingId === food._id}
//                 >
//                   <Trash2 size={15} />

//                   {deletingId === food._id
//                     ? "Deleting..."
//                     : "Delete"}
//                 </button>

//               </div>

//             </div>
//           ))}

//         </div>
//       )}

//       {/* ================= CREATE / EDIT MODAL ================= */}

//       {showForm && (
//         <div
//           className="food-modal-overlay"
//           onClick={closeForm}
//         >
//           <div
//             className="food-modal"
//             onClick={(e) => e.stopPropagation()}
//           >

//             <div className="food-modal-header">

//               <div>
//                 <h2>
//                   {editingFood
//                     ? "Edit Food"
//                     : "Add New Food"}
//                 </h2>

//                 <p>
//                   {editingFood
//                     ? "Update food information."
//                     : "Add a new item to the menu."}
//                 </p>
//               </div>

//               <button
//                 className="food-modal-close"
//                 onClick={closeForm}
//               >
//                 <X size={19} />
//               </button>

//             </div>

//             <form
//               className="food-form"
//               onSubmit={handleSubmit}
//             >

//               <div className="food-form-row">

//                 <div className="food-form-group">
//                   <label>
//                     Food Name
//                   </label>

//                   <input
//                     name="name"
//                     type="text"
//                     value={form.name}
//                     onChange={handleInputChange}
//                     placeholder="e.g. Paneer Butter Masala"
//                     required
//                   />
//                 </div>

//                 <div className="food-form-group">
//                   <label>
//                     Category
//                   </label>

//                   <input
//                     name="category"
//                     type="text"
//                     value={form.category}
//                     onChange={handleInputChange}
//                     placeholder="e.g. Indian"
//                     required
//                   />
//                 </div>

//               </div>

//               <div className="food-form-group">

//                 <label>
//                   Description
//                 </label>

//                 <textarea
//                   name="description"
//                   value={form.description}
//                   onChange={handleInputChange}
//                   placeholder="Enter food description..."
//                   rows={4}
//                   required
//                 />

//               </div>

//               <div className="food-form-row">

//                 <div className="food-form-group">
//                   <label>
//                     Price
//                   </label>

//                   <input
//                     name="price"
//                     type="number"
//                     min="0"
//                     step="0.01"
//                     value={form.price}
//                     onChange={handleInputChange}
//                     placeholder="250"
//                     required
//                   />
//                 </div>

//                 <div className="food-form-group">
//                   <label>
//                     Restaurant ID
//                   </label>

//                   <input
//                     name="restaurantId"
//                     type="text"
//                     value={form.restaurantId}
//                     onChange={handleInputChange}
//                     placeholder="e.g. RES002"
//                     required
//                   />
//                 </div>

//               </div>

//               <label className="food-availability-toggle">

//                 <input
//                   type="checkbox"
//                   checked={form.available}
//                   onChange={handleAvailabilityChange}
//                 />

//                 <span>
//                   Food is currently available
//                 </span>

//               </label>

//               <div className="food-form-actions">

//                 <button
//                   type="button"
//                   className="food-cancel-button"
//                   onClick={closeForm}
//                   disabled={saving}
//                 >
//                   Cancel
//                 </button>

//                 <button
//                   type="submit"
//                   className="food-save-button"
//                   disabled={saving}
//                 >
//                   {saving
//                     ? "Saving..."
//                     : editingFood
//                     ? "Update Food"
//                     : "Create Food"}
//                 </button>

//               </div>

//             </form>

//           </div>
//         </div>
//       )}

//       {/* ================= VIEW MODAL ================= */}

//       {showViewModal && selectedFood && (
//         <div
//           className="food-modal-overlay"
//           onClick={closeViewModal}
//         >
//           <div
//             className="food-view-modal"
//             onClick={(e) => e.stopPropagation()}
//           >

//             <div className="food-modal-header">

//               <div>
//                 <h2>{selectedFood.name}</h2>

//                 <p>
//                   Food details
//                 </p>
//               </div>

//               <button
//                 className="food-modal-close"
//                 onClick={closeViewModal}
//               >
//                 <X size={19} />
//               </button>

//             </div>

//             <div className="food-detail-content">

//               <div className="food-detail-icon">
//                 <Utensils size={32} />
//               </div>

//               <div className="food-detail-main">

//                 <div className="food-detail-price">
//                   ₹{selectedFood.price.toFixed(2)}
//                 </div>

//                 <span
//                   className={`food-availability ${
//                     selectedFood.available
//                       ? "available"
//                       : "unavailable"
//                   }`}
//                 >
//                   {selectedFood.available
//                     ? "Available"
//                     : "Unavailable"}
//                 </span>

//               </div>

//               <div className="food-detail-section">
//                 <span>Category</span>
//                 <strong>
//                   {selectedFood.category}
//                 </strong>
//               </div>

//               <div className="food-detail-section">
//                 <span>Restaurant ID</span>
//                 <strong>
//                   {selectedFood.restaurantId}
//                 </strong>
//               </div>

//               <div className="food-detail-section">
//                 <span>Description</span>
//                 <p>
//                   {selectedFood.description}
//                 </p>
//               </div>

//               <div className="food-detail-section">
//                 <span>Food ID</span>
//                 <strong className="food-id">
//                   {selectedFood._id}
//                 </strong>
//               </div>

//             </div>

//             <div className="food-view-actions">

//               <button
//                 className="food-edit-button"
//                 onClick={() => {
//                   closeViewModal();
//                   openEditForm(selectedFood);
//                 }}
//               >
//                 <Pencil size={15} />
//                 Edit Food
//               </button>

//               <button
//                 className="food-delete-button"
//                 onClick={() => handleDelete(selectedFood)}
//               >
//                 <Trash2 size={15} />
//                 Delete Food
//               </button>

//             </div>

//           </div>
//         </div>
//       )}

//     </div>
//   );
// }

// export default Foods;


import { useEffect, useState } from "react";
import {
  Search,
  RefreshCw,
  Eye,
  X,
  Utensils,
  CheckCircle,
  XCircle,
  Image as ImageIcon,
  Tag,
  Store,
} from "lucide-react";
import "./Foods.css";
import api from "../../services/api";

interface Food {
  _id: string;
  name?: string;
  description?: string;
  price?: number;
  category?: string;
  restaurantId?: string;
  available?: boolean;

  // Possible image fields used by restaurant food uploads
  imageUrl?: string;
  image_url?: string;
  image?: string;
  photo?: string;
  foodImage?: string;
  food_image?: string;
  images?: string[];
  [key: string]: any;
}

function getFoodImage(food: Food): string {
  const imageValue =
    food.imageUrl ||
    food.image_url ||
    food.image ||
    food.photo ||
    food.foodImage ||
    food.food_image ||
    (Array.isArray(food.images) ? food.images[0] : "");

  if (typeof imageValue !== "string" || !imageValue.trim()) {
    return "";
  }

  const image = imageValue.trim();

  if (
    image.startsWith("http://") ||
    image.startsWith("https://") ||
    image.startsWith("data:")
  ) {
    return image;
  }

  const baseURL = api.defaults.baseURL;

  if (baseURL) {
    try {
      return new URL(image, baseURL).toString();
    } catch {
      return image;
    }
  }

  return image;
}

function Foods() {
  const [foods, setFoods] = useState<Food[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [availabilityFilter, setAvailabilityFilter] = useState("all");

  const [selectedFood, setSelectedFood] = useState<Food | null>(null);
  const [showViewModal, setShowViewModal] = useState(false);

  const fetchFoods = async () => {
    try {
      setLoading(true);
      setError("");

      const PAGE_SIZE = 20;
      let skip = 0;
      let hasMore = true;
      let accumulated: Food[] = [];

      while (hasMore) {
        const response = await api.get("/api/foods/", {
          params: {
            lite: true,
            skip,
            limit: PAGE_SIZE,
          },
        });

        const payload = response.data;

        const batch: Food[] = Array.isArray(payload)
          ? payload
          : payload?.foods || payload?.data || [];

        accumulated = [...accumulated, ...batch];
        setFoods([...accumulated]);

        if (Array.isArray(payload)) {
          hasMore = false;
        } else {
          hasMore = Boolean(payload?.has_more) && batch.length > 0;
          skip += batch.length;
        }
      }
    } catch (err) {
      console.error("Failed to load foods:", err);
      setError("Unable to load foods. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchFoods();
  }, []);

  const categories = Array.from(
    new Set(
      foods
        .map((food) => food.category || "")
        .filter(Boolean)
    )
  );

  const filteredFoods = foods.filter((food) => {
    const searchText = search.toLowerCase().trim();

    const matchesSearch =
      String(food.name || "").toLowerCase().includes(searchText) ||
      String(food.description || "").toLowerCase().includes(searchText) ||
      String(food.category || "").toLowerCase().includes(searchText) ||
      String(food.restaurantId || "").toLowerCase().includes(searchText);

    const matchesCategory =
      categoryFilter === "all" ||
      food.category === categoryFilter;

    const matchesAvailability =
      availabilityFilter === "all" ||
      (availabilityFilter === "available" && food.available !== false) ||
      (availabilityFilter === "unavailable" && food.available === false);

    return (
      matchesSearch &&
      matchesCategory &&
      matchesAvailability
    );
  });

  const totalFoods = foods.length;

  const availableFoods = foods.filter(
    (food) => food.available !== false
  ).length;

  const unavailableFoods = foods.filter(
    (food) => food.available === false
  ).length;

  const openViewModal = (food: Food) => {
    setSelectedFood(food);
    setShowViewModal(true);
  };

  const closeViewModal = () => {
    setSelectedFood(null);
    setShowViewModal(false);
  };

  const formatPrice = (price?: number) =>
    `₹${Number(price || 0).toFixed(2)}`;

  return (
    <div className="foods-page">

      {/* HEADER */}
      <div className="foods-header">
        <div className="foods-heading">
          <div className="foods-heading-icon">
            <Utensils size={23} />
          </div>

          <div>
            <h1>Foods</h1>
            <p>
              View food items uploaded by restaurants.
            </p>
          </div>
        </div>

        <button
          className="foods-refresh-button"
          onClick={fetchFoods}
          disabled={loading}
        >
          <RefreshCw
            size={16}
            className={loading ? "foods-spin" : ""}
          />
          Refresh
        </button>
      </div>

      {/* ERROR */}
      {error && (
        <div className="foods-error">
          <span>{error}</span>
          <button onClick={() => setError("")}>
            <X size={16} />
          </button>
        </div>
      )}

      {/* STATISTICS */}
      <div className="foods-stats">

        <div className="foods-stat-card">
          <div className="foods-stat-icon total">
            <Utensils size={21} />
          </div>
          <div>
            <span>Total Foods</span>
            <strong>{totalFoods}</strong>
          </div>
        </div>

        <div className="foods-stat-card">
          <div className="foods-stat-icon available">
            <CheckCircle size={21} />
          </div>
          <div>
            <span>Available</span>
            <strong>{availableFoods}</strong>
          </div>
        </div>

        <div className="foods-stat-card">
          <div className="foods-stat-icon unavailable">
            <XCircle size={21} />
          </div>
          <div>
            <span>Unavailable</span>
            <strong>{unavailableFoods}</strong>
          </div>
        </div>

        <div className="foods-stat-card">
          <div className="foods-stat-icon categories">
            <Tag size={21} />
          </div>
          <div>
            <span>Categories</span>
            <strong>{categories.length}</strong>
          </div>
        </div>

      </div>

      {/* SEARCH AND FILTERS */}
      <div className="foods-toolbar">

        <div className="foods-search">
          <Search size={18} />

          <input
            type="text"
            placeholder="Search food, category or restaurant..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />

          {search && (
            <button
              className="foods-clear-search"
              onClick={() => setSearch("")}
              aria-label="Clear search"
            >
              <X size={16} />
            </button>
          )}
        </div>

        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
        >
          <option value="all">All Categories</option>
          {categories.map((category) => (
            <option key={category} value={category}>
              {category}
            </option>
          ))}
        </select>

        <select
          value={availabilityFilter}
          onChange={(e) => setAvailabilityFilter(e.target.value)}
        >
          <option value="all">All Status</option>
          <option value="available">Available</option>
          <option value="unavailable">Unavailable</option>
        </select>

      </div>

      {/* RESULT COUNT */}
      {!loading && (
        <div className="foods-results-info">
          Showing <strong>{filteredFoods.length}</strong> of{" "}
          <strong>{totalFoods}</strong> food items
        </div>
      )}

      {/* FOOD LIST */}
      {loading ? (
        <div className="foods-loading">
          <RefreshCw size={28} className="foods-spin" />
          <p>Loading food items...</p>
        </div>
      ) : filteredFoods.length === 0 ? (
        <div className="foods-empty">
          <Utensils size={42} />
          <h3>No foods found</h3>
          <p>
            {foods.length === 0
              ? "No food items have been uploaded by restaurants yet."
              : "Try changing your search or filters."}
          </p>
          {(search || categoryFilter !== "all" || availabilityFilter !== "all") && (
            <button
              onClick={() => {
                setSearch("");
                setCategoryFilter("all");
                setAvailabilityFilter("all");
              }}
            >
              Clear Filters
            </button>
          )}
        </div>
      ) : (
        <div className="foods-grid">
          {filteredFoods.map((food, index) => {
            const imageUrl = getFoodImage(food);

            return (
              <article
                className="foods-card"
                key={food._id}
                style={{ animationDelay: `${index * 0.04}s` }}
              >
                <div className="foods-card-image">
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={food.name || "Food"}
                      loading="lazy"
                      onError={(e) => {
                        e.currentTarget.style.display = "none";
                      }}
                    />
                  ) : (
                    <div className="foods-image-placeholder">
                      <ImageIcon size={35} />
                      <span>No image available</span>
                    </div>
                  )}

                  <span
                    className={`foods-status ${
                      food.available === false
                        ? "unavailable"
                        : "available"
                    }`}
                  >
                    {food.available === false
                      ? "Unavailable"
                      : "Available"}
                  </span>
                </div>

                <div className="foods-card-body">
                  <div className="foods-card-title-row">
                    <div className="foods-card-title">
                      <h3>{food.name || "Unnamed Food"}</h3>
                      <span className="foods-category">
                        {food.category || "Uncategorized"}
                      </span>
                    </div>

                    <strong className="foods-price">
                      {formatPrice(food.price)}
                    </strong>
                  </div>

                  <p className="foods-description">
                    {food.description || "No description available."}
                  </p>

                  <div className="foods-restaurant-info">
                    <Store size={15} />
                    <span>Restaurant ID</span>
                    <strong>{food.restaurantId || "Not available"}</strong>
                  </div>

                  <button
                    className="foods-view-button"
                    onClick={() => openViewModal(food)}
                  >
                    <Eye size={16} />
                    View Food Details
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* VIEW DETAILS MODAL */}
      {showViewModal && selectedFood && (
        <div
          className="foods-modal-overlay"
          onClick={closeViewModal}
        >
          <div
            className="foods-detail-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="foods-modal-header">
              <div>
                <span className="foods-modal-eyebrow">
                  FOOD INFORMATION
                </span>
                <h2>{selectedFood.name || "Food Details"}</h2>
              </div>

              <button
                className="foods-modal-close"
                onClick={closeViewModal}
                aria-label="Close"
              >
                <X size={20} />
              </button>
            </div>

            <div className="foods-modal-content">
              <div className="foods-detail-image">
                {getFoodImage(selectedFood) ? (
                  <img
                    src={getFoodImage(selectedFood)}
                    alt={selectedFood.name || "Food"}
                    onError={(e) => {
                      e.currentTarget.style.display = "none";
                    }}
                  />
                ) : (
                  <div className="foods-image-placeholder">
                    <ImageIcon size={38} />
                    <span>No image available</span>
                  </div>
                )}
              </div>

              <div className="foods-detail-price-row">
                <strong>{formatPrice(selectedFood.price)}</strong>

                <span
                  className={`foods-status ${
                    selectedFood.available === false
                      ? "unavailable"
                      : "available"
                  }`}
                >
                  {selectedFood.available === false
                    ? "Unavailable"
                    : "Available"}
                </span>
              </div>

              <div className="foods-detail-item">
                <span>Category</span>
                <strong>
                  {selectedFood.category || "Not available"}
                </strong>
              </div>

              <div className="foods-detail-item">
                <span>Restaurant ID</span>
                <strong>
                  {selectedFood.restaurantId || "Not available"}
                </strong>
              </div>

              <div className="foods-detail-item">
                <span>Description</span>
                <p>
                  {selectedFood.description || "No description available."}
                </p>
              </div>

              <div className="foods-detail-item">
                <span>Food ID</span>
                <strong className="foods-id">
                  {selectedFood._id}
                </strong>
              </div>
            </div>

            <div className="foods-modal-footer">
              <button onClick={closeViewModal}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

export default Foods;