export type LowStockItem =
  | string
  | {
      _id?: string;
      ingredient_name?: string;
      name?: string;
      quantity?: number;
      unit?: string;
      minimum_stock?: number;
    };

export const formatLowStockItem = (item: LowStockItem): string => {
  if (typeof item === "string") return item;
  const name = item.ingredient_name || item.name || "Unknown ingredient";
  if (item.quantity !== undefined) {
    const unit = item.unit || "";
    const min = item.minimum_stock ?? 0;
    return `${name} (${item.quantity} ${unit} / min ${min} ${unit})`.trim();
  }
  return name;
};

export const getLowStockItemKey = (item: LowStockItem, index: number): string | number =>
  typeof item === "string" ? index : item._id || index;
