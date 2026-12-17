import { API_URL } from "./api";

export interface RestaurantItem {
  _id: string;
  name?: string;
  description?: string;
  address?: string;
  image?: string | null;
  logo?: string | null;
  status?: string;
  rating?: number;
}

export interface FoodItem {
  _id?: string;
  id?: string;
  name?: string;
  food_name?: string;
  description?: string;
  category?: string;
  price?: number;
  image?: string | null;
  available?: boolean;
  availability?: boolean;
  restaurant_id?: string;
  restaurantId?: string;
  restaurant_name?: string;
}

const RESTAURANT_BATCH_SIZE = 3;
const ALL_FOODS_BATCH_SIZE = 8;
const IMAGE_QUEUE_CONCURRENCY = 2;

export function resolveMediaUrl(raw?: string | null): string {
  if (!raw) return "";
  const trimmed = raw.trim();
  if (!trimmed) return "";
  if (
    trimmed.startsWith("http://") ||
    trimmed.startsWith("https://") ||
    trimmed.startsWith("data:")
  ) {
    return trimmed;
  }
  const normalized = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
  return `${API_URL}${normalized}`;
}

export interface QueueSnapshot {
  restaurants: RestaurantItem[];
  restaurantsTotal: number;
  restaurantsLoadingInitial: boolean;
  restaurantsLoadingMore: boolean;
  restaurantsError: string;
  preloadedRestaurantIds: string[];
  menusByRestaurant: Record<string, FoodItem[]>;
  allFoods: FoodItem[];
  allFoodsTotal: number;
  allFoodsLoadingInitial: boolean;
  allFoodsLoadingMore: boolean;
}

const listeners = new Set<() => void>();

let restaurants: RestaurantItem[] = [];
let restaurantsTotal = 0;
let restaurantsLoadingInitial = false;
let restaurantsLoadingMore = false;
let restaurantsHasMore = true;
let restaurantsError = "";
let restaurantQueueStarted = false;

const menusByRestaurant: Record<string, FoodItem[]> = {};
const menuRequestsInFlight = new Map<string, Promise<FoodItem[]>>();
const preloadedRestaurantIds = new Set<string>();

const menuPreloadQueue: string[] = [];
let menuWorkerRunning = false;

const imageQueue: string[] = [];
const preloadedImages = new Set<string>();
const imageInFlight = new Map<string, Promise<void>>();
let activeImageLoads = 0;

let allFoods: FoodItem[] = [];
let allFoodsTotal = 0;
let allFoodsLoadingInitial = false;
let allFoodsLoadingMore = false;
let allFoodsHasMore = true;
let allFoodsStarted = false;

function buildSnapshot(): QueueSnapshot {
  return {
    restaurants: [...restaurants],
    restaurantsTotal,
    restaurantsLoadingInitial,
    restaurantsLoadingMore,
    restaurantsError,
    preloadedRestaurantIds: Array.from(preloadedRestaurantIds),
    menusByRestaurant: { ...menusByRestaurant },
    allFoods: [...allFoods],
    allFoodsTotal,
    allFoodsLoadingInitial,
    allFoodsLoadingMore,
  };
}

let cachedSnapshot: QueueSnapshot = buildSnapshot();

function emitChange(): void {
  cachedSnapshot = buildSnapshot();
  listeners.forEach((listener) => listener());
}

