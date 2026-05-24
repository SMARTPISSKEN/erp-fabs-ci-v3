/**
 * Page Utilisateurs — Sprint 13
 * Liste, modification rôle/statut (super_admin uniquement pour write)
 */
import React, { useState, useEffect } from "react";
import { UserCog, Edit, Power } from "lucide-react";
import { toast } from "sonner";

import DashboardLayout from "../components/layout/DashboardLayout";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../components/ui/select";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Badge } from "../components/ui/badge";
import { Skeleton } from "../components/ui/skeleton";
import { Switch } from "../components/ui/switch";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { Label } from "../components/ui/label";

import { getUtilisateurs, updateUtilisateur, deleteUtilisateur } from "../services/utilisateursApi";
import { useAuth } from "../hooks/useAuth";

const ROLES = [
  "super_admin",
  "directeur_general",
  "comptable",
  "directeur_commercial",
  "gestionnaire_stock",
  "responsable_magasinier",
  "secretariat",
  "service_logistique",
];
const ROLE_COLORS = {
  super_admin: "bg-red-600",
  directeur_general: "bg-purple-600",
  comptable: "bg-blue-600",
  directeur_commercial: "bg-green-600",
  gestionnaire_stock: "bg-orange-500",
  responsable_magasinier: "bg-yellow-500",
  secretariat: "bg-gray-500",
  service_logistique: "bg-cyan-600",
};

export default function Utilisateurs() {
  const { user } = useAuth();
  const isSuperAdmin = user?.role === "super_admin";

  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingUser, setEditingUser] = useState(null);

  const fetchUsers = async () => {
    setLoading(true);
    try {
      setUsers(await getUtilisateurs());
    } catch (e) { toast.error("Erreur chargement utilisateurs"); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchUsers(); }, []);

  const handleToggleActif = async (u) => {
    try {
      await updateUtilisateur(u.user_id, { actif: !u.actif });
      toast.success(`Utilisateur ${!u.actif ? "activé" : "désactivé"}`);
      fetchUsers();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Erreur");
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6" data-testid="utilisateurs-page">
        <div>
          <h1 className="text-3xl font-bold text-[#0A2540] dark:text-white">Utilisateurs</h1>
          <p className="text-gray-600 dark:text-white/60 mt-1">
            Gestion des comptes et des rôles ({users.length} utilisateur·trice·s)
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center"><UserCog className="h-5 w-5 mr-2" /> Liste des utilisateurs</CardTitle>
            <CardDescription>{isSuperAdmin ? "Vous pouvez modifier les rôles et statuts." : "Lecture seule — réservée au super_admin."}</CardDescription>
          </CardHeader>
          <CardContent>
            {loading ? <Skeleton className="h-32 w-full" /> : users.length === 0 ? (
              <div className="text-center py-12 text-gray-500">Aucun utilisateur</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="border-b">
                    <tr className="text-left">
                      <th className="pb-3 font-semibold">Nom complet</th>
                      <th className="pb-3 font-semibold">Email</th>
                      <th className="pb-3 font-semibold">Rôle</th>
                      <th className="pb-3 font-semibold">Actif</th>
                      <th className="pb-3 font-semibold">Créé le</th>
                      <th className="pb-3 font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.user_id} className="border-b" data-testid={`row-user-${u.email}`}>
                        <td className="py-3 font-medium">{u.nom_complet}</td>
                        <td className="py-3 text-sm text-gray-500">{u.email}</td>
                        <td className="py-3">
                          <Badge className={`${ROLE_COLORS[u.role]} text-white`}>{u.role}</Badge>
                        </td>
                        <td className="py-3">
                          <Switch
                            checked={u.actif}
                            disabled={!isSuperAdmin}
                            onCheckedChange={() => handleToggleActif(u)}
                            data-testid={`switch-actif-${u.email}`}
                          />
                        </td>
                        <td className="py-3 text-sm text-gray-500">{new Date(u.created_at).toLocaleDateString("fr-FR")}</td>
                        <td className="py-3">
                          {isSuperAdmin && (
                            <Button size="sm" variant="outline" onClick={() => setEditingUser(u)} data-testid={`btn-edit-${u.email}`}>
                              <Edit className="h-3 w-3 mr-1" /> Modifier
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {editingUser && (
          <EditUserDialog
            user={editingUser}
            onClose={() => setEditingUser(null)}
            onSaved={() => { setEditingUser(null); fetchUsers(); }}
          />
        )}
      </div>
    </DashboardLayout>
  );
}

function EditUserDialog({ user, onClose, onSaved }) {
  const [nomComplet, setNomComplet] = useState(user.nom_complet);
  const [role, setRole] = useState(user.role);
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    try {
      setSaving(true);
      await updateUtilisateur(user.user_id, { nom_complet: nomComplet, role });
      toast.success("Utilisateur mis à jour");
      onSaved();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Erreur");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent data-testid="dialog-edit-user">
        <DialogHeader>
          <DialogTitle>Modifier l'utilisateur</DialogTitle>
          <DialogDescription>{user.email}</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div>
            <Label>Nom complet</Label>
            <Input value={nomComplet} onChange={(e) => setNomComplet(e.target.value)} data-testid="edit-nom" />
          </div>
          <div>
            <Label>Rôle</Label>
            <Select value={role} onValueChange={setRole}>
              <SelectTrigger data-testid="edit-role"><SelectValue /></SelectTrigger>
              <SelectContent>
                {ROLES.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Annuler</Button>
          <Button onClick={handleSave} disabled={saving} className="bg-[#FF6200] hover:bg-[#E55900]" data-testid="btn-save-user">
            {saving ? "Enregistrement..." : "Enregistrer"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
