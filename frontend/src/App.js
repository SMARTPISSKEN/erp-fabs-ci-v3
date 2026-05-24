import { useLocation, BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import "@/App.css";
import { AuthProvider } from "./hooks/useAuth";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import AuthCallback from "./pages/AuthCallback";
import NotFound from "./pages/NotFound";
import Clients from "./pages/Clients";
import ClientDetail from "./pages/ClientDetail";
import Produits from "./pages/Produits";
import ProduitDetail from "./pages/ProduitDetail";
import Commandes from "./pages/Commandes";
import CommandeDetail from "./pages/CommandeDetail";
import CommandeForm from "./components/commandes/CommandeForm";
import Factures from "./pages/Factures";
import FactureDetail from "./pages/FactureDetail";
import Paiements from "./pages/Paiements";
import PaiementDetail from "./pages/PaiementDetail";
import Stock from "./pages/Stock";
import BonsLivraison from "./pages/BonsLivraison";
import BonsRetour from "./pages/BonsRetour";
import Comptabilite from "./pages/Comptabilite";
import Utilisateurs from "./pages/Utilisateurs";
import Parametres from "./pages/Parametres";
import ProtectedRoute from "./components/ProtectedRoute";
import { Toaster } from "sonner";

function AppRouter() {
  const location = useLocation();
  if (location.hash?.includes("session_id=")) {
    return <AuthCallback />;
  }
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="/login" element={<Login />} />
      <Route path="/dashboard" element={<ProtectedRoute moduleKey="dashboard"><Dashboard /></ProtectedRoute>} />

      {/* Sprint 4 — Clients */}
      <Route path="/clients" element={<ProtectedRoute moduleKey="clients"><Clients /></ProtectedRoute>} />
      <Route path="/clients/:id" element={<ProtectedRoute moduleKey="clients"><ClientDetail /></ProtectedRoute>} />

      {/* Sprint 5 — Produits */}
      <Route path="/produits" element={<ProtectedRoute moduleKey="produits"><Produits /></ProtectedRoute>} />
      <Route path="/produits/:id" element={<ProtectedRoute moduleKey="produits"><ProduitDetail /></ProtectedRoute>} />

      {/* Sprint 6 — Commandes */}
      <Route path="/commandes" element={<ProtectedRoute moduleKey="commandes"><Commandes /></ProtectedRoute>} />
      <Route path="/commandes/nouvelle" element={<ProtectedRoute moduleKey="commandes"><CommandeForm /></ProtectedRoute>} />
      <Route path="/commandes/:id" element={<ProtectedRoute moduleKey="commandes"><CommandeDetail /></ProtectedRoute>} />

      {/* Sprint 7 — Factures */}
      <Route path="/factures" element={<ProtectedRoute moduleKey="factures"><Factures /></ProtectedRoute>} />
      <Route path="/factures/:id" element={<ProtectedRoute moduleKey="factures"><FactureDetail /></ProtectedRoute>} />

      {/* Sprint 8 — Paiements */}
      <Route path="/paiements" element={<ProtectedRoute moduleKey="paiements"><Paiements /></ProtectedRoute>} />
      <Route path="/paiements/:id" element={<ProtectedRoute moduleKey="paiements"><PaiementDetail /></ProtectedRoute>} />

      {/* Sprint 9 — Stock */}
      <Route path="/stock" element={<ProtectedRoute moduleKey="stock"><Stock /></ProtectedRoute>} />

      {/* Sprint 10 — Bons de Livraison */}
      <Route path="/livraisons" element={<ProtectedRoute moduleKey="livraisons"><BonsLivraison /></ProtectedRoute>} />

      {/* Sprint 11 — Bons de Retour */}
      <Route path="/retours" element={<ProtectedRoute moduleKey="retours"><BonsRetour /></ProtectedRoute>} />

      {/* Sprint 12 — Comptabilité */}
      <Route path="/comptabilite" element={<ProtectedRoute moduleKey="comptabilite"><Comptabilite /></ProtectedRoute>} />

      {/* Sprint 13 — Utilisateurs + Paramètres */}
      <Route path="/utilisateurs" element={<ProtectedRoute moduleKey="utilisateurs"><Utilisateurs /></ProtectedRoute>} />
      <Route path="/parametres" element={<ProtectedRoute moduleKey="parametres"><Parametres /></ProtectedRoute>} />

      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}

function App() {
  return (
    <div className="App font-sans">
      <BrowserRouter>
        <AuthProvider>
          <AppRouter />
          <Toaster position="top-right" richColors />
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}

export default App;
