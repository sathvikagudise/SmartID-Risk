import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import * as authApi from "./api";
import { useAuthStore } from "./store";
import * as authStorage from "@/lib/auth-storage";
import type { LoginRequest, RegisterRequest } from "./types";

export function useLogin(remember = false) {
  const setAuth = useAuthStore((s) => s.setAuth);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: LoginRequest) => authApi.login(data),
    onSuccess: (res) => {
      authStorage.setToken(res.access_token, remember);
      const payload = JSON.parse(atob(res.access_token.split(".")[1]));
      setAuth(res.access_token, {
        id: Number(payload.sub),
        username: "",
        email: "",
        role: payload.role || "user",
      });
      queryClient.invalidateQueries({ queryKey: ["me"] });
      navigate("/dashboard");
    },
  });
}

export function useRegister() {
  return useMutation({
    mutationFn: (data: RegisterRequest) => authApi.register(data),
  });
}

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: authApi.getMe,
    enabled: authStorage.isAuthenticated(),
    retry: false,
  });
}

export function useUsers() {
  return useQuery({
    queryKey: ["users"],
    queryFn: authApi.getUsers,
    enabled: authStorage.isAuthenticated(),
  });
}

export function useLogout() {
  const clearAuth = useAuthStore((s) => s.clearAuth);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return () => {
    authApi.logout();
    clearAuth();
    queryClient.clear();
    navigate("/login");
  };
}
