"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type ProductListItem, type Category } from "@/lib/api";
import { useCartStore } from "@/store/cart";

export default function ProductsPage() {
  const [products, setProducts] = useState<ProductListItem[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const addItem = useCartStore((s) => s.addItem);
  const cartCount = useCartStore((s) => s.getItemCount());

  useEffect(() => {
    api.getCategories().then((r) => setCategories(r.items));
  }, []);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (selectedCategory) params.set("category_id", selectedCategory);
    if (search) params.set("search", search);
    api
      .getProducts(params.toString())
      .then((r) => setProducts(r.items))
      .finally(() => setLoading(false));
  }, [selectedCategory, search]);

  return (
    <div className="min-h-screen">
      {/* Header */}
      <header className="border-b bg-white sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link href="/" className="text-xl font-bold">
            Mini Shop
          </Link>
          <div className="flex items-center gap-4">
            <Link
              href="/cart"
              className="relative inline-flex items-center gap-1 rounded-md border px-4 py-2 text-sm hover:bg-accent"
            >
              🛒 Cart
              {cartCount > 0 && (
                <span className="absolute -top-2 -right-2 bg-primary text-primary-foreground rounded-full w-5 h-5 text-xs flex items-center justify-center">
                  {cartCount}
                </span>
              )}
            </Link>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 py-8">
        {/* Filters */}
        <div className="flex gap-4 mb-8 flex-wrap">
          <input
            type="text"
            placeholder="Search products..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="border rounded-md px-4 py-2 w-64"
          />
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="border rounded-md px-4 py-2"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        {/* Product Grid */}
        {loading ? (
          <div className="text-center py-12 text-muted-foreground">
            Loading...
          </div>
        ) : products.length === 0 ? (
          <div className="text-center py-12 text-muted-foreground">
            No products found
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
            {products.map((product) => (
              <div
                key={product.id}
                className="border rounded-lg overflow-hidden hover:shadow-md transition-shadow"
              >
                <div className="aspect-square bg-muted flex items-center justify-center text-4xl">
                  📦
                </div>
                <div className="p-4 space-y-2">
                  <Link
                    href={`/products/${product.id}`}
                    className="font-semibold hover:underline line-clamp-1"
                  >
                    {product.name}
                  </Link>
                  <div className="flex items-center justify-between">
                    <span className="text-lg font-bold">
                      ${Number(product.price).toFixed(2)}
                    </span>
                    <span
                      className={`text-xs px-2 py-1 rounded-full ${
                        (product.available_quantity ?? 0) > 0
                          ? "bg-green-100 text-green-700"
                          : "bg-red-100 text-red-700"
                      }`}
                    >
                      {(product.available_quantity ?? 0) > 0
                        ? `${product.available_quantity} in stock`
                        : "Out of stock"}
                    </span>
                  </div>
                  <button
                    onClick={() =>
                      addItem({
                        product_id: product.id,
                        name: product.name,
                        price: Number(product.price),
                        image_url: product.image_url,
                      })
                    }
                    disabled={(product.available_quantity ?? 0) <= 0}
                    className="w-full mt-2 rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Add to Cart
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
