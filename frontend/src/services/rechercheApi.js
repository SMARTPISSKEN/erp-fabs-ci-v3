/**
 * API Service for Recherche Globale - Sprint 15
 */
import axios from 'axios';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const rechercheGlobale = async (query, limit = 20) => {
  const params = new URLSearchParams();
  params.append('q', query);
  if (limit) params.append('limit', limit);
  
  const response = await axios.get(`${API}/recherche/globale?${params.toString()}`);
  return response.data;
};
