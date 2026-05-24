import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { useAuth, tokenStore } from "../hooks/useAuth";
import Logo from "../components/Logo";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function AuthCallback() {
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const hasProcessed = useRef(false);

  useEffect(() => {
    if (hasProcessed.current) return;
    hasProcessed.current = true;

    const hash = window.location.hash || "";
    const match = hash.match(/session_id=([^&]+)/);
    if (!match) {
      navigate("/login", { replace: true });
      return;
    }
    const sessionId = decodeURIComponent(match[1]);

    (async () => {
      try {
        const r = await axios.post(`${API}/auth/session`, { session_id: sessionId });
        // Store session_token in localStorage (cookie also set server-side, but ingress
        // strips/wildcards CORS, so we rely on the Authorization header pattern).
        if (r.data?.session_token) {
          tokenStore.set(r.data.session_token);
        }
        setUser(r.data);
        // clean URL fragment
        window.history.replaceState({}, document.title, "/dashboard");
        navigate("/dashboard", { replace: true, state: { user: r.data } });
      } catch (e) {
        console.error("Auth exchange failed", e);
        navigate("/login?error=auth_failed", { replace: true });
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-[#0A2540] to-[#040f1a]">
      <div className="text-white/80 flex flex-col items-center gap-6">
        <Logo variant="dark" size="md" />
        <div className="flex items-center gap-3">
          <span className="inline-block w-2 h-2 rounded-full bg-[#FF6200] animate-pulse" />
          <p className="text-sm tracking-wide" data-testid="auth-callback-status">
            Connexion en cours…
          </p>
        </div>
      </div>
    </div>
  );
}
