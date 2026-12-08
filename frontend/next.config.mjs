/** @type {import('next').NextConfig} */
const api = process.env.API_INTERNAL_URL || "http://127.0.0.1:8000";

const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  devIndicators: false,
  // Tarayıcı yalnızca Next.js kökenine konuşur; /api istekleri FastAPI'ye aktarılır.
  // Böylece oturum ve CSRF çerezleri aynı kökende kalır.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
};

export default nextConfig;
