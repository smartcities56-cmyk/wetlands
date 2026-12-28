// Empty values in .env files (e.g. `API_URL=`) count as unset: `||`, not `??`.
// Trailing slashes are dropped: "https://api.example.com/" would otherwise
// produce "//api/v1/..." paths, which the backend answers with 404.
function baseUrl(value: string): string {
  return value.trim().replace(/\/+$/, "");
}

export const env = {
  apiUrl: baseUrl(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"),
};

/**
 * Server-side base URL of the FastAPI backend. Inside Docker this is the
 * service name (http://backend:8000), which the browser cannot reach, so it
 * is kept separate from the public URL. Never import in client components.
 */
export const serverEnv = {
  apiUrl: baseUrl(
    process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  ),
};
