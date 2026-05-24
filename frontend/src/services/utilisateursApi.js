/**
 * API Service for Utilisateurs - Sprint 13
 */
import axios from 'axios';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const getUtilisateurs = async (filters = {}) => {
  const params = new URLSearchParams();
  if (filters.actif !== undefined) params.append('actif', filters.actif);
  
  const response = await axios.get(`${API}/utilisateurs?${params.toString()}`);
  return response.data;
};

export const getUtilisateur = async (userId) => {
  const response = await axios.get(`${API}/utilisateurs/${userId}`);
  return response.data;
};

export const updateUtilisateur = async (userId, data) => {
  const response = await axios.patch(`${API}/utilisateurs/${userId}`, data);
  return response.data;
};

export const deleteUtilisateur = async (userId) => {
  const response = await axios.delete(`${API}/utilisateurs/${userId}`);
  return response.data;
};