export function subscribeQueue(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function getQueueSnapshot(): QueueSnapshot {
  return cachedSnapshot;
}

function pumpImageQueue(): void {
  if (typeof window === "undefined") return;

  while (activeImageLoads < IMAGE_QUEUE_CONCURRENCY && imageQueue.length > 0) {
    const nextUrl = imageQueue.shift();
    if (!nextUrl || preloadedImages.has(nextUrl)) {
      continue;
    }

    activeImageLoads += 1;

    const loadPromise = new Promise<void>((resolve) => {
      const img = new Image();
      img.decoding = "async";
      img.onload = () => {
        preloadedImages.add(nextUrl);
        resolve();
      };
      img.onerror = () => {
        resolve();
      };
      img.src = nextUrl;
    }).finally(() => {
      activeImageLoads = Math.max(0, activeImageLoads - 1);
      imageInFlight.delete(nextUrl);
      pumpImageQueue();
    });

    imageInFlight.set(nextUrl, loadPromise);
  }
}

export function enqueueImages(urls: Array<string | null | undefined>, prioritize = false): void {
  const unique = urls
    .map((u) => resolveMediaUrl(u))
    .filter((u) => Boolean(u) && !preloadedImages.has(u) && !imageInFlight.has(u));

  if (unique.length === 0) return;

  if (prioritize) {
    for (let i = unique.length - 1; i >= 0; i -= 1) {
      const url = unique[i];
      if (!imageQueue.includes(url)) {
        imageQueue.unshift(url);
      }
    }
  } else {
    unique.forEach((url) => {
      if (!imageQueue.includes(url)) {
        imageQueue.push(url);
      }
    });
  }

  pumpImageQueue();
}

function normalizeFood(food: FoodItem, restaurantNameMap: Map<string, string>): FoodItem {
  const rid = String(food.restaurant_id || food.restaurantId || "");
  return {
    ...food,
    restaurant_id: rid,
    restaurantId: rid,
    image: resolveMediaUrl(food.image),
    restaurant_name:
      food.restaurant_name ||
      (rid ? restaurantNameMap.get(rid) : undefined) ||
      "Restaurant details unavailable",
  };
}

function getRestaurantNameMap(): Map<string, string> {
  const map = new Map<string, string>();
  restaurants.forEach((r) => {
    if (r._id && r.name) {
      map.set(String(r._id), r.name);
    }
  });
  return map;
}

async function fetchRestaurantMenuFromApi(
  restaurantId: string,
  prioritizeImages: boolean
): Promise<FoodItem[]> {
  if (menusByRestaurant[restaurantId]) {
    return menusByRestaurant[restaurantId];
  }

  const existing = menuRequestsInFlight.get(restaurantId);
  if (existing) {
    return existing;
  }

  const request = (async () => {
    const response = await fetch(
      `${API_URL}/api/foods/?restaurant_id=${encodeURIComponent(restaurantId)}&lite=true`
    );

    if (!response.ok) {
      throw new Error("Unable to load menu items for this restaurant.");
    }

    const payload = await response.json();
    const rawFoods: FoodItem[] = Array.isArray(payload)
      ? payload
      : payload.foods || [];

    const nameMap = getRestaurantNameMap();
    const normalized = rawFoods.map((item) => normalizeFood(item, nameMap));

    menusByRestaurant[restaurantId] = normalized;
    preloadedRestaurantIds.add(restaurantId);
    emitChange();

    enqueueImages(
      normalized.map((item) => item.image),
      prioritizeImages
    );

    return normalized;
  })().finally(() => {
    menuRequestsInFlight.delete(restaurantId);
  });

  menuRequestsInFlight.set(restaurantId, request);
  return request;
}

async function runMenuPreloadWorker(): Promise<void> {
  if (menuWorkerRunning) return;
  menuWorkerRunning = true;

  try {
    while (menuPreloadQueue.length > 0) {
      const nextId = menuPreloadQueue.shift();
      if (!nextId || menusByRestaurant[nextId]) {
        continue;
      }
      try {
        await fetchRestaurantMenuFromApi(nextId, false);
      } catch (err) {
        console.error("Background menu preload failed:", nextId, err);
      }
    }
  } finally {
    menuWorkerRunning = false;
  }
}

function enqueueRestaurantMenus(ids: string[]): void {
  ids.forEach((id) => {
    if (id && !menusByRestaurant[id] && !menuPreloadQueue.includes(id)) {
      menuPreloadQueue.push(id);
    }
  });
  void runMenuPreloadWorker();
}

export async function ensureRestaurantMenuLoaded(restaurantId: string): Promise<FoodItem[]> {
  if (menusByRestaurant[restaurantId]) {
    enqueueImages(
      menusByRestaurant[restaurantId].map((item) => item.image),
      true
    );
    return menusByRestaurant[restaurantId];
  }

  // Promote to the front of the preload queue if queued.
  const idx = menuPreloadQueue.indexOf(restaurantId);
  if (idx !== -1) {
    menuPreloadQueue.splice(idx, 1);
  }

  return fetchRestaurantMenuFromApi(restaurantId, true);
}

export async function startRestaurantQueue(): Promise<void> {
  if (restaurantQueueStarted) return;
  restaurantQueueStarted = true;

  restaurantsError = "";
  restaurantsLoadingInitial = restaurants.length === 0;
  restaurantsLoadingMore = true;
  emitChange();

  try {
    let skip = restaurants.length;

    while (restaurantsHasMore) {
      let response = await fetch(
        `${API_URL}/api/restaurants/?skip=${skip}&limit=${RESTAURANT_BATCH_SIZE}&lite=true`
      );

      if (!response.ok && response.status >= 500) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        response = await fetch(
          `${API_URL}/api/restaurants/?skip=${skip}&limit=${RESTAURANT_BATCH_SIZE}&lite=true`
        );
      }

      if (!response.ok) {
        throw new Error("Unable to load restaurants. Please try again.");
      }

      const payload = await response.json();
      const batch: RestaurantItem[] = (payload.restaurants || []).map(
        (r: RestaurantItem) => ({
          ...r,
          image: resolveMediaUrl(r.image || r.logo),
        })
      );

      const seen = new Set(restaurants.map((r) => r._id));
      const newItems = batch.filter((r) => !seen.has(r._id));

      if (newItems.length > 0) {
        restaurants = [...restaurants, ...newItems];
      }

      restaurantsTotal = Number(payload.total_all ?? restaurants.length);
      restaurantsHasMore = Boolean(payload.has_more) && batch.length > 0;
      restaurantsLoadingInitial = false;
      emitChange();

      // Queue visible restaurant logos first, then sequentially preload each restaurant's menu & dishes.
      enqueueImages(
        newItems.map((r) => r.image),
        skip === 0
      );
      enqueueRestaurantMenus(newItems.map((r) => r._id));

      skip += batch.length;
      if (!restaurantsHasMore) break;
    }
  } catch (err) {
    restaurantsError =
      err instanceof Error
        ? err.message
        : "Something went wrong while loading restaurants.";
    restaurantQueueStarted = false;
  } finally {
    restaurantsLoadingInitial = false;
    restaurantsLoadingMore = false;
    emitChange();
  }
}

