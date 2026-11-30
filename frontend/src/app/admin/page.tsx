"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type DashboardData } from "@/lib/api";

// In a real app, this token would come from Better Auth
const ADMIN_TOKEN = ""; // Set via auth flow

export default function AdminPage() {
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!ADMIN_TOKEN) {
      setError("Admin authentication required. Set up Better Auth to access this page.");
      return;
    }
    api
      .getDashboard(ADMIN_TOKEN)
      .then(setDashboard)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="min-h-screen">
      <header className="border-b bg-white">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <h1 className="text-xl font-bold">Admin Panel</h1>
          <Link href="/" className="text-sm text-muted-foreground hover:underline">
            ← Back to Shop
          </Link>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 py-8">
        {error ? (
          <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-6 text-center">
            <p className="text-yellow-800">{error}</p>
            <p className="text-sm text-yellow-600 mt-2">
              The admin panel requires authentication via Better Auth.
              Once configured, you&apos;ll see dashboard stats, product management,
              and order management here.
            </p>
          </div>
        ) : !dashboard ? (
          <div className="text-center py-12 text-muted-foreground">Loading...</div>
        ) : (
          <>
            {/* Stats Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
              <StatCard
                title="Total Products"
                value={dashboard.total_products}
                subtitle={`${dashboard.active_products} active`}
              />
              <StatCard
                title="Total Orders"
                value={dashboard.total_orders}
              />
              <StatCard
                title="Revenue"
                value={`$${dashboard.total_revenue.toFixed(2)}`}
              />
              <StatCard
                title="Low Stock"
                value={dashboard.low_stock_count}
                alert={dashboard.low_stock_count > 0}
              />
            </div>

            {/* Order Status Breakdown */}
            <div className="border rounded-lg p-6">
              <h2 className="text-lg font-semibold mb-4">Orders by Status</h2>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                {Object.entries(dashboard.orders_by_status).map(
                  ([status, count]) => (
                    <div key={status} className="flex justify-between border-b pb-2">
                      <span className="capitalize text-muted-foreground">
                        {status}
                      </span>
                      <span className="font-semibold">{count}</span>
                    </div>
                  ),
                )}
              </div>
            </div>

            {/* Quick Links */}
            <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-4">
              <AdminLink href="/admin/products" title="Manage Products" />
              <AdminLink href="/admin/orders" title="Manage Orders" />
              <AdminLink href="/admin/inventory" title="Manage Inventory" />
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function StatCard({
  title,
  value,
  subtitle,
  alert,
}: {
  title: string;
  value: string | number;
  subtitle?: string;
  alert?: boolean;
}) {
  return (
    <div
      className={`border rounded-lg p-6 ${alert ? "border-red-300 bg-red-50" : ""}`}
    >
      <p className="text-sm text-muted-foreground">{title}</p>
      <p className="text-3xl font-bold mt-1">{value}</p>
      {subtitle && (
        <p className="text-sm text-muted-foreground mt-1">{subtitle}</p>
      )}
    </div>
  );
}

function AdminLink({ href, title }: { href: string; title: string }) {
  return (
    <Link
      href={href}
      className="border rounded-lg p-6 hover:shadow-md transition-shadow flex items-center justify-between"
    >
      <span className="font-medium">{title}</span>
      <span className="text-muted-foreground">→</span>
    </Link>
  );
}
