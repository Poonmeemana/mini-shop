"use client";

import Link from "next/link";
import { useCartStore, type CartItem } from "@/store/cart";

export default function CartPage() {
  const items = useCartStore((s) => s.items);
  const updateQuantity = useCartStore((s) => s.updateQuantity);
  const removeItem = useCartStore((s) => s.removeItem);
  const clearCart = useCartStore((s) => s.clearCart);
  const total = useCartStore((s) => s.getTotal());

  return (
    <div className="min-h-screen">
      <header className="border-b bg-white">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <Link href="/products" className="text-sm text-muted-foreground hover:underline">
            ← Continue Shopping
          </Link>
        </div>
      </header>

      <div className="max-w-3xl mx-auto px-4 py-8">
        <h1 className="text-2xl font-bold mb-6">Shopping Cart</h1>

        {items.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-muted-foreground mb-4">Your cart is empty</p>
            <Link
              href="/products"
              className="inline-flex rounded-md bg-primary px-6 py-3 text-primary-foreground hover:bg-primary/90"
            >
              Browse Products
            </Link>
          </div>
        ) : (
          <>
            <div className="space-y-4">
              {items.map((item) => (
                <div
                  key={item.product_id}
                  className="flex items-center gap-4 border rounded-lg p-4"
                >
                  <div className="w-16 h-16 bg-muted rounded flex items-center justify-center text-2xl">
                    📦
                  </div>
                  <div className="flex-1">
                    <h3 className="font-medium">{item.name}</h3>
                    <p className="text-sm text-muted-foreground">
                      ${item.price.toFixed(2)} each
                    </p>
                  </div>
                  <div className="flex items-center border rounded-md">
                    <button
                      onClick={() =>
                        updateQuantity(item.product_id, item.quantity - 1)
                      }
                      className="px-2 py-1 hover:bg-accent text-sm"
                    >
                      -
                    </button>
                    <span className="px-3 py-1 border-x text-sm">
                      {item.quantity}
                    </span>
                    <button
                      onClick={() =>
                        updateQuantity(item.product_id, item.quantity + 1)
                      }
                      className="px-2 py-1 hover:bg-accent text-sm"
                    >
                      +
                    </button>
                  </div>
                  <p className="font-semibold w-20 text-right">
                    ${(item.price * item.quantity).toFixed(2)}
                  </p>
                  <button
                    onClick={() => removeItem(item.product_id)}
                    className="text-destructive hover:underline text-sm"
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>

            <div className="mt-8 border-t pt-6 space-y-4">
              <div className="flex justify-between text-lg font-bold">
                <span>Total</span>
                <span>${total.toFixed(2)}</span>
              </div>
              <div className="flex gap-4">
                <button
                  onClick={clearCart}
                  className="rounded-md border px-6 py-3 text-sm hover:bg-accent"
                >
                  Clear Cart
                </button>
                <Link
                  href="/checkout"
                  className="flex-1 text-center rounded-md bg-primary px-6 py-3 text-primary-foreground font-medium hover:bg-primary/90"
                >
                  Proceed to Checkout
                </Link>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
