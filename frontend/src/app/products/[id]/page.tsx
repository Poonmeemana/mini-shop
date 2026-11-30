"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api, type Product } from "@/lib/api";
import { useCartStore } from "@/store/cart";

export default function ProductDetailPage() {
  const params = useParams();
  const [product, setProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState(true);
  const [quantity, setQuantity] = useState(1);
  const addItem = useCartStore((s) => s.addItem);

  useEffect(() => {
    if (params.id) {
      api
        .getProduct(params.id as string)
        .then(setProduct)
        .finally(() => setLoading(false));
    }
  }, [params.id]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        Loading...
      </div>
    );
  }

  if (!product) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        Product not found
      </div>
    );
  }

  const available = product.inventory?.available ?? 0;

  return (
    <div className="min-h-screen">
      <header className="border-b bg-white">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <Link href="/products" className="text-sm text-muted-foreground hover:underline">
            ← Back to Products
          </Link>
        </div>
      </header>

      <div className="max-w-4xl mx-auto px-4 py-8">
        <div className="grid md:grid-cols-2 gap-8">
          <div className="aspect-square bg-muted rounded-lg flex items-center justify-center text-8xl">
            📦
          </div>

          <div className="space-y-4">
            <h1 className="text-3xl font-bold">{product.name}</h1>
            <p className="text-3xl font-bold text-primary">
              ${Number(product.price).toFixed(2)}
            </p>

            {product.description && (
              <p className="text-muted-foreground">{product.description}</p>
            )}

            <div className="flex items-center gap-2">
              <span
                className={`text-sm px-3 py-1 rounded-full ${
                  available > 0
                    ? "bg-green-100 text-green-700"
                    : "bg-red-100 text-red-700"
                }`}
              >
                {available > 0 ? `${available} in stock` : "Out of stock"}
              </span>
            </div>

            {available > 0 && (
              <div className="flex items-center gap-4 pt-4">
                <div className="flex items-center border rounded-md">
                  <button
                    onClick={() => setQuantity(Math.max(1, quantity - 1))}
                    className="px-3 py-2 hover:bg-accent"
                  >
                    -
                  </button>
                  <span className="px-4 py-2 border-x">{quantity}</span>
                  <button
                    onClick={() =>
                      setQuantity(Math.min(available, quantity + 1))
                    }
                    className="px-3 py-2 hover:bg-accent"
                  >
                    +
                  </button>
                </div>
                <button
                  onClick={() => {
                    addItem(
                      {
                        product_id: product.id,
                        name: product.name,
                        price: Number(product.price),
                        image_url: product.image_url,
                      },
                      quantity,
                    );
                    setQuantity(1);
                  }}
                  className="flex-1 rounded-md bg-primary px-6 py-3 text-primary-foreground font-medium hover:bg-primary/90"
                >
                  Add to Cart
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
