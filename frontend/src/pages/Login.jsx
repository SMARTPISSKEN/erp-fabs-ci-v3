import { useSearchParams, Navigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import Logo from "../components/Logo";
import { COMPANY } from "../constants/company";

export default function Login() {
  const { user, isLoading } = useAuth();
  const [params] = useSearchParams();
  const errorParam = params.get("error");

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-[#0A2540] to-[#040f1a]">
        <p className="text-white/60 text-sm">Chargement…</p>
      </div>
    );
  }
  if (user) return <Navigate to="/dashboard" replace />;

  const handleGoogleLogin = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + "/dashboard";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(
      redirectUrl
    )}`;
  };

  return (
    <div className="min-h-screen relative overflow-hidden bg-gradient-to-br from-[#0A2540] via-[#0a2540] to-[#040f1a] flex items-center justify-center px-4">
      {/* decorative grid background */}
      <div
        aria-hidden
        className="absolute inset-0 opacity-[0.07] pointer-events-none"
        style={{
          backgroundImage:
            "linear-gradient(#FFFFFF 1px, transparent 1px), linear-gradient(90deg, #FFFFFF 1px, transparent 1px)",
          backgroundSize: "44px 44px",
        }}
      />
      {/* orange accent blob */}
      <div
        aria-hidden
        className="absolute -top-32 -right-32 w-96 h-96 rounded-full blur-3xl opacity-30"
        style={{ background: "#FF6200" }}
      />

      <div
        data-testid="login-card"
        className="relative z-10 bg-white shadow-2xl rounded-2xl p-10 max-w-md w-full mx-auto"
      >
        <div className="flex flex-col items-center gap-2 mb-8">
          <Logo variant="light" size="lg" />
          <p className="text-xs uppercase tracking-[0.2em] text-[#0A2540]/60 mt-3">
            ERP — Année scolaire {COMPANY.anneeScolaire}
          </p>
        </div>

        <div className="space-y-5">
          <h1 className="text-2xl font-bold text-[#0A2540] tracking-tight text-center">
            Connexion à votre espace
          </h1>
          <p className="text-sm text-gray-600 text-center -mt-2">
            Connectez-vous avec votre compte Google professionnel.
          </p>

          {errorParam && (
            <div
              data-testid="login-error"
              className="bg-red-50 border border-[#C62828]/30 text-[#C62828] text-sm rounded-lg px-4 py-3"
            >
              Échec de la connexion. Veuillez réessayer.
            </div>
          )}

          <button
            data-testid="login-google-btn"
            onClick={handleGoogleLogin}
            className="w-full bg-[#FF6200] hover:bg-[#E65800] active:bg-[#CC4F00] transition-colors text-white py-3 rounded-lg font-semibold flex items-center justify-center gap-3 shadow-md hover:shadow-lg"
          >
            <svg width="20" height="20" viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
              <path
                fill="#FFFFFF"
                d="M44.5 20H24v8.5h11.7C34.7 33 30.1 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3 0 5.7 1.1 7.8 2.9l6-6C34.5 5.5 29.5 3.5 24 3.5 12.7 3.5 3.5 12.7 3.5 24S12.7 44.5 24 44.5c11 0 20-7.5 20-20 0-1.5-.2-3-.5-4.5z"
              />
            </svg>
            Se connecter avec Google
          </button>

          <div className="pt-2 border-t border-gray-100">
            <p className="text-[11px] uppercase tracking-wider text-gray-400 text-center">
              {COMPANY.nom} · {COMPANY.dg} (DG)
            </p>
          </div>
        </div>
      </div>

      <p
        className="absolute bottom-6 left-0 right-0 text-center text-[#F5F5F5]/60 text-xs italic px-4"
        data-testid="login-slogan"
      >
        « {COMPANY.slogan} »
      </p>
    </div>
  );
}
