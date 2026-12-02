import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "./AuthContext";

/** Route guard: signed-out visitors are sent to the sign-in page. */
export function RequireAuth() {
  const { username } = useAuth();
  const location = useLocation();
  if (!username) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