export async function retryRestaurantQueue(): Promise<void> {
  restaurantQueueStarted = false;
  restaurantsHasMore = true;
  restaurantsError = "";
  await startRestaurantQueue();
}

export interface CartItemSummary {
  cart_item_id?: string;
  food_id: string;
  name: string;
  category: string;
  base_price?: number;
  customization_total?: number;
  price: number;
  quantity: number;
  subtotal: number;
  customizations?: Array<{
    group?: string;
    name?: string;
    option: string;
    additional_price: number;
  }>;
  special_instructions?: string;
  image?: string;
  image_url?: string;
  food_image?: string;
}

export interface CartSummary {
  items: CartItemSummary[];
  total_items: number;
  total_price: number;
}

let cachedCartSummary: CartSummary | null = null;

export function getCachedCartSummary(): CartSummary | null {
  return cachedCartSummary;
}

export function setCachedCartSummary(next: CartSummary | null): void {
  cachedCartSummary = next
    ? {
        items: [...(next.items || [])],
        total_items: Number(next.total_items || 0),
        total_price: Number(next.total_price || 0),
      }
    : null;

  if (next?.items?.length) {
    enqueueImages(
      next.items.map((item) => item.image_url || item.image || item.food_image),
      true
    );
  }
}

let cartMutationQueue: Promise<unknown> = Promise.resolve();

/** Execute cart writes in strict FIFO order so rapid clicks never race on MongoDB carts.items. */
export function enqueueCartMutation<T>(task: () => Promise<T>): Promise<T> {
  const queued = cartMutationQueue.then(task, task);
  cartMutationQueue = queued.catch(() => undefined);
  return queued;
}

export async function startAllFoodsProgressiveLoad(): Promise<void> {
  if (allFoodsStarted) return;
  allFoodsStarted = true;

  allFoodsLoadingInitial = allFoods.length === 0;
  allFoodsLoadingMore = true;
  emitChange();

  try {
    await startRestaurantQueue();
    const nameMap = getRestaurantNameMap();
    let skip = allFoods.length;

    while (allFoodsHasMore) {
      const response = await fetch(
        `${API_URL}/api/foods/?skip=${skip}&limit=${ALL_FOODS_BATCH_SIZE}&lite=true`
      );

      if (!response.ok) {
        throw new Error("Unable to load menu. Please try again.");
      }

      const payload = await response.json();
      const rawBatch: FoodItem[] = Array.isArray(payload)
        ? payload
        : payload.foods || [];

      const normalizedBatch = rawBatch.map((f) => normalizeFood(f, nameMap));
      const seen = new Set(allFoods.map((f) => String(f._id || f.id || "")));
      const newItems = normalizedBatch.filter(
        (f) => !seen.has(String(f._id || f.id || ""))
      );

      if (newItems.length > 0) {
        allFoods = [...allFoods, ...newItems];
      }

      allFoodsTotal = Number(payload.total_all ?? allFoods.length);
      allFoodsHasMore = Boolean(payload.has_more) && rawBatch.length > 0;
      allFoodsLoadingInitial = false;
      emitChange();

      enqueueImages(
        newItems.map((f) => f.image),
        skip === 0
      );

      skip += rawBatch.length;
      if (!allFoodsHasMore) break;
    }
  } finally {
    allFoodsLoadingInitial = false;
    allFoodsLoadingMore = false;
    emitChange();
  }
}
