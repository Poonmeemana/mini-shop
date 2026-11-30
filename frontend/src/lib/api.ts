const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

type FetchOptions = {
  method?: string;
  body?: unknown;
  token?: string;
};

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

export async function apiFetch<T>(
  path: string,
  options: FetchOptions = {},
): Promise<T> {
  const { method = "GET", body, token } = options;

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Unknown error" }));
    throw new ApiError(res.status, error.detail || "Request failed");
  }

  return res.json();
}

// Typed API helpers
export const api = {
  // Categories
  getCategories: (params?: string) =>
    apiFetch<PaginatedResponse<Category>>(`/categories${params ? `?${params}` : ""}`),
  getCategory: (id: string) => apiFetch<Category>(`/categories/${id}`),

  // Products
  getProducts: (params?: string) =>
    apiFetch<PaginatedResponse<ProductListItem>>(`/products${params ? `?${params}` : ""}`),
  getProduct: (id: string) => apiFetch<Product>(`/products/${id}`),

  // Orders (require token)
  createOrder: (data: OrderCreateInput, token: string) =>
    apiFetch<Order>("/orders", { method: "POST", body: data, token }),
  getOrders: (token: string, params?: string) =>
    apiFetch<PaginatedResponse<OrderListItem>>(`/orders${params ? `?${params}` : ""}`, { token }),
  getOrder: (id: string, token: string) =>
    apiFetch<Order>(`/orders/${id}`, { token }),
  cancelOrder: (id: string, reason: string | undefined, token: string) =>
    apiFetch<Order>(`/orders/${id}/cancel`, { method: "POST", body: { reason }, token }),

  // Admin
  createCategory: (data: CategoryCreateInput, token: string) =>
    apiFetch<Category>("/categories", { method: "POST", body: data, token }),
  createProduct: (data: ProductCreateInput, token: string) =>
    apiFetch<Product>("/products", { method: "POST", body: data, token }),
  restockProduct: (productId: string, data: StockAdjustment, token: string) =>
    apiFetch<Inventory>(`/inventory/${productId}/restock`, { method: "POST", body: data, token }),
  confirmOrder: (id: string, token: string) =>
    apiFetch<Order>(`/orders/${id}/confirm`, { method: "POST", token }),
  getDashboard: (token: string) => apiFetch<DashboardData>("/admin/dashboard", { token }),
};

// Types
export type PaginatedResponse<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

export type Category = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  parent_id: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type ProductListItem = {
  id: string;
  name: string;
  slug: string;
  price: number;
  category_id: string;
  image_url: string | null;
  is_active: boolean;
  available_quantity: number | null;
};

export type Product = ProductListItem & {
  description: string | null;
  created_at: string;
  updated_at: string;
  inventory: {
    quantity: number;
    reserved: number;
    available: number;
    low_stock_threshold: number;
  } | null;
};

export type OrderListItem = {
  id: string;
  order_number: string;
  status: string;
  total_amount: number;
  created_at: string;
};

export type OrderItem = {
  id: string;
  product_id: string;
  quantity: number;
  unit_price: number;
  total_price: number;
};

export type Order = OrderListItem & {
  user_id: string;
  idempotency_key: string;
  shipping_address: Record<string, string> | null;
  notes: string | null;
  updated_at: string;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  items: OrderItem[];
};

export type Inventory = {
  id: string;
  product_id: string;
  quantity: number;
  reserved: number;
  available: number;
  low_stock_threshold: number;
  updated_at: string;
};

export type DashboardData = {
  total_products: number;
  active_products: number;
  total_orders: number;
  orders_by_status: Record<string, number>;
  total_revenue: number;
  low_stock_count: number;
};

// Input types
export type CategoryCreateInput = {
  name: string;
  description?: string;
  parent_id?: string;
};

export type ProductCreateInput = {
  name: string;
  description?: string;
  price: number;
  category_id: string;
  image_url?: string;
};

export type OrderCreateInput = {
  items: { product_id: string; quantity: number }[];
  idempotency_key: string;
  shipping_address?: Record<string, string>;
  notes?: string;
};

export type StockAdjustment = {
  quantity_change: number;
  notes?: string;
};
